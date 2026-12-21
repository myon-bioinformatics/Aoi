"""Verify actual cross-repository package imports without site packages or aliases."""
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
from cli_args import Command, build_env, run_command  # noqa: E402


class CanonicalPackages(unittest.TestCase):
    def test_ci_targets_current_ubuntu_and_python_boundaries(self):
        workflow = (ROOT / ".github/workflows/canonical-package-integration.yml").read_text(encoding="utf-8")
        self.assertIn("runs-on: ubuntu-26.04", workflow)
        self.assertNotIn("ubuntu-24.04", workflow)
        self.assertIn("python: ['3.12', '3.15']", workflow)

    def test_portfolio_browser_check_is_executed_in_existing_integration_lane(self):
        workflow = (ROOT / ".github/workflows/canonical-package-integration.yml").read_text(encoding="utf-8")
        self.assertIn("- 'tests/test_portfolio_gradio.py'", workflow)
        for repo in ("myon-bioinformatics.github.io", "PySaiyanWeBoo", "BrowserTestKit"):
            self.assertRegex(workflow, rf"repository: myon-bioinformatics/{repo}\n +ref: [0-9a-f]{{40}}\n")
        start = workflow.index("- name: Run actual Gradio, Chromium and Portfolio operations")
        end = workflow.index("- name: Preserve actual Portfolio integration evidence", start)
        step = workflow[start:end]
        for contract in ("if: matrix.python == '3.12'", "AOI_PORTFOLIO:", "AOI_STAGE:",
                         "AOI_PORTFOLIO_LIVE: '1'", "AOI_PYODIDE_MIRROR:",
                         "tests/test_portfolio_gradio.py --junitxml="):
            self.assertIn(contract, step)
        self.assertNotIn("continue-on-error", step)

    def run_python(self, *args, cwd=ROOT):
        # Only Aoi's isolation policy and assertion belong here; cli_args owns execution.
        env = build_env()
        for key in ("PYTHONPATH", "PYTHONHOME", "AOI_ROOT", "AOI_RESEARCH_CYCLE"):
            env.pop(key, None)
        command = Command((sys.executable, "-I", "-S", *args))
        result = run_command(command, cwd=cwd, env=env, timeout=60,
                             max_output_bytes=1_000_000)
        self.assertTrue(result.executed)
        self.assertFalse(result.timed_out, result.stdout + result.stderr)
        self.assertFalse(result.output_limited, result.stdout + result.stderr)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_real_modules_and_evidence(self):
        self.run_python("-c", r'''
import hashlib, importlib.util, sys
from pathlib import Path
from tempfile import TemporaryDirectory
root = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(root / d) for d in ("queryu", "blueprobe", "nagoyaction", ".")]
import aoi, blueprobe, queryu
import dragowing
from pythlib import registration_audit
assert Path(registration_audit.__file__).resolve() == root / "pythdragoras/pythlib/registration_audit.py"
assert importlib.util.find_spec("registration_audit") is None
from queryulib import ask, bank, suggest
from probelib import npb_calendar, npb_team_annual
from nagoyalib import inbox
for mod, rel in ((ask, "queryu/queryulib/ask.py"), (bank, "queryu/queryulib/bank.py"),
                 (suggest, "queryu/queryulib/suggest.py"), (queryu, "queryu/queryu.py"),
                 (npb_calendar, "blueprobe/probelib/npb_calendar.py"),
                 (npb_team_annual, "blueprobe/probelib/npb_team_annual.py"),
                 (inbox, "nagoyaction/nagoyalib/inbox.py"),
                 (dragowing, "dragowing/dragowing.py")):
    assert Path(mod.__file__).resolve() == root / rel, mod.__file__
assert callable(queryu.Cache) and issubclass(queryu.CacheIntegrityError, ValueError)
assert inbox.answer_results is ask.answer_results
assert inbox.cache_key is bank.cache_key
assert blueprobe.load_source("probelib.npb_calendar") is npb_calendar
for name in ("ask", "bank", "suggest", "cache_core", "npb_calendar", "inbox"):
    assert name not in sys.modules, name
    assert importlib.util.find_spec(name) is None, name
assert not hasattr(dragowing, "__path__")
assert dragowing.load_overlap.__module__ == "dragowing"
assert Path(dragowing.load_overlap.__code__.co_filename).resolve() == root / "dragowing/dragowing.py"
assert "draglib.overlap" not in sys.modules
for name in ("dragowing.overlap", "dragowing.draglib", "dragowing.dragowing", "_dragowing_alpha"):
    assert name not in sys.modules, name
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
                           ("nagoyaction", "inbox"), ("nagoyaction", "npb"),
                           ("pythdragoras", "core"), ("pythdragoras", "npb")):
            self.assertFalse((ROOT / owner / old).exists(), f"obsolete path {owner}/{old}")
        with tempfile.TemporaryDirectory() as work:
            self.assertIn("usage:", self.run_python(str(ROOT / "aoi.py"), "-m", "pythlib.season_sensitivity", "--help", cwd=work).lower())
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
                with (ROOT / pipeline).open("rb") as stream:
                    by_name = {step["name"]: step["run"] for step in tomllib.load(stream)["step"]}
                for name, module in (("question", "pythlib.season"), ("search", "pythlib.rule_search"),
                                     ("search_r21", "pythlib.rule_search"), ("judge", "pythlib.propositions")):
                    self.assertEqual(by_name[name][3:6], ["aoi.py", "-m", module])
                self.run_python(str(ROOT / "aoi.py"), "nagoyaction", "doctor", pipeline)
                self.run_python(str(ROOT / "aoi.py"), "nagoyaction", "run", pipeline, "--dry-run")
