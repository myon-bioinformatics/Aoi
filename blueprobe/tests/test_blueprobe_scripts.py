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
