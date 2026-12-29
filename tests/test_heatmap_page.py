"""Heatmap page and back navigation from the locked PySaiyanWeBoo pages dependency."""
import json
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from dragolib import load_vendored


ROOT = Path(__file__).resolve().parents[1]

_cli_args = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")
run_cli = _cli_args.run_cli


@pytest.fixture(scope="module")
def page_html() -> str:
    page = run_cli(ROOT / "scripts/build_heatmap_page.py", cwd=ROOT)
    assert page.returncode == 0, page.stderr
    return page.stdout


def test_heatmap_cli_rejects_duplicate_json_before_scene_export():
    result = run_cli(ROOT / "dragowing.py", "--heatmap", "-", python_options=("-I", "-S"),
                     stdin='{"z":[[1]],"z":[[2]]}')
    assert result.returncode == 1 and not result.stdout
    assert "duplicate JSON key" in result.stderr


def test_heatmap_cli_reads_and_writes_toon():
    """📜 the same matrix as TOON gives the same scene; --to toon writes it back as TOON (Ironmate's dump_toon)."""
    import dragowing as dw
    rng = random.Random()
    z = [[rng.uniform(1, 10) * 10 ** -rng.randint(1, 12) for _ in range(3)] for _ in range(2)]
    matrix = {"z": z, "x": ["朝", "昼", "夜"], "y": ["月", "火"]}
    toon = dw._json_structure().dump_toon(matrix)
    assert not toon.lstrip().startswith("{")
    scenes = {}
    for name, source, to in (("json", json.dumps(matrix), "json"), ("toon", toon, "json"), ("toon-out", toon, "toon")):
        result = run_cli(ROOT / "dragowing.py", "--heatmap", "-", "--to", to, python_options=("-I", "-S"), stdin=source)
        assert result.returncode == 0, result.stderr
        scenes[name] = dw._json_structure().parse_json_or_toon(result.stdout)
    assert scenes["json"] == scenes["toon"] == scenes["toon-out"] == dw.heatmap_scene(matrix)
    assert scenes["json"]["layers"][0]["z"] == z
    bad = run_cli(ROOT / "dragowing.py", "--heatmap", "-", python_options=("-I", "-S"), stdin="z[3]: 1,2\n")
    assert bad.returncode == 1 and not bad.stdout


def test_page_uses_pswb_parts(page_html):
    html = page_html
    assert html.startswith("<!doctype html>")
    assert '<body class="ui-elements" data-ui-theme="modern">' in html and '<main class="ui-page">' in html
    assert 'class="ui-grid" data-heatmap-workspace' in html
    assert 'class="ui-grid hm-grid"' in html and 'class="ui-studio-row hm-actions"' in html
    assert html.index('aria-labelledby="input-heading"') < html.index("data-heatmap-result") < html.index('aria-labelledby="preview-heading"')
    assert "data-ui-theme-switch" in html and 'data-ui-scroll="table"' in html
    assert '<div id="stats" hidden><div class="ui-grid ui-stats">' in html          # 📊 stat_tiles()
    assert html.count('<script type="module">') == 7                              # plus shared pythonRoom
    assert "<script>" not in html                                                    # no classic copy of PySaiyanWeBoo
    assert "ui.pngPayload(bytes)" not in html and "webUiImageStudio" not in html
    assert html.count("function heatmapColor(") == 1
    assert html.count("function matrix(source)") == 1  # PSWB is the only browser parser
    editor = html.rsplit('<script type="module">', 1)[-1]
    assert "ui.heatmapColor(value, low, high, levels, PALETTE)" in editor
    assert "ui.matrix(withMatrix(matrixSource, evaluated.values))" in editor and "function matrix(" not in editor   # 🧮 cells first
    assert "ui.textLayout(" in editor and "ui.textFont(" in editor
    assert "probe.getComputedTextLength()" in editor  # SVG metrics keep redraw canvas-free.
    assert "function textLayout(" not in editor  # PSWB owns wrapping, including Unicode graphemes.
    assert "function heatColor(" not in editor and "serializeSVGForExport" not in editor
    assert "ui.pythonRoom(" in editor and 'module: "ironlib.xlsx_ooxml"' in editor
    assert "bindDrafts(document" in html and "localStorage" not in html.split('<script type="module">')[-1]   # 📝 records.js
    assert "https://myon-bioinformatics.github.io/tools/#image-studio" not in html and "/tools/ironmate/" not in html


