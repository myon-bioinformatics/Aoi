"""Match the real C004 cases and original bytes to the checkout tested by this process."""
import hashlib
import json
from pathlib import Path

from aoi_paths import load_cli_args

ROOT = Path(__file__).resolve().parents[1]
ROLES = {"SSIS": "ssis", "FFSS": "ffss", "ONTO": "ontautology", "TALK": "talkcompress"}
SUITE = "test_ssis_vacuum_real_integration.C004RealVacuumPipeline"
# Independent of pytest discovery. Reject deleted, skipped or duplicated cases.
_PIPELINE = {"receipt.jsonl", "relax.json", "relax.html", "evidence.json", "proposition.json"}
REQUIRED = {
    "test_actual_nagoyaction_ssis_pythdragoras_dragowing_onto": _PIPELINE,
    "test_real_angular_pipeline_uses_ssis_and_checks_evidence": _PIPELINE,
    "test_sampling_preserves_unconverged_final_step_across_pipeline":
        _PIPELINE | {"dense.json", "dense.jsonl"},
    "test_recorded_pair_frames_match_ssis_independent_reference":
        _PIPELINE | {"analytic-comparison.jsonl", "minimum-comparison.jsonl"},
    "test_talkcompress_roundtrip_preserves_existing_proposition":
        _PIPELINE | {"compression-measurements.json", "compression-replay.jsonl", "restored-verdict.json",
                     "relax.json.tcpacket", "evidence.json.tcpacket"},
    "test_proposition_reuses_a_saved_run_and_leaves_an_identical_rerun_unknown":
        _PIPELINE | {"other-relax.json", "other-evidence.json", "mixed.json", "mixed.jsonl", "replay.json"},
    "test_equal_energies_are_false_and_unverifiable_provenance_stays_unknown":
        _PIPELINE | {"bad-graph.json", "bad-graph.jsonl", "legacy-result.json"},
    "test_bad_pdb_or_forcefield_stops_before_evidence":
        {"overlap.pdb", "bad-forcefield.json", "invalid-input-0.jsonl", "invalid-input-1.jsonl"},
    "test_tampered_receipts_are_rejected_by_real_ontautology":
        {"relax.json", "receipt.jsonl"} | {f"rejected-evidence-{i}.jsonl" for i in range(9)},
    "test_coupled_modes_simulation_handoff": {"simulation.json", "comparison.json", "displacement.gif"},
    "test_etch_sketch_cross_provider_handoff":
        {"etch-simulation.json", "etch-reference.json", "etch.svg"},
    "test_exam_science_provider_grid": {"exam-cases.json", "exam-run.json"},
}


def _c004_identity_provider():
    return load_cli_args().load_vendored(
        "aoi_c004_gh_identity", ROOT / "nagoyaction/vendor/gh_identity.py")


def source_identity(env):
    """Observe committed sources once, via the existing Git identity provider.

    A subtree tree OID is the exact committed content in Aoi, not a guessed
    upstream commit. The existing child-heads audit resolves its upstream
    commit. External checkouts have their own actual commit and root tree.
    Committed identities alone do not prove runtime closure or clean files.
    """
    ghi = _c004_identity_provider()
    scope = ghi.git_scope_identity(ROOT, paths=[
        "pythdragoras", "nagoyaction", "dragowing", "blueprobe",
        "cycles/c004-vacuum/fixtures", "cycles/c004-vacuum/pipeline.toml",
        "scripts/ssis_vacuum_relax.py", "scripts/ssis_vacuum_proposition.py", "scripts/ci_checks.py",
        "scripts/c004_evidence.py", "tests/test_ssis_vacuum_real_integration.py", ".github/workflows/ci.yml",
    ])
    return {
        "aoi_scope": scope,
        "external_checkouts": {
            role: ghi.checkout_tree_identity(Path(env[f"AOI_C004_{key}_ROOT"]).resolve(strict=True))
            for key, role in ROLES.items()
        },
    }


def _index(directory, test_name, source_identity):
    """Hash original receipts in place, including failed cases; do not copy them."""
    files = []
    for path in sorted(directory.iterdir()):
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"unexpected C004 file: {path}")
        if path.name != "evidence-index.json":
            files.append(path)
    identity = _c004_identity_provider().actions_environment_identity()
    return {
        "schema": "c004-evidence-index/2",
        "test": test_name,
        "run_id": identity["run_id"],
        "run_attempt": identity["run_attempt"],
        "source_identity": source_identity,
        "files": [{"path": path.relative_to(directory).as_posix(),
                   "size": path.stat().st_size,
                   "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                  for path in files],
    }


def write_index(directory, test_name, source_identity):
    index = _index(directory, test_name.removeprefix("tests."), source_identity)
    with (directory / "evidence-index.json").open("x", encoding="utf-8") as stream:
        stream.write(_index_text(index))


def _index_text(index):
    return json.dumps(index, sort_keys=True, allow_nan=False) + "\n"


def verify_cases(junit, directory, source, *, required=REQUIRED):
    """Ignore skips from unrelated suites and pytest's aggregate subtest counts."""
    load = load_cli_args().load_vendored
    xml = load("aoi_c004_xml", ROOT / "dragowing/vendor/ironmate/ironlib/xml_structure.py")
    nagoya = load("aoi_c004_nagoyaction", ROOT / "nagoyaction/nagoyaction.py")
    with junit.open("rb") as stream:
        report = xml.parse_xml_element(stream.read(xml.MAX_XML_BYTES + 1))
    cases = [case for case in report.iter("testcase")
             if case.get("classname", "").removeprefix("tests.") == SUITE]
    for label, ids in (("JUnit", [case.get("name") for case in cases]),
                       ("receipts", [path.name for path in directory.iterdir() if path.is_dir()])):
        coverage = nagoya.reconcile_evidence_ids(list(required), ids)
        if not coverage["complete"]:
            raise ValueError(f"C004 {label} coverage: {coverage}")
    for case in cases:
        name = case.get("name")
        if any(child.tag in {"skipped", "failure", "error"} for child in case):
            raise ValueError(f"C004 case did not pass: {name}")
        path = directory / name
        if path.is_symlink():
            raise ValueError(f"unexpected C004 directory link: {name}")
        actual = _index(path, f"{SUITE}.{name}", source)
        rows = actual["files"]
        if any(not row["size"] for row in rows) or not required[name] <= {row["path"] for row in rows}:
            raise ValueError(f"incomplete C004 outputs: {name}")
        saved = (path / "evidence-index.json").read_text(encoding="utf-8")
        if saved != _index_text(actual):
            raise ValueError(f"C004 evidence mismatch: {name}")
    scope = source["aoi_scope"]
    print(f"C004 verified {len(cases)} cases on {scope['commit_sha']} tree {scope['root_tree_sha']}")


def verify(junit, env, sources):
    identity = _c004_identity_provider().actions_environment_identity()
    if not identity["run_id"] or not identity["run_attempt"]:
        raise ValueError("missing C004 Actions identity")
    source = source_identity(env)
    for key, role in ROLES.items():
        if source["external_checkouts"][role]["commit_sha"] != sources[key][1]:
            raise ValueError(f"C004 revision mismatch: {role}")
    verify_cases(junit, Path(env["AOI_C004_EVIDENCE_ROOT"]), source)
