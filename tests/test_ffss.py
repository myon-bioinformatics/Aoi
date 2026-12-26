"""FFSS #32 records, numeric preservation, and SVG through DRAgoWing's static_svg (parent #308 lineage)."""
import hashlib
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import dragowing as dw
from dragowing import ffss_figures, ffss_series_markdown, figure_fence_html, figure_fence_spec, figure_svg, static_svg, read_ffss, read_jsonl


from dragolib import load_vendored


_cli_args = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")
run_cli = _cli_args.run_cli

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tests" / "ffss_records.source.toon"
RECORDS = ROOT / "tests" / "ffss_records.jsonl"


def test_fixture_receipt_and_pinned_renderer():
    receipt = dw._json_structure().parse_toon(SOURCE.read_text(encoding="utf-8"))  # 📜 TOON receipt
    rows = read_jsonl(RECORDS)
    with RECORDS.open("rb") as source:
        assert hashlib.file_digest(source, "sha256").hexdigest() == receipt["sha256"]
    assert len(rows) == receipt["rows"]
    assert sorted([list(k) for k in read_ffss(RECORDS)]) == receipt["selected_runs"]
    lock = json.loads((ROOT / "vendor.lock.json").read_text())
    # 🖼️ the renderer is DRAgoWing's own dragolib/static_svg.py now, not a locked copy of the parent's
    assert (ROOT / "dragolib/static_svg.py").is_file()
    assert not any("static_svg" in e["destination"] for e in lock["files"])


def test_every_ffss_numeric_series_matches_records():
    records = read_ffss(RECORDS)
    figs = ffss_figures(records)
    for name, key in (("F01_energy-coal", ("E31", "energy:coal")),
                      ("F02_energy-gtcc", ("E31", "energy:lng")),
                      ("F09_blood-flow", ("E30", "blood"))):
        trace = figs[name]["data"][0]
        rows = records[key]
        names = list(dict.fromkeys(n for r in rows for n in (r["source"], r["target"])))
        assert trace["link"]["value"] == [r["value"] for r in rows]
        assert trace["link"]["source"] == [names.index(r["source"]) for r in rows]
        assert trace["link"]["target"] == [names.index(r["target"]) for r in rows]
    for trace, key in zip(figs["F03_losses"]["data"], ("energy:coal", "energy:lng"), strict=True):
        rows = records[("E31", key)]
        assert trace["y"] == [100.0, *(-r["value"] for r in rows if r["target_group"] == "loss"),
                              next(r["value"] for r in rows if r["target"] == "送電端")]
    tq = records[("E31", "tq")]
    for trace, stream in zip(figs["F04_pinch-tq"]["data"], ("gas", "water"), strict=True):
        assert trace["x"] == [r["q_mw"] for r in tq if r["stream"] == stream]
        assert trace["y"] == [r["t_c"] for r in tq if r["stream"] == stream]
    pinch_rows = (r for r in tq if r["stream"] == "pinch")
    for shape, row in zip(figs["F04_pinch-tq"]["layout"]["shapes"], pinch_rows, strict=True):
        assert (shape["x0"], shape["y0"], shape["y1"]) == (row["q_mw"], row["t_c"], row["t_gas_c"])
    balance = records[("E32", "balance")]
    curve = [r for r in balance if r["kind"] == "curve"]
    *curves, catalog_trace = figs["F05_balance-point"]["data"]
    catalog = [r for r in balance if r["kind"] == "catalog"]
    assert catalog_trace["x"] == [r["t_out"] for r in catalog]
    assert catalog_trace["y"] == [r["max_kw"] for r in catalog]
    for trace, field in zip(curves, ("max_kw", "load_jis_kw", "load_iso_kw"), strict=True):
        assert trace["x"] == [r["t_out"] for r in curve]
        assert trace["y"] == [r[field] for r in curve]
    assert figs["F05_balance-point"]["layout"]["shapes"][0]["x0"] == next(
        r["t_out"] for r in balance if r["kind"] == "balance" and not r["iso"])
    startup = figs["F06_startup"]["data"]
    plants = [(plant, start) for plant in ("lng", "coal") for start in ("cold", "hot")]
    phases = {(r["plant"], r["start"], r["phase"]): r for r in records[("E31", "startup")]}
    for trace, phase in zip(startup[:3], ("steps", "warmup", "ramp"), strict=True):
        rows = [phases[plant, start, phase] for plant, start in plants]
        assert trace["base"] == [r["from_min"] for r in rows]
        assert trace["x"] == [r["to_min"] - r["from_min"] for r in rows]
    for trace, (plant, start) in zip(startup[3:], plants, strict=True):
        steps = phases[plant, start, "steps"]
        assert trace["x"] == [steps["agora_lo_min"], steps["agora_hi_min"]]
    sensitivity = records[("E31", "sensitivity")]
    spans = [[r for r in sensitivity if r["assumption"] == name] for name in dict.fromkeys(r["assumption"] for r in sensitivity)]
    spans.sort(key=lambda rows: max(r["metric"] for r in rows) - min(r["metric"] for r in rows))
    bar, marker = figs["F07_sensitivity"]["data"]
    assert bar["base"] == [min(r["metric"] for r in rows if not r["use"]) for rows in spans]
    assert bar["x"] == [max(r["metric"] for r in rows if not r["use"]) - a for rows, a in zip(spans, bar["base"], strict=True)]
    assert marker["x"] == [next(r["metric"] for r in rows if r["use"]) for rows in spans]
    heat = figs["F08_rate-window"]["data"][0]
    grid = {(r["tau_h"], r["rate_k_min"]): r["metric"] for r in records[("E31", "rate-window")]}
    assert heat["z"] == [[grid[(y, x)] for x in heat["x"]] for y in heat["y"]]
    assert max(map(max, heat["z"])) > heat["zmax"]  # Saturate colour only; preserve the measured value.


