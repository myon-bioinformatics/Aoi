"""図のデータは season.jsonl / propositions.jsonl の値と一致する。丸めない。"""
import ast, base64, hashlib, html, json, operator, sys, tempfile
from pathlib import Path; from unittest.mock import MagicMock, patch

import pytest

from dragowing import main, write_svg
import dragowing as research_report
from dragowing import A_COLOR, B_COLOR, FONT, heatmap_figure, trajectory_figure
from dragowing import _form_cell, contingency, format_contingency_cell
from dragowing import embed_json, figure_block, overlap_md, proposition_section, propositions_body, render_md, spec_from, standalone
from dragowing import PLOTLY_JS_SRI, PLOTLY_JS_URL, fetch_plotly_js, reset_plotly_js_cache
from dragowing import default_conditions, load_overlap
from dragowing import read_jsonl
from queryulib.ask import registration_status


from dragolib import load_vendored


_cli_args = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")
Command = _cli_args.Command
run_command = _cli_args.run_command
from reports.build_reports import page as report_page

import aoi_paths
ROOT = aoi_paths.resolve_aoi_root(anchor=Path(__file__))
RESULTS = aoi_paths.default_cycle_outputs(ROOT)
# 並び順は呼び出し側（Aoi）の設定。ここではテスト用に同じ並びを渡す
TEAM_ORDER = ("d", "g", "s", "db", "t", "c", "h", "f", "b", "e", "l", "m")


@pytest.fixture(scope="module")
def module_cwd():
    """Parent from which `python -m dragowing` runs this checkout."""
    pkg = Path(__file__).resolve().parents[1]
    if (ROOT / "dragowing").resolve() == pkg:
        yield ROOT
    elif pkg.name == "dragowing":
        yield pkg.parent
    else:
        with tempfile.TemporaryDirectory(prefix="dragowing-mod-") as directory:
            parent = Path(directory)
            (parent / "dragowing").symlink_to(pkg, target_is_directory=True)
            yield parent


OPS = {
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
    "==": operator.eq,
    "!=": operator.ne,
}


def spec_of(spec: dict) -> dict:
    return json.loads(embed_json(spec))


def shown(value) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return html.escape(text, quote=False)


def holds(row, cond) -> bool:
    value = row.get(cond["col"])
    if value is None:
        return False
    return bool(OPS[cond["op"]](value, cond["value"]))


def dump_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def proposition(**extra):
    base = {
        "id": "P9",
        "statement": "記録された文",
        "if": [{"col": "rd", "op": ">", "value": 0}],
        "if_any": [],
        "then": [{"col": "upper_half", "op": "==", "value": True}],
        "forms": [
            {
                "form": "original",
                "n": 5,
                "hold": 3,
                "rate": 0.6,
                "counterexamples": [
                    {
                        "unit": "d-2012",
                        "season": 2012,
                        "team": "d",
                        "team_name": "中日",
                        "focus": True,
                        "values": {"rd": 18, "upper_half": False},
                        "context": {"rank": 2, "rank_pythag": 2, "wins_vs_pythag": 8.4548548226457},
                        "surprise": 3,
                        "question": "中日 2012 は条件を満たすのに後件を満たさない。なぜか？",
                    }
                ],
            }
        ],
    }
    base.update(extra)
    return base


def season_row(**extra):
    base = {
        "season": 2012,
        "team": "d",
        "team_name": "中日",
        "league": "C",
        "rank_rf": 4,
        "rank_ra": 2,
        "upper_half": True,
        "wins_vs_pythag": 8.4548548226457,
        "rd": 18,
        "rank_pythag": 2,
    }
    base.update(extra)
    return base


def test_registration_labels_are_on_the_proposition_section():
    cases = [
        ({"posthoc": True}, "事後構成"),
        ({"preregistered": True}, "事前登録"),
        ({}, "不明"),
    ]
    for extra, label in cases:
        item = proposition(**extra)
        assert registration_status(item) == label
        page = proposition_section(item)
        assert f"［{label}］ P9" in page
        assert 'id="P9"' in page
        assert contingency(item) == {"P∧Q": 3, "P∧¬Q": 2, "¬P∧Q": None, "¬P∧¬Q": None}
        assert ">3<" in page and ">2<" in page
        assert "不明" in page


def test_disagreement_stays_a_string_and_listed_cards_are_not_the_count():
    item = proposition()
    item["forms"] = [
        {"form": "original", "n": 5, "hold": 3, "rate": 0.6, "counterexamples": [{"unit": "only-one", "values": {"rd": 1}, "context": {}, "question": "q"}]},
        {"form": "converse", "n": 9, "hold": 9, "rate": 1},
        {"form": "inverse", "n": 5, "hold": 4},
        {"form": "contrapositive", "n": 6, "hold": 4},
    ]
    assert str(contingency(item)["P∧Q"]).startswith("不一致")
    page = proposition_section(item)
    assert "不一致" in page
    assert "only-one" in page
    assert "3/5（反例 2）" in page
    assert "（1 行）" in page
    assert "同じ単位の並び" not in page
    assert "data-json" not in page
    summary = propositions_body([item])
    first = summary.split("</table>", 1)[0]
    assert '<a href="#P9">P9</a>' in first
    assert ">3<" in first and ">2<" in first and "0.6" in first
    assert "only-one" not in first
    assert summary.index("</table>") < summary.index("<h2")


