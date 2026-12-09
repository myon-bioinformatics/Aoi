"""Live LittleBit regressions; Aoi owns the frozen historical source audit.

The committed inputs and artifacts must match their recorded digests. Live
replay uses canonical modules in this checkout, not historical source paths.
Strict reconstruction is opt-in: the original BLAS/CPU configuration was not
recorded. No test overwrites research evidence or normalizes result values.
"""
import difflib, hashlib, json, os, platform, time
from copy import deepcopy
from pathlib import Path

import pytest

import aoi_paths

_REPO_ROOT = aoi_paths.resolve_aoi_root(anchor=Path(__file__))
SOURCE_ROOT = Path(__file__).resolve().parents[1]
PINNED_RUNTIME = {"python": "3.14.8", "numpy": "2.5.4", "polars": "2.0.0"}
ARTIFACTS = ("holdout.json", "holdout.md")
CYCLE_PATH = f"cycles/{aoi_paths.DEFAULT_CYCLE}"
EVIDENCE_PATH = f"{CYCLE_PATH}/outputs/exploratory/littlebit-holdout"
PROVENANCE_PATH = f"{EVIDENCE_PATH}/holdout.provenance.json"
INPUT_PATHS = tuple(f"{CYCLE_PATH}/{name}" for name in (
    "outputs/season.jsonl", "rule_candidates.toml", "analysis.toml"))
ARTIFACT_PATHS = tuple(f"{EVIDENCE_PATH}/{name}" for name in ARTIFACTS)
EVIDENCE_GROUPS = {"inputs_sha256": INPUT_PATHS, "artifacts_sha256": ARTIFACT_PATHS}


def _verify_replay_inputs(root, manifest):
    assert manifest["schema"] == "littlebit-holdout-provenance/1"
    for group, paths in EVIDENCE_GROUPS.items():
        expected = manifest[group]
        assert set(expected) == set(paths), f"{group}: incomplete or unexpected coverage"
        for name in paths:
            assert hashlib.sha256((root / name).read_bytes()).hexdigest() == expected[name], (
                f"{name}: SHA-256 drift")


def test_littlebit_committed_inputs_and_artifacts_are_untouched():
    root = _REPO_ROOT
    manifest = json.loads((root / PROVENANCE_PATH).read_text(encoding="utf-8"))
    _verify_replay_inputs(root, manifest)
    report = json.loads((root / EVIDENCE_PATH / "holdout.json").read_text(encoding="utf-8"))
    assert manifest["historical_runtime"] == report["runtime"]
    assert {f"{CYCLE_PATH}/{name}": digest for name, digest in report["inputs_sha256"].items()} == manifest["inputs_sha256"]
    assert report["posthoc"] is True and report["exploratory"] is True
    assert report["independent_confirmation"] is False


def test_littlebit_replay_uses_canonical_checkout_modules():
    from pythlib import littlebit_approx, littlebit_holdout, littlebit_prune, propositions, registration_audit, rule_search
    import pythdragoras

    assert Path(pythdragoras.__file__).resolve().parent == SOURCE_ROOT
    for module in (littlebit_approx, littlebit_holdout, littlebit_prune, propositions, registration_audit, rule_search):
        assert Path(module.__file__).resolve().parent == SOURCE_ROOT / "pythlib"
    assert littlebit_holdout.la is littlebit_approx
    assert littlebit_holdout.rs is rule_search


@pytest.fixture
def provenance_tree(tmp_path):
    manifest = {"schema": "littlebit-holdout-provenance/1"}
    for group, paths in EVIDENCE_GROUPS.items():
        manifest[group] = {}
        for name in paths:
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            content = f"synthetic provenance fixture: {name}\\n".encode()
            path.write_bytes(content)
            manifest[group][name] = hashlib.sha256(content).hexdigest()
    return tmp_path, manifest


def test_littlebit_replay_inputs_are_independent_of_historical_source_paths(provenance_tree):
    root, manifest = provenance_tree
    source = root / "pythdragoras.py"
    source.write_text('"""old documentation."""', encoding="utf-8")
    manifest["source_sha256"] = {"pythdragoras.py": hashlib.sha256(source.read_bytes()).hexdigest()}
    source.write_text('"""new documentation."""', encoding="utf-8")
    _verify_replay_inputs(root, manifest)
    source.unlink()
    _verify_replay_inputs(root, manifest)


