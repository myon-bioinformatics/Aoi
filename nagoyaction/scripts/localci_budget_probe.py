"""Bounded Linux CI evidence for identical linkcheck shards; no performance gate."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(ROOT))
from nagoyaction import CI_ENERGY_RUNNER_VCPUS, ci_energy_estimate
from nagoyalib import load_cli_args

yourself = load_cli_args().load_vendored("nagoyaction_ci_yourself", ROOT / "vendor/yourself.py")

SEED = 7
ROUNDS = 4
LIMIT_MIB = 128
SAMPLE_SECONDS = 0.02
WORKERS = (1, 2, 2, 1, 1, 2)


def rss_total(rows, assigned):
    roots = set(assigned)
    if not rows or not roots.intersection(rows):
        return None
    selected = roots.intersection(rows)
    while True:
        extra = {pid for pid, (parent, _) in rows.items() if parent in selected} - selected
        if not extra:
            return sum(rows[pid][1] for pid in selected)
        selected.update(extra)


def measured_vcpus(facts):
    """Usable CPUs (scheduler affinity), else the CPU count, of the executing runner, or None."""
    count = facts["usable_cpus"] or facts["cpus"]
    return count if type(count) is int and count >= 1 else None


def junit_cases(xml):
    return [[case.attrib["classname"], case.attrib["name"],
             next((tag for tag in ("failure", "error", "skipped") if case.find(tag) is not None), "pass")]
            for case in ET.parse(xml).iter("testcase")]


def unsharded_oracle(prefix, env, work):
    xml = work / "unsharded.xml"
    with (work / "unsharded.log").open("w") as stream:
        proc = subprocess.run([*prefix, f"--junitxml={xml}", "tests/test_linkcheck.py"],
                              env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=40, check=False)
    if proc.returncode:
        raise RuntimeError(f"unsharded linkcheck failed ({proc.returncode}): "
                           f"{(work / 'unsharded.log').read_text()[-1500:]}")
    return junit_cases(xml)


def sample_run(prefix, env, work, workers):
    def start(round_id):
        xml = work / f"{round_id}.xml"
        log = work / f"{round_id}.log"
        with log.open("w") as stream:
            command = [*prefix, "-p", "nagoyaction", "--localci-repeat", str(ROUNDS),
                       "--localci-round", str(round_id), "--localci-seed", str(SEED),
                       f"--junitxml={xml}", "tests/test_linkcheck.py"]
            process = subprocess.Popen(command, env=env, stdout=stream, stderr=subprocess.STDOUT)
        return process, xml, log

    clock = time.monotonic()
    cpu = yourself.process_usage(scope="waited_children")["cpu"]
    if not cpu["measured"]:
        raise RuntimeError(f"child CPU start unobserved: {cpu['reason']}")
    active = {}
    next_round = 1
    reports = {}
    aggregate = None
    per_worker = {}
    observations = {"samples": 0, "complete_samples": 0, "incomplete_reasons": {}, "errors": {}}
    try:
        while active or next_round <= ROUNDS:
            while len(active) < workers and next_round <= ROUNDS:
                active[next_round] = start(next_round)
                next_round += 1
            snapshot = yourself.process_rss_snapshot()
            observations["samples"] += 1
            observations["complete_samples"] += int(snapshot["complete"])
            if not snapshot["complete"]:
                reason = snapshot["reason"]
                observations["incomplete_reasons"][reason] = observations["incomplete_reasons"].get(reason, 0) + 1
            for reason, count in snapshot["errors"].items():
                observations["errors"][reason] = observations["errors"].get(reason, 0) + count
            rows = {row["pid"]: (row["ppid"], row["resident_rss_bytes"])
                    for row in snapshot["rows"]} if snapshot["complete"] else {}
            combined = rss_total(rows, [job[0].pid for job in active.values()])
            if combined is not None:
                aggregate = max(aggregate or 0, combined)
            for index, (child, xml, log) in list(active.items()):
                sampled = rss_total(rows, [child.pid])
                if sampled is not None:
                    per_worker[index] = max(per_worker.get(index, 0), sampled)
                if (code := child.poll()) is None:
                    continue
                if code:
                    raise RuntimeError(f"shard {index} failed ({code}): {log.read_text()[-1500:]}")
                reports[index] = junit_cases(xml)
                del active[index]
            if time.monotonic() - clock > 40:
                raise TimeoutError("linkcheck comparison exceeded 40 seconds")
            if active:
                time.sleep(SAMPLE_SECONDS)
    finally:
        for child, _, _ in active.values():
            if child.poll() is None:
                child.kill()
            child.wait()
    elapsed = time.monotonic() - clock
    end = yourself.process_usage(scope="waited_children")["cpu"]
    if not end["measured"]:
        raise RuntimeError(f"child CPU end unobserved: {end['reason']}")
    child_cpu_seconds = end["cpu_seconds"] - cpu["cpu_seconds"]
    if child_cpu_seconds < 0:
        raise RuntimeError("child CPU counter decreased")
    counts = collections.Counter(state for cases in reports.values() for _, _, state in cases)
    return {"workers": workers, "wall_seconds": elapsed,
            "child_cpu_seconds": child_cpu_seconds,
            "checks_per_second": sum(counts.values()) / elapsed,
            "sampled_aggregate_rss_bytes": aggregate,
            "sampled_worker_tree_rss_bytes": per_worker, "rss_observations": observations,
            "shards": reports, "outcomes": dict(counts)}


def memory_probe(env):
    child = subprocess.run(
        [sys.executable, "-S", "-c",
         "import resource,sys; n=int(sys.argv[1]); resource.setrlimit(resource.RLIMIT_AS,(n,n)); "
         "\ntry: bytearray(2*n)\nexcept MemoryError: sys.exit(17)\nsys.exit(1)", str(LIMIT_MIB * 2**20)],
        env=env, capture_output=True, check=False, timeout=5,
    )
    return {"limit_mib": LIMIT_MIB, "limit_kind": "one child RLIMIT_AS, virtual address space",
            "memory_error_observed": child.returncode == 17, "exit_code": child.returncode}


def energy_context():
    """Record identity and observed conditions, without guessing absent runner facts."""
    return {"run_identity": {"repository": os.environ.get("GITHUB_REPOSITORY"),
                             "run_id": os.environ.get("GITHUB_RUN_ID"),
                             "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
                             "event": os.environ.get("GITHUB_EVENT_NAME"),
                             "job": os.environ.get("GITHUB_JOB")},
            "measurement_context": {"scope": "localci-budget/linkcheck-child-cpu/1",
                                    "probe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                                    "test_source_sha256": hashlib.sha256((ROOT / "tests/test_linkcheck.py").read_bytes()).hexdigest(),
                                    "dependency_lock_sha256": hashlib.sha256((ROOT / "uv.lock").read_bytes()).hexdigest(),
                                    "runner_provider_sha256": hashlib.sha256((ROOT / "vendor/yourself.py").read_bytes()).hexdigest(),
                                    "runner_os": os.environ.get("RUNNER_OS"),
                                    "runner_arch": os.environ.get("RUNNER_ARCH"),
                                    "image_os": os.environ.get("ImageOS"),
                                    "image_version": os.environ.get("ImageVersion"),
                                    "python_version": sys.version}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runner-label", required=True, choices=sorted(CI_ENERGY_RUNNER_VCPUS),
                        help="runs-on label of this job; prices each run's CPU time in estimated joules")
    args = parser.parse_args()
    facts = yourself.resource_facts()
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    env.pop("PYTEST_ADDOPTS", None)
    env["PYTHONPATH"] = str(Path.cwd())
    prefix = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    preparation = os.environ.get("LOCALCI_PROBE_PREP_SECONDS")
    result = {"seed": SEED, "rounds": ROUNDS,
              "dependency_sync_seconds": int(preparation) if preparation else None,
              "preparation": "excluded from runs; Actions sync elapsed does not distinguish cold/warm",
              "rss_scope": "sampled Linux worker trees, sums RSS including shared pages; not a cgroup high-water mark",
              "sample_delay_seconds": SAMPLE_SECONDS, "runs": [], "acceptance": False,
              "github_event_sha": os.environ.get("GITHUB_SHA"), **energy_context()}
    try:
        with tempfile.TemporaryDirectory(prefix="localci-comparison-") as tmp:
            work = Path(tmp)
            result["unsharded_oracle"] = unsharded_oracle(prefix, env, work)
            for workers in WORKERS:
                result["runs"].append(sample_run(prefix, env, work, workers))
        result["memory_budget"] = memory_probe(env)
        first = result["runs"][0]
        identities = [tuple(case[:2]) for cases in first["shards"].values() for case in cases]
        oracle = result["unsharded_oracle"]
        oracle_identities = [tuple(case[:2]) for case in oracle]
        total = len(oracle_identities)
        result["baseline_check_count"] = total
        result["unsharded_parity"] = (total > 0 and total == len(set(oracle_identities))
                                      and all(case[2] == "pass" for case in oracle)
                                      and collections.Counter(identities) == collections.Counter(oracle_identities))
        result["rss_available_in_all_runs"] = all(run["sampled_aggregate_rss_bytes"] is not None for run in result["runs"])
        result["acceptance"] = (result["unsharded_parity"]
                                and all(set(run["shards"]) == set(range(1, ROUNDS + 1))
                                        and run["shards"] == first["shards"]
                                        and run["outcomes"] == {"pass": total}
                                        for run in result["runs"])
                                and result["rss_available_in_all_runs"]
                                and result["memory_budget"]["memory_error_observed"])
    except (OSError, RuntimeError, subprocess.SubprocessError, ET.ParseError) as exc:
        result["error"] = str(exc)
    cpu_facts = {key: facts[key] for key in ("cpus", "usable_cpus", "cpu_limit")}
    result["runner_cpu_facts"] = cpu_facts
    for run in result["runs"]:
        run.update(ci_energy_estimate(args.runner_label, cpu_seconds=run["child_cpu_seconds"],
                                      measured_vcpus=measured_vcpus(cpu_facts)))
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"checks": result.get("baseline_check_count"), "runs": len(result["runs"]),
                      "unsharded_parity": result.get("unsharded_parity"),
                      "rss_available": result.get("rss_available_in_all_runs"),
                      "memory_limit_observed": result.get("memory_budget", {}).get("memory_error_observed"),
                      "acceptance": result["acceptance"]}))
    return 0 if result["acceptance"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
