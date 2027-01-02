"""Preserve the exact recorded, generated report bytes without retaining duplicate Markdown."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from aoi_paths import parse_toon

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "research/epsilon-generality"
SCRIPT = ROOT / "research/eps_generality.py"


def test_all_saved_epsilon_markdown_reports_match_historical_bytes(tmp_path):
    doc = parse_toon((DIR / "derived-reports.toon").read_bytes())
    assert doc["schema"] == "aoi-eps-derived-reports/1"
    assert doc["archive_commit"] == "272decf3f7d5604fc837423653681343ad6d5343"
    expected = sorted(p.relative_to(DIR).as_posix() for p in DIR.rglob("eps_generality.json"))
    assert len(expected) == 18 and [row["summary"] for row in doc["rows"]] == expected
    for pos, row in enumerate(doc["rows"]):
        source = DIR / row["summary"]
        raw = source.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row["summary_sha256"]
        assert not source.with_suffix(".md").exists()
        out = tmp_path / str(pos)
        subprocess.run([sys.executable, "-S", str(SCRIPT), "--render-saved-json", str(source),
                        "--outdir", str(out)], check=True)
        assert sorted(p.name for p in out.iterdir()) == ["eps_generality.md"]
        assert hashlib.sha256((out / "eps_generality.md").read_bytes()).hexdigest() == row["markdown_sha256"]
        assert source.read_bytes() == raw


def _assert_saved_render_refuses_invalid_or_mixed_requests_without_output(tmp_path, problem):
    raw = (DIR / "results/eps_generality.json").read_bytes()
    obj = json.loads(raw)
    source = tmp_path / "summary.json"
    flags = []
    if problem == "invalid-json":
        raw = b"{"
    elif problem == "failed-control":
        obj["control"]["pass"] = False
    elif problem == "unrepeated":
        obj["repeat_identical"] = False
    elif problem == "missing-field":
        obj.pop("sets")
    elif problem == "nonfinite":
        obj["unexpected"] = float("nan")
    elif problem == "compute-flags":
        flags = ["--random-eps", "1"]
    elif problem == "two-sources":
        flags = ["--csv", "unavailable.csv"]
    if problem != "invalid-json":
        raw = json.dumps(obj).encode()
    source.write_bytes(raw)
    out = tmp_path / "out"
    run = subprocess.run([sys.executable, "-S", str(SCRIPT), "--render-saved-json", str(source),
                          "--outdir", str(out), *flags], capture_output=True)
    assert run.returncode == 2 and not out.exists() and source.read_bytes() == raw


def test_saved_render_refuses_invalid_json(tmp_path):
    _assert_saved_render_refuses_invalid_or_mixed_requests_without_output(tmp_path, "invalid-json")


def test_saved_render_refuses_failed_control(tmp_path):
    _assert_saved_render_refuses_invalid_or_mixed_requests_without_output(tmp_path, "failed-control")


def test_saved_render_refuses_unrepeated(tmp_path):
    _assert_saved_render_refuses_invalid_or_mixed_requests_without_output(tmp_path, "unrepeated")


def test_saved_render_refuses_missing_field(tmp_path):
    _assert_saved_render_refuses_invalid_or_mixed_requests_without_output(tmp_path, "missing-field")


def test_saved_render_refuses_nonfinite(tmp_path):
    _assert_saved_render_refuses_invalid_or_mixed_requests_without_output(tmp_path, "nonfinite")


def test_saved_render_refuses_compute_flags(tmp_path):
    _assert_saved_render_refuses_invalid_or_mixed_requests_without_output(tmp_path, "compute-flags")


def test_saved_render_refuses_two_sources(tmp_path):
    _assert_saved_render_refuses_invalid_or_mixed_requests_without_output(tmp_path, "two-sources")
