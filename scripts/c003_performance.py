"""Opt-in scheduler experiments: C003 factors and the whole suite with C004 (#524).

``--scope c003`` (default) runs the three original read-only C003 pytest
cases: serial, xdist and NagoyAction shards at each ``--workers`` count, each
with per-test and worker-local fixture reuse.

``--scope suite`` runs the complete Aoi pytest collection with the real C004
providers (the follow-main source set): serial pytest, xdist ``-n W`` and
NagoyAction scheduling of serial pytest module subprocesses (``parallel_map``
on 3.15+, ``execute_dependencies`` on 3.12) at each worker count. Every arm
keeps its raw JUnit and C004 receipts; case outcomes and producer receipts are
compared across arms instead of trusting any one arm.

No test runner, math evaluator, resource observer, or energy model is added.
Run from the Aoi checkout with the already locked dev/runtime environment.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
NAGOYA = ROOT / "nagoyaction"
TEST = "tests/test_c003_outlets.py"
CASES = (
    "test_no_unit_is_undetermined_inside_its_scope",
    "test_verdict_codes_and_counterexamples",
    "test_original_form_is_supported_where_no_counterexample",
)
BACKENDS = ("serial", "nagoya", "xdist")
# Whole-suite runs last minutes; a slower RSS poll keeps the observer's own CPU small.
SAMPLE_SECONDS = {"c003": .02, "suite": .1}
LIMIT_SECONDS = {"c003": 180, "suite": 2400}
# Same junit logging as the follow-main C004 gate, in every arm.
JUNIT_LOGGING = ("-o", "junit_logging=system-err", "-o", "junit_log_passing_tests=true")


def budget_probe():
    # Aoi's synchronized subtree already contains both the canonical
    # yourself RSS/CPU observer and NagoyAction's existing tree/energy adapter.
    sys.path.insert(0, str(NAGOYA))
    path = NAGOYA / "scripts/localci_budget_probe.py"
    spec = importlib.util.spec_from_file_location("aoi_c003_localci_budget", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("missing synchronized budget probe")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pytest_command(report, targets, *, backend="serial", workers=1, extra=()):
    from ci_checks import pytest_command as command
    return command(report, ["-p", "no:cacheprovider", *extra, *targets],
                   workers=workers, serial=backend != "xdist")


def case_groups(names, workers):
    """Contiguous shards; two workers keep the original [:2], [2:] split."""
    size = math.ceil(len(names) / max(1, min(workers, len(names))))
    return [tuple(names[i:i + size]) for i in range(0, len(names), size)]


def pytest_shard(item):
    report, targets, extra = item
    # Run pure pytest inside each shard: xdist is the separate comparator.
    return subprocess.run(pytest_command(report, targets, extra=extra), cwd=ROOT,
                          check=False).returncode


def nagoya_dispatch(plan):
    from ci_checks import load_parallel
    parallel = load_parallel()
    spec = json.loads(Path(plan).read_text(encoding="utf-8"))
    items = [(row["report"], row["targets"], tuple(spec["extra"])) for row in spec["items"]]
    workers = spec["workers"]
    if sys.version_info >= (3, 15):
        results = parallel.parallel_map(pytest_shard, items, mode="process", workers=workers)
    else:
        # 3.12 supports the existing DAG coordinator, not parallel_map.
        results = list(parallel.execute_dependencies(
            {str(i): () for i in range(len(items))},
            lambda key: pytest_shard(items[int(key)]), accepts=lambda code: code in (0, 1),
            on_blocked=lambda *_: 2, on_error=lambda *_: 2, workers=workers).values())
    # Exit 1 is "some test failed", kept in JUnit; anything else is a scheduler failure.
    return max(results, default=0)


def observe(probe, argv, env, directory, label, *, facts, runner_label, scope, accept=(0,)):
    rss, peak_processes = None, None
    pids = set()
    samples = complete = usable = 0
    incomplete = Counter()
    cpu_start = probe.yourself.process_usage(scope="waited_children")["cpu"]
    if not cpu_start["measured"]:
        raise RuntimeError("waited-child CPU unavailable")
    started = time.monotonic()
    with (directory / "run.log").open("w", encoding="utf-8") as log:
        child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=log,
                                 stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while child.poll() is None:
                snapshot = probe.yourself.process_rss_snapshot()
                samples += 1
                complete += int(snapshot["complete"])
                if not snapshot["complete"]:
                    incomplete[snapshot["reason"] or "unknown"] += 1
                else:
                    rows = {row["pid"]: (row["ppid"], row["resident_rss_bytes"])
                            for row in snapshot["rows"]}
                    amount = probe.rss_total(rows, [child.pid])
                    # Count via the same tree reducer with unit weights.
                    procs = probe.rss_total({pid: (parent, 1) for pid, (parent, _) in rows.items()},
                                            [child.pid])
                    if amount is not None:
                        usable += 1
                        rss = max(rss or 0, amount)
                        peak_processes = max(peak_processes or 0, procs)
                        # Same reducer, collecting the tree's PIDs (sampled launches).
                        tree = {child.pid}
                        while extra := {p for p, (parent, _) in rows.items() if parent in tree} - tree:
                            tree |= extra
                        pids |= tree & set(rows)
                if time.monotonic() - started > LIMIT_SECONDS[scope]:
                    raise TimeoutError(f"{label}: benchmark command exceeded {LIMIT_SECONDS[scope]} seconds")
                time.sleep(SAMPLE_SECONDS[scope])
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
    elapsed = time.monotonic() - started
    cpu_end = probe.yourself.process_usage(scope="waited_children")["cpu"]
    if child.returncode not in accept:
        raise RuntimeError(f"{label}: exit {child.returncode}: {(directory / 'run.log').read_text()[-3000:]}")
    if not cpu_end["measured"] or rss is None:
        raise RuntimeError(f"{label}: CPU or sampled process-tree RSS unobserved")
    cpu = cpu_end["cpu_seconds"] - cpu_start["cpu_seconds"]
    if cpu < 0:
        raise RuntimeError("waited-child CPU counter decreased")
    return {"exit": child.returncode, "wall_seconds": elapsed, "cpu_seconds": cpu,
            "sampled_aggregate_rss_bytes": rss, "sampled_peak_processes": peak_processes,
            "sampled_distinct_pids": len(pids),
            "rss_samples": samples, "rss_complete_samples": complete,
            "rss_usable_samples": usable, "rss_incomplete_reasons": dict(incomplete),
            **probe.ci_energy_estimate(runner_label, cpu_seconds=cpu,
                                       measured_vcpus=probe.measured_vcpus(facts))}


def bench_env(**extra):
    # EPS_COEF_SEED is the suite's own replay seed (tests/test_epsilon_generality.py); one
    # value for every arm keeps collected node IDs and drawn coefficients identical.
    env = dict(os.environ, POLARS_MAX_THREADS="1", RAYON_NUM_THREADS="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PYTHONHASHSEED="0",
               EPS_COEF_SEED="524", **extra)
    env.pop("PYTEST_ADDOPTS", None)
    return env


def c003_trial(probe, parent, arm, repetition, facts, runner_label):
    backend, reuse, workers = arm
    directory = parent / f"{repetition}-{backend}-{workers}-{int(reuse)}"
    directory.mkdir()
    env = bench_env(AOI_C003_BENCH_SCOPE="module" if reuse else "function",
                    AOI_C003_BENCH_EVIDENCE=str(directory), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    env.pop("AOI_C004_REAL_INTEGRATION", None)
    targets = [f"{TEST}::{n}" for n in CASES]
    if backend == "nagoya":
        plan = directory / "plan.json"
        plan.write_text(json.dumps({"workers": workers, "extra": [], "items": [
            {"report": str(directory / f"shard-{i}.xml"), "targets": [f"{TEST}::{n}" for n in group]}
            for i, group in enumerate(case_groups(CASES, workers))]}), encoding="utf-8")
        argv = [sys.executable, str(Path(__file__).resolve()), "--dispatch", str(plan)]
    else:
        argv = pytest_command(directory / "cases.xml", targets, backend=backend, workers=workers)
    result = observe(probe, argv, env, directory, f"{backend}-{workers}", facts=facts,
                     runner_label=runner_label, scope="c003")
    cases = sorted(case for report in directory.glob("*.xml") for case in probe.junit_cases(report))
    if Counter(case[1] for case in cases) != Counter(CASES) or any(case[2] != "pass" for case in cases):
        raise RuntimeError(f"{backend}: unexpected JUnit outcomes: {cases}")
    events = [json.loads(line) for path in directory.glob("*.jsonl")
              for line in path.read_text(encoding="utf-8").splitlines()]
    if not events or len({(r["digest"], r["propositions"]) for r in events}) != 1:
        raise RuntimeError(f"{backend}: missing or unequal evaluation receipts")
    evaluations = len(events)
    if not reuse and evaluations != len(CASES):
        raise RuntimeError("function-scope control did not evaluate each case")
    if reuse and backend == "serial" and evaluations != 1:
        raise RuntimeError("serial reuse did not evaluate exactly once")
    if reuse and backend != "serial" and not 1 <= evaluations <= min(workers, len(CASES)):
        raise RuntimeError("parallel reuse did not remain worker-local")
    return {"backend": backend, "reuse": reuse, "workers": workers, "repetition": repetition,
            **result, "evaluations": evaluations, "evaluation": events[0], "junit_cases": cases}


def suite_modules(probe, parent, repetition, facts, runner_label, env):
    """Serial collection once per repetition: the module list and its own cost."""
    directory = parent / f"{repetition}-collect"
    directory.mkdir()
    argv = [sys.executable, "-m", "pytest", "-c", "pyproject.toml", "-q", "-p", "no:cacheprovider",
            "--collect-only"]
    result = observe(probe, argv, env, directory, "collect", facts=facts,
                     runner_label=runner_label, scope="suite")
    nodes = [line for line in (directory / "run.log").read_text(encoding="utf-8").splitlines()
             if "::" in line and not line.startswith(" ")]
    modules = list(dict.fromkeys(node.split("::", 1)[0] for node in nodes))
    if not modules:
        raise RuntimeError("collection found no test modules")
    return modules, {"kind": "collect", "repetition": repetition, "nodes": len(nodes),
                     "modules": len(modules), **result}


def merge_junit(directory, destination):
    """One JUnit document for the C004 gate; shard reports are kept as they are."""
    root = ET.Element("testsuites")
    for report in sorted(directory.glob("shard-*.xml")):
        tree = ET.parse(report).getroot()
        root.extend(tree.iter("testsuite") if tree.tag == "testsuites" else [tree])
    ET.ElementTree(root).write(destination, encoding="utf-8", xml_declaration=True)


def producer_receipts(evidence):
    """Per C004 case: original file digests from its own evidence index."""
    cases = {}
    for index in sorted(evidence.glob("*/evidence-index.json")):
        saved = json.loads(index.read_text(encoding="utf-8"))
        cases[index.parent.name] = {row["path"]: row["sha256"] for row in saved["files"]}
    producers = sorted(path.name for path in evidence.glob("producer-*.json"))
    return {"cases": cases, "producers": len(producers)}


def receipt_semantics(evidence, roots):
    """Per C004 case: a digest of its receipts without run-local metadata.

    Removed: run-local roots (evidence and provider checkouts), timestamps
    (``started``/``ended``), compressed sizes of uuid-bearing text, unittest
    timing, and the identity of random ids/digests (uuid4 execution ids, the
    run/frame ids and file digests derived from them): each 32/64-hex token
    becomes its first-seen ordinal, so which ids and digests are equal to which
    is still compared. Everything else, numbers and verdicts included, must match.
    """
    ordinals = {}

    def strip(value):
        if isinstance(value, dict):
            return {k: strip(v) for k, v in value.items()
                    if k not in ("started", "ended") and not k.endswith("_zlib_bytes")}
        return [strip(v) for v in value] if isinstance(value, list) else value

    def text(raw):
        try:
            body = raw.decode("utf-8")
        except UnicodeDecodeError:
            return hashlib.sha256(raw).hexdigest()
        try:
            body = json.dumps(strip(json.loads(body)), sort_keys=True)
        except ValueError:
            try:
                body = "\n".join(json.dumps(strip(json.loads(line)), sort_keys=True)
                                 for line in body.splitlines() if line.strip())
            except ValueError:
                pass
        for name, root in roots.items():
            body = body.replace(root, f"<{name}>")
        body = re.sub(r"\b\d+\.\d+s\b", "<seconds>", body)
        return re.sub(r"\b[0-9a-f]{32}(?:[0-9a-f]{32})?\b",
                      lambda m: f"<hex{ordinals.setdefault(m[0], len(ordinals))}>", body)

    return {case.name: hashlib.sha256(json.dumps(
                {path.name: text(path.read_bytes()) for path in sorted(case.iterdir())},
                sort_keys=True).encode()).hexdigest()
            for case in sorted(evidence.iterdir()) if case.is_dir()}


def suite_trial(probe, parent, arm, repetition, facts, runner_label, modules, sources):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from ci_checks import C004_SOURCES, c004_environment
    from aoi_paths import SSIS_ROOT_ENV
    from scripts import c004_evidence
    backend, workers = arm
    directory = parent / f"{repetition}-{backend}-{workers}"
    directory.mkdir()
    # Fresh C004 evidence root per arm; providers are the follow-main fixed revisions.
    env = bench_env(**c004_environment(sources))
    junit = directory / "suite.xml"
    if backend == "nagoya":
        plan = directory / "plan.json"
        plan.write_text(json.dumps({"workers": workers, "extra": list(JUNIT_LOGGING), "items": [
            {"report": str(directory / f"shard-{i:03d}.xml"), "targets": [module]}
            for i, module in enumerate(modules)]}), encoding="utf-8")
        argv = [sys.executable, str(Path(__file__).resolve()), "--dispatch", str(plan)]
    else:
        argv = pytest_command(junit, [], backend=backend, workers=workers, extra=JUNIT_LOGGING)
    # Exit 1 (failed tests) is recorded, never discarded, but such an arm has no parity.
    result = observe(probe, argv, env, directory, f"{backend}-{workers}", facts=facts,
                     runner_label=runner_label, scope="suite", accept=(0, 1))
    if backend == "nagoya":
        missing = [row for row in range(len(modules)) if not (directory / f"shard-{row:03d}.xml").is_file()]
        if missing:
            raise RuntimeError(f"nagoya-{workers}: missing shard JUnit {missing}")
        merge_junit(directory, junit)
    cases = sorted(probe.junit_cases(junit))
    evidence = Path(env["AOI_C004_EVIDENCE_ROOT"])
    try:
        c004_evidence.verify(junit, env, C004_SOURCES)
        verified = True
    except (ValueError, KeyError, OSError) as error:
        verified = f"{type(error).__name__}: {error}"
    receipts = producer_receipts(evidence)
    roots = {key.lower(): value for key, value in env.items()
             if key == SSIS_ROOT_ENV or
             (key.startswith("AOI_C004_") and key != "AOI_C004_REAL_INTEGRATION")}
    semantic = receipt_semantics(evidence, roots)
    kept = directory / "c004"
    shutil.copytree(evidence, kept)
    # The suite's own replay seed, as JUnit shows it: the seeded epsilon cases carry it in their IDs.
    seed = env["EPS_COEF_SEED"]
    seeded = [name for classname, name, _ in cases
              if classname.endswith("test_epsilon_generality") and name.endswith(f"[{seed}]")]
    if not seeded:
        raise RuntimeError(f"{backend}-{workers}: no JUnit case carries EPS_COEF_SEED={seed}")
    return {"backend": backend, "workers": workers, "repetition": repetition,
            "nagoya_shards": len(modules) if backend == "nagoya" else None, **result,
            "outcomes": dict(Counter(case[2] for case in cases)),
            "cases_sha256": hashlib.sha256(json.dumps(cases).encode()).hexdigest(),
            "eps_coef_seed": seed, "eps_coef_seed_cases": seeded,
            "c004_verified": verified, "c004_producers": receipts["producers"],
            "c004_receipts_sha256": {name: hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
                                     for name, files in receipts["cases"].items()},
            "c004_receipt_paths": {name: sorted(files) for name, files in receipts["cases"].items()},
            "c004_semantic_sha256": semantic,
            "_cases": cases}


def summarize(rows, keys):
    medians = []
    for arm in dict.fromkeys(tuple(r[k] for k in keys) for r in rows):
        cohort = [r for r in rows if tuple(r[k] for k in keys) == arm]
        medians.append({**dict(zip(keys, arm)), "runs": len(cohort), **{
            metric: statistics.median(r[metric] for r in cohort)
            for metric in ("wall_seconds", "cpu_seconds", "sampled_aggregate_rss_bytes",
                           "sampled_peak_processes", "sampled_distinct_pids", "estimated_joules")}})
    return medians


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--runner-label", default="ubuntu-latest")
    cli.add_argument("--repetitions", type=int, default=3)
    cli.add_argument("--scope", choices=("c003", "suite"), default="c003")
    cli.add_argument("--workers", type=int, nargs="+", choices=(1, 2, 4), default=[2])
    cli.add_argument("--keep", type=Path, help="copy every arm's raw JUnit and C004 receipts here")
    cli.add_argument("--dispatch", type=Path, help=argparse.SUPPRESS)
    args = cli.parse_args()
    if args.dispatch:
        return nagoya_dispatch(args.dispatch)
    if not args.output or not 1 <= args.repetitions <= 5:
        cli.error("output is required; repetitions must be 1..5")
    if sys.platform != "linux":
        raise RuntimeError("Linux process-tree RSS measurement required")
    probe = budget_probe()
    facts = probe.yourself.resource_facts()
    needed = max(args.workers)
    if (facts.get("usable_cpus") or facts.get("cpus") or 0) < needed or (
            facts.get("cpu_limit") is not None and facts["cpu_limit"] < needed):
        raise RuntimeError(f"{needed} usable CPUs are required for this comparison")
    paths = [TEST, "uv.lock", "pyproject.toml", "scripts/ci_checks.py", "scripts/c003_performance.py",
             "scripts/c004_evidence.py", "cycles/c003-outlets/units.jsonl",
             "nagoyaction/nagoyalib/parallel.py",
             "nagoyaction/scripts/localci_budget_probe.py", "nagoyaction/vendor/yourself.py",
             "nagoyaction/nagoyaction.py"]
    paths += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "cycles/c003-outlets").glob("propositions*.toml"))]
    workers = sorted(set(args.workers))
    metadata = {"kind": "context", "schema": f"aoi-{args.scope}-performance/1", "scope": args.scope,
                "source_sha": probe.ghi.checkout_sha(ROOT, timeout=60),
                "actions_identity": probe.ghi.actions_environment_identity(),
                "python": sys.version, "packages": {n: importlib.metadata.version(n)
                    for n in ("pytest", "pytest-xdist", "execnet", "polars")},
                "files_sha256": {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths},
                "cpu_facts": {k: facts[k] for k in ("cpus", "usable_cpus", "cpu_limit")},
                "workers": workers, "repetitions": args.repetitions,
                "nagoya_api": "parallel_map(process)" if sys.version_info >= (3, 15) else "execute_dependencies",
                "rss_scope": "sampled concurrent sum of visible command+worker descendant RSS; shared pages counted per process; observer excluded",
                "sample_delay_seconds": SAMPLE_SECONDS[args.scope],
                "energy_scope": "waited child CPU core-seconds; NagoyAction model, not measured power",
                "thread_limits": 1, "pythonhashseed": "0", "eps_coef_seed": bench_env()["EPS_COEF_SEED"]}
    if args.scope == "c003":
        metadata["cases"] = list(CASES)
        arms = [("serial", reuse, 1) for reuse in (False, True)]
        arms += [(backend, reuse, w) for backend in BACKENDS[1:] for w in workers for reuse in (False, True)]
    else:
        from ci_checks import C004_SOURCES
        metadata["c004_sources"] = {key: list(value) for key, value in C004_SOURCES.items()}
        arms = [("serial", 1)] + [(backend, w) for backend in BACKENDS[1:] for w in workers]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    rows, reference = [], None
    with args.output.open("x", encoding="utf-8") as out, tempfile.TemporaryDirectory(prefix="aoi-perf-") as work:
        work = Path(work)

        def emit(row):
            line = json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False)
            out.write(line + "\n")
            out.flush()
            print(line, flush=True)
        emit(metadata)
        sources = work / "sources"
        sources.mkdir()
        if args.scope == "suite":
            # Untimed warm-up: bytecode and C004 provider fetch are preparation, not an arm.
            env = bench_env()
            env.pop("AOI_C004_REAL_INTEGRATION", None)
            started = time.monotonic()
            subprocess.run([sys.executable, "-m", "pytest", "-c", "pyproject.toml", "-q",
                            "-p", "no:cacheprovider", "--collect-only"], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, check=True)
            from ci_checks import c004_environment
            c004_environment(sources)
            emit({"kind": "preparation", "wall_seconds": time.monotonic() - started})
        for repetition in range(args.repetitions):
            # Rotate and reverse to reduce fixed warm/order bias; one run at a time.
            order = arms[repetition % len(arms):] + arms[:repetition % len(arms)]
            if repetition % 2:
                order.reverse()
            if args.scope == "suite":
                env = bench_env()
                env.pop("AOI_C004_REAL_INTEGRATION", None)
                modules, collect = suite_modules(probe, work, repetition, facts, args.runner_label, env)
                emit(collect)
            for arm in order:
                if args.scope == "c003":
                    row = c003_trial(probe, work, arm, repetition, facts, args.runner_label)
                    parity = (row["evaluation"], row["junit_cases"])
                else:
                    row = suite_trial(probe, work, arm, repetition, facts, args.runner_label,
                                      modules, sources)
                    cases = row.pop("_cases")
                    # Same named outcomes and semantically equal receipts, from a passing arm only.
                    parity = (cases, row["c004_semantic_sha256"])
                    passed = (row["exit"] == 0 and row["c004_verified"] is True
                              and set(row["outcomes"]) <= {"pass", "skipped"})
                    row["parity"] = passed and (reference is None or parity == reference)
                    if reference is not None and cases != reference[0]:
                        names = Counter(map(tuple, cases)), Counter(map(tuple, reference[0]))
                        row["cases_diff"] = {"missing": sorted(names[1] - names[0])[:20],
                                             "extra": sorted(names[0] - names[1])[:20]}
                    if reference is not None and parity[1] != reference[1]:
                        row["c004_semantic_diff"] = sorted(
                            name for name in set(parity[1]) | set(reference[1])
                            if parity[1].get(name) != reference[1].get(name))
                    if args.keep:
                        name = f"{repetition}-{arm[0]}-{arm[1]}"
                        shutil.copytree(work / name, args.keep / name,
                                        ignore=shutil.ignore_patterns("plan.json"))
                if reference is None:
                    reference = parity
                elif args.scope == "c003" and parity != reference:
                    raise RuntimeError("cross-arm evaluation or JUnit parity mismatch")
                rows.append(row)
                emit({"kind": "trial", **row})
        keys = ("backend", "reuse", "workers") if args.scope == "c003" else ("backend", "workers")
        emit({"kind": "summary", "parity": all(r.get("parity", True) for r in rows),
              "medians": summarize(rows, keys)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
