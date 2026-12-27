"""Plot recorded bounds and candidate decisions without evaluating them again."""
import copy
import json
from pathlib import Path
import re
import subprocess
import sys

import pytest
from dragowing import range_screen_figure

ROOT = Path(__file__).resolve().parents[1]
REPORT = {
    "unit": "degC", "status": "ok", "facts": {},
    "active": [
        {"id": "lower", "kind": "hard", "unit": "degC", "source": "reference <source>",
         "lower": -273.15, "upper": None, "lower_closed": True, "upper_closed": True},
        {"id": "reference", "kind": "typical", "unit": "degC", "source": "illustrative interval",
         "lower": 10, "upper": 30, "lower_closed": False, "upper_closed": True},
    ],
    "skipped": [{"id": "phase", "reason": "missing_assumptions"}],
    "hard_interval": {"lower": -273.15, "upper": None, "lower_closed": True, "upper_closed": True},
    "candidates": [
        {"value": -300, "status": "rejected", "violated_hard": ["lower"], "outside_typical": ["reference"]},
        {"value": 50, "status": "outside_reference", "violated_hard": [], "outside_typical": ["reference"]},
        {"value": 20, "status": "not_excluded", "violated_hard": [], "outside_typical": []},
    ],
}


def test_range_figure_preserves_bounds_status_and_provenance():
    original = copy.deepcopy(REPORT)
    fig = range_screen_figure(REPORT)
    assert REPORT == original
    lower, typical, *candidates = fig["data"]
    assert lower["x"] == [-273.15] and lower["mode"] == "markers"
    assert lower["text"] == ["lower; closed; reference &lt;source&gt;"]
    assert typical["x"] == [10, 30]
    assert typical["marker"]["symbol"] == ["circle-open", "circle"]
    assert typical["line"]["dash"] == "dash"
    assert {t["name"]: t["x"] for t in candidates} == {
        "rejected": [-300], "outside_reference": [50], "not_excluded": [20]}
    assert "missing_assumptions" in fig["layout"]["annotations"][0]["text"]
    assert fig["layout"]["xaxis"]["title"]["text"] == "degC"
    json.dumps(fig, allow_nan=False)


def test_recorded_decisions_are_not_rejudged():
    report = copy.deepcopy(REPORT)
    report["status"] = "conflict"
    report["candidates"] = [
        {"value": -300, "status": "conflict", "violated_hard": ["lower"], "outside_typical": []}
    ]
    fig = range_screen_figure(report)
    assert fig["data"][-1]["name"] == "conflict"
    assert "conflicting premises" in fig["layout"]["title"]["text"]


@pytest.mark.parametrize("value", [float("nan"), float("inf"), True, "20"])
def test_invalid_coordinates_rejected(value):
    report = copy.deepcopy(REPORT)
    report["candidates"][0]["value"] = value
    with pytest.raises(ValueError):
        range_screen_figure(report)


def test_standalone_cli_reads_record_from_stdin(tmp_path):
    result = subprocess.run([sys.executable, "-I", "-S", str(ROOT / "dragowing.py"), "--range-screen", "-"],
                            input=json.dumps(REPORT), text=True, encoding="utf-8",
                            capture_output=True, cwd=tmp_path, timeout=20)
    assert result.returncode == 0, result.stderr
    match = re.search(r'<script type="application/json" id="range-screen-data">(.*?)</script>', result.stdout, re.S)
    assert match
    assert json.loads(match[1]) == range_screen_figure(REPORT)

def test_standalone_cli_reads_toon_record(tmp_path):
    """📜 the same record written as TOON draws the same figure."""
    import dragowing as dw
    source = tmp_path / "report.toon"
    source.write_text(dw._json_structure().dump_toon(REPORT), encoding="utf-8")
    result = subprocess.run([sys.executable, "-I", "-S", str(ROOT / "dragowing.py"), "--range-screen", str(source)],
                            text=True, encoding="utf-8", capture_output=True, cwd=tmp_path, timeout=20)
    assert result.returncode == 0, result.stderr
    match = re.search(r'<script type="application/json" id="range-screen-data">(.*?)</script>', result.stdout, re.S)
    assert match and json.loads(match[1]) == range_screen_figure(REPORT)


def test_candidate_enclosures_keep_open_endpoints_order_and_missing_bounds():
    report = copy.deepcopy(REPORT)
    report["candidates"] += [
        {"value": {"lower": 1, "upper": 2, "lower_closed": True, "upper_closed": False},
         "status": "rejected", "violated_hard": ["anchor"], "outside_typical": []},
        {"value": {"lower": None, "upper": None, "lower_closed": True, "upper_closed": True},
         "status": "undetermined", "violated_hard": [], "outside_typical": []},
        {"value": {"lower": 3, "upper": None, "lower_closed": False, "upper_closed": True},
         "status": "not_excluded", "violated_hard": [], "outside_typical": []},
    ]
    original = copy.deepcopy(report)
    fig = range_screen_figure(report)
    assert report == original
    assert fig["layout"]["yaxis"]["ticktext"][-4:] == [
        "Candidates (recorded status)", "Candidate 4 (rejected)",
        "Candidate 5 (undetermined): no bounds", "Candidate 6 (not_excluded) →"]
    first, last = fig["data"][-2:]
    assert first["x"] == [1, 2]
    assert first["marker"]["symbol"] == ["circle", "circle-open"]
    assert "anchor" in first["text"][0]
    assert last["x"] == [3] and last["mode"] == "markers"
    assert not any("Candidate 5" in trace["name"] for trace in fig["data"])
    json.dumps(fig, allow_nan=False)


