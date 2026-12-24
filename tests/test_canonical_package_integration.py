"""Verify actual cross-repository package imports without site packages or aliases."""
import itertools
import json
import os
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
from cli_args import Command, build_env, run_command  # noqa: E402


def _isolated_python(case, *args, cwd=ROOT, timeout=60):
    # Only Aoi's isolation policy and assertion belong here; cli_args owns execution.
    env = build_env()
    for key in ("PYTHONPATH", "PYTHONHOME", "AOI_ROOT", "AOI_RESEARCH_CYCLE"):
        env.pop(key, None)
    command = Command((sys.executable, "-I", "-S", *args))
    result = run_command(command, cwd=cwd, env=env, timeout=timeout,
                         max_output_bytes=1_000_000)
    case.assertTrue(result.executed)
    case.assertFalse(result.timed_out, result.stdout + result.stderr)
    case.assertFalse(result.output_limited, result.stdout + result.stderr)
    case.assertEqual(result.returncode, 0, result.stdout + result.stderr)
    return result.stdout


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
            self.assertRegex(workflow, rf"repository: myon-bioinformatics/{repo}\n +ref: [0-9a-f]{{40}}(?: +# 📌 reviewed fixture)?\n")
        start = workflow.index("- name: Run actual Gradio, Chromium and Portfolio operations")
        end = workflow.index("- name: Preserve actual Portfolio integration evidence", start)
        step = workflow[start:end]
        for contract in ("if: matrix.python == '3.12'", "AOI_PORTFOLIO:", "AOI_STAGE:",
                         "AOI_PORTFOLIO_LIVE: '1'", "AOI_PYODIDE_MIRROR:",
                         "tests/test_portfolio_gradio.py --junitxml="):
            self.assertIn(contract, step)
        self.assertNotIn("continue-on-error", step)

    def run_python(self, *args, cwd=ROOT):
        return _isolated_python(self, *args, cwd=cwd)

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
assert "dragolib.overlap" not in sys.modules
for name in ("dragowing.overlap", "dragowing.dragolib", "dragowing.dragowing", "_dragowing_alpha"):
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

    def test_pinned_toon_wrappers_share_one_live_codec_in_every_order(self):
        # The root pytest fixture isolates child tests. Fresh interpreters prove
        # that the actual synced wrappers can instead share one codec without
        # clearing sys.modules mid-process.
        paths = (
            "dragowing/vendor/ironmate/ironlib/json_structure.py",
            "nagoyaction/vendor/ironlib/json_structure.py",
            "blueprobe/vendor/ironlib/json_structure.py",
            "queryu/vendor/json_structure.py",
        )
        for order in itertools.permutations(paths):
            with self.subTest(order=order):
                self.run_python("-c", r'''
import importlib.util, json, sys
from pathlib import Path
root = Path(sys.argv[1]).resolve()
value = {"label": "同じ値", "rows": [{"x": 1, "ok": True, "note": "a,b"},
                                      {"x": -2.5, "ok": False, "note": None}],
         "nested": {"empty": [], "items": [1, "2", None, False]}}
assert "toon_format" not in sys.modules
first_codec = first_text = None
for i, relative in enumerate(sys.argv[2:]):
    spec = importlib.util.spec_from_file_location(f"actual_wrapper_{i}", root / relative)
    wrapper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrapper)
    text = wrapper.dump_toon(value)
    decoded = wrapper.parse_toon(text)
    assert json.dumps(decoded, ensure_ascii=False, sort_keys=True) == json.dumps(
        value, ensure_ascii=False, sort_keys=True), relative
    codec = sys.modules["toon_format"]
    if first_codec is None:
        first_codec, first_text = codec, text
    else:
        assert codec is first_codec and text == first_text, relative
    for name, child in tuple(sys.modules.items()):
        if name.startswith("toon_format."):
            assert Path(child.__file__).resolve().parent == Path(codec.__file__).resolve().parent, name
''', str(ROOT), *order)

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


