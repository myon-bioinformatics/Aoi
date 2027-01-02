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


def test_native_saved_summaries_match_all_still_tracked_historical_originals(tmp_path):
    from aoi_paths import load_cli_args
    codec = load_cli_args().load_vendored("aoi_json_structure", ROOT / "vendor/json_structure.py")
    archive = DIR / "saved-summaries.toon"
    raw = archive.read_bytes()
    doc = codec.parse_toon(raw)
    previous = parse_toon((DIR / "derived-reports.toon").read_bytes())
    assert doc["history_commit"] == previous["archive_commit"]
    assert len(doc["records"]) == len(previous["rows"]) == 18
    for i, (record, old) in enumerate(zip(doc["records"], previous["rows"])):
        assert record["path"] == "research/epsilon-generality/" + old["summary"]
        source = ROOT / record["path"]
        original = source.read_bytes()
        assert len(original) == record["bytes"]
        assert record["projection"]["source_sha256"] == old["summary_sha256"]
        assert record["markdown_sha256"] == old["markdown_sha256"]
        assert codec.verify_projected_json(record["projection"], original)
        out = tmp_path / str(i)
        subprocess.run([sys.executable, "-S", str(SCRIPT), "--render-saved-toon", str(archive),
                        "--member", record["id"], "--outdir", str(out)], check=True)
        assert sorted(p.name for p in out.iterdir()) == ["eps_generality.md"]
        assert hashlib.sha256((out / "eps_generality.md").read_bytes()).hexdigest() == old["markdown_sha256"]
        assert source.read_bytes() == original and archive.read_bytes() == raw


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


def test_native_archive_invalid_members_and_tampering_never_write_output(tmp_path):
    from copy import deepcopy
    from aoi_paths import load_cli_args
    codec = load_cli_args().load_vendored("aoi_json_structure", ROOT / "vendor/json_structure.py")
    raw = (DIR / "saved-summaries.toon").read_bytes()
    doc = codec.parse_toon(raw)
    member = doc["records"][0]["id"]
    mutations = (
        ("schema", lambda d: d.update(schema="other")),
        ("format", lambda d: d.update(format="other")),
        ("history", lambda d: d.update(history_commit="f" * 40)),
        ("duplicate", lambda d: d["records"].__setitem__(1, deepcopy(d["records"][0]))),
        ("order", lambda d: d["records"].reverse()),
        ("missing", lambda d: d["records"].pop()),
        ("path", lambda d: d["records"][0].update(path="../escape.json")),
        ("bytes", lambda d: d["records"][0].update(bytes=d["records"][0]["bytes"] + 1)),
        ("markdown-digest", lambda d: d["records"][0].update(markdown_sha256="f" * 64)),
        ("markdown-type", lambda d: d["records"][0].update(markdown_sha256=123)),
        ("source-digest", lambda d: d["records"][0]["projection"].update(source_sha256="f" * 64)),
    )
    cases = []
    for label, mutate in mutations:
        changed = deepcopy(doc)
        mutate(changed)
        cases.append((label, codec.dump_toon(changed).encode(), member, []))
    cases.extend((
        ("unknown-member", raw, "../escape", []),
        ("missing-member", raw, None, []),
        ("mixed-compute", raw, member, ["--random-eps", "1"]),
        ("oversize", b" " * ((2 << 20) + 1), member, []),
        ("malformed", b"not: [", member, []),
    ))
    for label, data, ident, flags in cases:
        archive = tmp_path / (label + ".toon")
        archive.write_bytes(data)
        out = tmp_path / (label + "-out")
        command = [sys.executable, "-S", str(SCRIPT), "--render-saved-toon", str(archive),
                   "--outdir", str(out)]
        if ident is not None:
            command += ["--member", ident]
        result = subprocess.run(command + flags, capture_output=True)
        assert result.returncode == 2 and not out.exists() and archive.read_bytes() == data, label