def test_trajectory_and_heatmap_keep_source_values_including_a_gap():
    rows = [
        season_row(),
        season_row(season=2014, rank_rf=1, rank_ra=6, upper_half=False, wins_vs_pythag=-1.678984877580291),
        season_row(team="g", team_name="巨人", season=2012, rank_rf=1, rank_ra=1, upper_half=True, wins_vs_pythag=0),
    ]
    spec = spec_of(trajectory_figure(rows))
    traces = [trace for trace in spec["data"] if (trace.get("meta") or {}).get("role") == "trajectory"]
    dragons = next(trace for trace in traces if trace["meta"]["team"] == "d")
    assert dragons["x"] == [4, 1]
    assert dragons["y"] == [2, 6]
    assert dragons["line"]["shape"] == "linear"
    assert dragons["connectgaps"] is False
    assert [point["season"] for point in dragons["customdata"]] == [2012, 2014]
    assert [point["upper_half"] for point in dragons["customdata"]] == [True, False]
    assert dragons["marker"]["color"] == [A_COLOR, B_COLOR]
    assert "spline" not in json.dumps(spec)
    assert "trendline" not in json.dumps(spec)
    two = spec_of(trajectory_figure(rows + [season_row(league="P", team="h", team_name="ソフトバンク")]))
    refs = {(t.get("xaxis"), t.get("yaxis")) for t in two["data"] if (t.get("meta") or {}).get("role") == "trajectory"}
    assert refs == {("x", "y"), ("x2", "y2")}
    for ref in ("xaxis", "yaxis", "xaxis2", "yaxis2"):  # plotly.js が読む名前（x2axis では 2 つ目のリーグが 1 つ目に重なる）
        assert ref in two["layout"]
    assert not {"x2axis", "y2axis"} & set(two["layout"])
    assert two["layout"]["xaxis2"]["domain"][0] > two["layout"]["xaxis"]["domain"][1]
    heat = spec_of(heatmap_figure(rows, "wins_vs_pythag", TEAM_ORDER))
    payload = heat["data"][0]
    assert payload["zsmooth"] is False and payload["colorscale"] == "Viridis"   # 🎨 the named scale, no 10-stop copy
    x, y, z = payload["x"], payload["y"], payload["z"]
    assert x == [2012, 2014]
    assert y[0] == "d"
    assert heat["layout"]["yaxis"]["categoryarray"][-1] == "d"
    assert heat["layout"]["title"]["text"] == "球団 × 年"
    i = y.index("d")
    assert z[i][x.index(2012)] == 8.4548548226457
    assert z[i][x.index(2014)] == -1.678984877580291
    assert z[y.index("g")][x.index(2014)] is None
    assert payload["text"][i][x.index(2012)] == "A"
    assert payload["text"][i][x.index(2014)] == "B"
    assert payload["text"][y.index("g")][x.index(2014)] == ""
    assert set("".join(cell for row in payload["text"] for cell in row)) <= set("AB")
    cell = payload["customdata"][i][x.index(2012)]
    assert cell["value"] == 8.4548548226457
    assert cell["value_text"] == "8.4548548226457"
    assert cell["class"] == "A"
    assert cell["team"] == "d"
    assert cell["season"] == 2012
    assert cell["rank_text"] == "null"
    assert "upper_half" not in payload["hovertemplate"]
    assert "8.4548548226457" not in "".join(payload["text"][i])
    assert heat["layout"]["meta"]["marks"][i][x.index(2014)] == "B"
    assert heat["layout"]["meta"]["marks"][i][x.index(2012)] == "A"
    assert heat["data"][0]["zmin"] == min(v for row in heat["data"][0]["z"] for v in row if v is not None)
    assert heat["data"][0]["zmax"] == max(v for row in heat["data"][0]["z"] for v in row if v is not None)


def test_overlap_file_preserves_rows_without_filling_nulls(tmp_path):
    rows = [
        season_row(team="a", team_name="A", season=2012, rd=1, rank_pythag=1, upper_half=False),
        season_row(team="b", team_name="B", season=2012, rd=1, rank_pythag=5, upper_half=True),
        season_row(team="c", team_name="C", season=2012, rd=None, rank_pythag=1, upper_half=False),
        season_row(team="e", team_name="E", season=2012, rd=-3, rank_pythag=9, upper_half=True),
    ]
    path = tmp_path / "season.jsonl"
    dump_jsonl(path, rows)
    conds = [
        {"col": "rd", "op": ">", "value": 0},
        {"col": "rank_pythag", "op": "<=", "value": 3},
        {"col": "upper_half", "op": "==", "value": False},
    ]
    overlap = load_overlap(path, conds)
    assert overlap["matrix"] == [[holds(row, cond) for row in rows] for cond in conds]
    for unit in overlap["units"]:
        row = rows[unit["index"]]
        assert unit["in_set"] == [holds(row, cond) for cond in conds]
        assert unit["values"]["rd"] == row["rd"]
        assert unit["unit"] == f"{row['team']}-{row['season']}"
    assert sum(region["count"] for region in overlap["regions"]) == len(rows)
    named = {unit["unit"] for unit in overlap["units"] if unit["in_set"] == [True, True, True]}
    assert named == {"a-2012"}
    page = render_md(overlap_md(overlap))
    assert '"type":"circle"' not in page
    assert "円は描かない" in page
    for region in overlap["regions"]:
        assert shown(region["name"]) in page
        assert f"<td>{region['count']}</td>" in page
    assert "<td>null</td>" in page
    assert "a-2012" in page