def test_cell_table_is_compact(page_html):
    """The declared table widths are compact; actual layout needs a browser (check_cell_paint). A cell keeps one line:
    PSWB's tables wrap anywhere, so at 320px a focused =B1+C1 wrapped in its 80px column, and the blur on 🎨's press lifted
    the paint row from under the pointer. 📏 The size is the サイズ tile's alone, not the status line's too."""
    css = page_html[page_html.index(".hm-cells{width:auto}"):]
    assert ".hm-cells th[data-ref]{" in css and "width:48px" in css and ".hm-cells td{width:80px;white-space:nowrap}" in css
    assert "setStatus(`${paletteLabel} · ${scaleLabel(data.levels)}`" in page_html and "行 × ${cols}列" not in page_html


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_cell_table_is_compact_and_stats_round_to_two_places(page_html):
    """Exercise the generated stats renderer, not an independent rounding expression."""
    script = page_html.rsplit('<script type="module">', 1)[-1]
    code = r"""
const [script, cases] = [process.argv[1], JSON.parse(process.argv[2])];
const chunk = (start, end) => {
  const a = script.indexOf(start), b = script.indexOf(end, a);
  if (a < 0 || b <= a) throw Error("missing generated function: " + start);
  return script.slice(a, b);
};
const tiles = Array.from({length: 4}, () => ({}));
const fields = {stats: {querySelectorAll: selector => {
  if (selector !== ".ui-stat-value") throw Error(selector);
  return tiles;
}}, "legend-bar": {replaceChildren() {}, append() {}},
  "legend-low": {}, "legend-high": {}, "legend-note": {}, legend: {}, "cell-info": {}};
const render = new Function("el", "document", "scaleLabel", "PALETTE",
  chunk("  function fmtNum(", "  function parseCellToken(") +
  chunk("  function renderStatsAndLegend(", "  function renderTable(") +
  "; return renderStatsAndLegend;")(
    id => fields[id], {createElement: () => ({style: {}})}, () => "continuous", ["#000", "#fff"]);
console.log(JSON.stringify(cases.map(z => {
  render({z, xlabels: z[0].map((_, i) => i), low: -10, high: 10, levels: 0}, "test");
  return tiles.map(t => t.textContent);
})));
"""
    cases = [[[6.5, 1, 2.5]], [[1, None], [4, 5]], [[9, -3, 0, 2]], [[0]], [[None, None]]]
    run = subprocess.run(["node", "-e", code, script, json.dumps(cases)],
                         capture_output=True, text=True, check=True, timeout=10)
    assert json.loads(run.stdout) == [
        ["1 × 3", "-10 – 10", "3.33 / 2.50", "0"],
        ["2 × 2", "-10 – 10", "3.33 / 4.00", "1"],
        ["1 × 4", "-10 – 10", "2.00 / 1.00", "0"],
        ["1 × 1", "-10 – 10", "0.00 / 0.00", "0"],
        ["1 × 2", "-10 – 10", "—", "2"],
    ]


def test_matrix_input_uses_the_shared_disclosure_without_samples(page_html):
    assert "data-sample=" not in page_html   # 📚 the tables to try are only the pull-down at the top of the page
    disclosure = page_html.split('<details data-studio-inspector="table-studio">', 1)[1].split("</details>", 1)[0]
    assert 'id="source" form="heatmap-form"' in disclosure
    assert 'id="table-intermediate-view"' in disclosure
    assert '<button class="ui-button" type="submit" form="heatmap-form">' in disclosure
    assert '[[null,null,null],[null,null,null]]</textarea>' in disclosure


def test_tables_to_try_are_the_pull_down_at_the_top(page_html):
    picker = page_html.index('<p class="library-picker"><label for="table-library">📚 ライブラリから選択</label>')
    assert page_html.index('<h1 class="ui-title">') < picker < page_html.index('id="heatmap-form"')
    assert re.findall(r'<option value="([a-z]+)">', page_html[picker:page_html.index("</select>", picker)]) == ["empty", "formulas", "kuku"]
    tables = json.loads(re.search(r'<script type="application/json" id="table-library-tables">(.*?)</script>', page_html)[1])
    assert tables["empty"] == "[[null,null,null],[null,null,null]]" and json.loads(tables["kuku"])["z"][8][8] == 81
    assert json.loads(tables["formulas"])["z"][1][2] == "=SUM(A1:B2)"
    # ✋ a table typed over asks before a picked one replaces it, and the pull-down follows the box
    assert 'window.confirm("編集中の表を、選んだ表で置き換えますか？")' in page_html
    assert 'el("source").addEventListener("input", syncTable)' in page_html


