"""Offline stdlib tests; real native executor lanes on Python 3.15."""
import graphlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from nagoyalib import parallel as p


class DependencyPlan(unittest.TestCase):
    def test_layers_and_invalid_graph(self):
        self.assertEqual(p.dependency_batches({
            "finish": ["left", "right"], "right": ["start"],
            "start": [], "left": ["start", "start"], "independent": []
        }), [["start", "independent"], ["right", "left"], ["finish"]])
        self.assertEqual(p.dependency_batches({}), [])
        with self.assertRaisesRegex(ValueError, "unknown prerequisite"):
            p.dependency_batches({"task": ["missing"]})
        with self.assertRaises(graphlib.CycleError):
            p.dependency_batches({"a": ["b"], "b": ["a"]})
        with self.assertRaises(ValueError):
            p.dependency_batches({"a": "b", "b": []})

    def test_runtime_boundary(self):
        if sys.version_info < (3, 15):
            with self.assertRaisesRegex(RuntimeError, "3.15"):
                p.parallel_map(abs, [-1], mode="thread")
        else:
            self.assertEqual(p.parallel_map(abs, [-1], mode="thread"), [1])


@unittest.skipUnless(sys.version_info >= (3, 15), "3.15 specialist execution contract")
class ParallelContract(unittest.TestCase):
    def test_resource_limits(self):
        with patch.object(os, "process_cpu_count", return_value=8):
            self.assertEqual(p.worker_budget(mode="interpreter", workers=7,
                resource_facts={"usable_cpus": 4, "cpu_limit": 2.8}), 2)
            self.assertEqual(p.worker_budget(mode="thread", workers=7,
                resource_facts={"usable_cpus": 1}, memory_budget_bytes=300,
                memory_per_worker_bytes=100), 3)
            self.assertEqual(p.worker_budget(mode="process", workers=4,
                resource_facts={"cpu_limit": .25}), 1)
        for kwargs in ({"workers": True}, {"workers": 0},
                       {"memory_budget_bytes": 10},
                       {"memory_budget_bytes": 10, "memory_per_worker_bytes": 11}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                p.worker_budget(mode="thread", **kwargs)
        with self.assertRaises(ValueError):
            p.worker_budget(mode="process", resource_facts={"cpu_limit": float("nan")})

    def test_real_thread_concurrency_and_input_order(self):
        gate = threading.Barrier(2)
        def work(x):
            gate.wait(timeout=10)
            return x * x
        self.assertEqual(p.parallel_map(work, iter([3, 1, 4, 2]), mode="thread",
                                        workers=2, buffersize=2), [9, 1, 16, 4])

    def test_native_interpreter_and_process_equal_serial(self):
        values = [-3, 1, 0, -5]
        for mode in p.MODES:
            with self.subTest(mode=mode):
                self.assertEqual(p.parallel_map(abs, iter(values), mode=mode,
                        workers=2, buffersize=2, timeout=30), list(map(abs, values)))
                self.assertEqual(p.parallel_map(abs, [], mode=mode, workers=1), [])

    def test_errors_not_hidden_or_retried(self):
        for mode in p.MODES:
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                p.parallel_map(int, ["1", "bad", "3"], mode=mode,
                               workers=2, buffersize=2, timeout=30)
        for policy in ("terminate", "kill"):
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                p.parallel_map(int, ["bad"], mode="process", workers=1,
                               buffersize=1, on_error=policy, timeout=30)
        with self.assertRaises(ValueError):
            p.parallel_map(abs, [1], mode="thread", on_error="kill")
        with self.assertRaises(ValueError):
            p.parallel_map(abs, [1], mode="thread", buffersize=0)
        with self.assertRaises(ValueError):
            p.parallel_map(abs, [1], mode="automatic")
        with self.assertRaises(ValueError):
            p.parallel_map(abs, [1], mode="thread", timeout=float("nan"))

    def test_copyable_one_file(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "parallel.py"
            shutil.copyfile(p.__file__, target)
            proc = subprocess.run([sys.executable, "-I", "-S", "-c",
                "import sys; sys.path.insert(0, sys.argv[1]); "
                "from parallel import parallel_map; "
                "assert parallel_map(abs, [-2], mode='thread') == [2]", d],
                check=False, capture_output=True, text=True, timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
