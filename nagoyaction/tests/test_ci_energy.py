"""CI energy estimate: constants, comparison, X-ray rows and retry-ledger projection."""
import base64
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib

import nagoyaction as na


class Estimate(unittest.TestCase):
    def test_constants_come_from_the_cited_tables(self):
        self.assertEqual(na.CI_ENERGY_MAX_WATTS_PER_VCPU_BY_CLOUD, {"aws": 3.5, "azure": 3.76, "gcp": 4.26})
        self.assertEqual(na.CI_ENERGY_WATTS_PER_VCPU, 4.26)
        self.assertEqual(na.CI_ENERGY_RUNNER_VCPUS["ubuntu-latest"], 4)
        self.assertEqual(na.CI_ENERGY_RUNNER_VCPUS["ubuntu-slim"], 1)

    def test_cpu_basis_counts_core_seconds_once(self):
        self.assertEqual(na.ci_energy_estimate("ubuntu-latest", cpu_seconds=2.5, wall_seconds=100),
                         {"estimated_joules": 2.5 * 4.26, "energy_time_basis": "cpu",
                          "runner_label": "ubuntu-latest", "vcpus": 4, "vcpus_source": "table"})

    def test_wall_basis_prices_every_vcpu(self):
        self.assertEqual(na.ci_energy_estimate("ubuntu-24.04", wall_seconds=3),
                         {"estimated_joules": 3 * 4 * 4.26, "energy_time_basis": "wall",
                          "runner_label": "ubuntu-24.04", "vcpus": 4, "vcpus_source": "table"})
        self.assertEqual(na.ci_energy_estimate("ubuntu-slim", wall_seconds=0)["estimated_joules"], 0)

    def test_measured_vcpus_replace_the_table_and_are_labelled(self):
        wall = na.ci_energy_estimate("ubuntu-latest", wall_seconds=3, measured_vcpus=2)
        self.assertEqual((wall["estimated_joules"], wall["vcpus"], wall["vcpus_source"]),
                         (3 * 2 * 4.26, 2, "measured"))
        cpu = na.ci_energy_estimate("ubuntu-latest", cpu_seconds=3, measured_vcpus=2)
        self.assertEqual((cpu["estimated_joules"], cpu["vcpus"], cpu["vcpus_source"]),
                         (3 * 4.26, 2, "measured"))

    def test_refuses_invalid_measured_vcpus(self):
        for value in (0, -1, 2.0, True, "4"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "positive integer"):
                na.ci_energy_estimate("ubuntu-latest", wall_seconds=1, measured_vcpus=value)

    def test_refuses_unknown_labels_and_invalid_times(self):
        with self.assertRaisesRegex(ValueError, "unknown runner label"):
            na.ci_energy_estimate("macos-latest", wall_seconds=1)
        for kwargs in ({}, {"wall_seconds": True}, {"cpu_seconds": math.nan},
                       {"cpu_seconds": -1}, {"wall_seconds": "1"}):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, "finite nonnegative"):
                na.ci_energy_estimate("ubuntu-latest", **kwargs)