def test_every_draft_field_has_a_records_key(page_html):
    html = page_html
    keys = re.findall(r'data-ui-draft="([^"]+)"', html[:html.index('<script type="module">')])   # the markup, not the modules
    assert sorted(keys) == sorted({"source", "format", "palette", "steps", "zmin", "zmax", "labels", "reverse", "transpose",
                                   "flip-y", "export-axes", "table-appearance", "cell-paint"})


def test_pswb_is_pinned_by_commit_and_not_vendored():
    import tomllib
    pages = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["dependency-groups"]["pages"]
    assert len(pages) == 1 and re.fullmatch(r"pysaiyanweboo @ git\+https://github\.com/myon-bioinformatics/PySaiyanWeBoo@main", pages[0])  # 🔁 follows main; uv.lock records the commit
    assert not [f for f in json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]
                if f["repository"] == "myon-bioinformatics/PySaiyanWeBoo"]


def test_built_page_accepts_portfolio_back_nav(page_html):
    from pswlib import page as pagelib
    with_nav = pagelib.add_back_nav(page_html, [{"label": "← 🧰 Tools", "href": "../../index.html#tools"}], test_id="portfolio-back")
    assert '<main class="ui-page"><nav class="ui-back"' in with_nav and 'data-testid="portfolio-back"' in with_nav


def test_way_in_and_out_moves_into_a_pswb_header(page_html):
    """📂 💾 Under the portfolio's PySaiyanWeBoo header, the page's own way in and out become its rows (``data-chrome-io``)."""
    marked = re.findall(r'id="([\w-]+)"[^>]*\bdata-chrome-io="([^"]+)"', page_html)
    assert marked == [("file", "🌡️ 行列・CSV・Plotly JSON・Excel"), ("xlsx-save", "📊 Excel"),
                      ("copy-csv", "📋 CSV"), ("copy-md", "📋 Markdown 表")]
    assert 'if (io) link.dataset.chromeIo = io;' in page_html
    assert '"🧩 シーン JSON");' not in page_html and '"🖼 SVG");' not in page_html
    assert all(f'id="{name}"' not in page_html for name in ("export-heading", "raster", "b64panel", "copy-svg", "copy-scene", "png"))
    assert 'download("heatmap.csv", new Blob([csvText], { type: "text/csv;charset=utf-8" }));' in page_html   # 🧮 CSV is the portfolio's own row


def test_matrix_original_is_toon_under_a_host_and_json_alone(page_html):
    """📜 Under a host that answers PySaiyanWeBoo's ui-toon (the portfolio's 💾 room runs Ironmate's dump_toon / parse_toon), 💾 keeps
    matrix.toon and 📂 reads a .toon as its JSON; alone, the page keeps matrix.json as before. No TOON grammar lives here."""
    assert 'new CustomEvent("ui-toon", { cancelable: true, detail: { op, input, resolve, reject } })' in page_html
    assert 'if (!toonHost()) return download("matrix.json", json, "行列 JSON（元の順序・数式付き）");' in page_html
    assert 'download("matrix.toon", json, "行列 TOON（元の順序・数式付き）")' in page_html and 'await toonAsk("dump", rawMatrix)' in page_html
    assert 'if (name.endsWith(".toon"))' in page_html and 'await toonAsk("parse", await file.text())' in page_html
    assert 'accept=".toon,.json,' in page_html