def test_counterexample_table_copies_values_context_and_question():
    item = proposition(posthoc=True)
    card = item["forms"][0]["counterexamples"][0]
    page = proposition_section(item)
    assert "［事後構成］ P9" in page
    assert shown(card["question"]) in page
    assert shown(card["values"]) in page
    assert shown(card["context"]) in page
    assert "8.4548548226457" in page
    assert "rate=0.6" in page
    assert _form_cell(item["forms"][0]) in page
    assert "data-json" not in page
    assert "<article" not in page
    assert "<details>" in page
    assert "<details open" not in page
    assert "<th>links</th>" not in page
    assert "surprise" in page
    assert "Plotly.newPlot" not in page


def test_report_tables_keep_backslash_before_pipe_in_one_cell():
    md = load_vendored("dragowing_markdown", "vendor/markdown/markdown.py")
    assert research_report._markdown_library() is md
    label = "東\\|西\n<観測>&"
    item = proposition(statement=label)
    item["forms"][0]["counterexamples"][0]["question"] = label
    source = research_report.propositions_md([item])
    expected = shown(label.replace("\n", " "))
    row, = md.markdown_table_to_records(source)
    assert (row["ID"], row["statement"], row["元 hold"], row["元 rate"]) == (
        "[P9](#P9)", expected, "3", "0.6")
    page = render_md(source)
    assert page.count(f"<td>{expected}</td>") == 2
    assert "<観測>" not in page


def test_cli_writes_standalone_html_and_svg_without_chrome(tmp_path, monkeypatch, sibling_env, module_cwd):
    results = tmp_path / "results"
    results.mkdir()
    dump_jsonl(
        results / "season.jsonl",
        [season_row(), season_row(season=2013, team="g", team_name="巨人", rank_rf=2, rank_ra=3, upper_half=False, rd=-1, rank_pythag=4, wins_vs_pythag=-0.5)],
    )
    dump_jsonl(results / "propositions.jsonl", [proposition(posthoc=True)])
    out = tmp_path / "html"
    assert main([str(results), "--out", str(out), "--id", "P9"]) == 0
    index = (out / "index.html").read_text(encoding="utf-8")
    props = (out / "propositions.html").read_text(encoding="utf-8")
    assert not (out / "plotly.min.js").exists()
    assert f'src="{PLOTLY_JS_URL}"' in index
    assert f'integrity="{PLOTLY_JS_SRI}"' in index
    head = index.split("</head>", 1)[0]
    assert head.count("<script") == 2
    assert index.count("Plotly.newPlot") == 4  # 軌跡、球団×年、重なりの格子、重なりの内訳
    assert '"type":"circle"' not in index
    assert "8.4548548226457" in index
    assert "zmin=" in index and "zmax=" in index
    assert "<h2>球団 × 年" in index
    assert "Plotly.newPlot" not in props
    assert "cdn.plot.ly" not in props
    assert "［事後構成］ P9" in props
    assert "なぜか？" in props
    assert '<a href="#P9">P9</a>' in props
    assert props.index("<table") < props.index("<h2")
    embedded = tmp_path / "embedded"
    reset_plotly_js_cache()
    embed_body = b"window.Plotly=" + b"e" * 200
    monkeypatch.setattr(research_report, "PLOTLY_JS_SRI", "sha384-" + base64.b64encode(hashlib.sha384(embed_body).digest()).decode())
    embed_response = MagicMock()
    embed_response.read.return_value = embed_body
    embed_response.status = 200
    embed_response.getcode.return_value = 200
    embed_response.__enter__.return_value = embed_response
    embed_response.__exit__.return_value = False
    with patch("urllib.request.urlopen", return_value=embed_response):
        assert main([str(results), "--out", str(embedded), "--id", "P9", "--embed"]) == 0
    alone = (embedded / "index.html").read_text(encoding="utf-8")
    assert "src=\"plotly.min.js\"" not in alone
    assert PLOTLY_JS_URL not in alone
    assert fetch_plotly_js()[:80] in alone
    assert not (embedded / "plotly.min.js").exists()
    embedded_props = (embedded / "propositions.html").read_text(encoding="utf-8")
    assert fetch_plotly_js()[:80] not in embedded_props
    proc = run_command(
        Command([sys.executable, "-m", "dragowing", str(results), "--out", str(tmp_path / "mod"), "--id", "P9"]),
        cwd=module_cwd, env=sibling_env,
    )
    assert proc.returncode == 0, proc.stderr
    assert (tmp_path / "mod" / "index.html").is_file()
    assert (tmp_path / "mod" / "index.html").resolve().as_uri() in proc.stdout
    # 🖼️ SVG は static_svg が描く。Chrome の場所を壊しても、PATH を空にしても書ける
    monkeypatch.setenv("CHROME", str(tmp_path / "missing-chrome"))
    write_svg(heatmap_figure([season_row()], "wins_vs_pythag"), tmp_path / "x.svg")
    assert (tmp_path / "x.svg").read_text(encoding="utf-8").startswith("<svg")
    drawn = run_command(
        Command([sys.executable, "-m", "dragowing", str(results), "--out", str(tmp_path / "svg"), "--svg"]),
        cwd=module_cwd, env=sibling_env | {"CHROME": str(tmp_path / "missing-chrome"), "PATH": ""},
    )
    assert drawn.returncode == 0, drawn.stderr
    assert (tmp_path / "svg" / "index.html").is_file()
    svgs = sorted(path.stem for path in (tmp_path / "svg" / "svg").glob("*.svg"))
    assert len(svgs) == 4, svgs  # 軌跡、球団×年、重なりの格子、重なりの内訳
    assert not (tmp_path / "svg" / "png").exists()


