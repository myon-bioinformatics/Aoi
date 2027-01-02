"""Check heatmap exports and browser readability through canonical BTK APIs.

Run in BrowserTestKit's existing browser group; no consumer driver or dependency.
Axis/legend and numeric cell paint use observe_svg_text with their declared
backgrounds. Geometry is shared, while labels/data/export policy is local.
"""
import argparse, base64, hashlib, importlib.metadata, io, json, os, subprocess, sys, zipfile
from pathlib import Path


CHECK = r"""
async () => {
  if (document.querySelector('#stats .ui-stat-value').textContent !== '2 × 3' ||
      !document.querySelector('a[download="matrix.json"]') ||
      document.querySelectorAll('#view rect[data-cell]').length !== 6) throw Error('initial 2x3 editor is missing');
  const cell = (id) => document.querySelector(`#view [data-cell="${id}"]`);
  const worked = async () => {                       // 🐍 the formulas' values come from the page's Python room
    for (let i = 0; document.querySelector("[data-waiting]"); i++) {
      if (i > 1800 || document.querySelector("#status").hasAttribute("data-error")) throw Error("no formula values: " + document.querySelector("#status").textContent);
      await new Promise(done => setTimeout(done, 100));
    }
  };
  const draftInspector = document.querySelector('[data-studio-inspector="table-studio"]');
  const sourceInput = document.querySelector("#source");
  if (draftInspector.open || !draftInspector.contains(sourceInput) || document.querySelector("[data-sample]") ||
      JSON.parse(sourceInput.value).flat().some(v => v !== null)) throw Error("draft is not blank or source is outside shared intermediate data");
  sourceInput.value = "[[0,1,2],[3,null,4]]";
  document.querySelector("#heatmap-form").requestSubmit();
  const firstRowY = Number(cell("0,0").getAttribute("y"));
  const heading = document.querySelector('#view [data-axis="column"] tspan');
  if (!heading || Number(heading.getAttribute("y")) >= firstRowY ||
      Number(cell("1,0").getAttribute("y")) <= firstRowY) throw Error('column labels or row order moved');
  if (document.querySelector("#palette").value !== "white" ||
      cell("0,0").getAttribute("fill").toUpperCase() !== "#FFFFFF" ||
      cell("0,1").getAttribute("fill").toUpperCase() !== "#FFFFFF" ||
      cell("1,1").getAttribute("fill") !== "none") throw Error('white mode lost colour or missing-value semantics');
  const tableVal = [...document.querySelectorAll("#data-table td")].map(x => x.textContent);
  for (const value of document.querySelectorAll("#view [data-value-cell]")) {
    const [row, col] = value.dataset.valueCell.split(",").map(Number);
    if (tableVal[row * 3 + col] !== value.textContent) throw Error("white SVG changed the numeric data");
  }
  let canvases = 0;
  const create = document.createElement.bind(document);
  document.createElement = (tag, ...args) => {
    if (tag === "canvas") canvases++;
    return create(tag, ...args);
  };

  // 1. Labeled preview + CSV sample + transpose + zmin/zmax + cell click
  if (document.querySelector("#raster,#b64panel,#copy-scene,#copy-svg,#export-heading") ||
      document.querySelector('a[download="scene.json"],a[download="heatmap.svg"]')) throw Error("legacy image controls or downloads remain");
  document.querySelector("#export-axes").checked = true;
  sourceInput.value = "曜日,朝,昼,夜\n月,12,24,18\n火,15,,22\n水,9,30,14";
  document.querySelector("#heatmap-form").requestSubmit();
  if (document.querySelector("#stats .ui-stat-value").textContent !== "3 × 3") throw Error("CSV parse failed");
  if (!document.querySelector("#view svg").textContent.includes("朝")) throw Error("missing axis labels in SVG");

  document.querySelector("#palette").value = "cividis";
  document.querySelector("#palette").dispatchEvent(new Event("change"));
  if (!document.querySelector("#status").textContent.includes("Cividis")) throw Error("palette switch failed");

  document.querySelector("#transpose").click();
  document.querySelector("#zmin").value = "0";
  document.querySelector("#zmax").value = "40";
  document.querySelector("#zmax").dispatchEvent(new Event("change"));
  if (!document.querySelectorAll("#stats .ui-stat-value")[1].textContent.includes("0 – 40")) throw Error("zmin/zmax failed");

  const firstCell = document.querySelector("#view rect[data-cell]");
  firstCell.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  if (!document.querySelector("#cell-info").textContent.includes("選択セル")) throw Error("cell inspector failed");

  const colors = () => [...document.querySelectorAll("#view rect[data-cell]")].map(rect => rect.getAttribute("fill"));
  const forward = colors();
  document.querySelector("#reverse-palette").click();
  if (JSON.stringify(forward) === JSON.stringify(colors())) throw Error("reverse palette did not change the preview");
  // 2. PSWB theme switch
  const themeSel = document.querySelector("[data-ui-theme-switch]");
  themeSel.value = "github-like";
  themeSel.dispatchEvent(new Event("change"));
  if (document.body.dataset.uiTheme !== "github-like") throw Error("PSWB theme switch failed");

  // 3. Wide matrix stays inside mobile viewport (no document-level horizontal overflow)
  const wideRow = Array.from({ length: 24 }, (_, i) => i);
  document.querySelector('#transpose').checked = false;
  document.querySelector("#source").value = JSON.stringify([wideRow, wideRow]);
  document.querySelector("#format").value = "json";
  document.querySelector("form").requestSubmit();
  if (document.querySelectorAll('#view [data-axis="column"]').length !== 24) throw Error('wide matrix lost column labels');
  if (document.documentElement.scrollWidth > window.innerWidth) {
    throw Error("horizontal overflow on mobile: " + document.documentElement.scrollWidth + " > " + window.innerWidth);
  }

  // 4. The shared parser sees the selected trace and retains its original matrix.
  document.querySelector("#transpose").checked = false;
  document.querySelector("#flip-y").checked = false;
  document.querySelector("#zmin").value = "";
  document.querySelector("#zmax").value = "";
  const original = {data:[null,{type:"scatter",x:[0]}, {type:"heatmap",z:[[1,null,3]],x:["a","b","c"],y:["row"]}]};
  document.querySelector("#source").value = JSON.stringify(original);
  document.querySelector("form").requestSubmit();
  const shared = await (await fetch(document.querySelector('a[download="matrix.json"]').href)).json();
  if (JSON.stringify(shared) !== JSON.stringify({z:[[1,null,3]],x:["a","b","c"],y:["row"]}) ||
      JSON.stringify(JSON.parse(document.querySelector("#source").value)) !== JSON.stringify(original)) throw Error("shared matrix parser lost data or original source");
  document.querySelector("#source").value = "[[1,2],[3]]";
  document.querySelector("form").requestSubmit();
  if (!document.querySelector("#status").hasAttribute("data-error") ||
      document.querySelector('a[download="matrix.json"]')) throw Error("ragged matrix was accepted");

  // 6. 🧮 Cells: a formula draws its value, an edited cell goes back into the text, ➕ adds a row.
  document.querySelector("#format").value = "auto";
  document.querySelector("#source").value = "1,2\n3,=A1+B1*2";
  document.querySelector("form").requestSubmit();
  if (document.querySelector("#data-table td[data-formula]").textContent !== "⏳" || !document.querySelector("#status").textContent.includes("⏳") ||
      document.querySelector("#downloads a")) throw Error("a formula without its value was shown or offered as a file");
  await worked();
  cell("1,1").dispatchEvent(new MouseEvent("click", {bubbles:true}));
  if (!document.querySelector("#cell-info").textContent.includes("式: =A1+B1*2")) throw Error("SVG lost authored formula");
  if (!document.querySelector("#status").textContent.includes("式 1")) throw Error("formula was not counted");
  let formulaCell = document.querySelector('#data-table td[data-formula]');
  if (!formulaCell || formulaCell.textContent !== "5") throw Error("formula value is not 5: " + formulaCell?.textContent);
  const firstTd = document.querySelector("#data-table td[contenteditable]");
  firstTd.focus();
  firstTd.textContent = "=B1*3";
  firstTd.blur();
  await worked();
  if (document.querySelector("#source").value !== "=B1*3,2\n3,=A1+B1*2") throw Error("cell edit was not written back: " + document.querySelector("#source").value);
  formulaCell = document.querySelectorAll('#data-table td[data-formula]')[1];
  if (formulaCell.textContent !== "10") throw Error("dependent formula did not follow: " + formulaCell.textContent);
  document.querySelector("#add-row").click();
  await worked();
  if (document.querySelector("#stats .ui-stat-value").textContent !== "3 × 2" ||
      document.querySelector("#source").value !== "=B1*3,2\n,\n3,=A1+B1*2") throw Error("➕ row failed: " + document.querySelector("#source").value);   // after 🎯 A1
  const lastTd = [...document.querySelectorAll("#data-table td[contenteditable]")].at(-1);
  lastTd.focus();                                             // 🎯 B3: ➖ takes that row away again
  lastTd.blur();
  document.querySelector("#del-row").click();
  await worked();
  if (document.querySelector("#source").value !== "=B1*3,2\n,") throw Error("➖ row failed: " + document.querySelector("#source").value);
  const corner = document.querySelector("#data-table th[data-name=name]");
  corner.focus();
  corner.textContent = "出欠";
  corner.blur();
  await worked();
  if (JSON.parse(document.querySelector("#source").value).name !== "出欠" || document.querySelector("#data-table th[data-name=name]").textContent !== "出欠")
    throw Error("🏷️ table name failed: " + document.querySelector("#source").value);

  const originalMatrix = {z: [[1, null, "=A1+2"], [4, 5, 6]], x: ["朝", "昼", "夜"], y: ["月", "火"]};
  document.querySelector("#source").value = JSON.stringify(originalMatrix);
  document.querySelector("#transpose").checked = document.querySelector("#flip-y").checked = true;
  document.querySelector("form").requestSubmit();
  await worked();
  const exported = async name => (await fetch(document.querySelector(`a[download="${name}"]`).href)).text();
  const matrix = JSON.parse(await exported("matrix.json"));
  for (const key of ["z", "x", "y"]) {
    if (JSON.stringify(matrix[key]) !== JSON.stringify(originalMatrix[key])) throw Error("changed matrix " + key);
  }
  if (await exported("heatmap.csv") !== ",火,月\n朝,4,1\n昼,5,\n夜,6,3\n") throw Error("changed display CSV");
  const inspector = document.querySelector('[data-studio-inspector="table-studio"]');
  if (!inspector || inspector.open) throw Error("table inspector must start collapsed");
  inspector.querySelector("summary").click();
  const update = (selector, value, event = "change") => {
    const field = inspector.querySelector(selector);
    field.value = value;
    field.dispatchEvent(new Event(event));
  };
  const readView = mode => {
    update("#table-intermediate", mode);
    return JSON.parse(inspector.querySelector("#table-intermediate-view").textContent);
  };
  if (JSON.stringify(readView("source").z) !== JSON.stringify(originalMatrix.z) ||
      JSON.stringify(readView("visible").z) !== JSON.stringify([[4,1],[5,null],[6,3]]))
    throw Error("inspector conflates original and evaluated display order");
  const paintBefore = colors();
  update("#table-studio-appearance-color", "#6a297d", "input");
  update("#table-studio-appearance-font", "Yu Mincho");
  update("#table-studio-appearance-size", "22");
  const styled = JSON.parse(await exported("matrix.json"));
  if (styled.appearance.color !== "#6a297d" || styled.appearance.font !== "Yu Mincho" || styled.appearance.size !== 22 ||
      getComputedStyle(document.querySelector("#data-table")).fontSize !== "22px" ||
      JSON.stringify(styled.z) !== JSON.stringify(originalMatrix.z) ||
      JSON.stringify(colors()) !== JSON.stringify(paintBefore))
    throw Error("table typography or appearance data changed the heatmap or formula input");
  const fileInput = document.querySelector("#file");
  const files = new DataTransfer();
  files.items.add(new File([JSON.stringify(styled)], "styled.json", {type: "application/json"}));
  fileInput.files = files.files;
  await fileInput.onchange({target: fileInput});
  if (JSON.parse(await exported("matrix.json")).appearance.font !== "Yu Mincho" ||
      JSON.stringify(readView("source").z) !== JSON.stringify(originalMatrix.z))
    throw Error("opening the saved matrix lost formula or typography");
  inspector.querySelector("#table-studio-reset-appearance").click();
  if (Object.hasOwn(JSON.parse(await exported("matrix.json")), "appearance") ||
      document.querySelector("#data-table").hasAttribute("data-table-appearance"))
    throw Error("reset failed to restore the original table styling");

  document.createElement = create;
  if (canvases) throw Error("table preview allocated a canvas");
  return {status:"pass", contracts:["initial 2x3","SVG-only redraw","CSV","matrix JSON","palette","theme","wide scroll and all 24 labels","source","ragged input","cells and formulas","no image exports"]};
}
"""


