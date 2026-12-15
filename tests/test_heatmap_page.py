"""Heatmap page and back navigation from the locked PySaiyanWeBoo pages dependency."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from draglib import load_vendored


ROOT = Path(__file__).resolve().parents[1]

_cli_args = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")
run_cli = _cli_args.run_cli


@pytest.fixture(scope="module")
def page_html() -> str:
    page = run_cli(ROOT / "scripts/build_heatmap_page.py", cwd=ROOT)
    assert page.returncode == 0, page.stderr
    return page.stdout


def test_page_uses_pswb_parts(page_html):
    html = page_html
    assert html.startswith("<!doctype html>")
    assert '<body class="ui-elements" data-ui-theme="modern">' in html and '<main class="ui-page">' in html
    assert "data-ui-theme-switch" in html and 'data-ui-scroll="table"' in html
    assert '<div id="stats" hidden><div class="ui-grid ui-stats">' in html          # 📊 stat_tiles()
    assert html.count('<script type="module">') == 6                              # ui, scroll, records, theme, imagestudio, the page
    assert "<script>" not in html                                                    # no classic copy of PySaiyanWeBoo
    assert "ui.pngPayload(bytes)" in html and "webUiImageStudio" not in html         # 🔡 Named export from imagestudio.js
    assert html.count("function heatmapColor(") == 1
    assert html.count("function matrix(source)") == 1  # PSWB is the only browser parser
    editor = html.rsplit('<script type="module">', 1)[-1]
    assert "ui.heatmapColor(value, low, high, levels, PALETTE)" in editor
    assert "ui.matrix(withMatrix(matrixSource, evaluated.values))" in editor and "function matrix(" not in editor   # 🧮 cells first
    assert "ui.textLayout(" in editor and "ui.textFont(" in editor
    assert "probe.getComputedTextLength()" in editor  # SVG metrics keep redraw canvas-free.
    assert "function textLayout(" not in editor  # PSWB owns wrapping, including Unicode graphemes.
    assert "palette: [...PALETTE]" in editor and "function heatColor(" not in editor
    assert "bindDrafts(document" in html and "localStorage" not in html.split('<script type="module">')[-1]   # 📝 records.js
    assert "https://myon-bioinformatics.github.io/tools/#image-studio" in html and "/tools/ironmate/" not in html


def test_every_draft_field_has_a_records_key(page_html):
    html = page_html
    keys = re.findall(r'data-ui-draft="([^"]+)"', html[:html.index('<script type="module">')])   # the markup, not the modules
    assert sorted(keys) == sorted({"source", "format", "palette", "steps", "zmin", "zmax", "labels", "reverse", "transpose",
                                   "flip-y", "export-axes", "size"})


def test_pswb_is_pinned_by_commit_and_not_vendored():
    import tomllib
    pages = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["dependency-groups"]["pages"]
    assert len(pages) == 1 and re.fullmatch(r"pysaiyanweboo @ git\+https://github\.com/myon-bioinformatics/PySaiyanWeBoo@main", pages[0])  # 🔁 follows main; uv.lock records the commit
    assert not [f for f in json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]
                if f["repository"] == "myon-bioinformatics/PySaiyanWeBoo"]


def test_built_page_accepts_portfolio_back_nav(page_html):
    import pysaiyanweboo as ui
    with_nav = ui.add_back_nav(page_html, [{"label": "← 🧰 Tools", "href": "../../index.html#tools"}], test_id="portfolio-back")
    assert '<main class="ui-page"><nav class="ui-back"' in with_nav and 'data-testid="portfolio-back"' in with_nav


def test_way_in_and_out_moves_into_a_pswb_header(page_html):
    """📂 💾 Under the portfolio's PySaiyanWeBoo header, the page's own way in and out become its rows (``data-chrome-io``)."""
    marked = re.findall(r'id="([\w-]+)"[^>]*\bdata-chrome-io="([^"]+)"', page_html)
    assert marked == [("file", "🌡️ 行列・CSV・Plotly JSON"), ("copy-svg", "📋 SVG"), ("copy-scene", "📋 シーン JSON"),
                      ("copy-csv", "📋 CSV"), ("copy-md", "📋 Markdown 表"), ("png", "🖼 PNG")]
    assert 'if (io) link.dataset.chromeIo = io;' in page_html
    assert '"🧩 シーン JSON");' in page_html and '"🖼 SVG");' in page_html
    assert 'download("heatmap.csv", new Blob([csvText], { type: "text/csv;charset=utf-8" }));' in page_html   # 🧮 CSV is the portfolio's own row


# 🧮 The cells' own code, run in Node without a page: formulas, the text they go back into, and the Markdown table.
CELLS = r"""
const [script, cases] = [process.argv[1], JSON.parse(process.argv[2])];
const source = { value: "" };
const code = script.slice(script.indexOf("  function fmtNum("), script.indexOf("  function transformData("))
  .replace(/  function parseInputSource[\s\S]*?\n  }\n/, "");
const api = new Function("fail", "el", "draw", "setStatus",
  code + "; return { evaluateSheet, parseTableText, editCell, growSheet, toMarkdown, set: s => { sheet = s; } };")(
  m => { throw Error(m); }, () => source, () => {}, m => { throw Error(m); });
const out = cases.map(([raw, ...edits]) => {
  try {
    if (typeof raw !== "string") return api.evaluateSheet(raw).values;
    source.value = raw;
    const parsed = { source: api.parseTableText(raw, "auto") };
    for (const [r, c, written] of edits) {
      parsed.matrixSource = parsed.source;
      api.set({ parsed, raw: parsed.source.z });
      if (r < 0) api.growSheet(1, 0); else api.editCell(r, c, written);
      parsed.source = api.parseTableText(source.value, "auto");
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
              [[2, "=-A1^2+ROUND(10/3,2)", "=MAX(A1,B1)"]], [["=B1", "=A1"]], [[1, "=A1/0"]], [[1, "=FOO(A1)"]], [[1, "=C9"]]]
    cases = [[sheet] for sheet in sheets] + [["曜日,朝,夜\n月,1,2\n火,3,", [1, 1, "=A1+B1"]],
                                             ["1,2\n3,4", [0, 1, "=SUM(A1,A2)"], [-1, 0, ""]]]
    run = subprocess.run(["node", "-e", CELLS, script, json.dumps(cases)], capture_output=True, text=True, check=True)
    got = json.loads(run.stdout)
    assert got[:3] == [[[1, 2, 3], [3, None, 6]], [[6], [2], [4]], [[2, 7.33, 7.33]]]
    assert got[3:7] == ["ERR A1: 循環参照です", "ERR B1: 0 で割っています",
                        "ERR B1: FOO は使えない関数です（SUM・COUNT・AVERAGE・MIN・MAX・ABS・SQRT・ROUND）", "ERR B1: C9 は表の外です"]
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