@unittest.skipUnless(os.environ.get("AOI_C004_REAL_INTEGRATION") == "1",
                     "the C004 lane supplies the pinned TalkCompress checkout")
class NumericCacheIntegration(unittest.TestCase):
    """Display-independent numeric/cache handoff moved from PSWB (Aoi #535).

    Providers own their algorithms and exhaustive formats: TalkCompress
    numeric_rows, PythDRagoras matrix_factors, CaChereCyCle BinaryCache (QueRyu's
    locked copy) and DRAgoWing's figure data. Aoi only checks that one source
    array survives the real handoff between them, and that changes, budget
    misses and corrupt entries are rejected rather than accepted.
    """

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "scripts"))
        from ci_checks import C004_SOURCES, verify_checkout
        cls.talk_root = Path(os.environ["AOI_C004_TALK_ROOT"]).resolve(strict=True)
        # The same fixed revision the C004 producer receipts are matched to.
        verify_checkout(cls.talk_root, C004_SOURCES["TALK"][1])

    def test_one_source_array_through_numeric_packet_factors_and_verified_cache(self):
        lock = json.loads((ROOT / "queryu/vendor.lock.json").read_text(encoding="utf-8"))
        cccc, = [row for row in lock["files"] if row["destination"] == "vendor/cacherecycle.py"]
        report = json.loads(self.run_python("-c", r'''
import copy, hashlib, json, random, subprocess, sys, tempfile
from pathlib import Path
root, talk, lock = Path(sys.argv[1]), Path(sys.argv[2]), json.loads(sys.argv[3])
sys.path[:0] = [str(talk), str(root / "pythdragoras"), str(root / "dragowing"), str(root / "queryu")]
from RulePeerCodec import numeric_rows
from pythlib import matrix_factors
import dragowing as dw
import queryu
cccc = queryu._cccc()  # QueRyu's own route to its locked CaChereCyCle copy
for module, path in ((numeric_rows, talk / "RulePeerCodec/numeric_rows.py"),
                     (matrix_factors, root / "pythdragoras/pythlib/matrix_factors.py"),
                     (dw, root / "dragowing/dragowing.py"),
                     (cccc, root / "queryu/vendor/cacherecycle.py")):
    assert Path(module.__file__).resolve() == path, (module.__name__, module.__file__)
data = (root / "queryu" / lock["destination"]).read_bytes()
assert hashlib.sha256(data).hexdigest() == lock["sha256"]
blob = subprocess.run(["git", "hash-object", "--stdin"], input=data, capture_output=True, check=True)
assert blob.stdout.decode().strip() == lock["blob_sha"]

def key(payload):
    return hashlib.sha256(payload).hexdigest()

def encoded(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()

def expect(error, call):
    try:
        call()
    except error:
        return True
    raise AssertionError(f"{error.__name__} not raised")

# Error budgets are A x 10^-N with seeded A and N, not round human steps.
seed = 535
rng = random.Random(seed)
tiny = [rng.randint(1, 9) * 10.0 ** -rng.randint(9, 12) for _ in range(3)]
cases = [
    # name, source, rank, budget, expected acceptance
    ("rank1-exact", [[1.0, 2.0, 3.0], [2.0, 4.0, 6.0]], 1, tiny[0], True),
    ("rank1-approximate", [[1, 2, 3], [2, 4, 6], [3, 6, 9.05]], 1, rng.randint(1, 9) * 10.0 ** -rng.randint(1, 2), None),
    ("full-rank-signed", [[-1.5, 0.0, 2.25], [0.5, 8.0, -0.0]], 2, tiny[1], True),
    ("over-budget-kept-apart", [[1, 2, 3], [2, 4, 6], [3, 6, 9.05]], 1, tiny[2], False),
]
rows = []
with tempfile.TemporaryDirectory() as directory:
    cache = cccc.BinaryCache(Path(directory))
    for name, source, rank, budget, accepted in cases:
        original = copy.deepcopy(source)
        m, n = len(source), len(source[0])
        figure = dw.matrix_figure(list(range(n)), list(range(m)), source)
        exact = encoded(figure)
        packet = numeric_rows.pack_numeric_rows(source, columns=n)
        trial = matrix_factors.matrix_approximation(source, rank=rank, max_abs_error=budget)
        if accepted is None:  # budget drawn above the observed error of this case
            accepted = trial["max_abs_error"] <= budget
            assert accepted, (name, trial["max_abs_error"], budget)
        assert trial["accepted"] is accepted, (name, trial["max_abs_error"], budget)
        factors = encoded(trial)
        keys = {role: key(payload) for role, payload in
                (("exact", exact), ("packet", packet), ("factors", factors))}
        for role, payload in (("exact", exact), ("packet", packet), ("factors", factors)):
            cache[keys[role]] = payload
            assert cache[keys[role]] == payload, (name, role)
        # Original values: exact structure and lossless binary64 rows.
        restored = json.loads(cache[keys["exact"]])
        assert restored["data"][0]["z"] == source, name
        columns, unpacked = numeric_rows.unpack_numeric_rows(cache[keys["packet"]])
        assert columns == n and unpacked == source, name
        assert [[float(v) for v in row] for row in unpacked] == [[float(v) for v in row] for row in source]
        # Approximation only from its own factor record, with its own error and verdict.
        recovered = json.loads(cache[keys["factors"]])
        view = matrix_factors.matrix_approximation_view(source, recovered)
        approx = view["approximation"]
        observed = max(abs(a - b) for row, other in zip(source, approx) for a, b in zip(row, other))
        assert observed == view["max_abs_error"] == recovered["max_abs_error"], name
        assert view["accepted"] is accepted and (observed <= budget) is accepted, name
        assert dw.grid_height_figure(approx)["data"][-1]["z"] == [v for row in approx for v in row]
        if accepted:
            assert all(abs(a - b) <= budget for row, other in zip(source, approx) for a, b in zip(row, other))
        # The source was not changed by any provider.
        assert source == original, name
        # Abnormal: a changed source is a different key and no longer matches the stored trial.
        changed = copy.deepcopy(source)
        changed[0][0] += 1
        assert key(encoded(dw.matrix_figure(list(range(n)), list(range(m)), changed))) != keys["exact"]
        expect(ValueError, lambda: matrix_factors.matrix_approximation_view(changed, recovered))
        # Abnormal: well-formed JSON whose recorded error was edited is rejected.
        edited = copy.deepcopy(recovered)
        edited["max_abs_error"] = edited["max_abs_error"] + 1.0
        expect(ValueError, lambda: matrix_factors.matrix_approximation_view(source, edited))
        # Abnormal: a packet cut short is not restored as a smaller array.
        expect(ValueError, lambda: numeric_rows.unpack_numeric_rows(cache[keys["packet"]][:-8]))
        rows.append({"case": name, "shape": [m, n], "rank": view["rank"], "accepted": accepted,
                     "max_abs_error": observed, "budget": budget, "keys": keys})
    # Abnormal: corrupt and truncated entries are errors, never misses or stale bytes.
    for row in rows:
        for role, digest in row["keys"].items():
            path = Path(directory) / (digest + ".ccz")
            frame = path.read_bytes()
            for label, broken in (("corrupt", b"corrupt"), ("truncated", frame[:-1])):
                path.write_bytes(broken)
                expect(cccc.IntegrityError, lambda: cache[digest])
            path.write_bytes(frame)
    expect(KeyError, lambda: cache[key(b"never stored")])
print(json.dumps({"seed": seed, "cases": rows}, sort_keys=True))
''', str(ROOT), str(self.talk_root), json.dumps(cccc)))
        self.assertEqual([row["case"] for row in report["cases"]],
                         ["rank1-exact", "rank1-approximate", "full-rank-signed", "over-budget-kept-apart"])
        self.assertEqual([row["accepted"] for row in report["cases"]], [True, True, True, False])

    def run_python(self, *args):
        return _isolated_python(self, *args)