class Rise(unittest.TestCase):
    def test_strictly_more_than_the_threshold(self):
        self.assertEqual(na.ci_energy_rise_exceeds(100, 121),
                         {"exceeded": True, "rise_percent": 21.0, "threshold_percent": 20})
        self.assertFalse(na.ci_energy_rise_exceeds(10, 12)["exceeded"])
        self.assertEqual(na.ci_energy_rise_exceeds(100, 90)["rise_percent"], -10.0)
        self.assertFalse(na.ci_energy_rise_exceeds(100, 90)["exceeded"])
        self.assertEqual(na.ci_energy_rise_exceeds(100, 105, threshold_percent=4.5),
                         {"exceeded": True, "rise_percent": 5.0, "threshold_percent": 4.5})

    def test_comparison_is_exact_on_the_given_floats(self):
        # 0.1 + 0.2 is slightly above 0.3, so the exact rise is just above 0.
        result = na.ci_energy_rise_exceeds(0.3, 0.1 + 0.2, threshold_percent=0)
        self.assertTrue(result["exceeded"])
        self.assertGreater(result["rise_percent"], 0)

    def test_zero_previous_period(self):
        self.assertEqual(na.ci_energy_rise_exceeds(0, 0),
                         {"exceeded": False, "rise_percent": 0.0, "threshold_percent": 20})
        self.assertEqual(na.ci_energy_rise_exceeds(0, 0.5),
                         {"exceeded": True, "rise_percent": None, "threshold_percent": 20})

    def test_refuses_invalid_inputs(self):
        for args, kwargs in (((-1, 1), {}), ((1, math.inf), {}), ((1, False), {}),
                             ((1, 1), {"threshold_percent": -5}), ((1, 1), {"threshold_percent": None})):
            with self.subTest(args=args, kwargs=kwargs), self.assertRaisesRegex(ValueError, "finite and nonnegative"):
                na.ci_energy_rise_exceeds(*args, **kwargs)


def _order(needs):
    import graphlib
    return graphlib.TopologicalSorter(needs).static_order()


class XrayEnergy(unittest.TestCase):
    def test_rows_carry_estimate_and_basis(self):
        report = na.pipeline_xray({
            "cpu": {"status": "completed", "observed_duration_s": 10, "cpu_s": 1.5, "runner": "ubuntu-latest"},
            "wall": {"status": "failed", "started_s": 2, "finished_s": 4.5, "runner": "ubuntu-slim"},
            "unpriced": {"status": "completed", "observed_duration_s": 3},
            "untimed": {"status": "blocked", "runner": "ubuntu-latest"},
        }, dependency_order=_order)
        rows = report["observations"]
        self.assertEqual((rows["cpu"]["estimated_joules"], rows["cpu"]["energy_time_basis"]), (1.5 * 4.26, "cpu"))
        self.assertEqual((rows["wall"]["estimated_joules"], rows["wall"]["energy_time_basis"]), (2.5 * 4.26, "wall"))
        self.assertEqual((rows["cpu"]["vcpus"], rows["cpu"]["vcpus_source"]), (4, "table"))
        self.assertEqual((rows["wall"]["vcpus"], rows["wall"]["vcpus_source"]), (1, "table"))
        for name in ("unpriced", "untimed"):
            self.assertEqual((rows[name]["estimated_joules"], rows[name]["energy_time_basis"]), (None, None))
            self.assertEqual((rows[name]["vcpus"], rows[name]["vcpus_source"]), (None, None))

    def test_refuses_unknown_runner_and_nonterminal_cpu_time(self):
        with self.assertRaisesRegex(ValueError, "unknown runner label"):
            na.pipeline_xray({"a": {"runner": "self-hosted"}}, dependency_order=_order)
        with self.assertRaisesRegex(ValueError, "nonterminal job has terminal timing evidence"):
            na.pipeline_xray({"a": {"status": "blocked", "cpu_s": 1}}, dependency_order=_order)
        with self.assertRaisesRegex(ValueError, "cpu_s must be finite"):
            na.pipeline_xray({"a": {"status": "completed", "cpu_s": -1}}, dependency_order=_order)


