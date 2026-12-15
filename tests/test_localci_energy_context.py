"""The existing localci-budget document records explicit run and runner provenance."""
import hashlib
import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts import localci_budget_probe as probe


class EnergyContextTest(unittest.TestCase):
    def test_observed_context(self):
        env = {"GITHUB_REPOSITORY": "owner/repo", "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2",
               "GITHUB_EVENT_NAME": "push", "GITHUB_JOB": "local-ci", "GITHUB_SHA": "a" * 40, "RUNNER_OS": "Linux",
               "RUNNER_ARCH": "X64", "ImageOS": "ubuntu24", "ImageVersion": "20261212.1"}
        with patch.dict(os.environ, env, clear=True):
            with patch.object(probe.ghi, "actions_environment_identity",
                              wraps=probe.ghi.actions_environment_identity) as observe:
                result = probe.energy_context()
                observe.assert_called_once_with()
        self.assertEqual(result["github_event_sha"], "a" * 40)
        self.assertEqual(result["run_identity"], {"repository": "owner/repo", "run_id": "123", "run_attempt": "2",
                                                 "event": "push", "job": "local-ci"})
        context = result["measurement_context"]
        self.assertEqual(context["scope"], "localci-budget/linkcheck-child-cpu/1")
        self.assertEqual(context["probe_sha256"], hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest())
        self.assertEqual(context["test_source_sha256"],
                         hashlib.sha256((probe.ROOT / "tests/test_linkcheck.py").read_bytes()).hexdigest())
        for key, path in (("dependency_lock_sha256", "uv.lock"),
                          ("runner_provider_sha256", "vendor/yourself.py")):
            self.assertEqual(context[key], hashlib.sha256((probe.ROOT / path).read_bytes()).hexdigest())
        self.assertEqual(context["image_os"], "ubuntu24")
        self.assertEqual(context["image_version"], "20261212.1")
        self.assertEqual(context["runner_arch"], "X64")

    def test_resource_observation_survives_invalid_uptime(self):
        # Exercise the actual loaded vendor through the budget's CPU selector.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc, cg = root / "proc", root / "cgroup"
            proc.mkdir()
            cg.mkdir()
            (proc / "meminfo").write_text("MemTotal: 64 kB\n", encoding="utf-8")
            (cg / "cpu.max").write_text("200000 100000\n", encoding="utf-8")
            for raw, expected in (("0.0", 0), ("90061.5", 90061), ("-0.1", None),
                                  ("-1", None), ("nan", None), ("inf", None),
                                  ("1e9999", None), ("bad", None)):
                with self.subTest(raw=raw):
                    (proc / "uptime").write_text(raw + " 0\n", encoding="utf-8")
                    with patch.object(probe.yourself.os, "cpu_count", return_value=4):
                        with patch.object(probe.yourself.os, "sched_getaffinity",
                                          return_value={0, 1}, create=True):
                            facts = probe.yourself.resource_facts(proc_root=proc, cgroup_root=cg)
                    self.assertEqual(facts["uptime_seconds"], expected)
                    self.assertEqual(facts["memory_total_bytes"], 64 * 1024)
                    self.assertEqual(facts["cpu_limit"], 2.0)
                    self.assertEqual(probe.measured_vcpus(facts), 2)

    def test_resource_observation_distinguishes_missing_and_invalid_v2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc, cg = root / "proc", root / "cgroup"
            proc.mkdir()
            (cg / "cpu").mkdir(parents=True)
            (cg / "memory").mkdir()
            (proc / "meminfo").write_text("MemTotal: 64 kB\n", encoding="utf-8")
            (cg / "cpu" / "cpu.cfs_quota_us").write_text("100000", encoding="utf-8")
            (cg / "cpu" / "cpu.cfs_period_us").write_text("100000", encoding="utf-8")
            (cg / "memory" / "memory.limit_in_bytes").write_text("4096", encoding="utf-8")
            for cpu, memory, expected in (
                (None, None, (1.0, 4096)),
                ("", "", (None, None)),
                ("50000 100000 extra", "²", (None, None)),
                ("max 100000", "max", (None, None)),
                ("200000 100000", "8192", (2.0, 8192)),
            ):
                with self.subTest(cpu=cpu, memory=memory):
                    for name, raw in (("cpu.max", cpu), ("memory.max", memory)):
                        path = cg / name
                        if raw is None:
                            path.unlink(missing_ok=True)
                        else:
                            path.write_text(raw, encoding="utf-8")
                    reads = []
                    original = Path.open

                    def observed(path, *args, **kwargs):
                        if cg in path.parents:
                            reads.append(path.name)
                        return original(path, *args, **kwargs)

                    with patch.object(Path, "open", observed):
                        with patch.object(probe.yourself.os, "cpu_count", return_value=4):
                            with patch.object(probe.yourself.os, "sched_getaffinity",
                                              return_value={0, 1}, create=True):
                                facts = probe.yourself.resource_facts(proc_root=proc, cgroup_root=cg)
                    self.assertEqual((facts["cpu_limit"], facts["memory_limit_bytes"]), expected)
                    self.assertEqual(facts["memory_total_bytes"], 64 * 1024)
                    self.assertEqual(probe.measured_vcpus(facts), 2)
                    self.assertEqual(reads.count("cpu.max"), 1)
                    self.assertEqual(reads.count("memory.max"), 1)
                    if cpu is not None:
                        self.assertEqual(reads, ["memory.max", "cpu.max"])

    def test_resource_observation_survives_malformed_meminfo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc, cg = root / "proc", root / "cgroup"
            proc.mkdir()
            cg.mkdir()
            (proc / "uptime").write_text("12.5 0\n", encoding="utf-8")
            (cg / "cpu.max").write_text("200000 100000\n", encoding="utf-8")
            for raw, expected in (
                ("64 kB", 65536), ("0 kB", 0), ("² kB", None),
                ("１２ kB", None), ("1" * 5000 + " kB", None),
                ("64 MB", None), (str(2 ** 54) + " kB", None),
            ):
                with self.subTest(raw=raw[:40]):
                    (proc / "meminfo").write_text(
                        f"MemTotal: {raw}\nMemAvailable: 32 kB\nSwapTotal: 0 kB\n",
                        encoding="utf-8")
                    reads = []
                    original = Path.open

                    def observed(path, *args, **kwargs):
                        if path == proc / "meminfo":
                            reads.append(path)
                        return original(path, *args, **kwargs)

                    with patch.object(Path, "open", observed):
                        with patch.object(probe.yourself.os, "cpu_count", return_value=4):
                            with patch.object(probe.yourself.os, "sched_getaffinity",
                                              return_value={0, 1}, create=True):
                                facts = probe.yourself.resource_facts(proc_root=proc, cgroup_root=cg)
                    self.assertEqual(facts["memory_total_bytes"], expected)
                    self.assertEqual(facts["memory_available_bytes"], 32768)
                    self.assertEqual(facts["swap_total_bytes"], 0)
                    self.assertEqual(facts["uptime_seconds"], 12)
                    self.assertEqual(facts["cpu_limit"], 2.0)
                    self.assertEqual(probe.measured_vcpus(facts), 2)
                    self.assertEqual(len(reads), 1)

    def test_missing_context_is_not_invented(self):
        with patch.dict(os.environ, {}, clear=True):
            result = probe.energy_context()
        self.assertTrue(all(value is None for value in result["run_identity"].values()))
        self.assertIsNone(result["github_event_sha"])
        for key in ("runner_os", "runner_arch", "image_os", "image_version"):
            self.assertIsNone(result["measurement_context"][key])


    def test_invalid_identity_and_changed_attempt(self):
        env = {"GITHUB_REPOSITORY": "owner/repo", "GITHUB_RUN_ID": "123",
               "GITHUB_RUN_ATTEMPT": "1", "GITHUB_JOB": "/private/path",
               "GITHUB_SHA": "invalid", "GITHUB_TOKEN": "do-not-record"}
        with patch.dict(os.environ, env, clear=True):
            first = probe.energy_context()
            os.environ["GITHUB_RUN_ATTEMPT"] = "2"
            second = probe.energy_context()
        self.assertEqual(first["run_identity"]["run_attempt"], "1")
        self.assertEqual(second["run_identity"]["run_attempt"], "2")
        self.assertIsNone(second["run_identity"]["job"])
        self.assertIsNone(second["github_event_sha"])
        self.assertNotIn("do-not-record", str(second))
        self.assertNotIn("/private/path", str(second))


if __name__ == "__main__":
    unittest.main()
