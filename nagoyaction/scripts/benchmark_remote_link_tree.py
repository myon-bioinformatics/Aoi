"""Paired cold benchmark on exact Aoi run 47048235235 input."""
import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

TARGET = "f643c5cf9ed36c1152d35032554f243ceca2d52a"
REPO = "myon-bioinformatics/Aoi"


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measure(script, root):
    script = script.resolve()
    start = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-S", str(script), "linkcheck", "--root", str(root),
         "--remote", REPO, "--ref", TARGET, "--format", "json"],
        cwd=root, capture_output=True, text=True, check=False)
    elapsed = time.perf_counter() - start
    if proc.returncode != 0:
        raise RuntimeError(f"linkcheck failed: {proc.returncode}")
    report = json.loads(proc.stdout)
    if report["schema"] != "nagoyaction-linkcheck/1":
        raise ValueError("unexpected report schema")
    if any(report["counts"][k] for k in ("broken", "unverified", "remote_unverified")):
        raise ValueError("cannot compare incomplete or broken observations")
    rows = sorted(json.dumps([r.get(k) for k in ("file", "target", "path", "kind", "status", "remote")],
                             ensure_ascii=False) for r in report["results"])
    lock = script.parent / "vendor.lock.json"
    return {"elapsed_seconds": elapsed, "script_sha256": digest(script),
            "vendor_lock_sha256": digest(lock) if lock.is_file() else None,
            "counts": report["counts"],
            "result_sha256": hashlib.sha256(json.dumps(rows).encode()).hexdigest()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--repeats", type=int, default=3)
    args = p.parse_args()
    root = args.root.resolve()
    if args.repeats < 1 or git(root, "rev-parse", "HEAD") != TARGET or git(root, "status", "--porcelain", "--untracked-files=no"):
        p.error("require clean exact input commit and positive repetitions")
    samples = []
    for i in range(args.repeats):
        order = [("baseline", args.baseline), ("candidate", args.candidate)]
        if i % 2:
            order.reverse()
        samples.extend({"round": i + 1, "variant": name, **measure(script, root)}
                       for name, script in order)
    if len({row["result_sha256"] for row in samples}) != 1:
        raise ValueError("per-link verification results differ")
    print(json.dumps({"baseline_run": 47048235235, "historical_seconds": 163,
                      "target_commit": TARGET, "cache": "cold", "python": sys.version,
                      "platform": platform.platform(),
                      "gh_version": subprocess.check_output(["gh", "--version"], text=True).splitlines()[0],
                      "runner_os": os.environ.get("RUNNER_OS"), "image_os": os.environ.get("ImageOS"),
                      "image_version": os.environ.get("ImageVersion"), "samples": samples},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