def test_cli_refuses_a_missing_expression_file_and_a_text_column(tmp_path, sibling_env, module_cwd):
    results = tmp_path / "results"
    results.mkdir()
    dump_jsonl(results / "season.jsonl", [season_row()])
    dump_jsonl(results / "propositions.jsonl", [proposition()])
    assert main([str(results), "--out", str(tmp_path / "o"), "--id", "E25"]) == 1
    proc = run_command(
        Command([sys.executable, "-m", "dragowing", str(results), "--out", str(tmp_path / "o2"), "--id", "E25"]),
        cwd=module_cwd, env=sibling_env,
    )
    assert proc.returncode == 1
    assert "結果が読めない" in proc.stderr
    assert "結果にない" not in proc.stderr
    proc = run_command(
        Command([sys.executable, "-m", "dragowing", str(results), "--out", str(tmp_path / "o3"), "--column", "team_name"]),
        cwd=module_cwd, env=sibling_env,
    )
    assert proc.returncode == 1
    assert "数値ではない" in proc.stderr


def test_real_records_are_copied_into_the_figures():
    rows = read_jsonl(RESULTS / "season.jsonl")
    items = [json.loads(line) for line in (RESULTS / "propositions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    spec = spec_of(trajectory_figure(rows))
    traces = [trace for trace in spec["data"] if (trace.get("meta") or {}).get("role") == "trajectory"]
    seen = {}
    for trace in traces:
        assert trace["line"]["shape"] == "linear"
        for point, x, y, color in zip(trace["customdata"], trace["x"], trace["y"], trace["marker"]["color"]):
            seen[(point["league"], point["team"], point["season"])] = point
            assert point["rank_rf"] == x and point["rank_ra"] == y
            assert color == (A_COLOR if point["upper_half"] is True else B_COLOR)
    assert len(seen) == len(rows) == 168
    for row in rows:
        point = seen[(row["league"], row["team"], row["season"])]
        assert point["rank_rf"] == row["rank_rf"]
        assert point["rank_ra"] == row["rank_ra"]
        assert point["upper_half"] is row["upper_half"]
        assert point["team_name"] == row["team_name"]
    heat = spec_of(heatmap_figure(rows, "wins_vs_pythag", TEAM_ORDER))
    payload = heat["data"][0]
    assert payload["zsmooth"] is False
    assert payload["y"][0] == "d"
    assert heat["layout"]["yaxis"]["categoryarray"][-1] == "d"
    assert heat["layout"]["title"]["text"] == "球団 × 年"
    assert payload["y"] == ["d", "g", "s", "db", "t", "c", "h", "f", "b", "e", "l", "m"]
    assert "upper_half" not in payload["hovertemplate"]
    index = {(row["league"], row["team"], row["season"]): row for row in rows}
    for i, team in enumerate(payload["y"]):
        for j, season in enumerate(payload["x"]):
            row = next(item for item in rows if item["team"] == team and item["season"] == season)
            assert index[(row["league"], team, season)] is row
            assert payload["z"][i][j] == row["wins_vs_pythag"]
            assert heat["layout"]["meta"]["z"][i][j] == row["wins_vs_pythag"]
            mark = "A" if row["upper_half"] is True else "B" if row["upper_half"] is False else ""
            assert payload["text"][i][j] == mark
            assert heat["layout"]["meta"]["marks"][i][j] == mark
            hover = payload["customdata"][i][j]
            assert hover["value"] == row["wins_vs_pythag"]
            assert hover["value_text"] == json.dumps(row["wins_vs_pythag"])
            assert hover["rank"] == row["rank"]
            assert hover["rank_text"] == json.dumps(row["rank"])
            assert hover["class"] == mark
            assert hover["team"] == row["team"]
            assert hover["season"] == row["season"]
            assert json.dumps(row["wins_vs_pythag"]) not in payload["text"][i][j]
    dragons = next(row for row in rows if row["team"] == "d" and row["season"] == 2012)
    assert dragons["wins_vs_pythag"] == 8.4548548226457
    assert round(dragons["wins_vs_pythag"], 4) != dragons["wins_vs_pythag"]
    conds = default_conditions(items, rows)
    assert conds == [
        {"col": "rd", "op": ">", "value": 0},
        {"col": "rank_pythag", "op": "<=", "value": 3},
        {"col": "upper_half", "op": "==", "value": False},
    ]
    overlap = load_overlap(RESULTS / "season.jsonl", conds)
    assert sum(region["count"] for region in overlap["regions"]) == 168
    for unit in overlap["units"]:
        row = rows[unit["index"]]
        assert unit["in_set"] == [holds(row, cond) for cond in conds]
        for col, value in unit["values"].items():
            assert value == row[col]
    p1 = items[0]
    assert p1["id"] == "P1"
    form = p1["forms"][0]
    cells = contingency(p1)
    assert cells["P∧Q"] == form["hold"]
    assert cells["P∧¬Q"] == form["n"] - form["hold"]
    assert registration_status(p1) == "不明"
    page = proposition_section(p1)
    assert _form_cell(form) in page
    assert "rate=" + json.dumps(form["rate"], ensure_ascii=False) in page
    card = form["counterexamples"][0]
    assert shown(card["question"]) in page
    assert shown(card["context"]) in page
    assert shown(card["values"]) in page
    assert "同じ単位の並び" in page
    assert "data-json" not in page
    p6 = next(row for row in items if row["id"] == "P6")
    assert "0（前件が空）" in proposition_section(p6)


def test_cli_on_the_recorded_cycle_writes_standalone_html(tmp_path):
    out = tmp_path / "out"
    assert main([str(RESULTS), "--out", str(out), "--id", "P1"]) == 0
    index = (out / "index.html").read_text(encoding="utf-8")
    props = (out / "propositions.html").read_text(encoding="utf-8")
    assert f'src="{PLOTLY_JS_URL}"' in index
    assert f'integrity="{PLOTLY_JS_SRI}"' in index
    assert not (out / "plotly.min.js").exists()
    assert index.count("Plotly.newPlot") == 4
    assert '"type":"circle"' not in index
    heat = spec_from(index, "heatmap")
    assert any(cell == 8.4548548226457 for row in heat["data"][0]["z"] for cell in row)
    assert 'id="P1"' in props
    assert 'id="P2"' not in props
    assert "［不明］ P1" in props
    assert '<a href="#P1">P1</a>' in props
    assert "Plotly.newPlot" not in props


def test_every_proposition_table_matches_the_file():
    items = [json.loads(line) for line in (RESULTS / "propositions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(items) == 114
    page = propositions_body(items)
    assert page.index("<table") < page.index("<h2")
    assert "<details open" not in page
    assert "data-json" not in page
    assert "<article" not in page
    assert "Plotly.newPlot" not in page
    assert "同じ単位の並び" in page
    assert "<th>links</th>" not in page
    assert "除外した反例" in page
    assert page.count("held_out の再確認") == 8
    assert "surprise" in page
    first = page.split("</table>", 1)[0]
    p1 = items[0]
    original = p1["forms"][0]
    assert shown(p1["statement"]) in first
    assert shown(original["hold"]) in first
    assert shown(original["n"] - original["hold"]) in first
    assert shown(original["rate"]) in first
    sections = page.split('<h2 id="')[1:]
    for item, section in zip(items, sections, strict=True):
        assert section.startswith(f'{item["id"]}">')
        assert f'href="#{item["id"]}"' in first
        assert registration_status(item) in section
        if isinstance(item.get("statement"), str):
            assert shown(item["statement"]) in section
        for key in ("P∧Q", "P∧¬Q", "¬P∧Q", "¬P∧¬Q"):
            assert shown(format_contingency_cell(item, key)) in section
        for form in item["forms"]:
            assert _form_cell(form) in section
            if "rate" in form:
                assert "rate=" + json.dumps(form["rate"], ensure_ascii=False) in section
            for card in form.get("counterexamples") or []:
                if not isinstance(card, dict):
                    continue
                assert shown(card["unit"]) in section
                assert shown(card["question"]) in section
                assert shown(card["values"]) in section
                assert shown(card["context"]) in section
                if "surprise" in card:
                    assert shown(card["surprise"]) in section
        for card in item.get("excluded_counterexamples") or []:
            if isinstance(card, dict):
                assert shown(card["unit"]) in section


def test_sources_do_not_import_banned_plot_libraries():
    banned_roots = {"matplotlib", "seaborn", "statsmodels", "plotly"}
    package = Path(__file__).resolve().parents[1]
    skip = {"tests", ".test-deps", ".venv", ".git", "__pycache__", ".pytest_cache"}
    for path in package.rglob("*.py"):
        if skip.intersection(path.parts):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            modules = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules = [node.module]
            for module in modules:
                root = module.split(".")[0]
                assert root not in banned_roots
                assert module != "kaleido"
        text = path.read_text(encoding="utf-8")
        for word in ("trendline", "lowess", "spline"):
            assert word not in text


def test_spec_from_html_roundtrip_matches_the_figure():
    fig = heatmap_figure([season_row()], "wins_vs_pythag")
    page = standalone("t", figure_block(fig, "heatmap"), plotly=True)
    parsed = spec_from(page, "heatmap")
    assert parsed["data"][0]["z"] == spec_of(fig)["data"][0]["z"]


def test_figure_script_keeps_ids_inside_a_javascript_string():
    fig = heatmap_figure([season_row()], "wins_vs_pythag")
    block = figure_block(fig, 'x");alert(1)</script><script>alert(2)')
    assert block.count("</script>") == 2
    assert "<script>alert" not in block
    assert "\\u003c/script" in block


def test_svg_is_drawn_by_static_svg_and_png_is_gone(tmp_path):
    import dragowing as cli
    spec = heatmap_figure([season_row()], "wins_vs_pythag")
    cli.write_svg(spec, tmp_path / "deep" / "x.svg")
    text = (tmp_path / "deep" / "x.svg").read_text(encoding="utf-8")
    assert text.startswith("<svg") and "Meiryo" in text
    options = {action.dest for action in cli.build_parser()._actions}
    assert "svg" in options and not {"png", "chrome"} & options
    assert not hasattr(cli, "write_png")


def test_heatmap_team_order_is_an_argument_and_defaults_to_code_order():
    rows = [season_row(team=t, team_name=t) for t in ("g", "d")]
    assert spec_of(heatmap_figure(rows, "wins_vs_pythag"))["data"][0]["y"] == ["d", "g"]
    assert spec_of(heatmap_figure(rows, "wins_vs_pythag", ("g",)))["data"][0]["y"] == ["g", "d"]


def test_team_order_option_rejects_duplicates():
    from dragowing import team_order
    assert team_order("d, g ,") == ("d", "g")
    import pytest
    with pytest.raises(ValueError):
        team_order("d,d")


# ==== 文字: メイリオを先頭にして、図・ページ・研究用レポートで揃える
# dragowing.py の FONT が基準。研究レポートのテンプレートは FONT を差し込む。reports/build_reports.py（単独で配布・実行）は
# 同じ文字列を書いているので、ここで一致を確かめる。

TIGHT = FONT.replace(" ", "")  # CSS で詰めて書いている形: Meiryo,メイリオ,sans-serif


def test_font_puts_meiryo_first():
    assert FONT == "Meiryo, メイリオ, sans-serif"


def test_page_and_figure_use_the_font():
    fig = heatmap_figure([{"league": "C", "team": "d", "team_name": "中日", "season": 2020, "value": 1}], "value")
    assert fig["layout"]["font"]["family"] == FONT
    assert f"font-family: {FONT};" in standalone("t", figure_block(fig, "f"), plotly=True)


def test_research_report_template_uses_the_font_and_keeps_it_when_a_figure_sets_its_own_font():
    t = research_report.TEMPLATE
    assert f"font:16px/1.65 {FONT}" in t and f"family:'{FONT}'" in t and "@@FONT@@" not in t
    assert "system-ui" not in t
    # 図が layout.font（大きさだけなど）を持っても、既定の family と色を失わない
    assert "...p.layout,font:{family:" in t and "...(p.layout||{}).font}" in t


def test_report_pages_use_the_font():
    class Md:
        default_stylesheet = staticmethod(lambda: "")
    out = report_page("t", "<p>x</p>", Md)
    assert f"font-family:{TIGHT}" in out and "system-ui" not in out


# ==== 📈 分野を問わない系列・行列

def test_series_and_matrix_keep_order_gaps_and_caller_data():
    from dragowing import matrix_figure, series_figure
    data = [[1, None], [3, 4]]
    figure = matrix_figure(["beta", "alpha"], ["sensor-2", "sensor-1"], data)
    assert figure["data"][0]["z"] == data
    assert figure["layout"]["yaxis"]["categoryarray"] == ["sensor-2", "sensor-1"]
    data[0][0] = 100
    assert figure["data"][0]["z"][0][0] == 1
    assert figure["layout"]["font"]["family"] == FONT
    line = series_figure(["t1", "t2"], [0, None], name="n")
    assert line["data"][0]["connectgaps"] is False and line["data"][0]["y"] == [0, None]
    with pytest.raises(ValueError):
        matrix_figure([1], [2], [[3, 4]])
    with pytest.raises(ValueError):
        series_figure([1], [float("nan")])
    with pytest.raises(ValueError):
        series_figure([1, 2], [3])
    with pytest.raises(ValueError):
        series_figure([1], [2], mode="bars")
    from dragowing import figure_svg
    assert figure_svg(line).startswith(b"<svg") and figure_svg(figure).startswith(b"<svg")


def test_series_band_guides_preserve_observations_and_draw_center_lines():
    from dragowing import figure_fence_spec, figure_markdown, figure_svg, series_figure
    x, y = [0, 1, 2, None], [2, 1, 0, 2]
    labels = ["north", "center", "south", "missing"]
    args = dict(x=x, y=y, mode="markers", point_labels=labels,
                x_guides=[0.5, 1, 1.5], y_guides=[0.5, 1, 1.5])
    figure = series_figure(**args)
    trace = figure["data"][0]
    assert trace["x"] == x and trace["y"] == y
    assert trace["text"] == labels and trace["mode"] == "markers+text"
    assert trace["connectgaps"] is False
    shapes = figure["layout"]["shapes"]
    assert len(shapes) == 6
    for axis, group in (("x", shapes[:3]), ("y", shapes[3:])):
        assert [s[axis + "0"] for s in group] == [0.5, 1, 1.5]
        assert all(s[axis + "0"] == s[axis + "1"] for s in group)
        assert [s["line"]["dash"] for s in group] == ["solid", "dash", "solid"]
    body = "\n".join(figure_markdown("series", **args).splitlines()[1:-1])
    assert figure_fence_spec(body) == figure
    svg = figure_svg(figure)
    assert svg.startswith(b"<svg") and b"stroke-dasharray" in svg
    x[0], labels[0] = 100, "changed"
    assert trace["x"][0] == 0 and trace["text"][0] == "north"


def test_series_band_guides_collapse_equal_boundaries_and_reject_invalid_values():
    from dragowing import series_figure
    figure = series_figure([0], [0], mode="markers",
                           x_guides=[0, 0, 0], y_guides=[0, 0, 1])
    shapes = figure["layout"]["shapes"]
    assert len(shapes) == 3
    assert [s["line"]["dash"] for s in shapes] == ["dash", "dash", "solid"]
    assert "shapes" not in series_figure([0], [0])["layout"]
    for guides in ([0, 1], [2, 1, 0], [0, True, 2], [0, 1, float("inf")]):
        with pytest.raises(ValueError):
            series_figure([0], [0], x_guides=guides)
    with pytest.raises(ValueError):
        series_figure(["category"], [1], x_guides=[0, 1, 2])
    with pytest.raises(ValueError):
        series_figure([0], [0], point_labels=[])
    with pytest.raises(ValueError):
        series_figure([0], [0], point_labels=[False])


def test_graph_figure_draws_nodes_and_edges_in_2d_and_3d():
    """🕸️ 同じ節点・辺・量から 2D（scatter）と 3D（scatter3d）。辺は None で区切った線、量は色（heat_color）とホバー。"""
    from dragowing import figure_svg, graph_figure, heat_color
    nodes, edges, values = ["urn:x:A", "B", "<C>"], [("urn:x:A", "B"), ("B", "<C>")], [3, 0.5, 0]
    flat, deep = graph_figure(nodes, edges, values, title="🧠"), graph_figure(nodes, edges, values, dims=3)
    assert [t["type"] for t in flat["data"]] == ["scatter", "scatter"]
    assert [t["type"] for t in deep["data"]] == ["scatter3d", "scatter3d"] and "z" in deep["data"][1]
    assert flat["data"][0]["x"].count(None) == 2 and len(deep["data"][0]["z"]) == 6
    assert flat["data"][1]["text"][2] == "&lt;C&gt;" and flat["data"][1]["customdata"] == [3.0, 0.5, 0.0]
    assert flat["data"][1]["marker"]["color"] == [heat_color(v, 0, 3) for v in values] == deep["data"][1]["marker"]["color"]
    assert all(abs(x * x + y * y + z * z - 1) < 1e-12 for x, y, z in zip(*(deep["data"][1][a] for a in "xyz")))
    placed = graph_figure(["a", "b"], [("a", "b")], positions={"a": (0, 0), "b": (2, 1)})
    assert placed["data"][1]["x"] == [0.0, 2.0] and placed["data"][1]["customdata"] == [1.0, 1.0]
    assert figure_svg(flat).startswith(b"<svg")
    for args, kw in (((["a", "a"], []), {}), ((["a"], [("a", "z")]), {}), ((["a"], [], [float("inf")]), {}),
                     ((["a"], []), {"dims": 4}), ((["a"], []), {"positions": {"a": (1, 2, 3)}})):
        with pytest.raises(ValueError):
            graph_figure(*args, **kw)


@pytest.mark.parametrize("dims", [2, 3])
def test_graph_arrow_follows_ordered_endpoints(dims):
    from dragowing import graph_figure

    positions = {"a": (0,) * dims, "b": (1,) * dims}
    for src, dst in (("a", "b"), ("b", "a")):
        line = graph_figure(positions, [(src, dst)], dims=dims, positions=positions, directed=True)["data"][0]
        for axis in "xyz"[:dims]:
            start, end, gap, _, tip, _, after = line[axis]
            assert gap is None and after is None
            assert tip == pytest.approx(start + .78 * (end - start))
            assert (start, end) == (positions[src][0], positions[dst][0])


def test_shared_matrix_color_range_and_cell_projection():
    from dragowing import (matrix_colors, matrix_figure, heat_color, figure_svg,
                           figure_markdown, figure_fence_spec)
    from copy import deepcopy
    first = [[0, 1], [2, 4]]
    second = [[0, 1], [2, 3]]
    before = deepcopy(first)
    limits = [0, 4]
    colors = matrix_colors(first, color_range=limits)
    assert colors == [[heat_color(v, *limits) for v in row] for row in first]
    assert matrix_colors(second, color_range=limits)[0] == colors[0]
    for rows in (first, second, [[None, 1], [2, 3]]):
        args = dict(x=[0,1], y=[0,1], z=rows, color_range=limits)
        spec = matrix_figure(**args)
        trace = spec["data"][0]
        assert (trace["zmin"], trace["zmax"], trace["zauto"]) == (0,4,False)
        assert trace["z"] == rows and trace["colorscale"][0][1] == heat_color(0,0,4)
        assert trace["colorscale"][-1][1] == heat_color(4,0,4)
        body = "\n".join(figure_markdown("matrix", **args).splitlines()[1:-1])
        assert figure_fence_spec(body) == spec
        assert figure_svg(spec).startswith(b"<svg")
    assert first == before
    for limits in ([1,1], [4,0], [True,4], [-1e308,1e308], [0,3]):
        with pytest.raises(ValueError):
            matrix_colors(first, color_range=limits)
        with pytest.raises(ValueError):
            matrix_figure([0,1], [0,1], first, color_range=limits)
    for rows in ([], [[0],[1,2]], [[None]], [[True]], [[float("inf")]]):
        with pytest.raises(ValueError):
            matrix_colors(rows, color_range=[0,4])




def test_numeric_matrix_provider_preserves_missing_and_rejects_invalid_without_color_range():
    from dragowing import grid_height_figure, heatmap_scene, matrix_colors, matrix_figure
    for value in (True, "1", float("nan"), float("inf"), 10**1000):
        with pytest.raises(ValueError):
            grid_height_figure([[value]])
        with pytest.raises(ValueError):
            matrix_figure(["x"], ["y"], [[value]])
        with pytest.raises(ValueError):
            matrix_colors([[value]], color_range=[0, 1])
        with pytest.raises(ValueError):
            heatmap_scene([[value]])
    assert matrix_figure(["x"], ["y"], [[None]])["data"][0]["z"] == [[None]]
    assert matrix_figure([], [], [])["data"][0]["z"] == []


def test_grid_delegates_to_the_same_matrix_provider_with_stricter_display_limits():
    provider = load_vendored("dragowing_saka_metrics", "vendor/sakanalytics/metrics.py")
    rows = [[-(2**53 - 1), 2**53 - 1]]
    with patch.object(provider, "validate_numeric_matrix", wraps=provider.validate_numeric_matrix) as validate:
        assert research_report.grid_height_figure(rows)["data"][-1]["z"] == rows[0]
        validate.assert_called_once_with(rows, max_rows=64, max_columns=64)
    assert provider.validate_numeric_matrix([[2**53]]) == [[2**53]]
    with pytest.raises(ValueError, match="portable"):
        research_report.grid_height_figure([[2**53]])


def test_editable_heatmap_scene_preserves_source_and_detaches_layer():
    from copy import deepcopy
    from dragowing import heatmap_scene

    source = {"data": [{"type": "heatmap", "z": [[-2.123456789012345, None], [0, 2]],
                        "x": ["列A", "列B"], "y": ["行1", "行2"], "zmin": -4, "zmax": 8}],
              "layout": {"title": {"text": "original"}}}
    original = deepcopy(source)
    scene = heatmap_scene(source)
    layer = scene["layers"][0]
    assert scene["schema"] == "ironmate-image-studio/1"
    assert scene["source"] is source
    assert (layer["z"], layer["xlabels"], layer["ylabels"], layer["low"], layer["high"]) == (
        source["data"][0]["z"], ["列A", "列B"], ["行1", "行2"], -4, 8)
    layer["z"][0][0] = 100
    layer["xlabels"][0] = "edited"
    layer["ylabels"][0] = "edited"
    assert source == original
    assert heatmap_scene(source)["layers"][0]["z"] == original["data"][0]["z"]


def test_editable_heatmap_scene_defaults_and_rejects_invalid_input():
    import pytest
    from dragowing import heatmap_scene

    for source in ([[None, None]], {"z": [[None, None]], "x": None, "y": None}):
        layer = heatmap_scene(source)["layers"][0]
        assert (layer["xlabels"], layer["ylabels"], layer["low"], layer["high"]) == ([0, 1], [0], 0, 1)
        assert layer["z"] == [[None, None]]
    for bad in ([[True]], [[float("inf")]], [[2 ** 53]], [[1e100]], [[2 ** 1024]],
                [[1], [1, 2]], [], {"data": []}, {"z": [[1]], "x": []},
                {"z": [[1]], "zmin": 2, "zmax": 1}):
        with pytest.raises(ValueError):
            heatmap_scene(bad)


def test_multi_series_figure_renders_svg_and_rejects_bad_inputs():
    import pytest
    from dragowing import figure_svg, multi_series_figure

    spec = multi_series_figure(
        [
            {"x": [0.0, 0.5, 1.0], "y": [1.5, 1.0, 0.0], "name": "A", "color": "#f778ba"},
            {"x": [0.0, 0.8, 1.5], "y": [0.0, 0.0, 0.0], "name": "B", "color": "#7ee787", "dash": "dot"},
        ],
        title="Trajectories",
        x_title="x [m]",
        y_title="y [m]",
    )
    assert len(spec["data"]) == 2
    assert spec["data"][0]["line"]["color"] == "#f778ba"
    assert spec["data"][1]["line"]["dash"] == "dot"
    svg = figure_svg(spec).decode("utf-8")
    assert svg.startswith("<svg") and "Trajectories" in svg

    for bad in ([], [{"x": [1, 2], "y": [1]}], [{"x": [1], "y": [1], "mode": "bad"}], [{"x": [float("nan")], "y": [1]}]):
        with pytest.raises(ValueError):
            multi_series_figure(bad)


def test_archify_tree_preserves_parentage_and_labels():
    tree = research_report.archify_tree
    result = tree(["n1", "水", "case"], [("n1", "水"), ("水", "case")], title="条件")
    assert result == {"schema_version": 1, "diagram_type": "tree", "meta": {"title": "条件"},
                      "nodes": [{"id": "n1", "label": "n1"},
                                {"id": "n1_", "label": "水", "parent": "n1"},
                                {"id": "case", "label": "case", "parent": "n1_"}]}
    for edges in ([], [("a", "b"), ("b", "c"), ("a", "c")], [("a", "b"), ("a", "b")],
                  [("a", "b"), ("b", "a")], [("a", "b"), ("b", "missing")]):
        with pytest.raises(ValueError):
            tree(["a", "b", "c"], edges, title="bad")
    graph = dict(nodes=["a", "b"], edges=[("a", "b")], node_labels={"a": "入口", "b": "出口"}, title="経路")
    assert tree(**graph)["nodes"][1]["label"] == "出口"
    assert research_report.graph_figure(**graph)["data"]
