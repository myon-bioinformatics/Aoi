"""Explicit checkpoint replay and reuse planning; not automatic production resume."""
from pathlib import Path
from hashlib import sha256
from threading import Lock
import copy
import os
import re
import stat
import tempfile

from nagoyalib.diagram_records import pipeline_step_ids
from nagoyalib.parallel import execute_dependencies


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


def workflow_cache_plan(reference, observed, *, dependency_order):
    """Conservative reuse candidates for explicitly resolved job instances.

    Each inventory maps a job instance ID to exactly {needs, input_sha256,
    cacheable}. The caller verifies the complete input/runtime/command/dependency
    contract and resolves matrix/conditional jobs and their actual dependencies.
    None means unavailable evidence. cacheable=False is required for jobs whose
    side effects or complete outputs cannot be replayed. The ONTO dependency
    order provider validates the DAG. No jobs are executed, restored or passed.
    Even a candidate requires independently verified successful output evidence
    and the actual restoration/consumer contract before it may satisfy a job.
    """
    def normalize(inventory):
        if not isinstance(inventory, dict):
            raise ValueError("expected a job inventory")
        result = {}
        for name, spec in inventory.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError("invalid job instance ID")
            if not isinstance(spec, dict) or set(spec) != {"needs", "input_sha256", "cacheable"}:
                raise ValueError("expected needs, input_sha256 and cacheable")
            needs = spec["needs"]
            if (not isinstance(needs, list)
                    or any(not isinstance(dep, str) or dep not in inventory for dep in needs)
                    or len(needs) != len(set(needs))):
                raise ValueError("invalid job prerequisites")
            digest = spec["input_sha256"]
            if digest is not None and (not isinstance(digest, str)
                                       or re.fullmatch(r"[0-9a-f]{64}", digest) is None):
                raise ValueError("expected a SHA-256 input identity or None")
            if type(spec["cacheable"]) is not bool:
                raise ValueError("cacheable must be a bool")
            result[name] = {"needs": sorted(needs), "input_sha256": digest,
                            "cacheable": spec["cacheable"]}
        order = dependency_order({name: spec["needs"] for name, spec in result.items()})
        return result, order

    before, _ = normalize(reference)
    after, order = normalize(observed)
    execute = set()
    jobs = {}
    for name in order:
        current = after[name]
        previous = before.get(name)
        reasons = []
        if not current["cacheable"]:
            reasons.append("not_cacheable")
        if current["input_sha256"] is None:
            reasons.append("unknown_input")
        if previous is None:
            reasons.append("new_job")
        else:
            if not previous["cacheable"]:
                reasons.append("baseline_not_cacheable")
            if previous["input_sha256"] is None:
                reasons.append("unknown_baseline_input")
            if current["input_sha256"] != previous["input_sha256"]:
                reasons.append("input_changed")
            if current["needs"] != previous["needs"]:
                reasons.append("dependencies_changed")
        upstream = sorted(set(current["needs"]) & execute)
        if upstream:
            reasons.append("prerequisite_requires_execution")
        if reasons:
            execute.add(name)
        jobs[name] = {"decision": "execute" if reasons else "reuse_candidate",
                      "reasons": reasons, "upstream_execute": upstream}
    return {"schema": "nagoyaction-workflow-cache-plan/1",
            "order": list(order), "jobs": jobs,
            "execute": [name for name in order if name in execute],
            "reuse_candidates": [name for name in order if name not in execute],
            "removed": sorted(before.keys() - after.keys())}


