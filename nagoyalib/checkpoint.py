"""Explicit checkpoint replay evidence; not an automatic production resume policy."""
from pathlib import Path
import os
import tempfile

from nagoyalib.diagram_records import pipeline_step_ids


def _receipt(plan, record, steps):
    if not isinstance(record, dict):
        raise ValueError("expected a step receipt")
    name = record.get("step")
    if not isinstance(name, str) or not name:
        raise ValueError("missing step name")
    recorded_name = record.get("pipeline")
    if recorded_name != plan["name"] and not (recorded_name is None and plan["name"] == ""):
        raise ValueError("receipt belongs to another pipeline")
    if name in steps and record.get("argv") != steps[name]["expanded_run"]:
        raise ValueError("receipt command differs from declared command")
    return name


def pipeline_execution_conformance(plan, records, *, graph_factory, compare,
                                   verified_restorations=()):
    """Project actual serial run receipts onto the same IDs used by the diagram.

    ONTO owns dependency validation. This adapter uses the order of NagoyAction's
    serial run(), not a guessed dependency graph for parallel executors. The
    caller owns run provenance and verification of restoration evidence.
    """
    ids = pipeline_step_ids(plan)
    steps = {step["name"]: step for step in plan["steps"]}
    graph = graph_factory()
    previous = None
    for identity in ids.values():
        graph.add(identity, "Step")
        if previous is not None:
            graph.link(identity, "depends", previous)
        previous = identity
    observations = []
    for record in records:
        name = _receipt(plan, record, steps)
        identity = ids.get(name, "unexpected:" + name)
        if record.get("restored") is True and "returncode" not in record and "skipped" not in record:
            status = "restored"
        elif record.get("skipped") is True and "returncode" not in record and "restored" not in record:
            status = "skipped"
        elif type(record.get("returncode")) is int and "skipped" not in record and "restored" not in record:
            status = "completed" if record["returncode"] == 0 else "failed"
        else:
            raise ValueError("invalid step receipt")
        observations.append({"id": identity, "status": status})
    return {**compare(graph, observations, step_type="Step",
                      dependency_predicate="depends",
                      verified_restorations=verified_restorations),
            "observations": observations}


def restore_checkpoint(plan, baseline_record, *, cache, expected):
    """Restore one declared local output into a trusted private replay directory.

    Only a caller-verified successful baseline receipt and an independently
    recorded key/digest/size may be used. The caller must verify identical
    inputs/plan and declare that the output contains the entire required state.
    No network steps, undeclared outputs, overwrite, or implicit fallback.
    Return the restoration receipt and its shared step ID after publication.
    """
    ids = pipeline_step_ids(plan)
    steps = {step["name"]: step for step in plan["steps"]}
    name = _receipt(plan, baseline_record, steps)
    if (name not in steps or type(baseline_record.get("returncode")) is not int
            or baseline_record["returncode"] != 0 or "skipped" in baseline_record
            or "restored" in baseline_record):
        raise ValueError("checkpoint requires a successful baseline step")
    step = steps[name]
    outputs = step["outputs"]
    if step["network"] or not isinstance(outputs, list) or len(outputs) != 1:
        raise ValueError("checkpoint requires one declared local output")
    output = outputs[0]
    if (not isinstance(output, str) or output in ("", ".", "..")
            or any(c in output for c in ("/", "\\", ":", "\x00"))):
        raise ValueError("checkpoint output must be a direct filename")
    if not isinstance(expected, dict) or set(expected) != {"key", "sha256", "size"}:
        raise ValueError("checkpoint requires independent key, sha256 and size")
    workspace = Path(plan["root"]).resolve(strict=True)
    if not workspace.is_dir():
        raise ValueError("checkpoint workspace must be a directory")
    target = workspace / output
    if os.path.lexists(target):
        raise FileExistsError(target)
    data = cache.restore_verified(expected["key"], sha256=expected["sha256"],
                                  size=expected["size"])
    # All bytes are verified before publication. Exclusive link refuses races
    # with existing paths. The private staging directory is always cleaned up.
    with tempfile.TemporaryDirectory(prefix=".checkpoint-", dir=workspace) as staging:
        staged = Path(staging) / "output"
        staged.write_bytes(data)
        os.link(staged, target)
    return ({"pipeline": baseline_record["pipeline"], "step": name,
             "argv": list(baseline_record["argv"]), "restored": True,
             "checkpoint_sha256": expected["sha256"], "checkpoint_size": expected["size"]},
            ids[name])