class LedgerEnergy(unittest.TestCase):
    PLAN = {"schema": "nagoyaction-pipeline/1", "failure_policy": "collect"}

    def write_ledger(self, root, *, elapsed=1500):
        first, second = "a" * 32, "b" * 32
        lines = [na._ledger_line({"schema": na._LEDGER_SCHEMA, "kind": "plan", "run_id": first,
                                  "retry_of": None, "plan": self.PLAN})]
        for row in ({"status": "started"}, {"status": "completed", "elapsed_ms": 500},
                    {"status": "started"}, {"status": "failed", "elapsed_ms": elapsed},
                    {"skipped": True}):
            lines.append(na._ledger_line({"failure_policy": "collect", "run_id": first, **row}))
        prefix = hashlib.sha256(b"".join(lines)).hexdigest()
        lines.append(na._ledger_line({"schema": na._LEDGER_SCHEMA, "kind": "diagnosis", "run_id": first,
                                      "prefix_sha256": prefix, "observation": {}}))
        lines.append(na._ledger_line({"schema": na._LEDGER_SCHEMA, "kind": "plan", "run_id": second,
                                      "retry_of": first, "plan": self.PLAN}))
        lines.append(na._ledger_line({"failure_policy": "collect", "run_id": second,
                                      "status": "failed", "elapsed_ms": 250}))
        path = Path(root) / "ci.jsonl"
        path.write_bytes(b"".join(lines))
        return path

    def archive_first_attempt(self, path):
        """Replace the closed first attempt with one archive envelope, as compaction does."""
        raw = path.read_bytes()
        end = na._ledger_scan(raw)["latest_start"]
        old = raw[:end]
        archive = {"schema": na._LEDGER_SCHEMA, "kind": "archive", "run_ids": ["a" * 32],
                   "retry_of": None, "original_plan": self.PLAN, "raw_bytes": len(old),
                   "raw_sha256": hashlib.sha256(old).hexdigest(),
                   "data": base64.b64encode(zlib.compress(old)).decode("ascii")}
        archive["record_sha256"] = na._ledger_archive_digest(archive)
        path.write_bytes(na._ledger_line(archive) + raw[end:])

    def run_cli(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = na._ledger_main(list(map(str, argv)))
        return code, out.getvalue()

    def test_attempt_rows_split_wasted_retry_energy(self):
        with tempfile.TemporaryDirectory() as root:
            path = self.write_ledger(root)
            code, out = self.run_cli("energy", path, "--runner-label", "ubuntu-latest")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {
            "schema": "nagoyaction-ledger-energy/1", "estimate": True,
            "runner_label": "ubuntu-latest", "vcpus": 4, "vcpus_source": "table", "attempts": [
                {"run_id": "a" * 32, "retry_of": None, "energy_time_basis": "wall",
                 "estimated_joules": 0.5 * 4 * 4.26 + 1.5 * 4 * 4.26,
                 "wasted_retry_joules": 1.5 * 4 * 4.26},
                {"run_id": "b" * 32, "retry_of": "a" * 32, "energy_time_basis": "wall",
                 "estimated_joules": 0.25 * 4 * 4.26, "wasted_retry_joules": 0.0}]})

    def test_archived_attempts_are_restored_with_their_own_chain(self):
        class Inflater:
            @staticmethod
            def inflate_verified(source, target, *, size, sha256):
                data = zlib.decompress(source.read())
                assert (len(data), hashlib.sha256(data).hexdigest()) == (size, sha256)
                target.write(data)

        with tempfile.TemporaryDirectory() as root:
            path = self.write_ledger(root)
            _, plain = self.run_cli("energy", path, "--runner-label", "ubuntu-latest")
            self.archive_first_attempt(path)
            self.assertEqual(na._ledger_json(path.read_bytes().split(b"\n")[0])["kind"], "archive")
            with patch.object(na, "_ledger_cccc", return_value=Inflater):
                code, archived = self.run_cli("energy", path, "--runner-label", "ubuntu-latest")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(archived), json.loads(plain))
        self.assertEqual(len(json.loads(archived)["attempts"]), 2)

    def test_refuses_invalid_elapsed_and_label_misuse(self):
        with tempfile.TemporaryDirectory() as root:
            path = self.write_ledger(root, elapsed=-1)
            self.assertEqual(self.run_cli("energy", path, "--runner-label", "ubuntu-latest")[0], 2)
            for argv in (("energy", path), ("verify", path, "--runner-label", "ubuntu-latest")):
                with self.subTest(argv=argv), self.assertRaises(SystemExit) as raised, \
                        redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    na._ledger_main(list(map(str, argv)))
                self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