@pytest.mark.parametrize("name", INPUT_PATHS + ARTIFACT_PATHS)
def test_littlebit_replay_rejects_each_input_or_artifact_change(provenance_tree, name):
    root, manifest = provenance_tree
    path = root / name
    original = path.read_bytes()
    path.write_bytes(original + b"changed\\n")
    with pytest.raises(AssertionError, match="SHA-256 drift"):
        _verify_replay_inputs(root, manifest)
    path.unlink()
    with pytest.raises(FileNotFoundError):
        _verify_replay_inputs(root, manifest)


@pytest.mark.parametrize("group", EVIDENCE_GROUPS)
def test_littlebit_replay_rejects_incomplete_or_extra_coverage(provenance_tree, group):
    root, manifest = provenance_tree
    original = manifest[group]
    manifest[group] = {}
    with pytest.raises(AssertionError, match="coverage"):
        _verify_replay_inputs(root, manifest)
    manifest[group] = dict(original, extra="0" * 64)
    with pytest.raises(AssertionError, match="coverage"):
        _verify_replay_inputs(root, manifest)


def test_ci_resolves_aoi_main_without_hard_pinning_its_sha():
    workflow = (SOURCE_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    readme = (SOURCE_ROOT / "README.md").read_text(encoding="utf-8")
    assert "AOI_SHA" not in workflow
    # gh_identity's strict repo-identity resolves Aoi's main (id and default branch verified) into a step output.
    assert ('python -S vendor/gh_identity.py repo-identity myon-bioinformatics/Aoi --expected-id 1402862784 '
            '--expected-branch main --head-only --github-output "$GITHUB_OUTPUT"') in workflow
    assert "ref: ${{ steps.aoi.outputs.sha }}" in workflow
    assert "resolve-repo" not in workflow
    assert "workflow_dispatch:" not in workflow
    assert "schedule:" in workflow
    assert "HOLDOUT_SOURCE_PROVENANCE" not in workflow
    assert "&& 'report'" not in workflow
    assert "actions/setup-python" not in workflow
    assert "astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2" in workflow
    assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1" in workflow
    assert "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2" in workflow
    assert "git rev-parse HEAD" not in workflow
    assert "9249ab6e7bbec167cc75963ff315bc90ab5d9e0c" not in readme
    assert "git -C .test-deps/aoi checkout main" in readme


def _json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True,
                       allow_nan=False) + "\n").encode("utf-8")


def _assert_matches(expected, actual):
    """Compare the *whole* serialized evidence, with no rounding/field removal."""
    for name in ARTIFACTS:
        before, after = expected[name], actual[name]
        if before != after:
            diff = difflib.unified_diff(
                before.decode("utf-8").splitlines(),
                after.decode("utf-8").splitlines(),
                fromfile=f"committed/{name}", tofile=f"regenerated/{name}",
                lineterm="")
            # Bound failure logs, not the comparison or the saved artifacts.
            import itertools
            excerpt = "\n".join(itertools.islice(diff, 60))
            raise AssertionError(f"{name} generator drift (no values normalized):\n{excerpt}")


def _read_artifacts(directory):
    return {name: (directory / name).read_bytes() for name in ARTIFACTS}


def _regenerate(generator, cycle, output):
    committed = cycle / "outputs/exploratory/littlebit-holdout"
    if output.resolve() == committed.resolve():
        raise ValueError("regeneration must not overwrite committed evidence")
    # Use the real CLI and its real run_cycle/default settings/serialization.
    # Do not feed it saved encoders, decoders, selected rules, or research masks.
    result = generator.main(["--cycle-dir", str(cycle), "--out", str(output)])
    assert result == 0, f"live generator returned {result!r}"
    return _read_artifacts(output)


@pytest.fixture
def evidence():
    # Tiny examples exercise the drift checker; they are not research results.
    return {
        "method": "littlebit-frozen-projection/1",
        "runtime": dict(PINNED_RUNTIME),
        "posthoc": True, "exploratory": True, "independent_confirmation": False,
        "settings": {"rank": 8, "seed": 0, "zero_tol": 1e-10, "rcond": 1e-12,
                     "train_through": 2022, "min_train_years": 5},
        "inputs_sha256": {"analysis.toml": "a" * 64},
        "cohort": {"excluded_seasons": [2020]},
        "primary": {
            "train_years": [2012, 2022], "test_years": [2023, 2025],
            "fitted": {
                "model": {"encoder": [[0.1]], "decoder": [[0.2]]},
                "selected": {"derived": {"formula": "x == True",
                                          "if_any": [[{"col": "x", "value": True}]]}}},
            "evaluation": {"mcc": 0.8, "tp": 1, "sets": {"tp": ["a-2023"], "fp": ["b-2023"]}}},
        "walk_forward": {"folds": [{"test_years": [2023]}], "pooled": {"mcc": 0.7}},
    }


