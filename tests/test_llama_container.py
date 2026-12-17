"""nagoyaction/nagoyalib/llama.py: consumer pins only; acquisition/verification
is MAKIMONO prepare_model_file (vendor/makimonolib/model_prepare.py, #138). No network."""
import hashlib, io

import pytest

from nagoyalib import llama

IMAGE = "ghcr.io/ggml-org/llama.cpp:server@sha256:" + "a" * 64


def load(tmp_path, monkeypatch):
    monkeypatch.setattr(llama, "MODEL", tmp_path / ".models/model.gguf")
    return llama


@pytest.mark.parametrize("image", ["", "ghcr.io/ggml-org/llama.cpp:server", "docker.io/other/llama.cpp@sha256:" + "a" * 64])
def test_image_must_be_the_official_digest_pinned_server(tmp_path, monkeypatch, image):
    llama = load(tmp_path, monkeypatch)
    monkeypatch.setenv("AOI_LLAMA_IMAGE", image)
    with pytest.raises(ValueError, match="digest"):
        llama.prepare()


@pytest.mark.parametrize("url,sha", [("http://example.invalid/m.gguf", "b" * 64), ("https://example.invalid/m.gguf", "xyz")])
def test_model_needs_https_and_sha256(tmp_path, monkeypatch, url, sha):
    llama = load(tmp_path, monkeypatch)
    monkeypatch.setenv("AOI_LLAMA_IMAGE", IMAGE)
    monkeypatch.setenv("AOI_LLAMA_MODEL_URL", url)
    monkeypatch.setenv("AOI_LLAMA_MODEL_SHA256", sha)
    with pytest.raises(ValueError, match="SHA-256"):
        llama.prepare()


def test_download_is_verified_before_it_replaces_the_model(tmp_path, monkeypatch):
    llama = load(tmp_path, monkeypatch)
    body = b"model-bytes"
    monkeypatch.setenv("AOI_LLAMA_IMAGE", IMAGE)
    monkeypatch.setenv("AOI_LLAMA_MODEL_URL", "https://example.invalid/m.gguf")
    monkeypatch.setenv("AOI_LLAMA_MODEL_SHA256", hashlib.sha256(b"other").hexdigest())
    provider, _ = llama.load_model_provider()
    monkeypatch.setattr(provider.urllib.request, "urlopen",
                        lambda request, timeout: io.BytesIO(body))
    with pytest.raises(ValueError, match="sha256 mismatch"):
        llama.prepare()
    assert not llama.MODEL.exists()
    assert list(llama.MODEL.parent.glob("*.part")) == []
    monkeypatch.setenv("AOI_LLAMA_MODEL_SHA256", hashlib.sha256(body).hexdigest())
    llama.prepare()
    assert llama.MODEL.read_bytes() == body
    assert '"model_sha256"' in (llama.MODEL.parent / "identity.json").read_text()
    # Cache hits are rechecked against the pin; corruption is rejected,
    # not silently replaced by a fresh download.
    llama.MODEL.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="sha256 mismatch"):
        llama.prepare()

def test_compose_uses_provider_health_without_launching(monkeypatch):
    _, runtime = llama.load_model_provider()
    calls = []
    def probe(client, path, *, timeout):
        calls.append((client.base_url, path, timeout))
        return {"status": "ok"}
    monkeypatch.setattr(runtime.LocalModelClient, "request", probe)
    llama.wait_ready()
    assert calls == [("http://127.0.0.1:8080", "/health", 3)]
