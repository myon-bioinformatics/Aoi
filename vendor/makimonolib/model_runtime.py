"""Canonical local model runtime: verify, launch, health-check, reap.

MAKIMONO is the provider for GGUF/ONNX consumers (issue #300): byte
integrity lives in :mod:`makimonolib.model_prepare` (CCCC ``verify_stream``)
and the owned llama.cpp server lifecycle lives here. Consumers pass their
pinned model/runtime/settings as arguments and keep model selection,
prompts and quality metrics on their side; they do not reimplement
startup, health checks or process cleanup.

LocalModelClient can also be vendored as model_runtime.py alone.
For owned_model_server, distribute the real makimonolib package initializer
and the same-named model_runtime.py, model_prepare.py and _cacherecycle.py
siblings. Import the modules as package members; do not rename the runtime
to __init__.py or construct a synthetic package. CCCC remains the verifier.
Stdlib only. The server is bound to 127.0.0.1, only the owned process is
terminated, and server bodies/logs are never persisted in errors.
"""
from __future__ import annotations

import json
import math
import os
import re
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

MAX_RESPONSE_BYTES = 256 * 1024
_ENDPOINTS = {"/health", "/props", "/v1/chat/completions"}


class ModelRuntimeError(RuntimeError):
    """The pinned local model/runtime could not be verified or served."""


def runtime_version_matches(output: str, runtime: dict[str, Any]) -> bool:
    """Check one version line against the recorded build and full revision.

    Current upstream prints a semantic version plus build/commit; historical
    receipts print the build directly. The semantic label is syntax, not an
    alternative identity: both forms must match the exact recorded build and
    every reported commit character, not merely its first seven characters.
    """
    if not isinstance(output, str) or not 0 < len(output) <= 4096 or not isinstance(runtime, dict):
        return False
    expected_build = runtime.get("version")
    revision = runtime.get("revision")
    if (not isinstance(expected_build, str) or re.fullmatch(r"b?[0-9]+", expected_build) is None
            or not isinstance(revision, str) or re.fullmatch(r"[0-9a-f]{40}", revision) is None):
        return False
    lines = [line.strip() for line in output.splitlines() if line.lstrip().startswith("version:")]
    if len(lines) != 1:
        return False
    # The pinned v0.7.0 server prints "version: 0.7.0 (build 11669, commit 620d2225c)".
    match = re.fullmatch(
        r"version:[ \t]+[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z][0-9A-Za-z.-]*)?"
        r"(?:\+[0-9A-Za-z][0-9A-Za-z.-]*)?[ \t]+\(build ([0-9]+), commit ([0-9a-f]{7,40})\)", lines[0])
    return match is not None and match.group(1) == expected_build.removeprefix("b") and revision.startswith(match.group(2))


