"""Opt-in C003 factor experiment over the three original read-only pytest cases.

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
import os
from pathlib import Path
import signal
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
NAGOYA = ROOT / "nagoyaction"
TEST = "tests/test_c003_outlets.py"
CASES = (
    "test_no_unit_is_undetermined_inside_its_scope",
    "test_verdict_codes_and_counterexamples",
    "test_original_form_is_supported_where_no_counterexample",
)
BACKENDS = ("serial", "nagoya", "xdist")
SAMPLE_SECONDS = .02
N_WORKERS = 2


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


def pytest_command(report, names, *, backend="serial"):
    from ci_checks import pytest_command as command
    return command(report, ["-p", "no:cacheprovider", *[f"{TEST}::{n}" for n in names]],
                   workers=N_WORKERS, serial=backend == "serial")


def pytest_shard(item):
    report, names = item
    # Run pure pytest inside each shard: xdist is the separate comparator.
    return subprocess.run(pytest_command(report, names), cwd=ROOT, check=False).returncode


def nagoya_dispatch(directory):
    from ci_checks import load_parallel
    parallel = load_parallel()
    groups = (CASES[:2], CASES[2:])
    items = [(str(directory / f"shard-{i}.xml"), names) for i, names in enumerate(groups)]
    if sys.version_info >= (3, 15):
        results = parallel.parallel_map(pytest_shard, items, mode="process", workers=N_WORKERS)
    else:
        # 3.12 supports the existing DAG coordinator, not parallel_map.
        results = list(parallel.execute_dependencies(
            {str(i): () for i in range(len(items))},
            lambda key: pytest_shard(items[int(key)]), accepts=lambda code: code == 0,
            on_blocked=lambda *_: 1, on_error=lambda *_: 1, workers=N_WORKERS).values())
    return 0 if results == [0, 0] else 1


def observe(probe, argv, env, directory, backend, *, facts, runner_label):
    rss, peak_processes = None, None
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
                if time.monotonic() - started > 180:
                    raise TimeoutError(f"{backend}: benchmark command exceeded 180 seconds")
                time.sleep(SAMPLE_SECONDS)
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
    elapsed = time.monotonic() - started
    cpu_end = probe.yourself.process_usage(scope="waited_children")["cpu"]
    if child.returncode != 0:
        raise RuntimeError(f"{backend}: exit {child.returncode}: {(directory / 'run.log').read_text()[-3000:]}")
    if not cpu_end["measured"] or rss is None:
        raise RuntimeError(f"{backend}: CPU or sampled process-tree RSS unobserved")
    cpu = cpu_end["cpu_seconds"] - cpu_start["cpu_seconds"]
    if cpu < 0:
        raise RuntimeError("waited-child CPU counter decreased")
    cases = sorted(case for report in directory.glob("*.xml") for case in probe.junit_cases(report))
    if Counter(case[1] for case in cases) != Counter(CASES) or any(case[2] != "pass" for case in cases):
        raise RuntimeError(f"{backend}: unexpected JUnit outcomes: {cases}")
    events = [json.loads(line) for path in directory.glob("*.jsonl")
              for line in path.read_text(encoding="utf-8").splitlines()]
    if not events or len({(r["digest"], r["propositions"]) for r in events}) != 1:
        raise RuntimeError(f"{backend}: missing or unequal evaluation receipts")
    return {"wall_seconds": elapsed, "cpu_seconds": cpu,
            "sampled_aggregate_rss_bytes": rss, "sampled_peak_processes": peak_processes,
            "rss_samples": samples, "rss_complete_samples": complete,
            "rss_usable_samples": usable, "rss_incomplete_reasons": dict(incomplete),
            "evaluations": len(events), "evaluation": events[0], "junit_cases": cases,
            **probe.ci_energy_estimate(runner_label, cpu_seconds=cpu,
                                       measured_vcpus=probe.measured_vcpus(facts))}


def trial(probe, parent, backend, reuse, repetition, facts, runner_label):
    directory = parent / f"{repetition}-{backend}-{int(reuse)}"
    directory.mkdir()
    env = dict(os.environ, AOI_C003_BENCH_SCOPE="module" if reuse else "function",
               AOI_C003_BENCH_EVIDENCE=str(directory), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               POLARS_MAX_THREADS="1", RAYON_NUM_THREADS="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("AOI_C004_REAL_INTEGRATION", None)
    if backend == "nagoya":
        argv = [sys.executable, str(Path(__file__).resolve()), "--dispatch", str(directory)]
    else:
        argv = pytest_command(directory / "cases.xml", CASES, backend=backend)
    result = observe(probe, argv, env, directory, backend, facts=facts, runner_label=runner_label)
    if not reuse and result["evaluations"] != len(CASES):
        raise RuntimeError("function-scope control did not evaluate each case")
    if reuse and backend == "serial" and result["evaluations"] != 1:
        raise RuntimeError("serial reuse did not evaluate exactly once")
    if reuse and backend != "serial" and not 1 <= result["evaluations"] <= N_WORKERS:
        raise RuntimeError("parallel reuse did not remain worker-local")
    return {"backend": backend, "reuse": reuse, "repetition": repetition, **result}


def summarize(rows):
    keys = ("wall_seconds", "cpu_seconds", "sampled_aggregate_rss_bytes",
            "sampled_peak_processes", "estimated_joules", "evaluations")
    return [{"backend": backend, "reuse": reuse,
             "runs": len(cohort), **{key: statistics.median(r[key] for r in cohort) for key in keys}}
            for backend in BACKENDS for reuse in (False, True)
            if (cohort := [r for r in rows if r["backend"] == backend and r["reuse"] == reuse])]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--runner-label", default="ubuntu-latest")
    cli.add_argument("--repetitions", type=int, default=3)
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
    if (facts.get("usable_cpus") or facts.get("cpus") or 0) < N_WORKERS or (
            facts.get("cpu_limit") is not None and facts["cpu_limit"] < N_WORKERS):
        raise RuntimeError("two usable CPUs are required for a parallel comparison")
    paths = [TEST, "uv.lock", "scripts/ci_checks.py", "scripts/c003_performance.py",
             "cycles/c003-outlets/units.jsonl", "nagoyaction/nagoyalib/parallel.py",
             "nagoyaction/scripts/localci_budget_probe.py", "nagoyaction/vendor/yourself.py",
             "nagoyaction/nagoyaction.py"]
    paths += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "cycles/c003-outlets").glob("propositions*.toml"))]
    metadata = {"kind": "context", "schema": "aoi-c003-performance/1",
                "source_sha": probe.ghi.checkout_sha(ROOT, timeout=60),
                "actions_identity": probe.ghi.actions_environment_identity(),
                "python": sys.version, "packages": {n: importlib.metadata.version(n)
                    for n in ("pytest", "pytest-xdist", "execnet", "polars")},
                "files_sha256": {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths},
                "cpu_facts": {k: facts[k] for k in ("cpus", "usable_cpus", "cpu_limit")},
                "workers": N_WORKERS, "repetitions": args.repetitions,
                "nagoya_api": "parallel_map(process)" if sys.version_info >= (3, 15) else "execute_dependencies",
                "rss_scope": "sampled concurrent sum of visible command+worker descendant RSS; shared pages counted per process; observer excluded",
                "sample_delay_seconds": SAMPLE_SECONDS,
                "energy_scope": "waited child CPU core-seconds; NagoyAction model, not measured power",
                "thread_limits": 1, "cases": list(CASES)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    arms = [(backend, reuse) for backend in BACKENDS for reuse in (False, True)]
    rows = []
    with args.output.open("x", encoding="utf-8") as out, tempfile.TemporaryDirectory(prefix="aoi-c003-perf-") as work:
        def emit(row):
            line = json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False)
            out.write(line + "\n")
            out.flush()
            print(line, flush=True)
        emit(metadata)
        for repetition in range(args.repetitions):
            # Rotate and reverse to reduce fixed warm/order bias; one run at a time.
            order = arms[repetition:] + arms[:repetition]
            if repetition % 2:
                order.reverse()
            for backend, reuse in order:
                row = trial(probe, Path(work), backend, reuse, repetition, facts, args.runner_label)
                if rows and (row["evaluation"], row["junit_cases"]) != (rows[0]["evaluation"], rows[0]["junit_cases"]):
                    raise RuntimeError("cross-arm evaluation or JUnit parity mismatch")
                rows.append(row)
                emit({"kind": "trial", **row})
        emit({"kind": "summary", "parity": True, "medians": summarize(rows)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