# 🧮 The cells' own code, run in Node without a page: formulas, the text they go back into, and the Markdown table.
CELLS = r"""
const [script, cases] = [process.argv[1], JSON.parse(process.argv[2])];
const source = { value: "" };
const code = script.slice(0, script.indexOf("(() => {")).replaceAll("export function ", "function ") + script.slice(script.indexOf("  function fmtNum("), script.indexOf("  function transformData("))
  .replace(/  function parseInputSource[\s\S]*?\n  }\n/, "");
const api = new Function("fail", "el", "draw", "setStatus",
  code + "; return { evaluateSheet, parseTableText, editCell, growSheet, toMarkdown, set: s => { sheet = s; } };")(
  m => { throw Error(m); }, () => source, () => {}, m => { throw Error(m); });
const out = cases.map(([raw, ...edits]) => {
  try {
    if (typeof raw !== "string") return api.evaluateSheet(raw).values;
    source.value = raw;
    const mode = typeof edits[0] === "string" ? edits.shift() : "auto";
    const parsed = { source: api.parseTableText(raw, mode) };
    for (const [r, c, written] of edits) {
      parsed.matrixSource = parsed.source;
      api.set({ parsed, raw: parsed.source.z });
      if (r < 0) api.growSheet(1, 0); else api.editCell(r, c, written);
      parsed.source = api.parseTableText(source.value, mode);
    }
    return source.value;
  } catch (error) { return "ERR " + error.message; }
});
out.push(api.toMarkdown({ xlabels: ["朝", "a|b"], ylabels: ["月"], z: [[1, null]] }));
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_cells_evaluate_and_go_back_into_the_text(page_html):
    script = page_html.rsplit('<script type="module">', 1)[-1]
    sheets = [[[1, 2, "=A1+B1"], [3, None, "=SUM(A1:B2)"]], [["=AVERAGE(A2:A3)*2"], [2], [4]],
              [[2, "=-A1^2+ROUND(10/3,2)", "=MAX(A1,B1)"]], [["=B1", "=A1"]], [[1, "=A1/0"]], [[1, "=FOO(A1)"]], [[1, "=C9"]],
              [[2, "=A1^3^2", "=2^-A1^2", "=2*A1^2"]]]
    cases = [[sheet] for sheet in sheets] + [["曜日,朝,夜\n月,1,2\n火,3,", [1, 1, "=A1+B1"]],
                                             ["1,2\n3,4", [0, 1, "=SUM(A1,A2)"], [-1, 0, ""]]]
    run = subprocess.run(["node", "-e", CELLS, script, json.dumps(cases)], capture_output=True, text=True, check=True)
    got = json.loads(run.stdout)
    assert got[:3] == [[[1, 2, 3], [3, None, 6]], [[6], [2], [4]], [[2, 7.33, 7.33]]]
    assert got[3:7] == ["ERR A1: 循環参照です", "ERR B1: 0 で割っています",
                        "ERR B1: FOO は使えない関数です（SUM・COUNT・AVERAGE・MIN・MAX・ABS・SQRT・ROUND）", "ERR B1: C9 は表の外です"]
    assert got.pop(7) == [[2, 64, 0.0625, 8]]                              # ^ runs left to right and a sign binds first, as in Excel
    assert got[7] == "曜日,朝,夜\n月,1,2\n火,3,=A1+B1"                     # labels stay; A1 is the first number
    assert got[8] == '1,"=SUM(A1,A2)"\n3,4\n,'                             # a comma is quoted; ➕ adds an empty row
    assert got[9] == "|  | 朝 | a\\|b |\n| --- | --- | --- |\n| 月 | 1 |  |\n"


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
@pytest.mark.parametrize(
    ("src", "expected"),
    [
        ("曜日,朝,夜\n月,1,2\n火,3,4", "曜日,朝,夜\n月,1,2\n火,3,4\n行 3,,"),
        ("曜日\t朝\t夜\n月\t1\t2\n火\t3\t4", "曜日\t朝\t夜\n月\t1\t2\n火\t3\t4\n行 3\t\t"),
    ],
)
def test_add_row_keeps_delimited_row_labels(page_html, src, expected):
    script = page_html.rsplit('<script type="module">', 1)[-1]
    cases = [[src, [-1, 0, ""]]]
    run = subprocess.run(["node", "-e", CELLS, script, json.dumps(cases)], capture_output=True, text=True, check=True)
    assert json.loads(run.stdout)[0] == expected


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
@pytest.mark.parametrize(
    ("src", "edits", "expected"),
    [
        ("1\t2\n3\t4", [[-1, 0, ""], [2, 0, "5"]], "1\t2\n3\t4\n5\t"),
        ("1\t2\n\t\n3\t4", [[1, 1, "9"]], "1\t2\n\t9\n3\t4"),
        ("1\t2\r\n\t\r\n3\t4", [[1, 1, "9"]], "1\t2\n\t9\n3\t4"),
        ("1,2\n\t\n3,4", [[1, 0, "5"]], "1,2\n5,4"),
        ("1\t2\n\n3\t4", [[1, 0, "5"]], "1\t2\n5\t4"),
        ("1\t2\t3\n\t\n4\t5\t6", [], "ERR 各行の列数が揃っていません"),
        ("曜日\t朝\t夜\n月\t1\t2", [[-1, 0, ""], [1, 1, "=A1+B1"]], "曜日\t朝\t夜\n月\t1\t2\n行 2\t\t=A1+B1"),
        ("1\n2", [[-1, 0, ""], [2, 0, "5"]], "1\n2\n5"),
        ("1\n2\n3", [[1, 0, ""], [2, 0, "9"]], "1\nnull\n9"),
        ("1\t2", [[0, 0, ""], [0, 1, ""]], "null\t"),
        ("1\t2", [[0, 0, ""], [0, 1, ""], [0, 1, "9"]], "\t9"),
        ("1", [[0, 0, ""]], "null"),
        ("朝\n1\n2", [[0, 0, ""]], "朝\nnull\n2"),
        ("1,2", [[0, 0, ""], [0, 1, ""]], ","),
        ('曜日\t朝\n"月\t祝"\t1', ["tsv-quoted", [0, 0, "2"]], '曜日\t朝\n"月\t祝"\t2'),
        ('曜日\t朝\n"月"\t1', ["tsv-literal", [0, 0, "2"]], '曜日\t朝\n"月"\t2'),
        ('曜日\t朝\n"月支店\t1', ["tsv-literal", [0, 0, "2"]], '曜日\t朝\n"月支店\t2'),
        ('曜日\t朝\n"月"\t1', ["tsv"], "ERR TSVの引用符の扱いを入力形式で選んでください（原文は変更していません）"),
        ('曜日\t朝\n"月支店\t1', [], "ERR TSVの引用符の扱いを入力形式で選んでください（原文は変更していません）"),
        ('曜日,朝\n"月"x,1', [], "ERR 引用符の後に不正な文字があります"),
        ("1,2\n3,\"4", [], "ERR CSV の引用符が閉じられていません（複数行セルは未対応）"),
        ("1,2\n\"3,4", [], "ERR CSV の引用符が閉じられていません（複数行セルは未対応）"),
        ("曜日,朝\n\"月,祝\",1", [[0,0,"2"]], "曜日,朝\n\"月,祝\",2"),
        ("曜日,朝\n\"月\"\"祝\",1", [[0,0,"2"]], "曜日,朝\n\"月\"\"祝\",2"),
        ("曜日,朝\n\"月\n祝\",1", [], "ERR CSV の引用符が閉じられていません（複数行セルは未対応）"),
        ("1,\"=SUM(A1,A1)\"", [[0,0,"2"]], "2,\"=SUM(A1,A1)\""),
    ],
)
def test_delimited_missing_rows_keep_cell_coordinates(page_html, src, edits, expected):
    script = page_html.rsplit('<script type="module">', 1)[-1]
    cases = [[src, *edits]]
    run = subprocess.run(["node", "-e", CELLS, script, json.dumps(cases)], capture_output=True, text=True, check=True)
    assert json.loads(run.stdout)[0] == expected


# The page's actual JS evaluator and transform exercise the real Ironmate
# writer/reader in an isolated subprocess (the same pinned source as the room).
MATRIX_VIEWS = r"""
const [script, matrix] = [process.argv[1], JSON.parse(process.argv[2])];
const cells = script.slice(script.indexOf("  const colName"), script.indexOf("  const matrixOf"));
const transform = script.slice(script.indexOf("  function transformData("), script.indexOf("  function applyPalette("));
const csv = script.slice(0, script.indexOf("(() => {")).replaceAll("export function ", "function ") + script.slice(script.indexOf("  function toCSV("), script.indexOf("  // 📝 PySaiyanWeBoo"));
const api = new Function("fail", "clone", cells + transform + csv + "; return {evaluateSheet, transformData, toCSV};")(
  m => { throw Error(m); }, x => JSON.parse(JSON.stringify(x)));