def test_window_marker_is_recorded_and_grid_must_be_complete():
    records = read_ffss(RECORDS)
    for row in records[("E31", "sensitivity")]:
        if row["use"] and row["assumption"] == "metal-rate":
            row["x"] = 2.3
    assert ffss_figures(records)["F08_rate-window"]["data"][1]["x"] == [2.3]
    del records[("E31", "sensitivity")]
    assert len(ffss_figures(records)["F08_rate-window"]["data"]) == 1
    records[("E31", "rate-window")].pop()
    with pytest.raises(ValueError, match="complete grid"):
        ffss_figures(records)


@pytest.mark.parametrize("row", [[], {"id": "E31"}, {"id": 31, "run": "tq"}])
def test_invalid_envelopes_report_input_contract(tmp_path, row):
    path = tmp_path / "input.jsonl"
    path.write_text(json.dumps(row))
    with pytest.raises(ValueError, match="id and run must be strings"):
        read_ffss(path)


def test_shared_jsonl_reader_preserves_physical_lines_and_run_order(tmp_path):
    path = tmp_path / "runs.jsonl"
    rows = [{"id": "E34", "run": run, "step": i, "meta": {"note": "日本\u2028語\u2029🐉"}}
            for i, run in enumerate(("b", "a", "b"))]
    path.write_bytes("\r\n \t\r\n".join(json.dumps(row, ensure_ascii=False) for row in rows).encode())
    assert read_jsonl(path) == rows
    runs = read_ffss(path)
    assert list(runs) == [("E34", "b"), ("E34", "a")]
    assert runs[("E34", "b")] == rows[::2]
    assert runs[("E34", "a")] == rows[1:2]


@pytest.mark.parametrize("bad", [b'{"k":1,"k":2}', b'1e999', b'NaN', b'"\\ud800"', b'"\xff"'])
def test_shared_jsonl_reader_reports_invalid_nested_metadata(tmp_path, bad):
    path = tmp_path / "runs.jsonl"
    path.write_bytes(b'{"id":"E34","run":"x"}\n\n{"id":"E34","run":"x","meta":' + bad + b'}')
    with pytest.raises(ValueError, match=r"FFSS.*runs\.jsonl.*line 3"):
        read_ffss(path)


def test_invalid_run_reports_figure_and_nan_is_rejected():
    with pytest.raises(ValueError, match="F04_pinch-tq"):
        ffss_figures({("E31", "tq"): [{"stream": "gas"}]})
    records = read_ffss(RECORDS)
    records[("E31", "tq")][0]["t_c"] = float("nan")
    with pytest.raises(ValueError, match="finite"):
        ffss_figures(records)


def test_rich_markdown_series_uses_existing_recorded_values_and_renderer(tmp_path):
    # Use a single experiment with explicitly aligned numeric columns in every run.
    rows = [{"id": "E34", "run": run, "step": step, "external_electrons": value}
            for run, values in (("none", [0, 0, 0]), ("porous", [4, 8, 12]))
            for step, value in enumerate(values, 1)]
    path = tmp_path / "record.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    recorded = read_ffss(path)
    source = ffss_series_markdown(recorded, "E34", x="step", y="external_electrons")
    bodies = re.findall(r"^\x60\x60\x60dragowing-figure\n(.*?)^\x60\x60\x60$", source, re.M | re.S)
    assert len(bodies) == 2
    for body, ((eid, run), history) in zip(bodies, recorded.items(), strict=True):
        trace = figure_fence_spec(body)["data"][0]
        assert trace["x"] == [row["step"] for row in history]
        assert trace["y"] == [row["external_electrons"] for row in history]
        assert trace["name"] == run
        assert '<svg style="max-width:100%;height:auto" role="img" ' in figure_fence_html(body)
    result = run_cli(ROOT / "dragowing.py", "--ffss", str(path), "--markdown",
                     "--id", "E34", "--x", "step", "--y", "external_electrons", python_options=("-S",))
    assert result.returncode == 0, result.stderr
    assert result.stdout == source
    # 📜 --to toon: the same fences as TOON, which read back as the JSON records and draw the same images
    toon = run_cli(ROOT / "dragowing.py", "--ffss", str(path), "--markdown", "--to", "toon",
                   "--id", "E34", "--x", "step", "--y", "external_electrons", python_options=("-S",))
    assert toon.returncode == 0, toon.stderr
    assert toon.stdout == ffss_series_markdown(recorded, "E34", x="step", y="external_electrons", to="toon")
    toon_bodies = re.findall(r"^\x60\x60\x60dragowing-figure\n(.*?)^\x60\x60\x60$", toon.stdout, re.M | re.S)
    assert toon_bodies[0].startswith("kind: series\nargs:\n  x[3]: 1,2,3\n")
    for body, json_body in zip(toon_bodies, bodies, strict=True):
        assert load_vendored("ffss_markdown_toon", "vendor/ironmate/ironlib/json_structure.py").parse_toon(body) == \
            json.loads(json_body)
        assert figure_fence_html(body) == figure_fence_html(json_body)
    with pytest.raises(ValueError, match="TOON"):   # 2.0 would read back as 2
        ffss_series_markdown({("E34", "porous"): [{"step": 1, "value": 2.0}]}, "E34", x="step", y="value", to="toon")
    assert list(tmp_path.iterdir()) == [path]


