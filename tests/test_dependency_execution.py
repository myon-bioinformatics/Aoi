"""Real event-driven execution, bounded submission and explicit failure evidence."""
from concurrent.futures import ThreadPoolExecutor
from graphlib import CycleError
from threading import Event
import unittest
from unittest.mock import patch

from nagoyalib import parallel as p


def success(result):
    return result["status"] == "success"


def blocked(key, blockers):
    return {"status": "blocked", "blocked_by": list(blockers)}


def failed(key, error):
    return {"status": "error", "error": type(error).__name__}


class DependencyExecution(unittest.TestCase):
    def test_child_does_not_wait_for_unrelated_job(self):
        other_started, child_finished = Event(), Event()
        def work(key):
            if key == "other":
                other_started.set()
                if not child_finished.wait(5):
                    raise AssertionError("unrelated job delayed child")
            elif key == "first":
                if not other_started.wait(5):
                    raise AssertionError("independent job did not start")
            else:
                child_finished.set()
            return {"status": "success"}
        graph = {"first": [], "other": [], "child": ["first"]}
        result = p.execute_dependencies(graph, work, workers=2,
            accepts=success, on_blocked=blocked, on_error=failed)
        self.assertEqual(list(result), list(graph))
        self.assertTrue(all(map(success, result.values())), result)

    def test_blocked_and_held_evidence_does_not_stop_independent_work(self):
        called = []
        def work(key):
            called.append(key)
            if key == "exception":
                raise OSError("failure")
            return {"status": "held" if key == "hold" else "success"}
        graph = {"exception": [], "hold": [], "child": ["exception", "hold"],
                 "grandchild": ["child"], "independent": []}
        result = p.execute_dependencies(graph, work, workers=2, accepts=success,
            on_blocked=blocked, on_error=failed)
        self.assertCountEqual(called, ["exception", "hold", "independent"])
        self.assertEqual(result["exception"], {"status": "error", "error": "OSError"})
        self.assertEqual(result["child"], {"status": "blocked", "blocked_by": ["exception", "hold"]})
        self.assertEqual(result["grandchild"], {"status": "blocked", "blocked_by": ["child"]})
        self.assertTrue(success(result["independent"]))

    def test_all_ready_submissions_are_bounded(self):
        outstanding = []
        class RecordingExecutor(ThreadPoolExecutor):
            def submit(self, *args, **kwargs):
                # The submitting thread is the only writer. Futures may finish
                # between samples; use an event so the first two cannot finish
                # until the first wait (which must see only two submissions).
                future = super().submit(*args, **kwargs)
                outstanding.append(future)
                return future
        gate = Event()
        native_wait = p.futures.wait
        def wait(running, **kwargs):
            self.assertLessEqual(len(running), 2)
            if not gate.is_set():
                try:
                    self.assertEqual(len(outstanding), 2)
                finally:
                    gate.set()
            return native_wait(running, **kwargs)
        def work(key):
            if not gate.wait(5):
                raise AssertionError("no coordinator wait")
            return {"status": "success"}
        graph = {str(i): [] for i in range(20)}
        with patch.object(p.futures, "ThreadPoolExecutor", RecordingExecutor), patch.object(p.futures, "wait", wait):
            result = p.execute_dependencies(graph, work, workers=2, accepts=success,
                on_blocked=blocked, on_error=failed)
        self.assertEqual(len(outstanding), 20)
        self.assertTrue(all(map(success, result.values())))

    def test_invalid_graph_before_execution(self):
        def never(key):
            self.fail("invalid graph started execution")
        kwargs = dict(accepts=success, on_blocked=blocked, on_error=failed)
        for graph in ({"a": ["missing"]}, {"a": "b", "b": []}, {"a": [None]}):
            with self.subTest(graph=graph), self.assertRaises(ValueError):
                p.execute_dependencies(graph, never, **kwargs)
        with self.assertRaises(CycleError):
            p.execute_dependencies({"a": ["b"], "b": ["a"]}, never, **kwargs)
        with self.assertRaises(ValueError):
            p.execute_dependencies({}, never, workers=0, **kwargs)
        self.assertEqual(p.execute_dependencies({}, never, **kwargs), {})
        self.assertEqual(p.dependency_batches({"finish": ["left", "right"], "right": ["start"],
            "start": [], "left": ["start", "start"], "independent": []}),
            [["start", "independent"], ["right", "left"], ["finish"]])
