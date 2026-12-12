"""Evaluate the C004 energy proposition from an existing report and evidence graph."""

import argparse
import json
from pathlib import Path
import sys
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
MAX_RECEIPT_CHARS = 16 * 1024 * 1024


def evaluate(report, evidence, *, evidence_graph, digest, require_sha256, compare_condition):
    # Only revalidate the receipt and its graph projection. Neither call runs SSIS.
    expected = evidence_graph(report)
    report_sha = expected["source_report_sha256"]
    if not isinstance(evidence, dict) or evidence.get("schema") != expected["schema"]:
        raise ValueError("expected vacuum-evidence-graph/1")
    evidence_sha = require_sha256(evidence.get("source_report_sha256"), "evidence report SHA-256")
    execution_id = report.get("execution_id")
    if execution_id is not None and (not isinstance(execution_id, str) or UUID(execution_id).hex != execution_id):
        raise ValueError("invalid C004 execution_id")

    observation = None
    reason = None
    initial_energy = report["initial_energy_kj_mol"]
    if evidence_sha != report_sha:
        reason = "different_run"
    elif digest(evidence.get("graph")) != digest(expected["graph"]):
        raise ValueError("evidence graph differs from the projection of the matched report")
    elif execution_id is None:
        reason = "missing_execution_id"
    else:
        run = f"run:{report_sha}"
        graph = evidence["graph"]
        nodes = {node["id"]: node for node in graph["nodes"]}
        frames = (nodes[edge["target"]] for edge in graph["edges"]
                  if edge["source"] == run and edge["relation"] == "hasFrame")
        by_step = {frame["step"]: frame for frame in frames}
        first, last = by_step[0], by_step[nodes[run]["accepted_steps"]]
        initial_energy = first["energy_kj_mol"]
        observation = {"run": run, "initial_frame": first["id"], "final_frame": last["id"],
                       "initial_energy_kj_mol": initial_energy, "final_energy_kj_mol": last["energy_kj_mol"]}

    condition = {"col": "final_energy_kj_mol", "op": "<", "value": initial_energy}
    return {
        "schema": "c004-energy-proposition/1",
        "proposition": "final_energy_below_initial",
        "execution_id": execution_id,
        "source_report_sha256": report_sha,
        "evidence_report_sha256": evidence_sha,
        "observation": observation,
        "verdict": compare_condition(observation or {}, condition),
        "reason": reason,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--onto-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="exclusive verdict JSON output, default stdout")
    args = parser.parse_args(argv)
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        import aoi  # noqa: F401  configure the existing sibling roots
        from aoi_paths import load_cli_args
        from pythlib.conditions import compare_condition
        from scripts.ssis_vacuum_relax import _bounded_text

        onto_root = args.onto_root.resolve(strict=True)
        adapter = load_cli_args().load_vendored("aoi_c004_ontology", onto_root / "examples/ssis_vacuum_evidence.py")
        import ontautology

        if Path(ontautology.__file__).resolve() != onto_root / "ontautology.py":
            raise ImportError("OnTautoLogy does not originate in --onto-root")
        if not Path(compare_condition.__code__.co_filename).resolve().is_relative_to(ROOT / "pythdragoras"):
            raise ImportError("conditions do not originate in Aoi's PythDRagoras subtree")
        report = ontautology.parse_evidence_json(_bounded_text(args.report, MAX_RECEIPT_CHARS))
        evidence = ontautology.parse_evidence_json(_bounded_text(args.evidence, MAX_RECEIPT_CHARS))
        result = evaluate(report, evidence, evidence_graph=adapter.evidence_graph, digest=ontautology.digest,
                          require_sha256=ontautology.require_sha256, compare_condition=compare_condition)
        body = json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as handle:
                handle.write(body)
        else:
            sys.stdout.write(body)
    except (ValueError, OSError, ImportError) as error:
        parser.exit(2, f"{parser.prog}: error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