def test_rich_markdown_rejects_unknown_missing_or_invalid_observations():
    for rows in ([], [{"step": 1}], [{"step": 1, "value": True}],
                 [{"step": 1, "value": None}], [{"step": 1, "value": float("nan")}]):
        with pytest.raises(ValueError):
            ffss_series_markdown({("E34", "porous"): rows}, "E34", x="step", y="value")
    with pytest.raises(ValueError, match="no FFSS runs"):
        ffss_series_markdown({}, "E34", x="step", y="value")


def test_ffss_entry_uses_only_stdlib(tmp_path):
    result = run_cli(ROOT / "dragowing.py", "--ffss", str(RECORDS), "--out", str(tmp_path), python_options=("-S",))
    assert result.returncode == 0, result.stderr
    assert len(list((tmp_path / "svg").glob("*.svg"))) == 9


@pytest.mark.parametrize("spec", [
    {"data": [{"type": "scatter", "xaxis": "x2"}], "layout": {}},
    {"data": [], "layout": {"xaxis2": {}}},
    {"data": [], "layout": {"barmode": "stack"}},
    {"data": [{"type": "heatmap", "z": [[1.5]], "text": [["1.5"]], "texttemplate": "%{text}"}], "layout": {}},
])
def test_parent308_draws_subplots_stacks_and_cell_text(spec):
    """🖼️ #308 由来の static_svg は、野球の図に要る形（2 つ目の軸・積み上げ・マスの文字）も描く。"""
    assert figure_svg(spec).startswith(b"<svg")


def test_ffss_json_with_real_plotly():
    real = pytest.importorskip("plotly.graph_objects", reason="reference only: install plotly to validate JSON")
    pm = static_svg()
    for spec in ffss_figures(read_ffss(RECORDS)).values():
        # Plotly adds its default template. Compare the explicit layout and
        # complete traces after removing only that unspecified default.
        reference = real.Figure(spec).to_dict()
        reference["layout"].pop("template", None)
        assert reference == pm.Figure(spec).to_dict()


@pytest.mark.skipif(not os.environ.get("FFSS_ROOT"), reason="set FFSS_ROOT to the pinned FFSS #32 checkout")
def test_fixture_matches_ffss_actual_cli_output(tmp_path):
    receipt = dw._json_structure().parse_toon(SOURCE.read_text(encoding="utf-8"))  # 📜 TOON receipt
    ffss = Path(os.environ["FFSS_ROOT"]).resolve()
    commit = subprocess.check_output(["git", "-C", str(ffss), "rev-parse", "HEAD"], text=True).strip()
    assert commit == receipt["commit"]
    subprocess.run(["git", "-C", str(ffss), "diff", "--exit-code", "HEAD"], check=True, capture_output=True)
    selected = {tuple(key) for key in receipt["selected_runs"]}
    rows = []
    for experiment in ("E30", "E31", "E32"):
        output = tmp_path / f"{experiment}.jsonl"
        subprocess.run([sys.executable, "-S", str(ffss / "fluidfullspeedsimulation.py"), "run", experiment,
                        "--jsonl", str(output)], check=True, capture_output=True, timeout=120)
        rows.extend(r for r in read_jsonl(output) if (r["id"], r["run"]) in selected)
    expected = read_jsonl(RECORDS)
    for actual, saved in zip(rows, expected, strict=True):
        assert actual.keys() == saved.keys()
        for field, value in saved.items():
            if isinstance(value, float):
                # CPython 3.11 and 3.12+ can differ in FFSS's float reductions.
                assert math.isclose(actual[field], value, rel_tol=1e-12, abs_tol=1e-12), (field, actual, saved)
            else:
                assert actual[field] == value
