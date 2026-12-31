"""Match the real C004 cases and original bytes to the checkout tested by this process."""
import hashlib
import json
import re
from pathlib import Path
from uuid import uuid4

from aoi_paths import c004_checkout_env, load_cli_args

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
        "vendor/yourself.py", "vendor.lock.json",
    ])
    return {
        "aoi_scope": scope,
        "external_checkouts": {
            role: ghi.checkout_tree_identity(Path(env[c004_checkout_env(key)]).resolve(strict=True))
            for key, role in ROLES.items()
        },
    }


def _yourself_provider():
    return load_cli_args().load_vendored("aoi_yourself", ROOT / "vendor/yourself.py")


def _provider_source(path):
    try:
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError as error:
        return {"sha256": None, "status": type(error).__name__}
    return {"sha256": digest, "status": "observed"}


def _expected_provider_digest():
    lock = json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))
    return next(row["sha256"] for row in lock["files"]
                if row["repository"] == "myon-bioinformatics/yourself"
                and row["destination"] == "vendor/yourself.py")


def capture_producer(directory, source):
    """One observation per C004 test producer initialization, not per case or child."""
    identity = _c004_identity_provider().actions_environment_identity()
    provider_source = _provider_source(ROOT / "vendor/yourself.py")
    facts = resources = None
    if provider_source == {"sha256": _expected_provider_digest(), "status": "observed"}:
        provider = _yourself_provider()
        observed = provider.collect()
        facts = {key: observed[key] for key in ("schema_version", "os", "runtime")}
        resources = provider.resource_facts()
    producer_id = uuid4().hex
    receipt = {
        "schema": "c004-producer-environment/1",
        "producer_id": producer_id,
        "actions": identity,
        "source_sha256": hashlib.sha256(_index_text(source).encode("utf-8")).hexdigest(),
        "provider_source": provider_source,
        "facts": facts,
        "resources": resources,
    }
    raw = _index_text(receipt).encode("utf-8")
    name = f"producer-{producer_id}.json"
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / name).open("xb") as stream:
        stream.write(raw)
    return {"path": name, "sha256": hashlib.sha256(raw).hexdigest()}, identity


def _verify_producer(directory, reference, identity, source_digest, provider_digest, expected_python):
    if not isinstance(reference, dict) or set(reference) != {"path", "sha256"}:
        raise ValueError("missing or invalid C004 producer reference")
    name = reference["path"]
    match = re.fullmatch(r"producer-([0-9a-f]{32})\.json", name) if isinstance(name, str) else None
    if not match:
        raise ValueError("invalid C004 producer path")
    path = directory / name
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or linked C004 producer receipt")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != reference["sha256"]:
        raise ValueError("C004 producer digest mismatch")
    receipt = json.loads(raw)
    if (not isinstance(receipt, dict) or receipt.get("schema") != "c004-producer-environment/1"
            or receipt.get("producer_id") != match.group(1)
            or raw != _index_text(receipt).encode("utf-8")
            or receipt.get("actions") != identity or receipt.get("source_sha256") != source_digest):
        raise ValueError("C004 producer scope mismatch")
    if receipt.get("provider_source") != {"sha256": provider_digest, "status": "observed"}:
        raise ValueError("C004 producer provider mismatch")
    facts, resources = receipt.get("facts"), receipt.get("resources")
    if not isinstance(facts, dict) or not isinstance(resources, dict):
        raise ValueError("missing C004 producer observations")
    runtime = facts.get("runtime")
    version = runtime.get("version") if isinstance(runtime, dict) else None
    if not isinstance(version, str) or (expected_python is not None
            and ".".join(version.split(".")[:2]) != expected_python):
        raise ValueError("C004 producer Python matrix mismatch")


def _index(directory, test_name, source_identity, producer, identity):
    """Hash original receipts in place, including failed cases; do not copy them."""
    files = []
    for path in sorted(directory.iterdir()):
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"unexpected C004 file: {path}")
        if path.name != "evidence-index.json":
            files.append(path)
    return {
        "schema": "c004-evidence-index/3",
        "producer": producer,
        "test": test_name,
        "run_id": identity["run_id"],
        "run_attempt": identity["run_attempt"],
        "source_identity": source_identity,
        "files": [{"path": path.relative_to(directory).as_posix(),
                   "size": path.stat().st_size,
                   "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                  for path in files],
    }


def write_index(directory, test_name, source_identity, producer):
    reference, identity = producer
    index = _index(directory, test_name.removeprefix("tests."), source_identity, reference, identity)
    with (directory / "evidence-index.json").open("x", encoding="utf-8") as stream:
        stream.write(_index_text(index))


def _index_text(index):
    return json.dumps(index, sort_keys=True, allow_nan=False) + "\n"


def verify_cases(junit, directory, source, *, required=REQUIRED, identity=None):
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
    if identity is None:
        identity = _c004_identity_provider().actions_environment_identity()
    source_digest = hashlib.sha256(_index_text(source).encode("utf-8")).hexdigest()
    provider_digest = _expected_provider_digest()
    lane = re.fullmatch(r"c004-(\d+\.\d+)\.xml", junit.name)
    expected_python = lane.group(1) if lane else None
    verified = set()
    for case in cases:
        name = case.get("name")
        if any(child.tag in {"skipped", "failure", "error"} for child in case):
            raise ValueError(f"C004 case did not pass: {name}")
        path = directory / name
        if path.is_symlink():
            raise ValueError(f"unexpected C004 directory link: {name}")
        saved = (path / "evidence-index.json").read_text(encoding="utf-8")
        index = json.loads(saved)
        reference = index.get("producer")
        key = _index_text(reference)
        if key not in verified:
            _verify_producer(directory, reference, identity, source_digest, provider_digest, expected_python)
            verified.add(key)
        actual = _index(path, f"{SUITE}.{name}", source, reference, identity)
        rows = actual["files"]
        if any(not row["size"] for row in rows) or not required[name] <= {row["path"] for row in rows}:
            raise ValueError(f"incomplete C004 outputs: {name}")
        if saved != _index_text(actual):
            raise ValueError(f"C004 evidence mismatch: {name}")
    scope = source["aoi_scope"]
    print(f"C004 verified {len(cases)} cases on {scope['commit_sha']} tree {scope['root_tree_sha']}")


def verify(junit, env, sources):
    identity = _c004_identity_provider().actions_environment_identity()
    if not identity["run_id"] or not identity["run_attempt"] or not identity["job"]:
        raise ValueError("missing C004 Actions identity")
    source = source_identity(env)
    for key, role in ROLES.items():
        if source["external_checkouts"][role]["commit_sha"] != sources[key][1]:
            raise ValueError(f"C004 revision mismatch: {role}")
    verify_cases(junit, Path(env["AOI_C004_EVIDENCE_ROOT"]), source, identity=identity)