try {
  const data = {z:api.evaluateSheet(matrix.z).values, xlabels:matrix.x, ylabels:matrix.y};
  console.log(JSON.stringify([false,true].flatMap(f => [false,true].map(t => api.toCSV(api.transformData(data,t,f))))));
} catch (error) { console.log(JSON.stringify("ERR " + error.message)); }
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_ironmate_matrix_roundtrip_keeps_csv_view_and_raw_formulas(page_html):
    script = page_html.rsplit('<script type="module">', 1)[-1]
    matrix = {"z": [[1, None, "=SUM(A1:B2)"], [-2.5, "=ROUND(A2,0)", "=A1+B1"]],
              "x": ["朝", "昼", "夜"], "y": ["月", "火"]}
    # Use the provider's real XLSX package, not a mock or JSON-only roundtrip.
    code = """
import json, sys
from ironlib.xlsx_ooxml import matrix_from_base64, matrix_to_base64, read_spec
import base64
source = sys.stdin.read()
exported = matrix_to_base64(source)
print(json.dumps({"roundtrip": json.loads(matrix_from_base64(exported)),
                  "workbook": read_spec(base64.b64decode(exported))}, ensure_ascii=False))
"""
    vendor = ROOT / "vendor" / "ironmate"
    bridge = subprocess.run([sys.executable, "-S", "-c", code], cwd=vendor, input=json.dumps(matrix),
                            capture_output=True, text=True, check=True)
    result = json.loads(bridge.stdout)
    assert result["roundtrip"] == matrix
    rows = result["workbook"]["sheets"][0]["rows"]
    assert rows[1][3] == {"f": "SUM(B2:C3)"}
    assert rows[2][2] == {"f": "ROUND(B3,0)"}
    assert rows[2][3] == {"f": "B2+C2"}
    def views(source):
        run = subprocess.run(["node", "-e", MATRIX_VIEWS, script, json.dumps(source)],
                             capture_output=True, text=True, check=True)
        return json.loads(run.stdout)
    expected = [",朝,昼,夜\n月,1,,-4.5\n火,-2.5,-3,\n",
                ",月,火\n朝,1,-2.5\n昼,,-3\n夜,-4.5,\n",
                ",朝,昼,夜\n火,-2.5,-3,\n月,1,,-4.5\n",
                ",火,月\n朝,-2.5,1\n昼,-3,\n夜,,-4.5\n"]
    assert views(matrix) == expected == views(result["roundtrip"])
    cyclic = {"z":[["=B1","=A1"]],"x":["a","b"],"y":["c"]}
    assert "循環参照" in views(cyclic)
    # Excel ROUND uses half away from zero, including negative digits.
    assert views({"z":[["=ROUND(-2.5,0)","=ROUND(-1.005,2)","=ROUND(-25,-1)"]],
                  "x":[0,1,2],"y":[0]})[0] == ",0,1,2\n0,-3,-1.01,-30\n"