VALUES = [[0, None, 2, -3, 4, 5, 6], [7, 8, 9, 10, 11, 12, 13]]
FIXTURES = {
    "short": {"z": VALUES, "x": list("月火水木金土日"), "y": ["朝", "夜"]},
    "long": {"z": VALUES,
             "x": [f"列{i}_日本語ABC0123456789混合ラベル_検査対象XYZ987654321" for i in range(7)],
             "y": [f"行{i}_日本語ABC0123456789混合ラベル_完全保持XYZ987654321" for i in range(2)]},
    "edge": {"z": [[9007199254740991, -9007199254740991, 1.2345678901234567e-200,
                     -1.2345678901234567e-200, 0, None, 1e-7], [1, 2, 3, 4, 5, 6, 7]],
             "x": ["", " \t", "\n", "前半\n\n後半", "日本語" + " " * 100 + "ABC123", "列6", "終端\n"],
             "y": [" \n", "行二\n\n日本語"]},
}


def check_cell_editing(page):
    from playwright.sync_api import expect
    # CHECK leaves the labelled, transposed and flipped matrix on screen.
    cells = page.locator("#data-table td")
    def check_colors():
        assert cells.evaluate_all("""cells => cells.every((td, i) => {
          const rect = document.querySelectorAll('#view rect[data-cell]')[i];
          if (td.hasAttribute('data-missing')) return !td.style.backgroundColor && rect.getAttribute('fill') === 'none';
          const style = getComputedStyle(td);
          return style.backgroundColor === getComputedStyle(rect).fill &&
            style.color === (rect.style.getPropertyValue('--hm-cell-ink') === '#000000' ? 'rgb(0, 0, 0)' : 'rgb(255, 255, 255)');
        })""")
    check_colors()
    cells.nth(1).fill("7")  # displayed top right is A1
    page.keyboard.press("Tab")
    assert page.locator("#data-table td:focus").get_attribute("title") == "B2"
    expect(cells.nth(5)).to_have_text("9")
    assert page.locator("#data-table td:focus").get_attribute("title") == "B2"   # ⌨️ the values came; the cell kept its focus
    check_colors()
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Enter")
    assert page.locator("#data-table td:focus").get_attribute("title") == "B1"
    page.keyboard.press("Enter")
    assert cells.nth(5).inner_text() == "=A1+2"
    cells.nth(5).fill("99")
    page.keyboard.press("Escape")
    assert cells.nth(5).inner_text() == "9"
    assert json.loads(page.locator("#source").input_value())["z"] == [[7, None, "=A1+2"], [4, 5, 6]]


def draw(page, data, theme, *, transpose=False, flip=False):
    source = {"data": [None, {"type": "scatter", "x": [99]},
                       {"type": "heatmap", **data}, {"type": "heatmap", "z": [[999]]}],
              "layout": {"title": "元のデータを保持"}}
    page.evaluate("""({source, theme, transpose, flip}) => {
      document.querySelector('#reset-draft').click();
      const themeSelect = document.querySelector('[data-ui-theme-switch]');
      themeSelect.value = theme; themeSelect.dispatchEvent(new Event('change'));
      document.querySelector('#source').value = JSON.stringify(source);
      document.querySelector('#format').value = 'json';
      document.querySelector('#transpose').checked = transpose;
      document.querySelector('#flip-y').checked = flip;
      document.querySelector('#heatmap-form').requestSubmit();
    }""", dict(source=source, theme=theme, transpose=transpose, flip=flip))
    page.wait_for_function("document.querySelector('#view svg') && !document.querySelector('#status').hasAttribute('data-error')")
    page.evaluate("document.fonts.ready")
    return source


def transformed(data, transpose=False, flip=False):
    z, x, y = [row[:] for row in data["z"]], data["x"][:], data["y"][:]
    if flip:
        z.reverse()
        y.reverse()
    if transpose:
        z, x, y = [list(column) for column in zip(*z)], y, x
    return {"z": z, "xlabels": x, "ylabels": y}