def verify_model_runtime(binary: Path, runtime: dict[str, Any]) -> dict[str, Any]:
    """Check ``--version`` against the pinned runtime and hash the executable."""
    try:
        result = subprocess.run([str(binary), "--version"], capture_output=True, timeout=15, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        # This command has only --version: no model, source, evidence or prompt
        # argument has been sent. Expose a bounded stderr diagnostic here, never
        # server responses/logs from the later inference process.
        if isinstance(exc, subprocess.CalledProcessError):
            detail = f"exit code {exc.returncode}"
        elif isinstance(exc, subprocess.TimeoutExpired):
            detail = "15-second timeout"
        else:
            detail = f"OS error {getattr(exc, 'errno', None)}"  # no exception filename
        stderr = getattr(exc, "stderr", None)
        if isinstance(stderr, bytes):
            stderr = stderr[-8192:].decode("utf-8", errors="replace")
        if isinstance(stderr, str):
            tail = stderr[-2048:]
            tail = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", tail)
            tail = " ".join("".join(char for char in tail if char.isprintable() or char in "\n\t").split())
            if tail:
                detail += f"; pre-inference --version stderr tail: {tail}"
        raise ModelRuntimeError(f"Cannot inspect llama-server --version ({detail}).") from exc
    version = (result.stdout + result.stderr).decode("utf-8", errors="replace")
    if not runtime_version_matches(version, runtime):
        raise ModelRuntimeError("llama-server version/revision does not match the pinned runtime.")
    with binary.open("rb") as handle:
        import hashlib
        binary_sha256 = hashlib.file_digest(handle, "sha256").hexdigest()
    return {"version_output": version.strip(), "binary_sha256": binary_sha256,
            "verification": "Owned local process; version/revision checked and executable bytes hashed. The version string alone is not producer authentication."}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    error_type = ModelRuntimeError

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise self.error_type("Local model endpoint attempted a redirect; refusing to transmit evidence.")


class LocalModelClient:
    """Only direct 127.0.0.1 HTTP; no proxies, redirects, remote APIs or keys."""

    error_type = ModelRuntimeError

    def __init__(self, base_url: str):
        try:
            parsed = urllib.parse.urlsplit(base_url)
            port = parsed.port
        except ValueError as exc:
            raise self.error_type("Generation requires a valid loopback port.") from exc
        if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not port
                or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment):
            raise self.error_type("Generation requires a direct http://127.0.0.1:PORT endpoint.")
        self.base_url = base_url
        redirect = _NoRedirect()
        redirect.error_type = self.error_type
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), redirect)

    def wait_ready(self, *, timeout: float, process: subprocess.Popen | None = None) -> None:
        """Wait for a healthy loopback server without taking ownership of it."""
        if type(timeout) not in (float, int) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("A positive finite startup timeout is required.")
        deadline = time.monotonic() + timeout
        while (remaining := deadline - time.monotonic()) > 0:
            if process is not None and process.poll() is not None:
                raise self.error_type("Owned llama-server exited before it became ready.")
            try:
                healthy = self.request("/health", timeout=min(3, remaining)).get("status") == "ok"
            except self.error_type:
                healthy = False
            if healthy and time.monotonic() < deadline:
                if process is not None and process.poll() is not None:
                    raise self.error_type("Owned llama-server exited before it became ready.")
                return
            time.sleep(max(0, min(0.25, deadline - time.monotonic())))
        raise self.error_type(f"Local llama-server exceeded the {timeout:g}-second startup deadline.")

    def request(self, path: str, body: dict[str, Any] | None = None, *,
                timeout: float | None = None) -> dict[str, Any]:
        if path not in _ENDPOINTS:
            raise self.error_type("Unexpected local model endpoint.")
        raw = (json.dumps(body, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")
               if body is not None else None)
        req = urllib.request.Request(self.base_url + path, data=raw, headers={"Content-Type": "application/json"})
        try:
            limit = 120 if body is not None else 3
            with self.opener.open(req, timeout=limit if timeout is None else min(limit, timeout)) as response:
                raw_response = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw_response) > MAX_RESPONSE_BYTES:
                raise self.error_type("Local model response exceeds the 256-KiB limit.")
            value = json.loads(raw_response)
        except (OSError, ValueError) as exc:
            # Do not persist server bodies or exception URLs that might echo input.
            raise self.error_type("Local model HTTP request failed or returned invalid JSON.") from exc
        if not isinstance(value, dict):
            raise self.error_type("Local model response must be a JSON object.")
        return value


@contextmanager
def owned_model_server(binary: Path, model_path: Path, *, model_sha256: str,
                       model_size: int | None = None, runtime: dict[str, Any],
                       alias: str, server: dict[str, Any],
                       expected_top_k: int | None = None,
                       startup_timeout: float = 180,
                       client_type: type[LocalModelClient] = LocalModelClient,
                       ) -> Iterator[tuple[LocalModelClient, dict[str, Any]]]:
    """Verify pinned artifacts, launch one bounded CPU server, always reap it.

    ``server`` carries context_size/parallel/threads/batch_size/gpu_layers.
    The model bytes are rechecked against the pin before launch; only the
    process started here is terminated, and its exit is awaited.
    """
    from .model_prepare import IntegrityError, verify_model_file

    binary, model_path = binary.resolve(), model_path.resolve()
    if not model_path.is_file():
        raise ModelRuntimeError("Model size does not match the pinned model file.")
    try:
        verify_model_file(model_path, sha256=model_sha256, size=model_size)
    except IntegrityError as exc:
        field = "size" if "size" in str(exc) else "SHA-256"
        raise ModelRuntimeError(f"Model {field} does not match the pinned model file.") from exc
    runtime_observed = verify_model_runtime(binary, runtime)
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    client = client_type(f"http://127.0.0.1:{port}")
    command = [str(binary), "--model", str(model_path), "--alias", alias,
               "--host", "127.0.0.1", "--port", str(port),
               "--ctx-size", str(server["context_size"]), "--parallel", str(server["parallel"]),
               "--threads", str(server["threads"]), "--threads-batch", str(server["threads"]),
               "--batch-size", str(server["batch_size"]), "--ubatch-size", str(server["batch_size"]),
               "--n-gpu-layers", str(server["gpu_layers"])]
    # Do not let launcher environment variables silently replace the recipe.
    environment = {key: value for key, value in os.environ.items() if not key.startswith("LLAMA_ARG_")}
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, env=environment)
    try:
        client.wait_ready(timeout=startup_timeout, process=process)
        props = client.request("/props")
        params = props.get("default_generation_settings", {}).get("params", {})
        if props.get("model_path") != str(model_path):
            raise ModelRuntimeError("Local server model path does not match the verified launch.")
        if expected_top_k is not None:
            if type(params.get("top_k")) is not int or params["top_k"] != expected_top_k:
                raise ModelRuntimeError("Local server default top_k does not match the verified launch.")
            runtime_observed["observed_default_top_k"] = params["top_k"]
        if process.poll() is not None:
            raise ModelRuntimeError("Owned llama-server exited before generation.")
        yield client, runtime_observed
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)


