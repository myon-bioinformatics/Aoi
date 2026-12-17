"""Run the pinned MAKIMONO CPU benchmark only when its integration changes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


def model_scope(text):
    pin = [line for line in text.splitlines() if line.startswith("  AOI_LAB_SHA:")]
    job = text.partition("\n  model-integration:\n")[2].partition("\n  lab-integration:\n")[0]
    return pin, job


def scope():
    file = ".github/workflows/ci.yml"
    before = subprocess.check_output(["git", "show", "HEAD^:" + file], text=True)
    after = Path(file).read_text(encoding="utf-8")
    changed = model_scope(before) != model_scope(after) or bool(subprocess.check_output(
        ["git", "diff", "--name-only", "HEAD^", "HEAD", "--", "scripts/model_integration.py"]))
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"model={str(changed).lower()}", file=output)


def measure():
    lab = Path(".test-deps/lab").resolve()
    sys.path.insert(0, str(lab))
    from makimonolib.compaction_gguf_benchmark import EXPECTED_IMAGE, main
    from scripts.fetch_tiny_cpu_gguf import DEFAULT_SHA256

    results = Path("results")
    results.mkdir(exist_ok=True)
    source = {key: os.environ[key] for key in
              ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "AOI_LAB_SHA")}
    (results / "source.json").write_text(json.dumps(source) + "\n", encoding="utf-8")
    model = Path(os.environ["RUNNER_TEMP"]) / "model.gguf"
    subprocess.run([sys.executable, "scripts/fetch_tiny_cpu_gguf.py", str(model)],
                   cwd=lab, check=True)
    (results / "model.provenance.json").write_bytes(model.with_suffix(".gguf.provenance.json").read_bytes())
    container = subprocess.check_output([
        "docker", "run", "-d", "-p", "127.0.0.1:8080:8080", "-v", f"{model}:/model.gguf:ro",
        EXPECTED_IMAGE, "-m", "/model.gguf", "--host", "0.0.0.0", "--port", "8080",
        "-c", "8192", "-np", "1", "-t", "2"], text=True).strip()
    try:
        subprocess.run(["curl", "-fsS", "--retry", "30", "--retry-delay", "2",
                        "--retry-all-errors", "--max-time", "3", "http://127.0.0.1:8080/health"],
                       check=True)
        return main(["--model-file", str(model), "--expected-sha256", DEFAULT_SHA256,
                     "--trials", "2", "--out", str(results / "paired.json")])
    finally:
        subprocess.run(["docker", "rm", "-f", container], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = {"scope": scope, "measure": measure}
    parser.add_argument("command", choices=commands)
    raise SystemExit(commands[parser.parse_args().command]())
