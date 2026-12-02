"""Verify actual cross-repository package imports without site packages or aliases."""
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CanonicalPackages(unittest.TestCase):
    def test_ci_targets_current_ubuntu_and_python_boundaries(self):
        workflow = (ROOT / ".github/workflows/canonical-package-integration.yml").read_text(encoding="utf-8")
        self.assertIn("runs-on: ubuntu-26.04", workflow)
        self.assertNotIn("ubuntu-24.04", workflow)
        self.assertIn("python: ['3.12', '3.15']", workflow)

    def run_python(self, *args, cwd=ROOT):
        env = {k: v for k, v in os.environ.items()
               if k not in ("PYTHONPATH", "PYTHONHOME", "AOI_ROOT", "AOI_RESEARCH_CYCLE")}
        result = subprocess.run([sys.executable, "-I", "-S", *args], cwd=cwd,
                                env=env, text=True, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_real_modules_and_evidence(self):
        self.run_python("-c", r'''
import hashlib, importlib.util, sys
from pathlib import Path
from tempfile import TemporaryDirectory
root = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(root / d) for d in ("queryu", "blueprobe", "nagoyaction", ".")]
import aoi, blueprobe
import dragowing.draglib.overlap as overlap
from queryulib import ask, bank, suggest, cache_core
from probelib import npb_calendar, npb_team_annual
from nagoyalib import inbox
for mod, rel in ((ask, "queryu/queryulib/ask.py"), (bank, "queryu/queryulib/bank.py"),
                 (suggest, "queryu/queryulib/suggest.py"), (cache_core, "queryu/queryulib/cache_core.py"),
                 (npb_calendar, "blueprobe/probelib/npb_calendar.py"),
                 (npb_team_annual, "blueprobe/probelib/npb_team_annual.py"),
                 (inbox, "nagoyaction/nagoyalib/inbox.py"),
                 (overlap, "dragowing/draglib/overlap.py")):
    assert Path(mod.__file__).resolve() == root / rel, mod.__file__
assert inbox.answer_results is ask.answer_results
assert inbox.cache_key is bank.cache_key
assert blueprobe.load_source("probelib.npb_calendar") is npb_calendar
for name in ("ask", "bank", "suggest", "cache_core", "npb_calendar", "inbox"):
    assert name not in sys.modules, name
    assert importlib.util.find_spec(name) is None, name
assert importlib.util.find_spec("dragowing.overlap") is None
for paths in aoi.SIBLINGS.values():
    assert not set(paths) & {"queryu/ask", "queryu/core", "blueprobe/npb", "nagoyaction/inbox", "nagoyaction/npb"}
with TemporaryDirectory() as directory:
    cycle = Path(directory)
    out = cycle / "outputs"
    out.mkdir()
    data = (root / "cycles/c001-chunichi/outputs/sets.jsonl").read_bytes()
    (out / "sets.jsonl").write_bytes(data)
    snapshot = inbox.snapshot(root, cycle)
    for rel in ("queryu/queryulib/ask.py", "queryu/queryulib/bank.py", "queryu/queryulib/suggest.py",
                "nagoyaction/nagoyalib/inbox.py", "aoi_npb.py"):
        assert snapshot[rel] == hashlib.sha256((root / rel).read_bytes()).hexdigest()
    assert snapshot["results/outputs/sets.jsonl"] == hashlib.sha256(data).hexdigest()
    changed_data = data + b"\n"
    (out / "sets.jsonl").write_bytes(changed_data)
    changed = inbox.snapshot(root, cycle)
    assert changed.keys() == snapshot.keys()
    assert {key for key in snapshot if snapshot[key] != changed[key]} == {"results/outputs/sets.jsonl"}
    assert changed["results/outputs/sets.jsonl"] == hashlib.sha256(changed_data).hexdigest()
    (out / "sets.jsonl").unlink()
    try:
        inbox.snapshot(root, cycle)
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("missing result accepted")
''', str(ROOT))

    def test_launcher_from_clean_directory(self):
        for owner, old in (("queryu", "ask"), ("queryu", "core"), ("blueprobe", "npb"),
                           ("nagoyaction", "inbox"), ("nagoyaction", "npb")):
            self.assertFalse((ROOT / owner / old).exists(), f"obsolete path {owner}/{old}")
        with tempfile.TemporaryDirectory() as work:
            self.assertIn("intake", self.run_python(str(ROOT / "aoi.py"), "-m", "nagoyalib.inbox", "--help", cwd=work))
            self.assertIn("worker", self.run_python(str(ROOT / "aoi.py"), "-m", "nagoyalib.inbox", "worker", "--help", cwd=work))
            for module in ("probelib.npb_calendar", "probelib.npb_team_batting"):
                with self.subTest(module=module):
                    self.run_python(str(ROOT / "aoi.py"), "queryu", "--source", module,
                                    "--years", "2024", "--cache", str(Path(work) / "cache"),
                                    "--offline", "--plan", cwd=work)

    def test_pipeline(self):
        with (ROOT / "cycles/c001-chunichi/pipeline.toml").open("rb") as stream:
            steps = {step["name"]: step["run"] for step in tomllib.load(stream)["step"]}
        for name, module in (("inspect", "probelib.npb_calendar"),
                             ("fetch_batting", "probelib.npb_team_batting"),
                             ("observe_batting", "probelib.npb_team_batting"),
                             ("inspect_batting", "probelib.npb_team_batting")):
            self.assertEqual(steps[name][steps[name].index("--source") + 1], module)
        self.assertEqual(steps["digest"][3:6], ["aoi.py", "-m", "nagoyalib.research_digest"])
        with (ROOT / "nagoyaction/pipelines/inbox.toml").open("rb") as stream:
            self.assertEqual(tomllib.load(stream)["step"][0]["run"],
                             ["python", "aoi.py", "-m", "nagoyalib.inbox", "intake"])
        for pipeline in ("cycles/c001-chunichi/pipeline.toml",
                         "cycles/c001-chunichi/from-cycle-001/pipeline.toml"):
            with self.subTest(pipeline=pipeline):
                self.run_python(str(ROOT / "aoi.py"), "nagoyaction", "doctor", pipeline)
                self.run_python(str(ROOT / "aoi.py"), "nagoyaction", "run", pipeline, "--dry-run")