def workflow_cache_replay(reference, observed, *, baseline_receipts, cache, run_job,
                          dependency_order, graph_factory, compare, workers=4,
                          max_output_bytes=16 * 1024 * 1024):
    """Replay an explicit local DAG of single byte-output jobs using verified evidence.

    The trusted caller establishes complete job identities, actual dependencies
    and successful baseline receipts independently of the cache. run_job(id,
    inputs) executes the job and returns its complete bytes, or raises on
    failure. The caller guarantees isolation, output completeness, determinism,
    runtime identity and side-effect policy. Not an Actions runner or sandbox.

    Return (report, outputs). Populate CCCC separately from successful cold
    output bytes and retain receipts independently. Missing evidence/CCZ
    executes normally and forces dependents to execute. Inconsistent evidence
    or corruption fails and blocks dependents. Restored jobs keep the original
    execution receipt. The per-output byte limit is not an aggregate RSS limit.
    """
    if not isinstance(baseline_receipts, dict) or not callable(run_job):
        raise ValueError("expected baseline receipts and a job callback")
    if type(max_output_bytes) is not int or max_output_bytes < 1:
        raise ValueError("invalid output byte limit")
    reference, observed = copy.deepcopy(reference), copy.deepcopy(observed)
    baseline_receipts = copy.deepcopy(baseline_receipts)
    plan = workflow_cache_plan(reference, observed, dependency_order=dependency_order)
    if not observed:
        raise ValueError("replay requires at least one job")
    dependencies = {name: sorted(observed[name]["needs"]) for name in plan["order"]}
    graph = graph_factory()
    for name, needs in dependencies.items():
        graph.add(name, "Step")
        for dep in needs:
            graph.link(name, "depends", dep)
    graph.validate()

    outputs, states, observations, restored = {}, {}, [], []
    lock = Lock()

    def finish(name, row, data=None):
        with lock:
            states[name] = row["status"]
            if data is not None:
                outputs[name] = data
            status = row["status"]
            if status == "restored":
                restored.append(name)
            observations.append({"id": name, "status": (
                "skipped" if status == "blocked" else "failed" if status == "error" else status)})
        return row

    def work(name):
        with lock:
            inputs = {dep: outputs[dep] for dep in dependencies[name]}
            upstream_executed = any(states[dep] != "restored" for dep in dependencies[name])
        prereq_sha = {dep: sha256(data).hexdigest() for dep, data in inputs.items()}
        identity = observed[name]["input_sha256"]
        reason = "planned_execution"
        if plan["jobs"][name]["decision"] == "reuse_candidate":
            if upstream_executed:
                reason = "prerequisite_executed"
            elif name not in baseline_receipts:
                reason = "missing_receipt"
            else:
                receipt = baseline_receipts[name]
                if (not isinstance(receipt, dict)
                        or set(receipt) != {"job", "status", "input_sha256",
                                           "prerequisite_sha256", "key", "sha256", "size"}
                        or receipt["job"] != name or receipt["status"] != "completed"
                        or receipt["input_sha256"] != identity
                        or receipt["prerequisite_sha256"] != prereq_sha
                        or not isinstance(receipt["sha256"], str)
                        or re.fullmatch(r"[0-9a-f]{64}", receipt["sha256"]) is None
                        or receipt["key"] != receipt["sha256"]
                        or type(receipt["size"]) is not int
                        or not 0 <= receipt["size"] <= max_output_bytes):
                    raise ValueError("invalid independent baseline output receipt")
                try:
                    data = cache.restore_verified(receipt["key"], sha256=receipt["sha256"],
                                                  size=receipt["size"])
                except KeyError:
                    reason = "missing_cache"
                else:
                    return finish(name, {"status": "restored", "reason": "verified_cache",
                                         "receipt": receipt}, data)
        data = run_job(name, inputs)
        if type(data) is not bytes or len(data) > max_output_bytes:
            raise ValueError("job must return bounded complete bytes")
        digest = sha256(data).hexdigest()
        receipt = {"job": name, "status": "completed", "input_sha256": identity,
                   "prerequisite_sha256": prereq_sha,
                   "key": digest, "sha256": digest, "size": len(data)}
        return finish(name, {"status": "completed", "reason": reason,
                             "receipt": receipt}, data)

    jobs = execute_dependencies(
        dependencies, work, workers=workers,
        accepts=lambda row: row["status"] in ("completed", "restored"),
        on_blocked=lambda name, blockers: finish(
            name, {"status": "blocked", "blocked_by": sorted(blockers)}),
        on_error=lambda name, error: finish(
            name, {"status": "error", "error_type": type(error).__name__}))
    conformance = compare(graph, observations, step_type="Step",
                          dependency_predicate="depends", verified_restorations=restored)
    return ({"schema": "nagoyaction-workflow-cache-replay/1", "plan": plan,
             "jobs": jobs, "observations": observations,
             "verified_restorations": sorted(restored), "conformance": conformance},
            outputs)