def start_detached_model(command: list[str], log: Path, *, container: bool = False):
    """Start a Linux worker or detached Docker model across trusted CI steps.

    The exclusive receipt belongs to this log. Bind it to the worker environment
    or immutable container ID and label, never just a reusable PID or name.
    """
    import secrets

    log.parent.mkdir(parents=True, exist_ok=True)
    receipt = log.with_name("." + log.name + ".owner")
    token = secrets.token_hex(32)
    if container:
        if command[:3] != ["docker", "run", "--detach"]:
            raise ValueError("expected detached Docker command")
    elif not hasattr(os, "pidfd_open") or not Path("/proc/self/environ").exists():
        raise ModelRuntimeError("detached process ownership requires Linux pidfd and procfs")
    with receipt.open("x", encoding="ascii") as stream:
        proc = cid = None
        try:
            if container:
                result = subprocess.run([*command[:3], "--label", f"makimono.owner={token}", *command[3:]],
                                        check=True, stdout=subprocess.PIPE, text=True)
                value = result.stdout.strip()
                if not re.fullmatch("[0-9a-f]{64}", value):
                    raise ModelRuntimeError("missing Docker container ID")
                cid = value
            else:
                with log.open("wb") as output:
                    proc = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT,
                                            env={**os.environ, "MAKIMONO_OWNER": token}, start_new_session=True)
            stream.write(f"{token} {cid if container else proc.pid}")
            stream.flush()
            return proc
        except BaseException:
            if proc is not None:
                proc.kill()
                proc.wait()
            if cid:
                subprocess.run(["docker", "rm", "-f", cid], check=True)
            receipt.unlink(missing_ok=True)
            raise


def stop_detached_model(log: Path, *, inspection: Path | None = None) -> str:
    """Idempotent cleanup. Retain the receipt if ownership or removal fails."""
    import select
    import signal

    receipt = log.with_name("." + log.name + ".owner")
    try:
        record = receipt.read_text(encoding="ascii")
    except FileNotFoundError:
        return "absent"
    match = re.fullmatch(r"([0-9a-f]{64}) ([0-9a-f]{64}|[1-9][0-9]{0,9})", record)
    if not match:
        raise ModelRuntimeError("invalid model owner receipt")
    token, target = match.groups()
    if len(target) == 64:
        owner = subprocess.run(["docker", "inspect", "--type", "container", "--format",
                                '{{index .Config.Labels "makimono.owner"}}', target],
                               stdout=subprocess.PIPE, text=True, check=True)
        if owner.stdout.strip() != token:
            raise ModelRuntimeError("container ownership mismatch")
        try:
            if inspection is not None:
                with inspection.open("wb") as output:
                    subprocess.run(["docker", "inspect", target], stdout=output, stderr=subprocess.STDOUT)
            with log.open("wb") as output:
                subprocess.run(["docker", "logs", target], stdout=output, stderr=subprocess.STDOUT, check=True)
        finally:
            subprocess.run(["docker", "rm", "-f", target], check=True)
            receipt.unlink()
        return "container"
    try:
        fd = os.pidfd_open(int(target))
    except ProcessLookupError:
        receipt.unlink()
        return "absent"
    try:
        poll = select.poll()
        poll.register(fd, select.POLLIN)
        if not poll.poll(0):
            env = Path(f"/proc/{target}/environ").read_bytes().split(b"\0")
            if f"MAKIMONO_OWNER={token}".encode() not in env:
                raise ModelRuntimeError("process ownership mismatch")
            signal.pidfd_send_signal(fd, signal.SIGTERM)
            if not poll.poll(5000):
                signal.pidfd_send_signal(fd, signal.SIGKILL)
                if not poll.poll(5000):
                    raise ModelRuntimeError("owned process did not exit")
    except (ProcessLookupError, FileNotFoundError):
        if not poll.poll(0):
            raise
    finally:
        os.close(fd)
    receipt.unlink()
    return "process"
