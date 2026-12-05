"""Explicit checkpoint replay evidence; not an automatic production resume policy."""
from pathlib import Path
import copy
import os
import re
import stat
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


def checkpoint_input_identity(plan, name, *, ghi, paths, runtime_sha256,
                              contract_sha256, max_input_bytes=64 * 1024 * 1024):
    """Observe explicit regular Git files and a caller-verified replay contract.

    GHI owns committed object identity and blob hashing. This is limited to
    the first local step; later-step prerequisite state is not established.
    The trusted caller independently verifies the full dependency closure,
    runtime and contract digests and captures this evidence at execution.
    """
    ids = pipeline_step_ids(plan)
    if name != next(iter(ids)) or plan["steps"][0]["network"]:
        raise ValueError("checkpoint identity requires the first local step")
    if any(not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None
           for value in (runtime_sha256, contract_sha256)):
        raise ValueError("checkpoint requires runtime and contract digests")
    if type(max_input_bytes) is not int or max_input_bytes < 1:
        raise ValueError("invalid checkpoint input byte budget")
    root = Path(plan["root"]).resolve(strict=True)
    scope = ghi.git_scope_identity(root, paths=paths)
    if scope.get("schema") != "git-scope/1":
        raise ValueError("unexpected Git scope schema")
    remaining = max_input_bytes
    for entry in scope["entries"]:
        if (entry["mode"] not in ("100644", "100755") or entry["kind"] != "blob"
                or re.fullmatch(r"[0-9a-f]{40}", entry["oid"]) is None):
            raise ValueError("checkpoint requires explicit regular SHA-1 Git files")
        path = root
        for part in entry["path"].split("/"):
            path /= part
            if path.is_symlink():
                raise ValueError("symlink in checkpoint input path")
        info = path.stat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("checkpoint input is not a regular file")
        mode = "100755" if info.st_mode & stat.S_IXUSR else "100644"
        if mode != entry["mode"]:
            raise ValueError("checkpoint worktree mode differs from committed input")
        if info.st_size > remaining:
            raise ValueError("checkpoint input byte budget exceeded")
        with path.open("rb") as stream:
            data = stream.read(remaining + 1)
        if len(data) > remaining:
            raise ValueError("checkpoint input byte budget exceeded")
        remaining -= len(data)
        if ghi.git_blob_sha(data) != entry["oid"]:
            raise ValueError("checkpoint worktree bytes differ from committed input")
    return {"schema": "nagoyaction-checkpoint-input/1",
            "commit_sha": scope["commit_sha"], "root_tree_sha": scope["root_tree_sha"],
            "identity": {"step": name, "scope_sha256": scope["scope_sha256"],
                         "entries": copy.deepcopy(scope["entries"]),
                         "plan": copy.deepcopy({k: v for k, v in plan.items() if k != "root"}),
                         "runtime_sha256": runtime_sha256, "contract_sha256": contract_sha256}}


def restore_checkpoint(plan, baseline_record, *, cache, expected, baseline_identity,
                       ghi, paths, runtime_sha256, contract_sha256):
    """Restore one declared local output into a trusted private replay directory.

    Only a caller-verified successful baseline receipt and an independently
    recorded key/digest/size may be used. The caller must independently capture
    baseline_identity at baseline execution and verify run provenance, full
    dependency closure, runtime/contract digests and complete output state.
    Re-observe current committed inputs and actual bytes before any restore.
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
    if (not isinstance(baseline_identity, dict)
            or baseline_identity.get("schema") != "nagoyaction-checkpoint-input/1"
            or any(not isinstance(baseline_identity.get(key), str)
                   or re.fullmatch(r"[0-9a-f]{40}", baseline_identity[key]) is None
                   for key in ("commit_sha", "root_tree_sha"))):
        raise ValueError("checkpoint requires independent baseline input evidence")
    current = checkpoint_input_identity(plan, name, ghi=ghi, paths=paths,
                                        runtime_sha256=runtime_sha256,
                                        contract_sha256=contract_sha256)
    if baseline_identity.get("identity") != current["identity"]:
        raise ValueError("checkpoint input identity differs from baseline")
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
             "checkpoint_sha256": expected["sha256"], "checkpoint_size": expected["size"],
             "baseline_commit_sha": baseline_identity["commit_sha"],
             "replay_commit_sha": current["commit_sha"],
             "scope_sha256": current["identity"]["scope_sha256"]},
            ids[name])
