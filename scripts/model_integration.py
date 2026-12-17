"""Run the pinned MAKIMONO CPU benchmark only when its integration changes."""
import argparse, json, math, os, subprocess, sys, time
from pathlib import Path


def model_scope(text):
    pin = [line for line in text.splitlines() if line.startswith("  AOI_LAB_SHA:")]
    job = text.partition("\n  model-integration:\n")[2].partition("\n  lab-integration:\n")[0]
    return pin, job


MATH_PATHS = (
    "scripts/math_model_benchmark.py", "scripts/math_buff.py", "scripts/buff_spell.py",
    "pythdragoras/pythlib/conditions.py", "sakanalytics/sakalib/metrics.py",
    "queryu/queryu.py", "queryu/vendor/cacherecycle.py",
)


def selected_models(common_changed, math_changed):
    if common_changed:
        return ["gguf", "mdeberta-xnli-onnx", "mdeberta-xnli-onnx-int8", "minilm-l6-xnli-onnx"]
    return ["gguf"] if math_changed else []


def scope():
    file = ".github/workflows/ci.yml"
    before = subprocess.check_output(["git", "show", "HEAD^:" + file], text=True)
    after = Path(file).read_text(encoding="utf-8")
    changed = model_scope(before) != model_scope(after) or bool(subprocess.check_output(
        ["git", "diff", "--name-only", "HEAD^", "HEAD", "--", "scripts/model_integration.py"]))
    changed |= bool(subprocess.check_output([
        "git", "diff", "-G", '"TALK": .*TalkCompress', "--name-only", "HEAD^", "HEAD", "--", "scripts/ci_checks.py"]))
    math_changed = bool(subprocess.check_output(
        ["git", "diff", "--name-only", "HEAD^", "HEAD", "--", *MATH_PATHS]))
    models = selected_models(changed, math_changed)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"model={str(bool(models)).lower()}", file=output)
        print("models=" + json.dumps(models), file=output)


def check_scores(rows, expected):
    if [row["id"] for row in rows] != expected:
        raise ValueError("missing or reordered ONNX result")
    for row in rows:
        if type(row["input_tokens"]) is not int or row["input_tokens"] <= 0:
            raise ValueError("missing tokenizer observation")
        for key in ("score", "p_entail_fwd", "p_entail_bwd"):
            value = row[key]
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError("invalid NLI probability")
        if row["score"] != min(row["p_entail_fwd"], row["p_entail_bwd"]):
            raise ValueError("directional score mismatch")


def onnx():
    sys.path.insert(0, str(Path(".test-deps/talk").resolve()))
    from talklib import ai_readability as air

    key = os.environ["MODEL"]
    if air.backend_of(key) != "nli-onnx":
        raise ValueError("expected an ONNX judge")
    directory = Path(os.environ["RUNNER_TEMP"]) / key
    directory.mkdir(exist_ok=True)
    start = time.monotonic()
    receipt = air.fetch(key, directory)
    ready = time.monotonic()
    if not receipt["sha256_verified"] or air.fetch(key, directory) != receipt:
        raise ValueError("model cache receipt mismatch")
    verified = time.monotonic()
    examples = {"same": "The train arrived.", "negated": "The train did not arrive."}
    pairs = [{"id": name, "gold_index": 1, "got_index": 1, "gold": examples["same"],
              "restored": text} for name, text in examples.items()]
    merged = {"run": os.environ["GITHUB_RUN_ID"], "restore": {"model": "fixture"}, "pairs": pairs}
    report = air.judge(merged, key, "", {}, model_dir=directory)
    end = time.monotonic()
    check_scores(report["scores"], list(examples))
    report.update(receipt=receipt, fetch_seconds=ready-start, cache_verify_seconds=verified-ready,
                  judge_wall_seconds=end-verified, talk_sha=os.environ["TALK_SHA"])
    Path("results/onnx.json").write_text(json.dumps(report) + "\n", encoding="utf-8")
    print(key, report["scores"], flush=True)


def measure():
    lab = Path(".test-deps/lab").resolve()
    sys.path.insert(0, str(lab))
    from makimonolib.compaction_gguf_benchmark import EXPECTED_IMAGE, _http_json, history, main, plan, score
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
        status = main(["--model-file", str(model), "--expected-sha256", DEFAULT_SHA256,
                       "--trials", "2", "--out", str(results / "paired.json")])
        if status:
            return status
        # Share the verified model, model context metadata and live server with the existing benchmark.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        import aoi
        from scripts.math_model_benchmark import run_matrix
        from nagoyaction import ci_energy_estimate

        paired = json.loads((results / "paired.json").read_text(encoding="utf-8"))
        report = run_matrix(lambda path, payload: _http_json("http://127.0.0.1:8080" + path, payload),
                            history, plan, score, ci_energy_estimate,
                            context_window=paired["context_window_tokens"], repeats=2)
        report.update(source=source, model=paired["model"], model_sha256=paired["model_sha256"],
                      server_image_digest=paired["server_image_digest"], server_build=paired["server_build"])
        (results / "math-buff-factorial.json").write_text(json.dumps(report, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(report["summaries"]), flush=True)
        return 0
    finally:
        subprocess.run(["docker", "rm", "-f", container], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = {"scope": scope, "measure": measure, "onnx": onnx}
    parser.add_argument("command", choices=commands)
    command = parser.parse_args().command
    if command == "scope":
        raise SystemExit(scope())
    sys.path.insert(0, str(Path("nagoyaction").resolve()))
    from nagoyaction import ci_energy_estimate

    Path("results").mkdir(exist_ok=True)
    started = time.monotonic()
    status = commands[command]()
    elapsed = time.monotonic() - started
    energy = ci_energy_estimate("ubuntu-24.04", wall_seconds=elapsed)
    energy.update(scope="model_command_including_preparation", wall_seconds=elapsed,
                  measured_joules=None, run=os.environ["GITHUB_RUN_ID"],
                  attempt=os.environ["GITHUB_RUN_ATTEMPT"], sha=os.environ["GITHUB_SHA"])
    Path("results/energy.json").write_text(json.dumps(energy) + "\n", encoding="utf-8")
    print(json.dumps(energy))
    raise SystemExit(status)