def test_excel_embeds_only_pinned_ironmate_sources(page_html, tmp_path):
    # The source bundle is reproducible and goes into the existing Python room
    # only on Excel operations, with the same files verified by vendor.lock.
    editor = page_html.rsplit('<script type="module">', 1)[-1]
    assert 'el("xlsx-sources").textContent' in editor
    supplied = json.loads(page_html.split('<script type="application/json" id="xlsx-sources">', 1)[1].split("</script>", 1)[0])
    assert set(supplied) == {"ironlib/" + name for name in (
        "__init__.py", "xlsx_spec.py", "xlsx_ooxml.py", "xml_structure.py", "json_structure.py")}
    (tmp_path / "ironlib").mkdir()
    for filename, source in supplied.items():
        assert source == (ROOT / "vendor/ironmate" / filename).read_text(encoding="utf-8")
        (tmp_path / filename).write_text(source, encoding="utf-8")
    # The room must work with only the embedded Python files. Neither a
    # second z key nor a missing JSON reader may silently change the workbook.
    code = """
import sys
sys.path.insert(0, sys.argv[1])
from ironlib.xlsx_ooxml import matrix_to_base64
assert matrix_to_base64('{"z":[[1]],"x":["x"],"y":["y"]}')
try:
    matrix_to_base64('{"z":[[1]],"z":[[2]],"x":["x"],"y":["y"]}')
except ValueError as exc:
    assert "duplicate" in str(exc)
else:
    raise AssertionError("duplicate matrix accepted")
"""
    subprocess.run([sys.executable, "-I", "-S", "-c", code, str(tmp_path)], check=True, cwd=tmp_path)
    # The actual Portfolio joins this page into its existing PSWB views host.
    from pswlib import views as viewslib
    joined = viewslib.views_html([{"source": "tools/heatmap/index.html", "document": page_html,
                             "repository": "myon-bioinformatics/DRAgoWing"}])
    assert json.loads(joined.split('<script type="application/json" id="xlsx-sources">', 1)[1].split("</script>", 1)[0]) == supplied


