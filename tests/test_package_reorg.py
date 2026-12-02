"""Canonical child-package integration gates. Stdlib-only on Python 3.12 and 3.15.

No compatibility imports, network access, fixture shims, or subtree rewrites.
Use the synchronized Aoi child trees; evidence hashes cover actual bytes.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CanonicalChildPackages(unittest.TestCase):
    def run_aoi(self, *args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
        env = {k: v for k, v in os.environ.items()
               if k not in {"PYTHONPATH", "AOI_ROOT", "AOI_RESEARCH_CYCLE", "PYTHONSAFEPATH"}}
        return subprocess.run(
            [sys.executable, "-S", str(ROOT / "aoi.py"), *args],
            cwd=cwd, env=env, text=True, capture_output=True, timeout=30, check=False,
        )

    def test_pkg_roots_are_canonical_not_flat_legacy_dirs(self):
        import aoi
        paths = [item for group in aoi.SIBLINGS.values() for item in group]
        for old in ("queryu/ask", "queryu/core", "blueprobe/npb",
                    "nagoyaction/inbox", "nagoyaction/npb"):
            self.assertNotIn(old, paths)
        self.assertEqual(aoi._MODULE_OWNERS, {
            "queryulib": "queryu", "probelib": "blueprobe",
            "nagoyalib": "nagoyaction",
        })
        for owner, package in (("queryu", "queryulib"),
                               ("blueprobe", "probelib"),
                               ("nagoyaction", "nagoyalib")):
            self.assertTrue((ROOT / owner / package / "__init__.py").is_file())
        for owner, old in (("queryu", "ask"), ("queryu", "core"),
                           ("blueprobe", "npb"), ("nagoyaction", "inbox")):
            self.assertFalse((ROOT / owner / old).is_dir(),
                             f"obsolete package folder must not be restored: {owner}/{old}")

    def test_module_entry_points_from_foreign_cwd_under_no_site(self):
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory)
            for args, needle in (
                (("-m", "nagoyalib.inbox", "--help"), "intake"),
                (("-m", "queryulib.ask", "--schema"), '"properties"'),
            ):
                with self.subTest(args=args):
                    result = self.run_aoi(*args, cwd=cwd)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(needle, result.stdout)

    def test_npb_sources_are_loaded_from_real_package(self):
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory)
            for module in ("probelib.npb_calendar", "probelib.npb_team_batting"):
                with self.subTest(module=module):
                    result = self.run_aoi(
                        "queryu", "--source", module, "--years", "2024",
                        "--cache", str(cwd / "cache"), "--wait", "0", "--plan",
                        cwd=cwd,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_pipeline_uses_new_source_and_execution_paths(self):
        with (ROOT / "cycles/c001-chunichi/pipeline.toml").open("rb") as stream:
            steps = {item["name"]: item["run"] for item in tomllib.load(stream)["step"]}
        for name, module in (
            ("inspect", "probelib.npb_calendar"),
            ("fetch_batting", "probelib.npb_team_batting"),
            ("observe_batting", "probelib.npb_team_batting"),
            ("inspect_batting", "probelib.npb_team_batting"),
        ):
            self.assertEqual(steps[name][steps[name].index("--source") + 1], module)
        self.assertEqual(steps["digest"][3:5],
                         ["aoi.py", "nagoyaction/nagoyalib/research_digest.py"])
        with (ROOT / "nagoyaction/pipelines/inbox.toml").open("rb") as stream:
            intake = tomllib.load(stream)["step"][0]["run"]
        self.assertEqual(intake, ["python", "aoi.py", "-m", "nagoyalib.inbox", "intake"])

    def test_fingerprint_tracks_real_main_code_and_detects_result_changes(self):
        # Import the production owner, not a copy in a hand-written test runner.
        sys.path[:0] = [str(ROOT / "nagoyaction"), str(ROOT / "queryu"),
                        str(ROOT / "blueprobe"), str(ROOT)]
        from nagoyalib.inbox import snapshot
        with tempfile.TemporaryDirectory() as directory:
            cycle = Path(directory)
            (cycle / "outputs").mkdir()
            results = cycle / "outputs/sets.jsonl"
            results.write_text('{"id":"P1"}\n', encoding="utf-8")
            hashes = snapshot(ROOT, cycle)
            owned = (
                "queryu/queryulib/ask.py",
                "queryu/queryulib/bank.py",
                "queryu/queryulib/suggest.py",
                "nagoyaction/nagoyalib/inbox.py",
                "aoi_npb.py",
            )
            for path in owned:
                self.assertEqual(hashes[path], hashlib.sha256((ROOT / path).read_bytes()).hexdigest())
            self.assertFalse(any(k.startswith(("queryu/ask/", "nagoyaction/inbox/")) for k in hashes))
            self.assertEqual(hashes["results/outputs/sets.jsonl"],
                             hashlib.sha256(results.read_bytes()).hexdigest())
            results.write_text('{"id":"P2"}\n', encoding="utf-8")
            changed = snapshot(ROOT, cycle)
            self.assertEqual(
                {key for key in hashes if hashes[key] != changed[key]},
                {"results/outputs/sets.jsonl"},
            )
            results.unlink()
            with self.assertRaises(FileNotFoundError):
                snapshot(ROOT, cycle)

    def test_subtree_registry_remains_owned_by_parent(self):
        registry = json.loads((ROOT / "child-heads.json").read_text(encoding="utf-8"))
        self.assertEqual(registry["schema"], "child-heads/1")
        for name, prefix in (
            ("BlueProbe", "blueprobe"), ("QueRyu", "queryu"),
            ("NagoyAction", "nagoyaction"),
        ):
            child = registry["heads"][f"myon-bioinformatics/{name}"]
            self.assertEqual(child["optional"]["subtree_prefix"], prefix)
            self.assertIsInstance(child["repository_id"], int)


if __name__ == "__main__":
    unittest.main()