def _example_artifacts(report, markdown=b"# Example\n"):
    return {"holdout.json": _json_bytes(report), "holdout.md": markdown}


def test_littlebit_drift_accepts_identical_evidence_without_mutation(evidence):
    expected = _example_artifacts(evidence)
    before = deepcopy(expected)
    _assert_matches(expected, deepcopy(expected))
    assert expected == before


@pytest.mark.parametrize(("path", "replacement"), [
    (("method",), "changed-method"),
    (("settings", "rank"), 9),
    (("settings", "seed"), 1),
    (("settings", "zero_tol"), 2e-10),
    (("settings", "rcond"), 2e-12),
    (("settings", "train_through"), 2021),
    (("settings", "min_train_years"), 6),
    (("inputs_sha256", "analysis.toml"), "b" * 64),
    (("cohort", "excluded_seasons"), []),
    (("primary", "train_years"), [2012, 2021]),
    (("primary", "test_years"), [2024, 2025]),
    (("primary", "fitted", "model", "encoder"), [[0.10000000000000002]]),
    (("primary", "fitted", "model", "decoder"), [[0.20000000000000004]]),
    (("primary", "fitted", "selected", "derived", "formula"), "x == False"),
    (("primary", "fitted", "selected", "derived", "if_any"), [[{"col": "x", "value": False}]]),
    (("primary", "evaluation", "mcc"), 0.8000000000000002),
    (("primary", "evaluation", "tp"), 2),
    # Same counts/MCC but different classification identities must still fail.
    (("primary", "evaluation", "sets"), {"tp": ["b-2023"], "fp": ["a-2023"]}),
    (("walk_forward", "folds"), [{"test_years": [2024]}]),
    (("walk_forward", "pooled", "mcc"), 0.71),
    (("posthoc",), False),
    (("exploratory",), False),
    (("independent_confirmation",), True),
    (("runtime", "numpy"), "different-environment"),
    (("new_scientific_field",), {"must_not_be_silently_ignored": True}),
])
def test_littlebit_drift_rejects_generator_and_research_contract_changes(evidence, path, replacement):
    changed = deepcopy(evidence)
    node = changed
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = replacement
    with pytest.raises(AssertionError, match="holdout.json generator drift"):
        _assert_matches(_example_artifacts(evidence), _example_artifacts(changed))


def test_littlebit_drift_rejects_markdown_only_changes(evidence):
    with pytest.raises(AssertionError, match="holdout.md generator drift"):
        _assert_matches(_example_artifacts(evidence),
                        _example_artifacts(evidence, b"# Changed interpretation\n"))


@pytest.mark.parametrize("missing", ARTIFACTS)
def test_littlebit_drift_rejects_missing_output(evidence, missing):
    actual = _example_artifacts(evidence)
    del actual[missing]
    with pytest.raises(KeyError):
        _assert_matches(_example_artifacts(evidence), actual)


def test_littlebit_drift_calls_live_cli_and_protects_committed_files(tmp_path, evidence):
    cycle, output = tmp_path / "cycle", tmp_path / "regenerated"
    committed = cycle / "outputs/exploratory/littlebit-holdout"
    committed.mkdir(parents=True)
    expected = _example_artifacts(evidence)
    for name, data in expected.items():
        (committed / name).write_bytes(data)
    calls = []

    class Generator:
        @staticmethod
        def main(argv):
            calls.append(argv)
            output.mkdir()
            for name, data in expected.items():
                (output / name).write_bytes(data)
            return 0

    _assert_matches(expected, _regenerate(Generator, cycle, output))
    assert calls == [["--cycle-dir", str(cycle), "--out", str(output)]]
    with pytest.raises(ValueError, match="must not overwrite"):
        _regenerate(Generator, cycle, committed / ".." / committed.name)
    assert len(calls) == 1
    assert _read_artifacts(committed) == expected