def check_semantics(page, source, expected):
    from btklib.platform_adapter import contains_box

    strings = page.evaluate("""data => ({x:data.xlabels.map(String), y:data.ylabels.map(String),
      z:data.z.map(row=>row.map(value=>value===null ? null : String(value)))})""", expected)
    actual = page.evaluate("""async () => {
      const svg = document.querySelector('#view svg');
      const cells = root => [...root.querySelectorAll('rect[data-cell]')].map(e => ({
        id:e.dataset.cell, title:e.querySelector('title').textContent, fill:e.getAttribute('fill')}));
      const values = root => [...root.querySelectorAll('text[data-value-cell]')].map(e=>({
        id:e.dataset.valueCell, label:e.getAttribute('aria-label'),text:e.textContent,
        fill:e.getAttribute('fill'),size:e.getAttribute('font-size')}));
      const axes = root => [...root.querySelectorAll('text[data-axis]')].map(e=>({
        axis:e.dataset.axis,index:e.dataset.index,label:e.getAttribute('aria-label'),
        font:e.getAttribute('font-family'),size:e.getAttribute('font-size'),
        lines:[...e.querySelectorAll('tspan')].map(s=>s.textContent),
        positions:[...e.querySelectorAll('tspan')].map(s=>[s.getAttribute('x'),s.getAttribute('y')])}));
      const geometry = root => [...root.querySelectorAll('text[data-axis] > tspan')].map(e=>{
        const b=e.getBBox();return {x:b.x,y:b.y,width:b.width,height:b.height,length:e.getComputedTextLength()};});
      const vb=svg.viewBox.baseVal;
      const matrix=await (await fetch(document.querySelector('a[download="matrix.json"]').href)).json();
      return {matrix, source:JSON.parse(document.querySelector('#source').value),
        cells:cells(svg), values:values(svg), axes:axes(svg),
        axis_geometry:geometry(svg), viewbox:{x:vb.x,y:vb.y,width:vb.width,height:vb.height},
        missing_table:document.querySelectorAll('#data-table td[data-missing]').length,
        table_columns:[...document.querySelectorAll('#data-table thead tr:last-child th')].slice(2).map(e=>e.textContent),
        table_rows:[...document.querySelectorAll('#data-table tbody tr')].map(e=>[...e.children].slice(1).map(c=>c.textContent))};
    }""")
    assert actual["source"] == source, "editor lost original multi-trace source"
    traces = [trace for trace in source["data"] if trace and trace["type"] == "heatmap"]
    trace = traces[int(page.locator("#trace-index").input_value() or 0)]
    assert actual["matrix"] == {"z": trace["z"], "x": trace.get("x", [0]), "y": trace.get("y", [0])}
    expected_ids = [f"{r},{c}" for r, row in enumerate(expected["z"]) for c in range(len(row))]
    assert [cell["id"] for cell in actual["cells"]] == expected_ids, "cell identifiers changed"
    missing = 0
    for cell, (r, c) in zip(actual["cells"], ((r, c) for r, row in enumerate(expected["z"]) for c in range(len(row)))):
        value = expected["z"][r][c]
        missing += value is None
        assert cell["title"] == f'{strings["y"][r]} / {strings["x"][c]} / {"欠測" if value is None else strings["z"][r][c]}'
        assert (cell["fill"] == "none") == (value is None), "missing cell paint changed"
    assert actual["missing_table"] == missing
    assert actual["table_columns"] == strings["x"]
    assert actual["table_rows"] == [[strings["y"][r], *("欠測" if v is None else v for v in row)]
                                    for r, row in enumerate(strings["z"])]
    assert [(item['id'], item['label'], item['text']) for item in actual['values']] == [
        (f'{r},{c}', value, value) for r, row in enumerate(strings['z']) for c, value in enumerate(row) if value is not None]
    labels = [axis["label"] for axis in actual["axes"]]
    assert all(contains_box(actual['viewbox'], box, tolerance=0) for box in actual['axis_geometry']), 'label exceeds its viewBox'
    for axis in actual["axes"]:
        if axis['label'].strip():
            assert axis["lines"] and all(line.strip() for line in axis["lines"]), "empty or missing painted lines"
        else:
            assert axis['lines'] == [], 'intentional blank axis should retain only its semantic node'
        assert "".join("".join(axis["lines"]).split()) == "".join(axis["label"].split()), "wrapped text lost characters"
        if axis['label'] == '前半\n\n後半':
            assert axis['lines'] == ['前半', '後半']
            assert float(axis['positions'][1][1]) - float(axis['positions'][0][1]) > 2 * float(axis['size']), 'blank paragraph spacing collapsed'
    for axis, key in (("row", "ylabels"), ("column", "xlabels")):
        selected = [item for item in actual["axes"] if item["axis"] == axis]
        assert [(item["index"], item["label"]) for item in selected] == [(str(i), str(label)) for i, label in enumerate(expected[key])]
    assert sum(axis["axis"] == "legend" for axis in actual["axes"]) == 1
    return {"status": "pass", "cells": len(actual["cells"]), "missing": missing,
            "original_source": True, "matrix_export": True, "labels": labels,
            "axis_geometry": actual["axis_geometry"], "viewbox": actual["viewbox"]}


def save_exports(page, output, stem):
    texts = page.evaluate("""async () => Object.fromEntries(await Promise.all(
      ['heatmap.csv','matrix.json'].map(async name => [name, await (await fetch(
        document.querySelector(`a[download="${name}"]`).href)).text()])) )""")
    for name, text in texts.items():
        (output / f'{stem}-{name}').write_text(text, encoding='utf-8')
    return {'status': 'pass', 'csv': f'{stem}-heatmap.csv', 'matrix': f'{stem}-matrix.json'}


def selectors_for(expected):
    return ([f'#view [data-axis="row"][data-index="{i}"]' for i in range(len(expected["ylabels"]))]
            + [f'#view [data-axis="column"][data-index="{i}"]' for i in range(len(expected["xlabels"]))]
            + ['#view [data-axis="legend"]'])


def value_selectors(expected):
    return [(f'#view text[data-value-cell="{r},{c}"]', f'#view rect[data-cell="{r},{c}"]')
            for r, row in enumerate(expected['z']) for c, value in enumerate(row) if value is not None]


def observe_values(page, expected):
    from btklib.svg_text import observe_svg_text

    observations = [dict(cell=cell, text=text, **observe_svg_text(page.locator(text),
        background_selector=cell.removeprefix('#view '), background_kind='svg_rect',
        minimum_css_px=14, minimum_contrast=4.5)) for text, cell in value_selectors(expected)]
    expected_count = len(observations)
    actual_count = page.locator('#view text[data-value-cell]').count()
    return {'status': 'pass' if actual_count == expected_count and all(
        observation['status'] == 'pass' and observation['count'] == 1 for observation in observations) else 'fail',
        'expected_count': expected_count, 'actual_count': actual_count, 'cells': observations}


def layout_failures(layout, declared, expected_pairs, svg_box, background_box):
    """Declare heatmap policy; BTK owns overlap and containment validation."""
    from btklib.platform_adapter import evaluate_layout_checkpoint

    failures = []
    if layout['complete'] is not True:
        failures.append('layout_incomplete')
    if layout['selectors'] != declared or any(
            [box['selector'] for box in layout.get(key, [])] != declared
            for key in ('boxes', 'final_boxes')):
        failures.append('layout_selector_coverage')
    try:
        evaluation = evaluate_layout_checkpoint(
            layout, allow_overlap=expected_pairs,
            within={'svg': svg_box, 'background': background_box})
    except ValueError:
        failures.append('layout_invalid')
    else:
        # The existing reachability test separately exercises real scrolling,
        # including vertical page movement. Do not weaken it to horizontal only.
        failures.extend(reason for reason in evaluation['failed']
                        if not reason.startswith('outside:'))
    return failures

def check_layout_receipt_policy(observation):
    """Reuse a real passing observation; inject receipt faults, not DOM changes."""
    layout = observation['layout']
    declared = layout['selectors']
    pairs = observation['expected_overlap_pairs']
    before = json.dumps(layout, sort_keys=True)
    svg_box, background_box = observation['svg_box'], observation['background_box']

    def policy(receipt, allowed=pairs):
        return layout_failures(receipt, declared, allowed, svg_box, background_box)

    assert not policy(layout)
    faults = {
        'layout_incomplete': dict(layout, complete=False, ok=False),
        'layout_selector_coverage': dict(layout, boxes=layout['boxes'][:-1]),
        'layout_invalid': dict(layout, events=layout['events'] + [{'reason': 'unexpected'}]),
    }
    results = {name: policy(receipt) for name, receipt in faults.items()}
    assert all(name in reasons for name, reasons in results.items()), results
    final_missing = dict(layout, final_boxes=layout['final_boxes'][:-1])
    results['final_selector_missing'] = policy(final_missing)
    assert 'layout_selector_coverage' in results['final_selector_missing'], results

    # Keep the reason and all redundant witness lists consistent. Only geometry
    # changes, so rejecting this requires the canonical witness evaluation.
    pair = next(pair for pair in pairs if 'overlap:' + ':'.join(pair) in layout['failed'])
    target = next(event for event in layout['events'] if event['reason'] == 'overlap:' + ':'.join(pair))
    events = [dict(event, overlaps=[dict(w, width=0) for w in event['overlaps']])
              if event is target else event for event in layout['events']]
    malformed = dict(layout, events=events, overlaps=[w for event in events for w in event['overlaps']])
    results['invalid_allowed_overlap'] = policy(malformed)
    assert target['reason'] in results['invalid_allowed_overlap'], results
    results['unapproved_valid_overlap'] = policy(layout, [p for p in pairs if p != pair])
    assert target['reason'] in results['unapproved_valid_overlap'], results
    # Independently alter either endpoint of the same native receipt. The
    # other endpoint, declared selectors, and canonical overlap events remain
    # unchanged. No new browser measurements or frozen evidence edits.
    # Moving-page receipts are not stationary layout waivers. Exercise the
    # provider's evidence boundary without another browser observation.
    from btklib.platform_adapter import evaluate_layout_checkpoint
    try:
        evaluate_layout_checkpoint(layout, within={'svg': svg_box, 'background': background_box},
                                   local_scroll=observation['scroll'])
    except ValueError as error:
        assert 'stationary horizontal' in str(error), error
    else:
        raise AssertionError('accepted a page-moving receipt as a stationary waiver')
    results['page_moving_receipt'] = ['rejected']
    for key in ('boxes', 'final_boxes'):
        first = layout[key][0]
        outside = dict(first, x=max(svg_box['x'] + svg_box['width'],
                                    background_box['x'] + background_box['width']) + 1)
        moved = dict(layout, **{key: [outside, *layout[key][1:]]})
        name = key + '_outside_surface'
        results[name] = policy(moved)
        assert {'outside_container:svg:' + first['selector'],
                'outside_container:background:' + first['selector']} <= set(results[name]), results
    assert json.dumps(layout, sort_keys=True) == before
    return {'source': 'same native layout observation', 'synthetic_receipt_faults': results}