def retry_pipeline_steps(plan, observation, *, run_id=None):
    """Select failed/blocked steps and their declared prerequisite closure.

    Accept the read-only Err-o-RoadRunner pipeline observation, not executable
    commands from an error report. Its sequence numbers are matched to a
    caller-verified, unchanged NagoyAction collect plan. This is a selection
    hint, not authenticated run provenance or cached success evidence. Re-run
    every selected prerequisite. Incomplete or unsafe process boundaries need
    manual review; never silently interpret them as an ordinary retry.
    """
    if not isinstance(plan, dict) or plan.get("schema") != "nagoyaction-pipeline/1" or plan.get("failure_policy") != "collect":
        raise ValueError("retry requires a collect plan")
    if not isinstance(observation, dict) or observation.get("schema") != "errorr-pipeline-observation/1":
        raise ValueError("expected Err-o-RoadRunner pipeline observation")
    runs = observation.get("runs")
    if not isinstance(runs, list) or not runs or any(not isinstance(row, dict) for row in runs):
        raise ValueError("invalid observation runs")
    ids = [row.get("run_id") for row in runs]
    if any(not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{32}", value) is None for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("invalid observation run IDs")
    if run_id is None:
        if len(runs) != 1:
            raise ValueError("choose an explicit retry run ID")
        run_id = ids[0]
    if run_id not in ids:
        raise ValueError("unknown retry run ID")
    run = runs[ids.index(run_id)]
    if run.get("plan_coverage_verified") is not True:
        raise ValueError("incomplete observation requires manual review")
    steps = plan["steps"]
    declared = run.get("declared_steps")
    if (not isinstance(declared, list) or not isinstance(steps, list)
            or len(declared) != len(steps) or run.get("steps") != declared):
        raise ValueError("observation inventory differs from plan")
    names = {}
    selected = set()
    for seq, (step, row) in enumerate(zip(steps, declared), 1):
        name, needs = step["name"], step["needs"]
        if (not isinstance(name, str) or name in names or not isinstance(needs, list)
                or any(dep not in names for dep in needs)):
            raise ValueError("invalid collect plan dependency")
        if (not isinstance(row, dict) or type(row.get("sequence")) is not int
                or row["sequence"] != seq or row.get("step") != name
                or row.get("needs") != [names[dep] for dep in needs]
                or row.get("timeout_seconds") != step["timeout_seconds"]):
            raise ValueError("observation step differs from declared plan")
        names[name] = seq
        status = row.get("status")
        if status == "failed":
            if row.get("failure_kind") not in ("nonzero_exit", "launch_error"):
                raise ValueError("unsafe process boundary requires manual review")
            selected.add(name)
        elif status == "blocked":
            selected.add(name)
        elif status != "completed":
            raise ValueError("unexecuted or unknown step requires manual review")
    if not any(row["status"] == "failed" for row in declared):
        raise ValueError("observation has no retryable failure")
    # Collect plans are already topologically ordered by NagoyAction. Walk
    # backwards once to include prerequisites of every selected step.
    for step in reversed(steps):
        if step["name"] in selected:
            selected.update(step["needs"])
    result = [step["name"] for step in steps if step["name"] in selected]
    if any(step["network"] for step in steps if step["name"] in selected):
        raise ValueError("retry selection includes a network step; execute explicitly instead")
    return result
