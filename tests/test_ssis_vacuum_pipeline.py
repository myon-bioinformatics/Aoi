"""NagoyAction runs the chemistry/provenance steps without a new runner."""
import json
from pathlib import Path
from types import SimpleNamespace

import nagoyaction
import pytest

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "cycles" / "c004-vacuum" / "pipeline.toml"


def test_pipeline_reuses_nagoyaction_contract_and_stays_offline():
    recipe = nagoyaction.load(PIPELINE)
    assert recipe["_root"] == ROOT
    assert recipe["name"] == "ssis-vacuum-proof-of-concept"
    assert [step["name"] for step in recipe["step"]] == ["relax", "evidence", "proposition"]
    assert all(step["network"] is False for step in recipe["step"])
    assert recipe["requires"]["python"] == "3.12"
    view = json.loads(nagoyaction.show(recipe, json_output=True))
    assert view["schema"] == "nagoyaction-pipeline/1"
    relax, evidence, proposition = (step["expanded_run"] for step in view["steps"])
    assert relax[:3] == ["python", "-S", "scripts/ssis_vacuum_relax.py"]
    assert evidence == [
        "python", "-I", "-S", "../OnTautoLogy/examples/ssis_vacuum_evidence.py",
        recipe["vars"]["report"], "--output", recipe["vars"]["evidence"],
    ]
    assert proposition == [
        "python", "-I", "-S", "scripts/ssis_vacuum_proposition.py",
        "--onto-root", recipe["vars"]["onto_root"], "--report", recipe["vars"]["report"],
        "--evidence", recipe["vars"]["evidence"], "--output", recipe["vars"]["proposition"],
    ]
    assert "--ssis-root" in relax
    assert "--html" in relax
    # The runner does not fetch any structures or create an implicit cache.
    assert "queryu" not in " ".join(relax + evidence + proposition).lower()


def test_execution_and_failure_handling_delegated_to_nagoyaction(tmp_path):
    recipe = nagoyaction.load(PIPELINE)
    commands, records = [], []

    def success(argv, *, cwd, check):
        commands.append((argv, cwd, check))
        return SimpleNamespace(returncode=0)

    receipt = tmp_path / "receipt.jsonl"
    rc = nagoyaction.run(recipe, offline=True, receipt=receipt, runner=success,
                        records=records, quiet=True, var_overrides={"ssis_root": "explicit-checkout",
                                                                   "onto_root": "other provider checkout"})
    assert rc == 0
    assert len(commands) == len(records) == 3
    assert commands[0][0][commands[0][0].index("--ssis-root") + 1] == "explicit-checkout"
    assert commands[1][0][:4] == [
        "python", "-I", "-S", "other provider checkout/examples/ssis_vacuum_evidence.py",
    ]
    assert all(cwd == ROOT and check is False for _, cwd, check in commands)
    assert [json.loads(line)["step"] for line in receipt.read_text().splitlines()] == ["relax", "evidence", "proposition"]

    attempted = []
    def failure(argv, *, cwd, check):
        attempted.append(argv)
        return SimpleNamespace(returncode=3)

    rc = nagoyaction.run(recipe, runner=failure, quiet=True)
    assert rc == 3
    assert len(attempted) == 1  # Evidence cannot run if relaxation failed.

    def evidence_failure(argv, *, cwd, check):
        return SimpleNamespace(returncode=3 if "ssis_vacuum_evidence.py" in argv[3] else 0)

    records.clear()
    rc = nagoyaction.run(recipe, runner=evidence_failure, records=records, quiet=True)
    assert rc == 3
    assert [record["step"] for record in records] == ["relax", "evidence"]


def test_known_fixture_is_an_explicit_two_site_model():
    structures = (ROOT / "cycles/c004-vacuum/fixtures/two-points.pdb").read_text().splitlines()
    parameter = json.loads((ROOT / "cycles/c004-vacuum/fixtures/two-points-forcefield.json").read_text())
    assert len(structures) == len(parameter["sites"]) == 2
    assert parameter["schema"] == "vacuum-forcefield/1"
    assert [site["atom_id"] for site in parameter["sites"]] == ["1", "2"]
    assert sum(site["charge_e"] for site in parameter["sites"]) == 0
    assert all(len(line) >= 78 and line[76:78].strip() == "C" for line in structures)
    assert [float(line[30:38]) for line in structures] == [0.0, 10.0]