# 🎨 The page's own cellPaint (Ironmate's matrix `colors`): exact shape for a saved file, fitted for a draft or a resized sheet.
PAINT = r"""
const [script, cases] = [process.argv[1], JSON.parse(process.argv[2])];
const code = script.slice(script.indexOf("  function cellPaint("), script.indexOf("  function transformData("));
const cellPaint = new Function("fail", code + "; return cellPaint;")(m => { throw Error(m); });
console.log(JSON.stringify(cases.map(args => { try { return cellPaint(...args); } catch (error) { return "ERR " + error.message; } })));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_cell_paint_is_ironmates_colors_kept_apart_from_values(page_html):
    script = page_html.rsplit('<script type="module">', 1)[-1]
    bad = "ERR 🎨 colors は z と同じ形で、#RRGGBB か null にしてください"
    cases = [[None, 2, 2], [[[None, "#ffcc00"], [None, ""]], 2, 2], [[[None, None], [None, None]], 2, 2],
             [[["#FFCC00"]], 2, 2], [[["red", None]], 1, 2], [[["#FFCC00", None, "#00aa88"]], 2, 2, False],
             [[["red", "#00AA88"]], 1, 2, False], ["#FFCC00", 1, 1, False]]
    run = subprocess.run(["node", "-e", PAINT, script, json.dumps(cases)], capture_output=True, text=True, check=True)
    assert json.loads(run.stdout) == [None, [[None, "#FFCC00"], [None, None]], None, bad, bad,
                                      [["#FFCC00", None], [None, None]], [[None, "#00AA88"]], None]
    editor = script
    # 🌈 the value palette and 🎨 the paint are two operations: the SVG cell keeps its value colour and gets a frame,
    # the workbook gets the paint as `colors`, CSV and Markdown stay values only.
    assert 'rect.setAttribute("data-paint", painted);' in editor and '"data-paint-cell"' in editor
    assert 'excelCall("matrix_to_base64", JSON.stringify(snapshot.workbook))' in editor
    assert "function toCSV(data)" in editor and "paint" not in editor[editor.index("function toCSV(data)"):editor.index("// 📝 PySaiyanWeBoo")]
    assert all(f'id="{name}"' in page_html for name in ("paint-color", "paint-cell", "unpaint-cell", "unpaint-all", "paint-target"))


def tiny(rng: random.Random) -> float:
    """A×10^-N with A and N drawn at random, not a hand-picked 1e-3 / 1e-6 ladder."""
    return round(rng.uniform(1, 10), rng.randint(0, 6)) * 10 ** -rng.randint(0, 12)


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
@pytest.mark.parametrize("seed", range(5))
def test_repainting_keeps_values_and_formulas(page_html, seed):
    """🎨 → 🌈: whatever colors the cells carry, the Excel workbook keeps the same z (numbers and formulas), x and y, and the page's
    own evaluator draws the same CSV in every transpose / flip. Only `colors` changes."""
    rng = random.Random(seed)
    rows, cols = rng.randint(1, 4), rng.randint(2, 4)
    z = [[tiny(rng) * rng.choice((1, -1)) if rng.random() > .15 else None for _ in range(cols)] for _ in range(rows)]
    z[-1][-1] = f"=SUM(A1:A{rows})*2"                                    # column A never holds the formula (cols >= 2)
    matrix = {"z": z, "x": [f"列{c}" for c in range(cols)], "y": [f"行{r}" for r in range(rows)]}
    paints = [None] + [[[rng.choice((None, "#%06X" % rng.randrange(1 << 24))) for _ in range(cols)] for _ in range(rows)]
                       for _ in range(3)]
    code = """
