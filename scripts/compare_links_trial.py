"""One-shot Aoi link performance trial; this branch is not for merging."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

root = Path.cwd()
sha = os.environ["AOI_REVISION"]
assert subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == sha
keys = ("file", "target", "kind", "path", "status", "remote")

def run(path):
    start = time.monotonic()
    result = subprocess.run(
        [sys.executable, "-S", path, "linkcheck", "--root", str(root),
         "--remote", "myon-bioinformatics/Aoi", "--ref", sha, "--json"],
        cwd=root, capture_output=True, timeout=240, check=False, text=True,
    )
    elapsed = time.monotonic() - start
    report = json.loads(result.stdout)
    assert report["schema"] == "nagoyaction-linkcheck/1"
    assert result.returncode == 0 and report["exit"] == 0 and report["ok"] is True
    selected = report["results"]
    assert all(r.get("remote") != "unverified" for r in selected)
    relative = [r for r in selected if r.get("kind") == "relative" and r.get("path")]
    assert len(relative) >= 1
    return elapsed, len(relative), [tuple(r.get(k) for k in keys) for r in selected]

before, before_count, a = run("nagoyaction/nagoyaction.py")
after, after_count, b = run(".linkcheck-candidate/nagoyaction.py")
assert before_count == after_count and a == b, "link observations differ"
print(json.dumps({"aoi_sha": sha, "provider_candidate_sha": "50c40004b602ef6cf3f04294883dcf6430141cc0",
                  "input_links": len(a), "relative_links": after_count,
                  "before_seconds": round(before, 3), "after_seconds": round(after, 3),
                  "status_parity": True}))