@pytest.mark.parametrize("change", ["projection-tolerance", "mcc-contract"])
def test_littlebit_live_generator_and_dependency_changes_are_detected(tmp_path, monkeypatch, change):
    pytest.importorskip("polars")
    import itertools
    from pythlib import littlebit_holdout as lh

    # A tiny *freshly fitted* cycle tests mutations of real computation, not
    # just hand-edits to a stored report. The c001 evidence is never involved.
    rows = [{"season": year, "team": str(team),
             **{f"x{j}": bit for j, bit in enumerate(bits)}, "y": bool(bits[0] or bits[1])}
            for year in range(2010, 2018)
            for team, bits in enumerate(itertools.product((0, 1), repeat=3))]
    # Exercise the actual loader and its input receipts instead of maintaining
    # a second, signature-coupled loader stub. All inputs are temporary.
    inputs = {
        "outputs/season.jsonl": "".join(json.dumps(row) + "\n" for row in rows),
        "analysis.toml": "exclude = []\n",
        "rule_candidates.toml": (
            'max_terms = 1\nmax_conds = 1\n'
            '[[target]]\ncol = "y"\nop = "=="\nvalue = true\n'
            + "".join(f'[[candidate]]\ncol = "x{j}"\nop = "=="\nvalue = 1\n'
                      for j in range(3))
        ),
    }
    for name, content in inputs.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))
    expected_hashes = {name: hashlib.sha256(content.encode("utf-8")).hexdigest()
                       for name, content in inputs.items()}

    def generate():
        report = lh.run_cycle(tmp_path, train_through=2015, min_train_years=2)
        assert report["inputs_sha256"] == expected_hashes
        return _example_artifacts(report, lh.render_markdown(report).encode("utf-8"))

    expected = generate()
    if change == "projection-tolerance":
        monkeypatch.setattr(lh, "ZERO_TOL", lh.ZERO_TOL * 2)
    else:
        real_mcc = lh.rs._mcc
        monkeypatch.setattr(lh.rs, "_mcc", lambda *args: real_mcc(*args) + 0.125)
    with pytest.raises(AssertionError, match="holdout.json generator drift"):
        _assert_matches(expected, generate())


@pytest.mark.skipif(os.environ.get("AOI_REGENERATE_LITTLEBIT_HOLDOUT") != "1",
                    reason="opt-in bitwise reconstruction; BLAS-dependent drift is recorded in provenance")
def test_littlebit_committed_holdout_regenerates_from_current_generator(tmp_path, monkeypatch):
    import numpy as np
    import polars as pl
    from pythlib import littlebit_holdout as lh

    root = _REPO_ROOT
    cycle = aoi_paths.resolve_cycle_path(root)
    committed = cycle / "outputs/exploratory/littlebit-holdout"
    expected = _read_artifacts(committed)
    report = json.loads(expected["holdout.json"])
    runtime = {"python": platform.python_version(), "numpy": np.__version__, "polars": pl.__version__}
    assert report["runtime"] == PINNED_RUNTIME, "review the pinned environment explicitly; do not rebaseline research"
    assert runtime == PINNED_RUNTIME, f"use the pinned drift CI environment, got {runtime}"
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "POLARS_MAX_THREADS"):
        assert os.environ.get(key) == "1", f"set {key}=1 before starting Python"
    assert report["posthoc"] is True and report["exploratory"] is True
    assert report["independent_confirmation"] is False
    output = Path(os.environ.get("AOI_HOLDOUT_DRIFT_OUTPUT", str(tmp_path / "regenerated")))
    assert output.resolve() != committed.resolve()
    output.mkdir(parents=True, exist_ok=True)
    fit_calls = []
    real_fit = lh.fit_rules

    def tracked_fit(*args, **kwargs):
        fit_calls.append(args[0].height)
        return real_fit(*args, **kwargs)

    monkeypatch.setattr(lh, "fit_rules", tracked_fit)
    started = time.monotonic()
    diagnostics = {"runtime": runtime, "comparison": "not-completed",
                   "normalization": "none; exact JSON and Markdown bytes",
                   "source_sha256": {p.relative_to(SOURCE_ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                     for p in sorted([*SOURCE_ROOT.glob("*.py"), *SOURCE_ROOT.glob("pythlib/*.py")])}}
    try:
        actual = _regenerate(lh, cycle, output)
        assert len(fit_calls) == 1 + len(report["walk_forward"]["folds"]), "every fold must refit, not replay saved models"
        _assert_matches(expected, actual)
        assert _read_artifacts(committed) == expected, "committed evidence must remain untouched"
        diagnostics["comparison"] = "identical"
    finally:
        diagnostics["elapsed_seconds"] = time.monotonic() - started
        diagnostics["fit_training_rows"] = fit_calls
        diagnostics["expected_sha256"] = {n: hashlib.sha256(v).hexdigest() for n, v in expected.items()}
        diagnostics["actual_sha256"] = {n: hashlib.sha256((output / n).read_bytes()).hexdigest()
                                         for n in ARTIFACTS if (output / n).is_file()}
        (output / "reproducibility.json").write_bytes(_json_bytes(diagnostics))
        print(json.dumps({k: v for k, v in diagnostics.items() if k != "source_sha256"}, sort_keys=True))