import json, sys
from ironlib.xlsx_ooxml import matrix_from_base64, matrix_to_base64
out = []
for source in json.load(sys.stdin):
    out.append(json.loads(matrix_from_base64(matrix_to_base64(json.dumps(source)))))
print(json.dumps(out))
"""
    painted = [matrix | ({"colors": colors} if colors else {}) for colors in paints]
    bridge = subprocess.run([sys.executable, "-S", "-c", code], cwd=ROOT / "vendor" / "ironmate", input=json.dumps(painted),
                            capture_output=True, text=True, check=True)
    script = page_html.rsplit('<script type="module">', 1)[-1]
    views = lambda source: subprocess.run(["node", "-e", MATRIX_VIEWS, script, json.dumps(source)],
                                          capture_output=True, text=True, check=True).stdout
    plain = views(matrix)
    assert not plain.startswith('"ERR')
    for sent, kept in zip(painted, json.loads(bridge.stdout)):          # (TOON is Ironmate's own round trip, tested there)
        assert {key: kept[key] for key in ("z", "x", "y")} == matrix          # 🧮 values and formulas untouched
        assert kept.get("colors") == sent.get("colors")                        # 🎨 the paint is exactly what was set
        assert views(kept) == plain                                            # 🌈 the drawn values are the same

IMPORTS = r"""
const assert = require("node:assert/strict");
const script = process.argv[1];
const chunk = (start, end) => script.slice(script.indexOf(start), script.indexOf(end, script.indexOf(start)));
const fields = { source: {value: '{"z":[[2,"=A1*3",null]]}'}, format: {value: "json"}, file: {} };
const el = id => fields[id];
let paint = null, tableAppearance = {}, drawCount = 0, cleared = 0, status = [];
let draftRevision = 0, importSequence = 0;
const draw = () => { drawCount++; draftRevision++; };
const clearOutput = () => { cleared++; };
const setStatus = (message, error) => status.push({message, error});
const fail = text => { throw Error(text); };
const tableAppearancePatch = value => value || {};
const waiting = new Map();
const toonAsk = (op, text) => new Promise((resolve, reject) => waiting.set(text, {resolve, reject}));
const begin = text => {
  const pending = fields.file.onchange({target: {files: [{name: "matrix.toon", size: 10, text: async () => text}]}});
  return {pending};
};
eval(chunk("  function cellPaint(", "  function transformData(") +
     chunk("  function takeSaved(", script.includes("  let draftRevision") ? "  let draftRevision" : "  function draw(") +
     chunk('  el("file").onchange', "\n  draw();\n})();"));

(async () => {
  const parsed = {z:[[2, "=A1*3", null]], colors:[[null, "#008800", "#123456"]]};
  const roundtrip = begin("initial");
  await Promise.resolve();
  waiting.get("initial").resolve(parsed);
  await roundtrip.pending;
  assert.deepEqual(JSON.parse(el("source").value).z, parsed.z);
  assert.deepEqual(paint, parsed.colors);

  const editing = begin("editing");
  await Promise.resolve();
  el("source").value = '{"z":[[2,"=A1*4",null]]}';
  waiting.get("editing").resolve(parsed);
  await editing.pending;
  assert.equal(JSON.parse(el("source").value).z[0][1], "=A1*4");

  const painting = begin("painting");
  await Promise.resolve();
  paint = [[null, "#AA7700", "#123456"]];
  draw();
  waiting.get("painting").resolve(parsed);
  await painting.pending;
  assert.equal(paint[0][1], "#AA7700");

  const oldest = begin("oldest");
  await Promise.resolve();
  const newest = begin("newest");
  await Promise.resolve();
  waiting.get("newest").resolve(parsed);
  await newest.pending;
  waiting.get("oldest").reject(Error("old parse failed"));
  await oldest.pending;
  assert.deepEqual(paint, parsed.colors);
  assert.equal(cleared, 0);
  assert.equal(drawCount, 3);
})().catch(error => { console.error(error); process.exitCode = 1; });
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_delayed_import_keeps_newer_formula_paint_and_file(page_html):
    script = page_html.rsplit('<script type="module">', 1)[-1]
    subprocess.run(["node", "-e", IMPORTS, script], capture_output=True, text=True, check=True)