def observe(page, expected, *, reachability=True):
    from btklib.platform_adapter import contains_box, horizontal_scroll_checkpoint, layout_checkpoint
    from btklib.svg_text import observe_svg_text

    all_selectors = selectors_for(expected)
    labels = [*expected['ylabels'], *expected['xlabels']]
    selectors = [selector for selector, label in zip(all_selectors[:-1], labels) if str(label).strip()] + [all_selectors[-1]]
    paint = observe_svg_text(page.locator(','.join(selectors)), background_selector='#view',
                             minimum_css_px=12, minimum_contrast=4.5)
    value_paint = observe_values(page, expected)
    cell_selectors = [f'#view rect[data-cell="{r},{c}"]' for r, row in enumerate(expected['z']) for c in range(len(row))]
    line_selectors = []
    for selector in selectors:
        count = page.locator(selector + ' > tspan').count()
        # Keep an absent/empty parent selector so BTK reports missing/empty geometry.
        line_selectors.extend([selector + f' > tspan:nth-of-type({i + 1})' for i in range(count)] or [selector])
    pairs = value_selectors(expected)
    declared = line_selectors + cell_selectors + [text for text, _ in pairs]
    layout = layout_checkpoint(page, declared, duration_ms=48, targets=[])
    expected_pairs = [[cell, text] for text, cell in pairs]
    svg_box, background_box = page.locator('#view svg').bounding_box(), page.locator('#view').bounding_box()
    failures = layout_failures(layout, declared, expected_pairs, svg_box, background_box)
    if paint['status'] != 'pass' or paint['count'] != len(selectors):
        failures.append('text_readability_or_count')
    if value_paint['status'] != 'pass':
        failures.append('cell_text_readability_or_count')
    structure = page.locator('#view text[data-axis]').evaluate_all("""nodes => nodes.map(e=>({
      axis:e.dataset.axis,index:e.dataset.index??null,label:e.getAttribute('aria-label'), text:e.textContent,
      box:e.getBoundingClientRect().toJSON()}))""")
    expected_keys = [('row', str(i)) for i in range(len(expected['ylabels']))] + [
        ('column', str(i)) for i in range(len(expected['xlabels']))] + [('legend', None)]
    parents = [item['box'] for item in structure if item['label'].strip()]
    if [(item['axis'], item['index']) for item in structure] != expected_keys or any(
            not item['label'].strip() and item['text'] for item in structure):
        failures.append('axis_semantic_presence')
    if len(parents) != len(selectors) or any(not contains_box(svg_box, box) or not contains_box(background_box, box) for box in parents):
        failures.append('axis_group_containment_or_count')
    # BTK owns local scroll geometry, document movement and position restoration.
    # Negative paint/layout cases need no target traversal; keep the scroll
    # observation separate and never report those targets as reached.
    scroller = page.locator('.hm-view-scroll')
    targets = [*selectors, *(text for text, _ in pairs)] if reachability and not failures else None
    scroll = horizontal_scroll_checkpoint(scroller, selectors=targets, page_vertical=targets is not None)
    failures.extend('scroll:' + reason for reason in scroll['failed'])
    if reachability and not failures:
        assert scroll['ok'] and scroll['restored'] and scroll['page_restored'], scroll
    return {'status': 'fail' if failures else 'pass', 'failed': failures, 'paint': paint, 'value_paint': value_paint,
            'intentional_blank_axes': len(all_selectors) - len(selectors), 'expected_overlap_pairs': expected_pairs,
            'layout': layout, 'svg_box': svg_box, 'background_box': background_box,
            'scroll': scroll}


MUTATIONS = {
    'shrink': "svg.style.width = `${svg.viewBox.baseVal.width / 2}px`; svg.style.height = `${svg.viewBox.baseVal.height / 2}px`",
    'background-fill': "text.style.fill = getComputedStyle(document.querySelector('#view')).backgroundColor",
    'transparent-fill': "text.style.fill = 'transparent'",
    'zero-opacity': "text.style.opacity = '0'",
    'overlap': "const a=text.getBBox(),b=other.getBBox(); other.setAttribute('transform',`translate(${a.x-b.x} ${a.y-b.y})`)",
    'intra-label-overlap': "const spans=[...text.querySelectorAll('tspan')]; spans.forEach(e=>e.setAttribute('y',spans[0].getAttribute('y')))",
    'outside-viewbox': "text.setAttribute('transform', 'translate(-10000 0)')",
    'missing-label': "text.remove()",
}

VALUE_MUTATIONS = {
    'value-same-fill': "text.style.fill = svg.querySelector('rect[data-cell=\"0,0\"]').getAttribute('fill')",
    'value-outside-cell': "text.setAttribute('transform','translate(120 0)')",
    'value-missing': "text.remove()",
}


def check_mutations(page, expected, *, values=False):
    before = page.locator('#view').inner_html()
    evidence = {}
    for name, code in (VALUE_MUTATIONS if values else MUTATIONS).items():
        # Keep the original nodes and listeners; restore each exact attribute set/order.
        page.evaluate("""({code,values}) => {
          const svg=document.querySelector('#view svg'), text=svg.querySelector(values ? '[data-value-cell="0,0"]' : '[data-axis="column"]'),
            other=svg.querySelector('[data-axis="column"][data-index="1"]');
          const nodes=[svg,text,other,...text.querySelectorAll('tspan')];
          globalThis.heatmapRestore = {parent:text.parentNode, text, next:text.nextSibling,
            nodes,attrs:nodes.map(e=>[...e.attributes].map(a=>[a.name,a.value]))};
          (new Function('svg','text','other',code))(svg,text,other);
        }""", {'code': code, 'values': values})
        try:
            observation = observe(page, expected, reachability=False)
            assert observation['status'] == 'fail', f'undetected mutation: {name}'
            # A different failing predicate cannot stand in for the injected fault.
            # Consume the existing BTK observations; do not measure the page again.
            paint = observation['paint']
            axis_leaves = [leaf for item in paint['items'] for leaf in (item['lines'] or [item])]
            value_paint = observation['value_paint']
            first_value = next(cell for cell in value_paint['cells'] if cell['text'] == '#view text[data-value-cell="0,0"]')
            failed = observation['failed']
            axis_failures = {
                reason for leaf in axis_leaves for reason in leaf['failed']
            }
            detected = {
                'shrink': 'font_css_px' in axis_failures,
                'background-fill': 'contrast_ratio' in axis_failures,
                'transparent-fill': 'unpainted' in axis_failures,
                'zero-opacity': bool({'invisible', 'unpainted'} & axis_failures),
                'overlap': any(reason.startswith('overlap:') and
                               '[data-axis="column"][data-index="0"]' in reason and
                               '[data-axis="column"][data-index="1"]' in reason for reason in failed),
                'intra-label-overlap': any(reason.startswith('overlap:') and
                                           reason.count('[data-axis="column"][data-index="0"]') == 2
                                           for reason in failed),
                'outside-viewbox': any(reason.startswith('outside_container:') and
                                       '[data-axis="column"][data-index="0"]' in reason for reason in failed),
                'missing-label': paint['count'] == len(selectors_for(expected)) - 1 and
                                 'axis_semantic_presence' in failed,
                'value-same-fill': any('contrast_ratio' in item['failed'] for item in first_value['items']),
                'value-outside-cell': any('background_rect_not_containing_text' in item['unsupported']
                                          for item in first_value['items']),
                'value-missing': first_value['count'] == 0 and
                                 value_paint['actual_count'] == value_paint['expected_count'] - 1,
            }[name]
            assert detected, f'mutation {name} failed without its intended evidence: {failed}'
            evidence[name] = observation
        finally:
            page.evaluate("""() => {
              const saved=globalThis.heatmapRestore;
              if (!saved.text.isConnected) saved.parent.insertBefore(saved.text,saved.next);
              saved.nodes.forEach((e,i)=>{for(const a of [...e.attributes])e.removeAttribute(a.name);
                for(const [name,value] of saved.attrs[i])e.setAttribute(name,value);});
              delete globalThis.heatmapRestore;
            }""")
        assert page.locator('#view').inner_html() == before, f'DOM not restored after {name}'
    assert observe(page, expected)['status'] == 'pass', 'restored baseline failed'
    return evidence


