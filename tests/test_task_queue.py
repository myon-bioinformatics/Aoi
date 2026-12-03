"""Local SQLite handoff, recovery, and actual multi-worker exclusion."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest

from queryulib.task_queue import LeaseError, TaskQueue


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "queue.db"
        self.now = 1000
        self.queue = TaskQueue(self.path, clock=lambda: self.now)

    def test_priority_fifo_idempotence_and_reopen(self):
        q = self.queue
        self.assertTrue(q.enqueue("first", {"source": "a"}))
        self.assertFalse(q.enqueue("first", {"source": "a"}))
        with self.assertRaises(ValueError):
            q.enqueue("first", {"source": "different"})
        q.enqueue("high", {"source": "b"}, priority=2)
        q.enqueue("second", {}, priority=0)
        claims = TaskQueue(self.path, clock=lambda: self.now).claim("worker", limit=3)
        self.assertEqual([r["task_id"] for r in claims], ["high", "first", "second"])
        q.finish("first", claims[1]["token"], state="succeeded", result={"sha": "x"})
        self.assertEqual(q.status("first")["state"], "succeeded")
        self.assertEqual(q.history("first")[0]["result"], {"sha": "x"})
        self.assertNotIn("token", q.history("first")[0])
        self.assertEqual(q.counts()["leased"], 2)
        self.assertFalse(q.cancel("high"))

    def test_expiry_fencing_and_explicit_retry_history(self):
        q = self.queue
        q.enqueue("task", {})
        first = q.claim("w1", lease_seconds=5)[0]
        self.now += 4
        self.assertEqual(q.renew("task", first["token"], lease_seconds=5), 1009)
        self.now = 1009
        with self.assertRaises(LeaseError):
            q.finish("task", first["token"], state="succeeded", result={})
        self.assertEqual(q.claim("w2"), [])
        self.assertEqual(q.recover_expired(), [{"task_id": "task", "attempt": 1}])
        self.assertEqual(q.status("task")["state"], "interrupted")
        self.assertEqual(q.claim("w2"), [])
        with self.assertRaises(LeaseError):
            q.retry("task", expected_attempt=2)
        q.retry("task", expected_attempt=1)
        second = q.claim("w2")[0]
        self.assertEqual(second["attempt"], 2)
        with self.assertRaises(LeaseError):
            q.finish("task", first["token"], state="succeeded", result={})
        q.finish("task", second["token"], state="failed", result={"error_type": "OSError"})
        self.assertEqual([r["state"] for r in q.history("task")], ["failed", "interrupted"])
        q.retry("task", expected_attempt=2)
        self.assertTrue(q.cancel("task"))
        self.assertEqual(q.claim("w3"), [])

    def test_thread_contention_claims_each_task_once(self):
        q = self.queue
        for i in range(12):
            q.enqueue(str(i), {"i": i})
        gate = threading.Barrier(4)
        def claim(i):
            local = TaskQueue(self.path, clock=lambda: self.now)
            gate.wait(timeout=10)
            return local.claim(f"worker-{i}", limit=3)
        with ThreadPoolExecutor(4) as pool:
            claims = [row for batch in pool.map(claim, range(4)) for row in batch]
        self.assertEqual(sorted(r["task_id"] for r in claims), sorted(str(i) for i in range(12)))
        self.assertEqual(len({r["token"] for r in claims}), 12)

    def test_distinct_processes_claim_same_db(self):
        for i in range(6):
            self.queue.enqueue(str(i), {})
        source = str(Path(__file__).resolve().parents[1] / "queryulib")
        code = ("import sys,json; sys.path.insert(0, sys.argv[1]); "
                "from task_queue import TaskQueue; "
                "q=TaskQueue(sys.argv[2],clock=lambda:1000); "
                "print(json.dumps(q.claim(sys.argv[3],limit=3)))")
        children = [subprocess.Popen([sys.executable, "-I", "-S", "-c", code, source,
                    str(self.path), f"worker-{i}"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True) for i in range(2)]
        try:
            rows = []
            for child in children:
                out, err = child.communicate(timeout=15)
                self.assertEqual(child.returncode, 0, err)
                rows.extend(json.loads(out))
            self.assertEqual(sorted(r["task_id"] for r in rows), list("012345"))
        finally:
            for child in children:
                if child.poll() is None:
                    child.kill()
                    child.communicate()

    def test_invalid_inputs_and_foreign_database(self):
        q = self.queue
        for value in ({"a": float("nan")}, {"a": "x" * (1 << 20)}, []):
            with self.assertRaises(ValueError):
                q.enqueue("bad", value)
        with self.assertRaises(ValueError):
            q.claim("worker", limit=65)
        with self.assertRaises(ValueError):
            q.claim("worker", lease_seconds=0)
        q.enqueue("task", {})
        item = q.claim("worker")[0]
        with self.assertRaises(ValueError):
            q.finish("task", item["token"], state="pending", result={})
        with self.assertRaises(LeaseError):
            q.finish("task", "wrong", state="succeeded", result={})
        self.assertEqual(q.status("task")["state"], "leased")
        path = Path(self.tmp.name) / "unrelated.db"
        with sqlite3.connect(path) as conn:
            conn.execute("CREATE TABLE keep(x)")
        with self.assertRaises(ValueError):
            TaskQueue(path)
        with sqlite3.connect(path) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT count(*) FROM keep").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
