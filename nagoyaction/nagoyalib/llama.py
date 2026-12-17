"""NagoyAction hooks: model pins and loopback readiness.

Model acquisition/verification is MAKIMONO's canonical prepare_model_file
(vendor/makimonolib/model_prepare.py, CCCC verify_stream; NagoyAction #138 / MAKIMONO
#300). This module keeps only the consumer pins (digest-pinned image,
HTTPS URL, SHA-256, 4GiB cap) and the compose endpoint. MAKIMONO owns readiness polling.
Only administrator configuration supplies image/model locations, never comments.
"""
import argparse, json, os, re, urllib.parse
from pathlib import Path

from nagoyalib import load_model_provider

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / ".models/model.gguf"


def prepare():
    image = os.environ.get("AOI_LLAMA_IMAGE", "")
    expected = os.environ.get("AOI_LLAMA_MODEL_SHA256", "")
    url = os.environ.get("AOI_LLAMA_MODEL_URL", "")
    if not re.fullmatch(r"ghcr\.io/ggml-org/llama\.cpp(?::[a-zA-Z0-9_.-]+)?@sha256:[a-f0-9]{64}", image):
        raise ValueError("AOI_LLAMA_IMAGE は公式serverイメージをdigest固定してください")
    if not re.fullmatch(r"[a-f0-9]{64}", expected) or urllib.parse.urlsplit(url).scheme != "https":
        raise ValueError("モデルのHTTPS URLとSHA-256が必要")
    # Stage, verify (CCCC verify_stream), publish only verified bytes, and
    # recheck cache hits; a corrupt cache is rejected, not silently replaced.
    models, _ = load_model_provider()
    models.prepare_model_file(
        url, MODEL, sha256=expected, max_bytes=4 * 1024**3, timeout=60, retries=1)
    (MODEL.parent / "identity.json").write_text(json.dumps({"image": image, "model_sha256": expected}) + "\n")


def wait_ready():
    _, runtime = load_model_provider()
    runtime.LocalModelClient("http://127.0.0.1:8080").wait_ready(timeout=180)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=("prepare", "wait"))
    args = ap.parse_args(argv)
    (prepare if args.action == "prepare" else wait_ready)()


if __name__ == "__main__":
    main()