def test_candidate_enclosure_does_not_guess_missing_endpoint_metadata():
    report = copy.deepcopy(REPORT)
    report["candidates"][0]["value"] = {"lower": 0, "upper": 1}
    with pytest.raises(ValueError, match="recorded candidate interval"):
        range_screen_figure(report)


def test_still_image_tells_open_ends_and_statuses_apart():
    """⭕ The still SVG draws an open end hollow and a closed one filled, as Plotly does, and each recorded status keeps
    its own marker (x, open diamond, open circle, open square, cross) instead of one filled dot for all."""
    from dragowing import figure_svg
    report = copy.deepcopy(REPORT)
    report["candidates"] += [
        {"value": -100, "status": "undetermined", "violated_hard": [], "outside_typical": []},
        {"value": -200, "status": "conflict", "violated_hard": [], "outside_typical": []},
        {"value": {"lower": 0, "upper": 40, "lower_closed": True, "upper_closed": False}, "status": "not_excluded",
         "violated_hard": [], "outside_typical": []}]
    spec = range_screen_figure(report)
    spec["layout"]["showlegend"] = False
    svg = figure_svg(spec).decode("utf-8")
    circles = re.findall(r'<circle cx="[^"]*" cy="[^"]*" r="([^"]*)" (fill="[^"]*")(?: stroke="([^"]*)")?', svg)
    # rule ends: lower closed (hard); 10 open, 30 closed (typical); candidate interval 0 closed, 40 open
    assert [(fill, stroke) for r, fill, stroke in circles if r == "5"] == [
        ('fill="#2866a8"', ""), ('fill="none"', "#b07825"), ('fill="#b07825"', ""),
        ('fill="#2866a8"', ""), ('fill="none"', "#2866a8")]
    assert [(fill, stroke) for r, fill, stroke in circles if r == "6"] == [('fill="none"', "#2866a8")]   # not_excluded
    paths = re.findall(r'<path d="(M[^"]*)" fill="none" stroke="(#[0-9a-f]{6})" stroke-width="[^"]*"/>', svg)
    marks = {stroke: "outline" if d.endswith("Z") else d.count("M") for d, stroke in paths}
    assert marks["#bc4444"] == 2 and marks["#883a91"] == 2            # rejected ×, conflict +: two bars each
    assert marks["#666666"] == "outline"                                # undetermined: a hollow square


def test_row_labels_fit_in_the_still_image():
    """The rows are named by ticktext over numeric positions; the still SVG widens its left margin for them as Plotly's
    automargin does, so a long (or wide-character) row name is not cut off at the image's edge."""
    from dragowing import figure_svg, static_svg
    report = copy.deepcopy(REPORT)
    report["active"][0]["id"] = "絶対零度の下限という長い名前"
    svg = figure_svg(range_screen_figure(report)).decode("utf-8")
    found = re.search(r'<text x="([0-9.]+)"[^>]*text-anchor="end"[^>]*font-size="([0-9.]+)"[^>]*>(絶対零度[^<]*)</text>', svg)
    assert found, svg[:400]
    right, size, label = float(found[1]), float(found[2]), found[3]
    assert right - static_svg()._text_width(label, size) >= 0


def test_every_status_of_the_horizontal_legend_is_inside_the_still_image():
    """The figure asks for a horizontal legend under the plot; the still SVG lays its entries side by side below the axis
    title (wrapping at the plot's width) instead of stacking them off the bottom edge."""
    from dragowing import figure_svg
    report = copy.deepcopy(REPORT)
    report["candidates"] = [{"value": -300, "status": "rejected", "violated_hard": ["lower"], "outside_typical": []},
                            {"value": 50, "status": "outside_reference", "violated_hard": [], "outside_typical": ["reference"]},
                            {"value": 20, "status": "not_excluded", "violated_hard": [], "outside_typical": []}]
    svg = figure_svg(range_screen_figure(report)).decode("utf-8")
    height = float(re.search(r'<svg[^>]* height="([0-9.]+)"', svg)[1])
    at = {name: (float(x), float(y)) for x, y, name in
          re.findall(r'<text x="([0-9.]+)" y="([0-9.]+)"[^>]*>(rejected|outside_reference|not_excluded|degC)</text>', svg)}
    assert set(at) == {"rejected", "outside_reference", "not_excluded", "degC"}
    assert all(at["degC"][1] < y < height for name, (_, y) in at.items() if name != "degC")
    assert at["rejected"][1] == at["outside_reference"][1] and at["rejected"][0] < at["outside_reference"][0]
