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

    def test_dependency_order_priority_fifo_and_retry(self):
        q = self.queue
        q.enqueue("prepare", {}, priority=-1)
        q.enqueue("render", {}, priority=100, depends_on=["prepare"])
        q.enqueue("publish", {}, priority=200, depends_on=["render", "prepare"])
        q.enqueue("independent-first", {}, priority=5)
        q.enqueue("independent-second", {}, priority=5)
        self.assertEqual(q.dependencies("publish"), [
            {"prerequisite_id": "prepare", "state": "pending"},
            {"prerequisite_id": "render", "state": "pending"}])
        first = q.claim("worker", limit=64)
        self.assertEqual([r["task_id"] for r in first], [
            "independent-first", "independent-second", "prepare"])
        self.assertEqual(q.claim("other"), [])
        prepared = first[-1]
        q.finish("prepare", prepared["token"], state="failed", result={})
        self.assertEqual(q.dependencies("render"), [
            {"prerequisite_id": "prepare", "state": "failed"}])
        self.assertEqual(q.claim("other"), [])
        q.retry("prepare", expected_attempt=1)
        retry = q.claim("other", lease_seconds=1)[0]
        self.assertEqual(retry["task_id"], "prepare")
        self.now += 1
        q.recover_expired()
        self.assertEqual(q.dependencies("render")[0]["state"], "interrupted")
        self.assertEqual(q.claim("worker"), [])
        q.retry("prepare", expected_attempt=2)
        retry = q.claim("other")[0]
        with self.assertRaises(LeaseError):
            q.finish("prepare", prepared["token"], state="succeeded", result={})
        q.finish("prepare", retry["token"], state="succeeded", result={"verified": True})
        render = q.claim("worker", limit=64)
        self.assertEqual([r["task_id"] for r in render], ["render"])
        self.assertEqual(q.claim("worker", limit=64), [])
        q.finish("render", render[0]["token"], state="succeeded", result={})
        self.assertEqual([r["task_id"] for r in q.claim("worker")], ["publish"])

    def test_dependency_validation_idempotence_and_cancel(self):
        q = self.queue
        q.enqueue("a", {})
        q.enqueue("b", {})
        for invalid in (["later"], ["c"], ["a", "a"], "a", { "a": 1 },
                        [None], ["bad id"], [f"item-{i}" for i in range(65)]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                q.enqueue("c", {}, depends_on=invalid)
            self.assertIsNone(q.status("c"))
        self.assertTrue(q.enqueue("c", {}, depends_on=["b", "a"]))
        self.assertFalse(q.enqueue("c", {}, depends_on=["a", "b"]))
        with self.assertRaises(ValueError):
            q.enqueue("c", {}, depends_on=["a"])
        with self.assertRaises(ValueError):
            q.enqueue("a", {}, depends_on=["c"])
        self.assertIsNone(q.dependencies("unknown"))
        self.assertEqual(q.dependencies("a"), [])
        self.assertTrue(q.cancel("a"))
        self.assertEqual(q.dependencies("c")[0]["state"], "cancelled")
        b = q.claim("worker")[0]
        q.finish("b", b["token"], state="succeeded", result={})
        self.assertEqual(q.claim("worker"), [])
        self.assertTrue(q.cancel("c"))
        self.assertEqual(q.counts()["cancelled"], 2)

    def test_dependency_workers_never_claim_waiting_or_duplicate_tasks(self):
        q = self.queue
        q.enqueue("prepare", {})
        for i in range(24):
            q.enqueue(f"step-{i}", {}, priority=100, depends_on=["prepare"])
        ready = q.claim("leader")[0]
        self.assertEqual(ready["task_id"], "prepare")
        def parallel_claim():
            gate = threading.Barrier(4)
            def claim(i):
                local = TaskQueue(self.path, clock=lambda: self.now)
                gate.wait(timeout=10)
                return local.claim(f"worker-{i}", limit=6)
            with ThreadPoolExecutor(4) as pool:
                return [r for batch in pool.map(claim, range(4)) for r in batch]
        self.assertEqual(parallel_claim(), [])
        q.finish("prepare", ready["token"], state="succeeded", result={})
        rows = parallel_claim()
        self.assertEqual({r["task_id"] for r in rows}, {f"step-{i}" for i in range(24)})
        self.assertEqual(len(rows), 24)
        self.assertEqual(len({r["token"] for r in rows}), 24)

    def test_version_one_migration_retains_rows_and_live_lease(self):
        # v1's task and attempt tables are unchanged; simulate its exact
        # two-table database with populated old records and no prerequisites.
        q = self.queue
        q.enqueue("done", {"original": True})
        q.enqueue("active", {})
        q.enqueue("pending", {})
        rows = q.claim("worker", limit=2)
        q.finish("done", rows[0]["token"], state="succeeded", result={"verified": 3})
        statuses = {name: q.status(name) for name in ("done", "active", "pending")}
        histories = {name: q.history(name) for name in statuses}
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TRIGGER enforce_task_prerequisites")
            db.execute("DROP TABLE task_dependency")
            db.execute("PRAGMA user_version=1")
        with ThreadPoolExecutor(4) as pool:
            reopened = list(pool.map(lambda _: TaskQueue(self.path, clock=lambda: self.now), range(4)))
        for current in reopened:
            self.assertEqual({name: current.status(name) for name in statuses}, statuses)
            self.assertEqual({name: current.history(name) for name in statuses}, histories)
            self.assertEqual(current.dependencies("pending"), [])
        q = reopened[0]
        q.enqueue("next", {}, priority=100, depends_on=["done", "active"])
        # A stale v1 connection uses this legacy claim UPDATE without an
        # eligibility predicate. The storage guard must fail closed.
        with sqlite3.connect(self.path) as db, self.assertRaises(sqlite3.IntegrityError):
            db.execute("UPDATE task SET state='leased',attempt=1,updated=1000 WHERE id='next'")
        self.assertEqual(q.status("next")["state"], "pending")
        self.assertEqual(q.status("next")["attempt"], 0)
        self.assertEqual(q.history("next"), [])
        claim = q.claim("worker")
        self.assertEqual([r["task_id"] for r in claim], ["pending"])
        q.finish("active", rows[1]["token"], state="succeeded", result={"old-token": "valid"})
        self.assertEqual([r["task_id"] for r in q.claim("worker")], ["next"])
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)

    def test_malformed_version_one_migration_fails_without_mutation(self):
        path = Path(self.tmp.name) / "malformed.db"
        with sqlite3.connect(path) as db:
            db.execute("PRAGMA application_id=0x51554555")
            db.execute("PRAGMA user_version=1")
            db.execute("CREATE TABLE task(id TEXT)")
        with self.assertRaises(ValueError):
            TaskQueue(path)
        with sqlite3.connect(path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT name FROM sqlite_master").fetchall(), [("task",)])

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
