"""Static script-element observation. Counts only; no unused-script verdict."""
import json
import subprocess
import sys
from pathlib import Path

import blueprobe

ROOT = Path(__file__).resolve().parents[1]
HTML = """<!doctype html>
<script src="app.js"></script>
<script src="app.js" defer></script>
<script nomodule src="legacy.js"></script>
<script type="application/ld+json">{"@type":"WebPage"}</script>
<script>window.ready = 1;</script>
"""


def test_scripts_observe_counts_inline_bytes_and_duplicate_src():
    report = blueprobe.scripts.observe(HTML)
    assert report["schema"] == "blueprobe-dom-scripts/1"
    assert report["scripts"] == 5
    assert report["external"] == 3
    assert report["inline"] == 2
    assert report["inline_bytes"] == len('{"@type":"WebPage"}'.encode()) + len("window.ready = 1;".encode())
    assert report["duplicate_src_extra"] == 1
    assert report["duplicates"] == [{"src": "app.js", "count": 2, "extra": 1, "indexes": [0, 1]}]
    assert report["records"][1]["defer"] is True
    assert report["records"][2]["nomodule"] is True
    assert report["records"][3]["type"] == "application/ld+json"
    assert report["records"][4]["inline"] is True
    assert "unused" not in report


def test_scripts_observe_empty_and_rejects_bad_limits():
    empty = blueprobe.scripts.observe("<p>no script</p>")
    assert empty["status"] == "empty" and empty["scripts"] == 0
    try:
        blueprobe.scripts.observe(HTML, max_records=0)
    except ValueError:
        pass
    else:
        raise AssertionError("max_records 0 must fail")


def test_scripts_cli_json(tmp_path):
    page = tmp_path / "page.html"
    page.write_text(HTML, encoding="utf-8")
    ran = subprocess.run(
        [sys.executable, "-S", str(ROOT / "blueprobe.py"), "scripts", str(page), "--format", "json"],
        check=False, capture_output=True, text=True,
    )
    assert ran.returncode == 0, ran.stderr
    report = json.loads(ran.stdout)
    assert report["duplicate_src_extra"] == 1


def test_scripts_cli_capture_relocation_and_stale_digest(tmp_path):
    import hashlib

    html = HTML + '<script>const label = "日本語";</script>'
    digest = hashlib.sha256(html.encode("utf-8")).hexdigest()
    capture = {"schema": "btk-browser-dom/1", "source_kind": "dom",
               "url": "https://example.invalid/page", "html": html,
               "html_sha256": digest}
    plain = tmp_path / "baseline.html"
    plain.write_text(html, encoding="utf-8")
    moved = tmp_path / "移設"
    moved.mkdir()
    path = moved / "renamed.json"

    def run(target, cwd):
        return subprocess.run(
            [sys.executable, "-S", str(ROOT / "blueprobe.py"), "scripts",
             str(target), "--format", "json"],
            cwd=cwd, check=False, capture_output=True, text=True,
        )

    baseline = run(plain.name, tmp_path)
    assert baseline.returncode == 0, baseline.stderr
    expected = json.loads(baseline.stdout)
    assert expected["source_sha256"] == digest
    assert expected["scripts"] == 6
    assert expected["inline_bytes"] == (
        len('{"@type":"WebPage"}'.encode()) + len("window.ready = 1;".encode())
        + len('const label = "日本語";'.encode("utf-8"))
    )

    path.write_text(json.dumps(capture, ensure_ascii=False), encoding="utf-8")
    observed = run(path.name, moved)
    assert observed.returncode == 0, observed.stderr
    assert json.loads(observed.stdout) == expected

    # Removing a script is valid HTML, but not the recorded browser DOM.
    removed = html.replace('<script src="app.js"></script>\n', "", 1)
    assert removed != html
    for changed in ({**capture, "html": removed},
                    {key: value for key, value in capture.items() if key != "html_sha256"}):
        path.write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")
        rejected = run(path.name, moved)
        assert rejected.returncode == 2, rejected.stderr
        assert rejected.stdout == ""
        assert "html_sha256" in rejected.stderr

    # A new observation with its own digest is a valid removal, not an unused-script verdict.
    fresh_digest = hashlib.sha256(removed.encode("utf-8")).hexdigest()
    path.write_text(json.dumps({**capture, "html": removed, "html_sha256": fresh_digest},
                               ensure_ascii=False), encoding="utf-8")
    fresh = run(path.name, moved)
    assert fresh.returncode == 0, fresh.stderr
    report = json.loads(fresh.stdout)
    assert report["source_sha256"] == fresh_digest
    assert report["scripts"] == 5 and report["duplicate_src_extra"] == 0
    assert "unused" not in report


def test_scripts_truncated_records_keep_observation_distinct_from_verdict():
    complete = blueprobe.scripts.observe(HTML)
    partial = blueprobe.scripts.observe(HTML, max_records=1)
    assert partial["status"] == "truncated"
    assert partial["complete"] is False
    assert partial["omitted_records"] == 4
    assert partial["records"] == complete["records"][:1]
    for key in ("source_sha256", "scripts", "inline", "external",
                "inline_bytes", "duplicates", "duplicate_src_extra"):
        assert partial[key] == complete[key]