def check_keyboard(page, expected):
    from btklib.platform_adapter import contains_box
    from btklib.svg_text import observe_svg_text

    scroller = page.locator('.hm-view-scroll')
    assert scroller.get_attribute('role') == 'region' and scroller.get_attribute('tabindex') == '0'
    assert 'ヒートマップ' in scroller.get_attribute('aria-label')
    state = """e => ({left:e.scrollLeft, maximum:e.scrollWidth-e.clientWidth,
      document:document.documentElement.scrollLeft,focused:document.activeElement===e})"""
    # Finish the previous observation's scroll events before starting real keyboard actions.
    page.evaluate('() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
    scroller.focus()
    keys = []
    end = None
    for key, destination in (('Home', 'start'), ('End', 'end'), ('ArrowRight', 'end'), ('ArrowLeft', 'before_end'), ('Home', 'start'), ('ArrowRight', 'after_start'), ('Home', 'start')):
        scroller.press(key)
        # PSWB synchronizes its companion scrollbar on the browser's next frame.
        page.evaluate('() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
        current = scroller.evaluate(state)
        if key == 'End':
            end = current['left']
            assert end > 0
            clip = scroller.evaluate("""e => {const r=e.getBoundingClientRect();return {
              x:r.x+e.clientLeft,y:r.y+e.clientTop,width:e.clientWidth,height:e.clientHeight};}""")
            for target in (f'#view rect[data-cell="0,{len(expected["xlabels"]) - 1}"]', selectors_for(expected)[-2]):
                assert contains_box(clip, page.locator(target).bounding_box()), 'End did not reveal the final column'
        # Native scroll clamping can differ from scrollWidth-clientWidth with a stable gutter.
        # Prove the actual keyboard endpoint, its final cell, and inability to advance farther.
        wanted = {'start': 0, 'end': end, 'before_end': max(0, (end or 0) - 100), 'after_start': min(100, end or 0)}[destination]
        assert abs(current['left'] - wanted) <= 1 and current['document'] == 0 and current['focused'], (key, current, wanted)
        keys.append({'key': key, **current})
    reached = []
    for r, row in enumerate(expected['z']):
        for c, value in enumerate(row):
            page.keyboard.press('Tab')
            page.evaluate('() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
            focused = page.evaluate("""() => {
              const cell=document.activeElement, scroller=document.querySelector('.hm-view-scroll'), clip=scroller.getBoundingClientRect();
              const value=document.querySelector(`[data-value-cell="${cell.dataset.cell}"]`);
              return {id:cell.dataset.cell,selected:cell.hasAttribute('data-selected'),box:cell.getBoundingClientRect().toJSON(),
                clip:{x:clip.x+scroller.clientLeft,y:clip.y+scroller.clientTop,width:scroller.clientWidth,height:scroller.clientHeight},
                info:document.querySelector('#cell-info').textContent,
                value_fill:value ? getComputedStyle(value).fill : null,value_box:value ? value.getBoundingClientRect().toJSON() : null,
                outline:{style:getComputedStyle(cell).outlineStyle,width:getComputedStyle(cell).outlineWidth,
                  offset:getComputedStyle(cell).outlineOffset,color:getComputedStyle(cell).outlineColor}};
            }""")
            assert focused['id'] == f'{r},{c}' and focused['selected'], focused
            assert '選択セル' in focused['info'] and contains_box(focused['clip'], focused['box']), focused
            assert contains_box({'x': 0, 'y': 0, **page.viewport_size}, focused['box']), focused
            assert focused['outline']['style'] == 'solid' and float(focused['outline']['width'].removesuffix('px')) > 0
            assert float(focused['outline']['offset'].removesuffix('px')) < 0
            if value is not None:
                assert focused['outline']['color'] == focused['value_fill'], 'selection lost the readable cell ink'
                inset = float(focused['outline']['width'].removesuffix('px'))
                box = focused['box']
                safe = {'x': box['x'] + inset, 'y': box['y'] + inset,
                        'width': box['width'] - 2 * inset, 'height': box['height'] - 2 * inset}
                assert contains_box(safe, focused['value_box'], tolerance=0), 'selection outline crosses value text'
            reached.append(focused)
    selected = reached[-1]['id']
    painted = observe_svg_text(page.locator(f'#view [data-value-cell="{selected}"]'),
        background_selector=f'rect[data-cell="{selected}"]', background_kind='svg_rect',
        minimum_css_px=14, minimum_contrast=4.5)
    assert painted['status'] == 'pass', painted
    inset = float(reached[-1]['outline']['width'].removesuffix('px'))
    surface = painted['items'][0]['background_box']
    outline_free = {'x': surface['x'] + inset, 'y': surface['y'] + inset,
                    'width': surface['width'] - 2 * inset, 'height': surface['height'] - 2 * inset}
    assert contains_box(outline_free, painted['items'][0]['box'], tolerance=0), 'selection outline crosses value text'
    return {'status': 'pass', 'keys': keys, 'cells': reached, 'focused_value_paint': painted,
            'outline_free_background': outline_free}


def open_intermediate(page):
    summary = page.locator('[data-studio-inspector="table-studio"] > summary')
    if summary.locator("..").get_attribute("open") is None:
        summary.click()


def check_table_pages(browser, origin, html):
    """One native editor with independent table data, views and shared tab navigation."""
    for width in (320, 1280):
        for theme in ("modern", "github-like"):
            with browser.new_context(viewport={"width": width, "height": 960}) as context:
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(origin + "/" + html.name)
                page.wait_for_function("document.querySelector('#view svg')")
                page.locator("[data-ui-theme-switch]").select_option(theme)
                scope = "dragowing-heatmap/2:"
                raw1 = '{"name":"最初","z":[[2,null],[4,5]],"x":["朝","昼"],"y":["月","火"]}'
                raw2 = '{"name":"二番目","z":[[0,9]],"x":["A","B"],"y":["row"]}'
                page.evaluate("""({scope,raw}) => { localStorage.removeItem(scope+'tables'); localStorage.setItem(scope+'source',raw); localStorage.setItem(scope+'format','json'); localStorage.setItem(scope+'colours','plasma'); }""", {"scope":scope,"raw":raw1})
                page.reload()
                source = page.locator("#source")
                mode = page.locator("#table-page-view")
                tab = lambda name: page.locator(f'[data-ui-artifact-tab="{name}"]')
                matrix = lambda: page.locator('a[download="matrix.json"]').evaluate("async a => (await fetch(a.href)).json()")
                csv = lambda: page.locator('a[download="heatmap.csv"]').evaluate("async a => (await fetch(a.href)).text()")
                fills = lambda: page.locator("#view rect[data-cell]").evaluate_all("rs => rs.map(r => r.getAttribute('fill'))")
                record = lambda: page.evaluate("scope=>JSON.parse(localStorage.getItem(scope+'tables'))",scope)
                assert source.input_value() == raw1 and matrix() == json.loads(raw1)
                assert page.locator("#palette").input_value() == "plasma" and mode.input_value() == "both"
                assert tab("table-1").inner_text() == "最初"
                assert page.evaluate("scope=>Object.keys(localStorage).filter(k=>k.startsWith(scope))",scope) == [scope+"tables"]
                first_csv, first_fills = csv(), fills()
                mode.select_option("raw")
                assert page.locator("#table-details").is_visible() and not page.locator(".hm-view-scroll").is_visible()
                assert matrix() == json.loads(raw1) and csv() == first_csv
                page.locator("[data-ui-artifact-add]").click()
                assert tab("table-2").get_attribute("aria-current") == "page"
                assert source.input_value() == "[[null,null,null],[null,null,null]]" and mode.input_value() == "both"
                page.evaluate("""raw=>{document.querySelector('#source').value=raw;document.querySelector('#heatmap-form').requestSubmit()}""",raw2)
                page.locator("#palette").select_option("viridis")
                mode.select_option("heatmap")
                assert not page.locator("#table-details").is_visible() and page.locator(".hm-view-scroll").is_visible()
                second_csv, second_fills = csv(), fills()
                assert matrix() == json.loads(raw2) and first_fills != second_fills
                tab("table-2").press("ArrowLeft")
                assert tab("table-1").get_attribute("aria-current") == "page"
                assert mode.input_value() == "raw" and source.input_value() == raw1 and csv() == first_csv and fills() == first_fills
                tab("table-1").press("ArrowRight")
                assert tab("table-2").get_attribute("aria-current") == "page"
                assert mode.input_value() == "heatmap" and source.input_value() == raw2 and csv() == second_csv and fills() == second_fills
                page.reload()
                assert tab("table-2").get_attribute("aria-current") == "page" and source.input_value() == raw2
                assert mode.input_value() == "heatmap" and matrix() == json.loads(raw2)
                data = record()
                assert len(data["items"]) == 2 and [item["fields"]["source"] for item in data["items"]] == [raw1,raw2]
                page.once("dialog", lambda dialog: dialog.dismiss())
                page.locator('[data-ui-artifact-close="table-2"]').click()
                assert record() == data
                page.once("dialog", lambda dialog: dialog.accept())
                page.locator('[data-ui-artifact-close="table-2"]').click()
                assert not tab("table-2").count() and source.input_value() == raw1
                assert mode.input_value() == "raw" and matrix() == json.loads(raw1) and csv() == first_csv
                mode.select_option("both")
                assert page.locator("#table-details").is_visible() and page.locator(".hm-view-scroll").is_visible()
                assert fills() == first_fills and len(record()["items"]) == 1
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth") and not errors, errors
                # A malformed collection must not be silently overwritten by the default table.
                bad = '{"version":1,"selected":"missing","next":2,"items":[]}'
                page.evaluate("({scope,bad})=>localStorage.setItem(scope+'tables',bad)", {"scope":scope,"bad":bad})
                page.reload()
                assert "元の保存内容は上書きせず" in page.locator("#draft-note").inner_text()
                assert page.evaluate("scope=>localStorage.getItem(scope+'tables')",scope) == bad
                page.locator("[data-ui-artifact-add]").click()
                assert tab("table-2").get_attribute("aria-current") == "page"
                assert page.evaluate("scope=>localStorage.getItem(scope+'tables')",scope) == bad
    return {"status":"pass","widths":[320,1280],"themes":["modern","github-like"],"legacy_migration":True,"selected_exports":True,"malformed_retained":True}


def check_table_page_conflicts(browser, origin, html):
    """Separate same-origin views must not overwrite each other's saved tables."""
    url = origin + "/" + html.name
    key = "dragowing-heatmap/2:tables"
    # Simulate a host that mounts the shared records module before the editor.
    # The canonical explicit scope must still win without a duplicate key.
    first, last = html.read_text(encoding="utf-8").rsplit('<script type="module">', 1)
    hosted = first + '<script type="module">globalThis.PySaiyanWeBoo.bindDrafts(document);</script><script type="module">' + last
    def host(context):
        context.route(url, lambda route: route.fulfill(content_type="text/html; charset=utf-8", body=hosted))
    def backup(page, keys):
        return page.evaluate("keys=>document.dispatchEvent(new CustomEvent('pswb-before-backup',{cancelable:true,detail:{keys}}))",keys)
    def current(page):
        return page.evaluate("key=>localStorage.getItem(key)", key)
    def values(page):
        return [json.loads(item["fields"]["source"])[0][0] for item in json.loads(current(page))["items"]]
    def put(page, n):
        page.evaluate("""n=>{document.querySelector('#source').value=JSON.stringify([[n]]);document.querySelector('#heatmap-form').requestSubmit()}""", n)
    def tab(page, n):
        page.locator(f'[data-ui-artifact-tab="table-{n}"]').click()
    def matrix(page):
        return page.locator('a[download="matrix.json"]').evaluate("async a=>(await fetch(a.href)).json()")
    def seed(context, width, theme):
        host(context)
        first = context.new_page()
        first.goto(url)
        first.locator("[data-ui-theme-switch]").select_option(theme)
        put(first,1)
        first.locator("[data-ui-artifact-add]").click()
        put(first,2)
        tab(first,1)
        assert values(first) == [1,2]
        assert first.evaluate("document.querySelector('#table-pages-draft').pswbBackupDraft.key") == key
        assert first.evaluate("localStorage.getItem('pswb-drafts:tables')") is None
        assert backup(first, ["dragowing-heatmap/2:*"]) and values(first) == [1,2]
        second = context.new_page()
        second.goto(url)
        assert values(second) == [1,2]
        return first,second
    def conflict(page):
        warning = page.locator("#table-pages-warning")
        assert warning.is_visible() and "別の画面で表の保存内容が変更されました" in warning.inner_text()
        assert "個別に保存" in warning.inner_text() and "再読込" in warning.inner_text()
    for width in (320,1280):
        for theme in ("modern","github-like"):
            with browser.new_context(viewport={"width":width,"height":960}) as context:
                a,b = seed(context,width,theme)
                put(a,111)
                durable = current(a)
                # A stale view-only redraw must not change the saved collection.
                b.locator("#table-page-view").select_option("raw")
                conflict(b)
                assert current(b) == durable and values(b) == [111,2]
                put(b,333)                       # same-table conflict; B's work remains exportable
                assert matrix(b)["z"] == [[333]] and current(a) == durable
                tab(b,2)
                put(b,222)                       # different-table conflict
                assert matrix(b)["z"] == [[222]] and current(a) == durable
                assert backup(b, ["pswb-drafts:other"])  # unrelated backup remains available
                assert not backup(b, ["dragowing-heatmap/2:*"]) and current(a) == durable
                independent = context.new_page()
                independent.goto(url)
                assert values(independent) == [111,2]
                assert matrix(independent)["z"] == [[111]]
                independent.close()
                tab(b,1)
                assert matrix(b)["z"] == [[333]]  # both RAM edits still available
                b.locator("[data-ui-artifact-add]").click()
                put(b,444)
                assert matrix(b)["z"] == [[444]] and current(a) == durable
                tab(a,2)
                a.once("dialog",lambda d:d.accept())
                a.locator('[data-ui-artifact-close="table-2"]').click()
                deleted = current(a)
                assert values(a) == [111]
                tab(b,2)
                put(b,555)                       # stale writer cannot resurrect deleted table
                assert matrix(b)["z"] == [[555]] and current(a) == deleted
                conflict(b)
                third = context.new_page()
                third.goto(url)
                assert values(third) == [111] and matrix(third)["z"] == [[111]]
                assert not third.locator("#table-pages-warning").is_visible()
                # Reload is explicit; it loads the bank the user kept rather than stale RAM.
                b.reload()
                assert values(b) == [111] and matrix(b)["z"] == [[111]]
                assert not b.locator("#table-pages-warning").is_visible()
            with browser.new_context(viewport={"width":width,"height":960}) as context:
                page = context.new_page()
                page.goto(url)
                # Simulate a storage failure with the real browser Storage boundary.
                page.evaluate("""key=>{const set=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===key)throw new DOMException('quota','QuotaExceededError');return set.call(this,k,v)}}""",key)
                saved = current(page)
                put(page,707)
                assert current(page) == saved and matrix(page)["z"] == [[707]]
                warning=page.locator("#table-pages-warning")
                assert warning.is_visible() and "保存できません" in warning.inner_text()
                assert not backup(page, [key]) and current(page) == saved
                assert backup(page, ["pswb-drafts:other"])
            with browser.new_context(viewport={"width":width,"height":960}) as context:
                # A failed first migration may not remove the old individual draft.
                context.add_init_script("""(() => {
                  localStorage.setItem('dragowing-heatmap/2:source','[[808]]');
                  const set=Storage.prototype.setItem;
                  Storage.prototype.setItem=function(k,v){
                    if(k==='dragowing-heatmap/2:tables')throw new DOMException('quota','QuotaExceededError');
                    return set.call(this,k,v);
                  };
                })()""")
                page = context.new_page()
                page.goto(url)
                assert current(page) is None and matrix(page)["z"] == [[808]]
                assert page.evaluate("localStorage.getItem('dragowing-heatmap/2:source')") == "[[808]]"
                assert "保存できません" in page.locator("#table-pages-warning").inner_text()
                assert not backup(page, [key]) and current(page) is None
                assert page.evaluate("localStorage.getItem('dragowing-heatmap/2:source')") == "[[808]]"
    return {"status":"pass","widths":[320,1280],"themes":["modern","github-like"],"stale_view":True,"different_table":True,"same_table":True,"deleted_table":True,"quota_failure":True,"failed_migration_retains_legacy":True,"host_prebind_scoped":True,"backup_healthy":True,"backup_conflict_refused":True,"unrelated_backup":True}


def check_tsv_drafts(browser, origin, html):
    """Restore ambiguous /2 drafts without changing their text before selection."""
    for width in (320, 1280):
        with browser.new_context(viewport={"width": width, "height": 900}) as context:
            page = context.new_page()
            url = origin + "/" + html.name
            page.goto(url)
            status = page.locator("#status")
            source, mode = page.locator("#source"), page.locator("#format")
            matrix = page.locator('a[download="matrix.json"]')
            for label in ('"月"', '"月支店'):
                open_intermediate(page)
                mode.select_option("tsv")
                raw = f"曜日\t朝\n{label}\t1"
                source.fill(raw)
                page.reload()
                assert source.input_value() == raw and mode.input_value() == "tsv"
                assert "引用符の扱い" in status.inner_text()
                assert not matrix.count() and page.locator("#xlsx-save").is_disabled()
                open_intermediate(page)
                mode.select_option("tsv-literal")
                cell = page.locator("#data-table td[contenteditable]").first
                cell.fill("2")
                cell.press("Enter")
                page.reload()
                assert mode.input_value() == "tsv-literal" and source.input_value() == raw[:-1] + "2"
                assert matrix.evaluate("async a => (await fetch(a.href)).json()") == {"name": "曜日", "x": ["朝"], "y": [label], "z": [[2]]}   # 🏷️ the corner is the table's name
            open_intermediate(page)
            source.fill('曜日\t朝\n"月\t祝"\t2')
            mode.select_option("tsv-quoted")
            assert matrix.evaluate("async a => (await fetch(a.href)).json()")["y"] == ["月\t祝"]
    return {"status": "pass", "widths": [320, 1280], "literal_drafts": 2, "quoted_tab": True}


def check_table_appearance_drafts(browser, origin, html):
    """One validated appearance record restores next to the existing formula draft."""
    for width in (320, 1280):
        with browser.new_context(viewport={"width": width, "height": 900}) as context:
            page = context.new_page()
            page.goto(origin + "/" + html.name)
            open_intermediate(page)
            source = page.locator("#source")
            raw = json.dumps({"z": [[2, "=A1*3", None], [4, 5, "=SUM(A1:B2)"]], "x": ["A", "B", "C"], "y": ["row", "next"]})   # 📚 the sample's cells
            source.fill(raw)
            page.locator("#format").select_option("json")
            page.locator("#palette").select_option("plasma")
            inspector = page.locator('[data-studio-inspector="table-studio"]')
            inspector.locator("input[type=color]").fill("#6a297d")
            inspector.locator("#table-studio-appearance-font").select_option("Yu Mincho")
            size = inspector.locator("#table-studio-appearance-size")
            size.fill("22")
            size.press("Tab")
            matrix = page.locator('a[download="matrix.json"]')
            read = lambda: matrix.evaluate("async a => (await fetch(a.href)).json()")
            assert read()["appearance"] == {"color": "#6a297d", "font": "Yu Mincho", "size": 22}
            page.reload()
            assert inspector.get_attribute("open") is None
            assert source.input_value() == raw and page.locator("#palette").input_value() == "plasma"
            assert read() == json.loads(raw) | {"appearance": {"color": "#6a297d", "font": "Yu Mincho", "size": 22}}
            assert page.locator("#data-table td").nth(1).inner_text() == "6"
            inspector.locator("summary").click()
            inspector.locator("#table-studio-reset-appearance").click()
            page.reload()
            assert read() == json.loads(raw) and source.input_value() == raw
            assert page.locator("#palette").input_value() == "plasma"
            # Selecting a library example after restoring a custom draft
            # must not destroy it on cancel. Exercise the native dialog,
            # not a static source assertion, at both existing widths.
            picker = page.locator("#table-library")
            assert picker.input_value() == ""
            dialogs = []
            def decline(dialog):
                dialogs.append(dialog.type)
                dialog.dismiss()
            page.once("dialog", decline)
            picker.select_option("kuku")
            assert dialogs == ["confirm"]
            assert picker.input_value() == "" and source.input_value() == raw
            assert read() == json.loads(raw)
            assert page.locator("#format").input_value() == "json"
            assert page.locator("#palette").input_value() == "plasma"
            page.reload()
            assert source.input_value() == raw and picker.input_value() == ""
            def accept(dialog):
                dialogs.append(dialog.type)
                dialog.accept()
            page.once("dialog", accept)
            picker.select_option("kuku")
            expected = json.loads(page.locator("#table-library-tables").text_content())["kuku"]
            assert dialogs == ["confirm", "confirm"]
            assert picker.input_value() == "kuku" and source.input_value() == expected
            assert page.locator("#format").input_value() == "auto"
            assert read()["z"][8][8] == 81
    return {"status": "pass", "widths": [320, 1280], "library_cancel_accept": True}


def check_cell_paint(browser, origin, html):
    """🎨 Painting cells and 🌈 switching the value palette are two operations: neither changes z (numbers and formulas),
    x, y, the input text or the CSV, and neither changes the other's colours. The paint is Ironmate's matrix ``colors``,
    in the authored cells' places (it follows a transpose), restored from the draft and from a saved original."""
    raw = {"z": [[2, "=A1*3", None], [4, 5, "=SUM(A1:B2)"]], "x": ["朝", "昼", "夜"], "y": ["月", "火"]}
    colors = [[None, "#FFCC00", "#00AA88"], [None, None, None]]
    for width in (320, 1280):
        with browser.new_context(viewport={"width": width, "height": 900}) as context:
            page = context.new_page()
            page.goto(origin + "/" + html.name)
            open_intermediate(page)
            page.locator("#format").select_option("json")
            page.locator("#source").fill(json.dumps(raw, ensure_ascii=False))
            page.locator("#draw-btn").click()
            matrix = page.locator('a[download="matrix.json"]')
            read = lambda: matrix.evaluate("async a => (await fetch(a.href)).json()")
            csv = lambda: page.evaluate("""async () => (await fetch(document.querySelector('a[download="heatmap.csv"]').href)).text()""")
            fills = lambda: page.locator("#view rect[data-cell]").evaluate_all("rs => rs.map(r => r.getAttribute('fill'))")
            cells = page.locator("#data-table td")
            text = page.locator("#source").input_value()
            before = {"csv": csv(), "fills": fills(), "matrix": read()}
            assert before["matrix"] == raw and page.locator("#paint-cell").is_disabled()
            assert "行 ×" not in page.locator("#status").inner_text()           # 📏 the size is the サイズ tile's alone
            # ✏️ C2 shows =SUM(A1:B2) while focused, wider than its 80px column: its row keeps one line, so 🎨 below stays put
            # in the page (its place in the document: focusing a cell may scroll the window)
            places = """() => [document.querySelector("#data-table tbody tr:nth-child(2)").getBoundingClientRect().height,
                               document.querySelector("#paint-cell").getBoundingClientRect().top + scrollY]"""
            resting = page.evaluate(places)
            cells.nth(5).focus()
            assert cells.nth(5).inner_text() == "=SUM(A1:B2)"
            page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")   # scroll.js redraws
            focused = page.evaluate(places)
            assert focused == resting, (width, resting, focused)
            for index, color in ((1, "#ffcc00"), (2, "#00aa88")):              # B1 (a formula) and C1 (missing)
                cells.nth(index).focus()
                page.locator("#paint-color").fill(color)
                page.locator("#paint-cell").click()
            painted = raw | {"colors": colors}
            assert read() == painted, read()
            assert csv() == before["csv"] and fills() == before["fills"] and page.locator("#source").input_value() == text
            assert cells.nth(1).inner_text() == "6" and cells.nth(1).get_attribute("data-formula") == "=A1*3"
            assert [cells.nth(i).get_attribute("data-paint") for i in range(3)] == [None, "#FFCC00", "#00AA88"]
            assert page.locator("#view rect[data-paint-cell]").count() == 2 and "🎨 2" in page.locator("#status").inner_text()
            page.locator("#palette").select_option("plasma")                   # 🌈 values recoloured, paint kept
            assert fills() != before["fills"] and read() == painted and csv() == before["csv"]
            assert cells.nth(1).get_attribute("data-paint") == "#FFCC00"
            page.reload()                                                       # 📝 the draft keeps the paint
            assert read() == painted and page.locator("#source").input_value() == text
            page.locator("#transpose").check()                                  # B1 is now the second row's first cell
            assert read() == painted and cells.nth(2).get_attribute("data-paint") == "#FFCC00"
            assert cells.nth(2).get_attribute("title").startswith("B1")
            cells.nth(2).focus()
            assert page.locator("#paint-target").inner_text() == "🎯 B1 🎨 #FFCC00"
            page.locator("#unpaint-cell").click()
            assert read() == raw | {"colors": [[None, None, "#00AA88"], [None, None, None]]}
            page.locator("#unpaint-all").click()
            assert read() == raw and page.locator("#view rect[data-paint-cell]").count() == 0
            saved = page.locator("#file")                                       # 📂 a saved original brings its paint back
            saved.set_input_files({"name": "painted.json", "mimeType": "application/json",
                                   "buffer": json.dumps(painted, ensure_ascii=False).encode()})
            page.wait_for_function("document.querySelector('#data-table td[data-paint]')")
            assert read() == painted and "colors" not in json.loads(page.locator("#source").input_value())
            saved.set_input_files({"name": "broken.json", "mimeType": "application/json",
                                   "buffer": json.dumps(raw | {"colors": [["red"]]}).encode()})
            page.wait_for_function("document.querySelector('#status').textContent.includes('🎨 colors')")
            assert page.locator("#status").get_attribute("data-error") is not None
    return {"status": "pass", "widths": [320, 1280], "colors": colors}


def check_excel(browser, html, output):
    """One real PSWB Python room and XLSX edit/import cycle; no mocked writer."""
    from btk import serve_static

    matrix = {"name": "出欠",                                                   # 🏷️ the corner of the CSV, of the workbook, and its sheet's name
              "z": [[1, None, "=SUM(A1:B2)"], [-2.5, "=ROUND(A2,0)", "=A1+B1"]],
              "x": ["朝", "昼", "夜"], "y": ["月", "火"]}
    vendor = Path(__file__).resolve().parents[1] / "vendor" / "ironmate"
    runtime = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/"
    mirror = Path(os.environ["CHAT_MIRROR"]) / "pyodide" if os.environ.get("CHAT_MIRROR") else None
    def provider(source, operation):
        code = ("import sys; from ironlib.xlsx_ooxml import " + operation +
                "; print(" + operation + "(sys.stdin.read()))")
        return subprocess.run([sys.executable, "-S", "-c", code], cwd=vendor, input=source,
                              capture_output=True, text=True, check=True).stdout.strip()
    with serve_static(html.resolve().parent) as origin:
        context = browser.new_context(viewport={"width": 1280, "height": 960})
        requests = []
        def asset(route):
            requests.append(route.request.url)
            if mirror:
                name = route.request.url.removeprefix(runtime).split("?")[0]
                path = mirror / name
                types = {".mjs": "text/javascript", ".wasm": "application/wasm", ".json": "application/json"}
                return route.fulfill(path=str(path), content_type=types.get(path.suffix, "application/octet-stream"),
                                     headers={"Access-Control-Allow-Origin": "*"})
            return route.continue_()
        context.route(runtime + "**", asset)
        page = context.new_page()
        try:
            page.goto(origin + "/" + html.name)
            open_intermediate(page)
            csv = lambda: page.evaluate("""async () => (await fetch(document.querySelector('a[download="heatmap.csv"]').href)).text()""")
            def draw_formulas(source):
                page.locator("#source").fill(json.dumps(source, ensure_ascii=False))
                page.locator("#draw-btn").click()
                page.locator('a[download="heatmap.csv"]').wait_for(state="attached", timeout=200_000)
            large = [[1] * 64 for _ in range(64)]
            page.locator("#source").fill(json.dumps(large))
            page.locator("#draw-btn").click()
            assert len(csv().splitlines()) == 65
            page.locator("#source").fill(json.dumps([[1] * 65 for _ in range(65)]))
            page.locator("#draw-btn").click()
            assert "4096セル" in page.locator("#status").inner_text()
            assert page.locator('a[download="heatmap.csv"]').count() == 0
            assert not requests, "a table of numbers started Python"
            large[-1][-1] = "=A1+2"
            draw_formulas(large)
            assert requests and csv().splitlines()[-1].split(",")[-1] == "3"
            draw_formulas(matrix)
            started = len(requests)
            page.locator("#transpose").check()
            page.locator("#flip-y").check()
            expected = "出欠,火,月\n朝,-2.5,1\n昼,-3,\n夜,,-4.5\n"
            assert csv() == expected
            page.locator("#data-table td").first.focus()                        # 🎨 shown top left = authored A2
            page.locator("#paint-color").fill("#3366ff")
            page.locator("#paint-cell").click()
            matrix = matrix | {"colors": [[None, None, None], ["#3366FF", None, None]]}
            assert csv() == expected and page.locator("[data-waiting]").count() == 0, "painting a cell changed the values or worked them out again"
            with page.expect_download(timeout=200_000) as downloaded:
                page.locator("#xlsx-save").click()
            assert len(requests) == started, "Excel started a second Python"
            workbook = output / "heatmap-formulas.xlsx"
            downloaded.value.save_as(workbook)
            raw = workbook.read_bytes()
            assert json.loads(provider(base64.b64encode(raw).decode(), "matrix_from_base64")) == matrix
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                assert 'name="出欠"' in archive.read("xl/workbook.xml").decode("utf-8")
            page.locator("#source").fill("[[999]]")
            page.locator("#draw-btn").click()
            page.locator("#file").set_input_files(str(workbook))
            page.wait_for_function("!document.querySelector('#file').disabled", timeout=30_000)
            assert json.loads(page.locator("#source").input_value()) | {"colors": matrix["colors"]} == matrix
            assert page.locator("#data-table td").first.get_attribute("data-paint") == "#3366FF"
            assert csv() == expected and page.locator("#status").get_attribute("data-error") is None
            original = page.locator("#source").input_value()
            cyclic = {"z": [["=B1", "=A1"]], "x": [0, 1], "y": [0]}
            broken = base64.b64decode(provider(json.dumps(cyclic), "matrix_to_base64"), validate=True)
            for data, expected_error in ((broken, "循環参照"), (b"not a zip", "invalid matrix XLSX")):
                page.locator("#file").set_input_files({"name": "invalid.xlsx", "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "buffer": data})
                page.wait_for_function("!document.querySelector('#file').disabled", timeout=30_000)
                assert expected_error in page.locator("#status").inner_text()
                assert page.locator("#status").get_attribute("data-error") is not None
                assert page.locator("#source").input_value() == original and csv() == expected
            return {"status": "pass", "workbook": workbook.name, "sha256": hashlib.sha256(raw).hexdigest(),
                    "csv": expected, "formula_and_labels": True, "invalid_preserves_source": True,
                    "runtime": runtime, "local_mirror": bool(mirror)}
        finally:
            context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', type=Path)
    parser.add_argument('--btk-dir', type=Path, default=Path('.test-deps/browser-test-kit'))
    parser.add_argument('--browser', type=Path)
    parser.add_argument('--out', type=Path, default=Path('heatmap-evidence'))
    args = parser.parse_args()
    sys.path.insert(0, str(args.btk_dir.resolve()))
    from btk import find_browser, serve_static
    from playwright.sync_api import sync_playwright

    args.out.mkdir(parents=True, exist_ok=True)
    report = {'schema': 'dragowing-heatmap-readability/1', 'status': 'incomplete',
              'scope': 'axis/legend against opaque CSS surface; numeric text against its own SVG cell; intentionally blank axes retain semantic nodes',
              'html': str(args.html.resolve()), 'cases': [], 'exports': []}
    report['keyboard'] = {'status': 'incomplete'}
    report['provenance'] = {
        'python': sys.version.split()[0], 'playwright': importlib.metadata.version('playwright'),
        'html_sha256': hashlib.sha256(args.html.read_bytes()).hexdigest(),
        'btk_files_sha256': {name: hashlib.sha256((args.btk_dir / name).read_bytes()).hexdigest()
                            for name in ('btk.py', 'btklib/svg_text.py', 'btklib/platform_adapter.py', 'btklib/element_overlay.py')},
    }
    try:
        with serve_static(args.html.resolve().parent) as origin, sync_playwright() as playwright:   # 🐍 a file:// page has no Python room
            selected = find_browser('chromium', playwright.chromium.executable_path)
            executable = str(args.browser.resolve()) if args.browser else selected.get('path')
            assert args.browser or selected['source'] != 'missing', selected
            browser = playwright.chromium.launch(headless=True, executable_path=executable, args=['--no-sandbox'])
            report['browser'] = {'version': browser.version, 'discovery': selected, 'explicit': bool(args.browser)}
            for width in (320, 1280):
                for theme in ('modern', 'github-like'):
                    context = browser.new_context(viewport={'width': width, 'height': 960}, device_scale_factor=1)
                    page = context.new_page()
                    page.set_default_timeout(10000)
                    page.goto(origin + "/" + args.html.name)
                    page.wait_for_function("document.querySelector('#view svg')")
                    page.locator('[data-ui-theme-switch]').select_option(theme)
                    page.evaluate('document.fonts.ready')
                    cells, result, inputs = (page.locator(selector).bounding_box() for selector in (
                        '#table-details', '[aria-labelledby="preview-heading"]', '[aria-labelledby="input-heading"]'))
                    if width == 1280:                        # 🧮 | 🌡️ side by side, the settings under both
                        assert result["x"] >= cells["x"] + cells["width"] - 1, (cells, result)
                    else:
                        assert result["y"] >= cells["y"] + cells["height"] - 1, (cells, result)
                    assert inputs["y"] >= max(box["y"] + box["height"] for box in (cells, result)) - 1, (inputs, cells, result)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    exported = page.evaluate(CHECK)
                    check_cell_editing(page)
                    report['exports'].append({'width': width, 'theme': theme, **exported})
                    for kind, data in FIXTURES.items():
                        source = draw(page, data, theme)
                        expected = transformed(data)
                        case = {'fixture': kind, 'width': width, 'theme': theme}
                        report['cases'].append(case)
                        case['semantics'] = check_semantics(page, source, expected)
                        case['observation'] = observe(page, expected)
                        assert case['observation']['status'] == 'pass', case['observation']['failed']
                        if kind == 'short':
                            case['layout_receipt_policy'] = check_layout_receipt_policy(case['observation'])
                        if kind == 'edge':
                            case['keyboard'] = check_keyboard(page, expected)
                        # Finish queued companion-scroll events before resetting the capture position.
                        page.locator('.hm-view-scroll').evaluate("""async e => {
                          await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
                          e.scrollLeft=0;
                          await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
                        }""")
                        assert page.locator('.hm-view-scroll').evaluate('e => e.scrollLeft') == 0, 'capture did not return to the first column'
                        stem = f'{kind}-{width}-{theme}'
                        page.locator('.hm-view-scroll').screenshot(path=str(args.out / f'{stem}.png'))
                        case['exports'] = save_exports(page, args.out, stem)
                        if kind == 'long':
                            # Evaluate new faults on the retained real-browser receipt, not the DOM.
                            from btklib.svg_text import evaluate_svg_text
                            paint = case['observation']['paint']
                            original_paint = json.dumps(paint, sort_keys=True)
                            groups = [item for item in paint['items'] if item['lines']]
                            assert groups, 'long-label group evidence missing'
                            group = groups[0]
                            assert group['status'] == 'pass', group
                            missing = dict(group)
                            del missing['background']
                            case['group_background_faults'] = {}
                            for name, altered in (('missing', missing),
                                                  ('translucent', dict(group, background='rgba(0, 0, 0, 0.5)'))):
                                verdict = evaluate_svg_text(altered, minimum_css_px=12, minimum_contrast=4.5)
                                case['group_background_faults'][name] = verdict
                                assert verdict['status'] == 'unsupported', verdict
                                assert 'opaque_srgb_background_required' in verdict['unsupported'], verdict
                                assert all(line['status'] == 'pass' for line in verdict['lines']), verdict
                            assert json.dumps(paint, sort_keys=True) == original_paint
                            case['mutations'] = check_mutations(page, expected)
                        case['transforms'] = []
                        if kind == 'edge':
                            if width == 320 and theme == 'modern':
                                case['mutations'] = check_mutations(page, expected, values=True)
                                draw(page, FIXTURES['short'], theme)
                                case['palettes'] = {}
                                for palette in ('viridis', 'cividis', 'plasma', 'rdbu', 'blues'):
                                    page.locator('#palette').select_option(palette)
                                    painted = observe_values(page, transformed(FIXTURES['short']))
                                    assert painted['status'] == 'pass', (palette, painted)
                                    case['palettes'][palette] = painted
                            continue
                        for transpose, flip in ((False, True), (True, False), (True, True)):
                            original = draw(page, data, theme, transpose=transpose, flip=flip)
                            expected_transform = transformed(data, transpose, flip)
                            semantic = check_semantics(page, original, expected_transform)
                            geometry = observe(page, expected_transform)
                            case['transforms'].append({'transpose': transpose, 'flip': flip, 'semantics': semantic, 'observation': geometry})
                            assert geometry['status'] == 'pass', geometry['failed']
                    if width == 320 and theme == 'modern':
                        source = draw(page, FIXTURES['short'], theme)
                        page.locator('#trace-index').select_option('1')
                        page.wait_for_function("document.querySelectorAll('#view rect[data-cell]').length === 1")
                        report['trace_selection'] = check_semantics(page, source, {'z': [[999]], 'xlabels': [0], 'ylabels': [0]})
                    context.close()
            report["table_pages"] = check_table_pages(browser, origin, args.html)
            report["table_page_conflicts"] = check_table_page_conflicts(browser, origin, args.html)
            report["tsv_drafts"] = check_tsv_drafts(browser, origin, args.html)
            report["table_appearance_drafts"] = check_table_appearance_drafts(browser, origin, args.html)
            report["cell_paint"] = check_cell_paint(browser, origin, args.html)
            report["excel"] = check_excel(browser, args.html, args.out)
            browser.close()
            assert sum('layout_receipt_policy' in case for case in report['cases']) == 4
            assert sum('keyboard' in case for case in report['cases']) == 4
            report['keyboard']['status'] = 'pass'
            report['status'] = 'pass'
    except Exception as error:
        report['error'] = f'{type(error).__name__}: {error}'
        raise
    finally:
        (args.out / 'observations.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': report['status'], 'cases': len(report['cases']), 'exports': len(report['exports']),
                      'mutations': sum(len(case.get('mutations', {})) for case in report['cases']),
                      'keyboard': report['keyboard']['status'],
                      'evidence': str(args.out)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
