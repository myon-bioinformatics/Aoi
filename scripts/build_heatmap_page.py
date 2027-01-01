"""🌡️ The DRAgoWing heatmap editor as one page (``page()``; ``uv run --locked --only-group pages python
scripts/build_heatmap_page.py`` writes it to stdout).

Its parts are PySaiyanWeBoo's, the pinned ``pysaiyanweboo`` (📦 the ``pages`` group in pyproject.toml): the stylesheet (``bundle_css``), the theme switch, the stat tiles and the browser modules (ui.js,
scroll.js, records.js for the drafts, imagestudio.js for heatmap colors). The formulas (``sheet_values``, below) and Excel (pinned Ironmate) run in one
PSWB/MAKIMONO Python room, started when first needed. Only the heatmap controls,
axes, and other page-specific behavior live here; the browser matrix parser is the existing PSWB imagestudio module.
"""
import argparse
import html
import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from pswlib import bundles as bundleslib, forms as formslib, shared as sharedlib, sources as sourceslib, theme as themelib  # noqa: E402  (📦 the pinned PySaiyanWeBoo)
from pswlib.element_appearance import (  # noqa: E402
    element_appearance_client_js, element_appearance_controls_css,
    element_appearance_controls_html, studio_inspector_html,
)
from dragowing import FONT, PALETTE  # noqa: E402

# 🎨 The heatmap's own rules, after PySaiyanWeBoo's sheet (every theme of the switch, scroll, records).
HEATMAP_CSS = """@layer components{
.hm-head{display:flex;align-items:flex-start;justify-content:space-between;gap:1rem;flex-wrap:wrap;margin-bottom:var(--ui-space)}
.hm-head .ui-title{margin:0 0 .25rem}
.hm-head .ui-muted{margin:0}
.hm-head .ui-layout-switch{display:inline-flex;flex-wrap:wrap;align-items:center;gap:.5rem;margin:0;border:0;padding:0}
.hm-source{width:100%;box-sizing:border-box;font-family:var(--ui-font-mono);min-height:7.5rem;resize:vertical}
#heatmap-form #file{display:block;max-width:100%;box-sizing:border-box}
[data-table-source] :is(select,textarea){max-width:100%;box-sizing:border-box}
[data-heatmap-workspace]{align-items:start}[data-heatmap-workspace]>*{min-width:0}
.hm-grid{margin:.75rem 0}
.hm-grid label{display:block}
.hm-grid .ui-input,.hm-grid select{width:100%;box-sizing:border-box;margin-top:.25rem}
.hm-checks label{display:inline-flex;align-items:center;gap:.4rem;cursor:pointer;color:var(--ui-fg)}
.hm-range-row{display:grid;grid-template-columns:1fr auto;gap:.5rem;align-items:center;margin-top:.25rem}
.hm-range-row input[type=range]{width:100%;margin:0}
.hm-primary{border-color:var(--ui-accent);font-weight:700}
.hm-status{margin:.5rem 0;font-weight:600;overflow-wrap:anywhere}
.hm-status[data-error]{color:var(--ui-danger)}
.hm-legend{display:flex;flex-wrap:wrap;align-items:center;gap:.75rem;margin:.75rem 0;padding:.5rem .75rem;border:1px solid var(--ui-border);border-radius:var(--ui-radius)}
.hm-bar{flex:1 1 180px;min-width:120px;height:16px;border:1px solid var(--ui-border);border-radius:var(--ui-radius);overflow:hidden;display:flex}
.hm-bar-grad{width:100%;height:100%}
.hm-bar-step{flex:1 1 0;height:100%}
.hm-cell-info{margin:.5rem 0;padding:.5rem .75rem;border-left:4px solid var(--ui-accent);background:var(--ui-bg);font-family:var(--ui-font-mono);font-size:.875rem;overflow-wrap:anywhere}
.ui-scroll-table>.hm-view-scroll[data-ui-scroll="table"]{max-height:none}
.hm-view-scroll{border:1px solid var(--ui-border);border-radius:var(--ui-radius);padding:.75rem;background:repeating-conic-gradient(color-mix(in srgb,var(--ui-border) 22%,transparent) 0 25%,transparent 0 50%) 0 0/16px 16px}
#view{width:max-content;background:var(--ui-panel)}
.hm-view-scroll svg{display:block;max-width:none;height:auto}
.hm-view-scroll rect[data-cell]{cursor:pointer}
.hm-view-scroll rect[data-selected]{outline:3px solid var(--hm-cell-ink,currentColor);outline-offset:-3px}
.hm-details{margin:.75rem 0 0}
.hm-details summary{cursor:pointer;font-weight:600}
.hm-cells[data-table-appearance]{font-family:var(--hm-table-font);font-size:var(--hm-table-size)}
.hm-cells[data-table-appearance] th{color:var(--hm-table-ink)}
#table-intermediate-view{max-block-size:18rem;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}
.hm-cells{width:auto}
.hm-cells th[data-ref]{color:var(--ui-muted);font-weight:400;text-align:center;width:48px}
.hm-cells td{width:80px;white-space:nowrap}
.hm-cells td[contenteditable]{cursor:text;min-width:4ch}
.hm-cells :is(td,th)[contenteditable]:focus{outline:2px solid currentColor;outline-offset:-3px}
.hm-shape{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));max-width:320px}
.hm-shape .ui-button{min-width:0;padding-inline:0;white-space:nowrap}
.hm-cells th[data-name]{cursor:text}
.hm-cells th[data-name]:empty::before{content:"✏️";opacity:.35}
.hm-cells th[data-name=name]:empty::before{content:"🏷️"}
.hm-cells td[data-formula]{font-style:italic}
a.ui-button{display:inline-flex;align-items:center;text-decoration:none;box-sizing:border-box}
.hm-actions button,.hm-actions a.ui-button{min-height:44px}
[hidden]{display:none!important}
}
/* ⏳ out of sight after a blink (0.2 s), so an edit whose values come at once does not flash */
[data-waiting] :is(#stats,#legend,#cell-info,#view){visibility:hidden;transition:visibility 0s .2s}
/* 🧮 | 🌡️ one row of 8px steps; ⚙️ the settings take the full width under it */
[data-simplex-workspace]{grid-template-columns:repeat(auto-fit,minmax(min(100%,384px),1fr));gap:16px;align-items:start}
[data-simplex-workspace]>*{min-width:0;margin-block:0}
[data-simplex-workspace][data-table-view=heatmap]{grid-template-columns:minmax(0,1fr)}
[data-simplex-workspace][data-table-view=heatmap] #table-details{display:none!important}
[data-simplex-workspace][data-table-view=raw] :is(#stats,#legend,#cell-info,.hm-view-scroll){display:none!important}
#table-page-view{max-width:100%;margin:4px 0 8px}
[data-heatmap-workspace]{grid-template-columns:minmax(0,1fr)}
/* 🎯 the picked cell's tag stands as tall as the 🎨 🧽 buttons beside it */
#paint-target{box-sizing:border-box;min-height:48px;display:inline-flex;align-items:center;padding:8px}
/* 🗂️ the folded settings' heading reads as their summary; 📊 the four tiles stay small beside the figure, one row on a phone */
#heatmap-settings>summary{cursor:pointer}#input-heading{display:inline;margin:0}
#stats .ui-stats{grid-template-columns:repeat(2,minmax(0,1fr))}#stats .ui-stat{margin:0;padding:8px}
@media(max-width:600px){#stats .ui-stats{grid-template-columns:none;grid-auto-flow:column;grid-auto-columns:144px;overflow-x:auto;padding-bottom:8px}}
#table-scroll{margin-block-start:8px}#table-details .hm-actions:last-child{margin-block-end:0}[aria-labelledby=preview-heading]>h2{margin:0 0 8px}
#stats .ui-stat-value{font-size:24px;line-height:32px}
main:has(#export-axes:checked) #legend{display:none!important}   /* 🏷️ one legend: the figure draws its own while 軸ラベル・凡例 is on */
"""


# 🧩 Named PSWB exports used by this page; scroll.js also binds [data-ui-scroll] on load.
MODULES = (("ui.js", ("copyText", "bindTheme", "keeper", "once")), ("scroll.js", ("refreshScroll",)), ("records.js", ("bindDrafts",)),
           ("pager.js", ("pagerIndex",)),
           ("theme.js", ("contrast",)), ("async-task.js", ("pythonRoom",)),
           ("imagestudio.js", ("heatmapColor", "matrix", "textLayout", "textFont")))

PAGE = r"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ | DRAgoWing</title>
<style>__STYLE_CSS__</style>
</head>
<body class="ui-elements" data-ui-theme="modern">
<main class="ui-page">
<header class="hm-head">
  <div>
    <h1 class="ui-title">__TITLE__</h1>
    __LIBRARY__
  </div>
  __THEME_SWITCH__
</header>
<div id="table-tabs" class="ui-artifact-tabs" data-ui-artifact-tabs>
  <div class="ui-artifact-rail" data-ui-artifact-rail role="group" aria-label="表"></div>
  <button type="button" data-ui-artifact-add aria-label="表を追加">＋</button>
</div>
<label for="table-page-view">表示</label>
<select id="table-page-view" class="ui-input" data-table-field="page-view">
  <option value="both">表とヒートマップ</option><option value="raw">表・生データ</option><option value="heatmap">ヒートマップ</option>
</select>
<p class="ui-muted" id="table-pages-warning" role="status" aria-live="polite" hidden></p>
<div id="table-pages-storage" hidden><input type="hidden" id="table-pages-draft" value=""></div>

<div class="ui-grid" data-simplex-workspace data-ui-design-workspace>
<details class="ui-panel hm-details" id="table-details" data-ui-design-region="cells" data-ui-design-live open hidden>
  <summary__CELLS_LABEL__>__CELLS__</summary>
  <div class="ui-shell-scroll" data-ui-scroll="table" data-scroll-label="セル" id="table-scroll">
    <table class="ui-table hm-cells" id="data-table"></table>
  </div>
  <div class="ui-studio-row hm-actions hm-shape" role="group" aria-label="行と列を足す・消す">
    <button type="button" class="ui-button" id="add-row" title="🎯 のセルの次に行を足す（🎯 がなければ最後）">➕ 行</button>
    <button type="button" class="ui-button" id="del-row" title="🎯 のセルの行を消す" disabled>➖ 行</button>
    <button type="button" class="ui-button" id="add-col" title="🎯 のセルの次に列を足す（🎯 がなければ最後）">➕ 列</button>
    <button type="button" class="ui-button" id="del-col" title="🎯 のセルの列を消す" disabled>➖ 列</button>
  </div>
  <div class="ui-studio-row hm-actions" role="group" aria-label="🎨 セルの塗り（値の配色とは別）">
    <input type="hidden" id="cell-paint-draft" data-table-field="cell-paint" value="null">
    <input class="ui-input" id="paint-color" type="color" value="#ffcc00" aria-label="🎨 塗る色">
    <button type="button" class="ui-button" id="paint-cell" disabled>🎨 塗る</button>
    <button type="button" class="ui-button" id="unpaint-cell" disabled>🧽 消す</button>
    <button type="button" class="ui-button" id="unpaint-all" disabled>🧽 すべて</button>
    <span class="ui-tag" id="paint-target" aria-live="polite">🎯 —</span>
  </div>
</details>
<section class="ui-panel" aria-labelledby="preview-heading" data-ui-design-region="preview" data-ui-design-live>
  <h2 id="preview-heading">__PREVIEW__</h2>
  <input type="hidden" id="table-appearance-draft" data-table-field="table-appearance" value="{}">
  __TABLE_INSPECTOR__
  <p role="status" id="status" class="hm-status" aria-live="polite"></p>
  __STATS__
  <div class="hm-legend" id="legend" hidden>
    <span id="legend-low" class="ui-tag"></span>
    <div class="hm-bar" id="legend-bar" aria-hidden="true"></div>
    <span id="legend-high" class="ui-tag"></span>
    <span class="ui-muted" id="legend-note"></span>
  </div>
  <p class="hm-cell-info" id="cell-info" hidden>セルをクリックまたはカーソルを合わせると、行・列・元の値・表示色を確認できます。</p>
  <div class="ui-shell-scroll hm-view-scroll" data-ui-scroll="table" data-scroll-label="ヒートマップ">
    <div id="view"></div>
  </div>
</section>
</div>

<div class="ui-grid" data-heatmap-workspace>
<section class="ui-panel" aria-labelledby="input-heading">
  <details id="heatmap-settings"__OPEN__><summary><h2 id="input-heading">__DATA__</h2></summary>
  <form id="heatmap-form">
      <div>
        <label for="file">ファイルを開く（2 MB 以下）</label>
        <input class="ui-input" id="file" data-chrome-io="🌡️ 行列・CSV・Plotly JSON・Excel" type="file" accept=".toon,.json,.csv,.tsv,.txt,.xlsx,application/json,text/csv,text/tab-separated-values,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet">
      </div>
    <div class="ui-grid hm-grid">
      <div>
        <label for="palette">配色パレット</label>
        <select class="ui-input" id="palette" data-table-field="colours">
          <option value="white">白（値で色分けしない）</option>
          <option value="viridis">Viridis 風</option>
          <option value="cividis">Cividis 風（色覚多様性配慮）</option>
          <option value="plasma">Plasma 風</option>
          <option value="rdbu">青 – 白 – 赤（発散）</option>
          <option value="blues">青（単色階調）</option>
        </select>
      </div>
      <div>
        <label for="steps">色の段階（0 は連続、2〜256）</label>
        <div class="hm-range-row">
          <input id="steps-range" type="range" min="0" max="256" value="0" aria-label="色の段階スライダー">
          <input class="ui-input" id="steps" data-table-field="steps" type="number" min="0" max="256" value="0" style="width:5.5rem">
        </div>
      </div>
      <div>
        <label for="zmin">色の下限（空欄は自動）</label>
        <input class="ui-input" id="zmin" data-table-field="zmin" type="number" step="any" placeholder="自動">
      </div>
      <div>
        <label for="zmax">色の上限（空欄は自動）</label>
        <input class="ui-input" id="zmax" data-table-field="zmax" type="number" step="any" placeholder="自動">
      </div>
    </div>
    <div class="ui-studio-row hm-checks">
      <label><input type="checkbox" id="labels" data-table-field="labels" checked> 値を表示</label>
      <label><input type="checkbox" id="reverse-palette" data-table-field="reverse"> 配色を反転</label>
      <label><input type="checkbox" id="transpose" data-table-field="transpose"> 転置（行⇄列）</label>
      <label><input type="checkbox" id="flip-y" data-table-field="flip-y"> 上下反転</label>
      <label><input type="checkbox" id="export-axes" data-table-field="export-axes" checked> 軸ラベル・凡例を表示</label>
    </div>
    <div class="ui-studio-row hm-actions">
      <button class="ui-button hm-primary" type="submit" id="draw-btn">描画</button>
      <button class="ui-button" type="button" id="continuous">連続色に戻す</button>
      <button class="ui-button" type="button" id="auto-range">範囲を自動に戻す</button>
      <button class="ui-button" type="button" id="reset-draft">既定に戻す</button>
    </div>
    <p class="ui-muted" id="draft-note">設定と入力内容はこのブラウザに一時保存されます（外部送信なし）。</p>
  </form></details>
</section>

<section data-heatmap-result aria-label="結果">
<div>
  <p id="downloads" class="ui-studio-row hm-actions"></p>
  <button type="button" class="ui-button" id="xlsx-save" data-chrome-io="📊 Excel" disabled>Excel を保存</button>
  <div class="ui-studio-row hm-actions" id="copy-actions" hidden>
    <button type="button" class="ui-button" id="copy-csv" data-chrome-io="📋 CSV">CSV をコピー</button>
    <button type="button" class="ui-button" id="copy-md" data-chrome-io="📋 Markdown 表">Markdown 表をコピー</button>
    <span class="ui-muted" id="copy-status" role="status" aria-live="polite"></span>
  </div>
</div>
</section>
</div>
</main>

<script type="application/json" id="sheet-room-sources">__ROOM_SOURCES__</script>
__SCRIPTS__
</body>
</html>"""

SCRIPT = r"""(() => {
  const DEFAULT_PALETTE = __PALETTE__;
  const PALETTES = {
    white: { name: "白", stops: ["#FFFFFF", "#FFFFFF"] },
    viridis: { name: "Viridis 風", stops: DEFAULT_PALETTE },
    cividis: { name: "Cividis 風", stops: ["#00224E", "#414D6B", "#7C7B78", "#BBAE6F", "#FEE838"] },
    plasma: { name: "Plasma 風", stops: ["#0D0887", "#7E03A8", "#CC4778", "#F89540", "#F0F921"] },
    rdbu: { name: "青–白–赤", stops: ["#2166AC", "#92C5DE", "#F7F7F7", "#F4A582", "#B2182B"] },
    blues: { name: "青単色", stops: ["#F7FBFF", "#C6DBEF", "#6BAED6", "#2171B5", "#08306B"] },
  };
  let PALETTE = PALETTES.white.stops;
  const clone = structuredClone;
  function fail(message) { throw Error(message); }
  const ui = globalThis.PySaiyanWeBoo;
  const heatColor = (value, low, high, levels = 0) => ui.heatmapColor(value, low, high, levels, PALETTE);
  ui.bindTheme(document);

  const el = id => document.getElementById(id);
  const urls = [];
  let lastState = null;
  let room = null, excelBusy = false;
  const tableTarget = { id: "table" };
  let tableAppearance = {};
  let syncTableAppearance = () => {};
  let paint = null;                 // 🎨 explicit cell paint (Ironmate's matrix `colors`), in the authored z's places
  let pick = null;                  // [r, c] of the authored cell that 🎨 paints
  let view = { transpose: false, flipY: false };
  const tableDefaults = { color: "#2563eb", font: "Meiryo", size: 16 };
  const tableFonts = {
    Meiryo: __FONT__,
    "Yu Mincho": '"Yu Mincho", 游明朝, serif',
    "Yu Gothic": '"Yu Gothic", 游ゴシック, sans-serif',
    mono: "var(--ui-font-mono)",
  };

  function tableAppearancePatch(value) {
    const patch = {};
    if (!value || typeof value !== "object" || Array.isArray(value)) return patch;
    if (typeof value.color === "string" && /^#[0-9a-f]{6}$/i.test(value.color)) patch.color = value.color.toLowerCase();
    if (Object.hasOwn(tableFonts, value.font)) patch.font = value.font;
    if (Number.isInteger(value.size) && value.size >= 1 && value.size <= 512) patch.size = value.size;
    return patch;
  }

  function paintTableAppearance() {
    const table = el("data-table");
    table.toggleAttribute("data-table-appearance", Object.keys(tableAppearance).length > 0);
    const { color, font, size } = { ...tableDefaults, ...tableAppearance };
    table.style.setProperty("--hm-table-ink", color);
    table.style.setProperty("--hm-table-font", tableFonts[font]);
    table.style.setProperty("--hm-table-size", size + "px");
  }

  function refreshIntermediate() {
    const mode = el("table-intermediate").value;
    const view = el("table-intermediate-view");
    view.hidden = !(mode && lastState);
    view.textContent = view.hidden ? "" : JSON.stringify(mode === "source" ? lastState.original : lastState.visible, null, 2);
  }

  el("table-intermediate").addEventListener("change", refreshIntermediate);
  bindObjectElementAppearance("table-studio", {
    defaults: tableDefaults,
    elementById: id => id === tableTarget.id ? tableTarget : null,
    read: () => tableAppearance,
    showFont: () => true,
    showSize: () => true,
    onReady: sync => { syncTableAppearance = sync; },
    apply: (_, patch) => {
      tableAppearance = { ...tableAppearance, ...tableAppearancePatch(patch) };
      draw();
    },
    resetOne: () => { tableAppearance = {}; draw(); },
  });

  function setStatus(text, isError = false) {
    const node = el("status");
    node.textContent = text;
    if (isError) node.setAttribute("data-error", "");
    else node.removeAttribute("data-error");
  }

  function clearOutput(waiting = false) {   // ⏳ the figure keeps its place, unseen, until the formulas are worked out
    el("view").closest("section").toggleAttribute("data-waiting", waiting);
    for (const id of ["paint-cell", "unpaint-cell", "unpaint-all"]) el(id).disabled = true;
    if (!waiting) {
      for (const id of ["stats", "legend", "cell-info"]) el(id).hidden = true;
      el("view").replaceChildren();
    }
    el("table-details").hidden = true;
    el("copy-actions").hidden = true;
    el("copy-status").textContent = "";
    el("downloads").replaceChildren();
    el("data-table").replaceChildren();
    lastState = null;
    refreshIntermediate();
    el("xlsx-save").disabled = true;
    for (const url of urls.splice(0)) URL.revokeObjectURL(url);
  }

  function download(name, blob, io) {
    const link = document.createElement("a");
    if (io) link.dataset.chromeIo = io;   // under a PySaiyanWeBoo header this save is one of its 💾 rows
    link.className = "ui-button";
    link.download = name;
    link.textContent = "⬇ " + name;
    link.href = URL.createObjectURL(blob);
    urls.push(link.href);
    el("downloads").append(link);
    return link;
  }

  // 📜 PySaiyanWeBoo's ui-toon: a host holding Ironmate's TOON reader/writer (the portfolio's 💾 room: dump_toon / parse_toon)
  // claims the ask and answers. With a host the matrix is kept as a TOON original; alone, this page keeps JSON.
  const toonAsk = (op, input) => new Promise((resolve, reject) => {
    if (document.dispatchEvent(new CustomEvent("ui-toon", { cancelable: true, detail: { op, input, resolve, reject } })))
      reject(Error("no TOON host"));
  });
  const toonHost = () => !document.dispatchEvent(new CustomEvent("ui-toon", { cancelable: true, detail: { op: "probe", resolve() {}, reject() {} } }));
  function matrixSave(rawMatrix) {
    const json = new Blob([JSON.stringify(rawMatrix)], { type: "application/json" });
    if (!toonHost()) return download("matrix.json", json, "行列 JSON（元の順序・数式付き）");
    const link = download("matrix.toon", json, "行列 TOON（元の順序・数式付き）");
    link.addEventListener("click", async event => {
      event.preventDefault();
      const keep = document.createElement("a");
      try {
        keep.href = URL.createObjectURL(new Blob([await toonAsk("dump", rawMatrix)], { type: "text/plain;charset=utf-8" }));
        keep.download = "matrix.toon";
      } catch {
        keep.href = URL.createObjectURL(json);
        keep.download = "matrix.json";   // the room could not start: the same matrix, as JSON
      }
      keep.click();
      setTimeout(() => URL.revokeObjectURL(keep.href), 1000);
    });
    return link;
  }

  function fmtNum(n) {
    if (n === null || n === undefined) return "—";
    if (Number.isInteger(n)) return String(n);
    return Number(n.toPrecision(6)).toString();
  }

  function parseCellToken(token) {
    const trimmed = token.trim();
    if (!trimmed || /^(?:null|na|n\/a)$/i.test(trimmed)) return { kind: "null", value: null };
    if (trimmed.startsWith("=")) return { kind: "formula", value: trimmed };
    if (/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(trimmed)) {
      const n = Number(trimmed);
      if (Number.isFinite(n) && (!Number.isInteger(n) || Number.isSafeInteger(n))) {
        return { kind: "number", value: n };
      }
    }
    return { kind: "label", value: trimmed };
  }

  function parseTableText(raw, mode) {
    const lines = raw.replace(/\r\n?/g, "\n").split("\n");
    const sep = mode.startsWith("tsv") ? "\t" : (mode === "csv" ? "," : (lines.some(l => l.trim() !== "" && l.includes("\t")) ? "\t" : ","));
    const opts = {quoteMode: mode === "tsv-literal" ? "literal" : "quoted"};
    const checkQuotes = sep === "\t" && (mode === "auto" || mode === "tsv");
    // A tab-only line is a row of missing cells, not a blank separator.
    const rows = lines.filter(l => l.trim() !== "" || (sep === "\t" && l.includes("\t"))).map(line => {
      const ambiguous = "TSVの引用符の扱いを入力形式で選んでください（原文は変更していません）";
      const read = options => parseDelimitedRecord(line, sep, options).map(field => field.trim());
      let quoted;
      try { quoted = read(opts); }
      catch (error) {
        if (checkQuotes && line.includes('"')) fail(ambiguous);
        if (error.message === "unterminated quoted field") fail("CSV の引用符が閉じられていません（複数行セルは未対応）");
        fail("引用符の後に不正な文字があります");
      }
      if (checkQuotes && line.includes('"')) {
        const literal = read({quoteMode: "literal"});
        if (quoted.length !== literal.length || quoted.some((field, i) => field !== literal[i])) fail(ambiguous);
      }
      return quoted;
    });
    if (!rows.length) fail("入力が空です");
    const width = rows[0].length;
    if (!width || rows.some(r => r.length !== width)) fail("各行の列数が揃っていません");

    const parsed = rows.map(r => r.map(parseCellToken));
    const row0HasLabel = parsed[0].some(c => c.kind === "label");
    const col0HasLabel = rows.length > 1 && parsed.slice(1).every(r => r[0].kind === "label" || r[0].kind === "null")
      && parsed.slice(1).some(r => r[0].kind === "label");
    const col0AllLabel = rows.every(r => r[0].kind === "label");

    let xlabels, ylabels, r0 = 0, c0 = 0;
    if (row0HasLabel && rows.length > 1) {
      r0 = 1;
      if (col0HasLabel && width > 1) {
        c0 = 1;
        xlabels = rows[0].slice(1);
        ylabels = rows.slice(1).map(r => r[0]);
      } else {
        xlabels = rows[0];
        ylabels = rows.slice(1).map((_, i) => i);
      }
    } else if (col0AllLabel && width > 1) {
      c0 = 1;
      xlabels = Array.from({ length: width - 1 }, (_, i) => i);
      ylabels = rows.map(r => r[0]);
    } else {
      xlabels = Array.from({ length: width }, (_, i) => i);
      ylabels = rows.map((_, i) => i);
    }

    const z = parsed.slice(r0).map(row => row.slice(c0).map(cell => {
      if (cell.kind === "label") fail(`数値として読めない値があります: ${cell.value}`);
      return cell.value;
    }));
    // how it was written (kept out of the scene's source): the cells go back into the text in the same shape
    return Object.defineProperty({ z, x: xlabels, y: ylabels }, "text", { value: { rows, r0, c0, sep, opts, mode } });
  }

  function parseInputSource(rawText, mode, traceIdx) {
    const trimmed = rawText.trim();
    if (!trimmed) fail("数値を入力してください");
    const useJson = mode === "json" || (mode === "auto" && (trimmed.startsWith("[") || trimmed.startsWith("{")));
    if (!useJson) {
      el("trace-wrap").hidden = true;
      return { source: parseTableText(rawText, mode), traceCount: 0 };
    }
    const parsed = JSON.parse(trimmed);
    if (parsed && !Array.isArray(parsed) && Array.isArray(parsed.data)) {
      const traces = parsed.data.filter(t => t && t.type === "heatmap");
      if (!traces.length) fail("Plotly JSON に type: 'heatmap' のトレースが見つかりません");
      if (traces.length > 1) {
        const select = el("trace-index");
        const prev = Number.isInteger(traceIdx) ? traceIdx : 0;
        const chosen = Math.max(0, Math.min(traces.length - 1, prev));
        select.replaceChildren(...traces.map((t, i) => {
          const opt = document.createElement("option");
          opt.value = String(i);
          opt.textContent = t.name ? `${i + 1}: ${t.name}` : `トレース ${i + 1}`;
          return opt;
        }));
        select.value = String(chosen);
        el("trace-wrap").hidden = false;
        return { source: parsed, matrixSource: traces[chosen], traceCount: traces.length };
      }
      el("trace-wrap").hidden = true;
      return { source: parsed, matrixSource: traces[0], traceCount: 1 };
    }
    el("trace-wrap").hidden = true;
    return { source: parsed, traceCount: 0 };
  }

  // 🧮 Cells, as in a spreadsheet: A1 is the first number of the first row (labels are not cells), and a cell that starts
  // with "=" is a formula over the others. The input text keeps what was written (the formula) and the heatmap draws the value,
  // so the two go back and forth: an edited cell is written into the text, and the text is read again.
  const colName = i => { let s = ""; for (let n = i + 1; n > 0; n = Math.floor((n - 1) / 26)) s = String.fromCharCode(65 + (n - 1) % 26) + s; return s; };
  const isFormula = v => typeof v === "string" && v.trim().startsWith("=");
  const matrixOf = source => Array.isArray(source) ? source : source.z;
  const withMatrix = (source, z) => Array.isArray(source) ? z : { ...source, z };
  // 🐍 sheet_values() (Python, in the room below) works the formulas out; its answers are kept by the cells, the 📚 sample's from the build
  const answers = new Map(Object.entries(__SHEET_VALUES__));
  async function calculate(raw) {
    const key = JSON.stringify(raw);
    if (!answers.has(key)) answers.set(key, JSON.parse(await python("sheet_values", key)));
    return answers.get(key);
  }
  const valued = (raw, answer) => raw.map((row, r) => row.map((v, c) =>
    isFormula(v) ? answer?.[colName(c) + (r + 1)] ?? null : v === "" ? null : v));
  let sheet = null;                                          // what the cells were read from: the text's parts and the raw matrix

  function writeSheet() {                                    // the raw cells back into the input text, in the form it was written
    const { parsed, raw } = sheet, before = el("source").value;
    let text;
    if (parsed.source.text) {
      const { rows, r0, c0, sep, opts } = parsed.source.text;
      raw.forEach((row, r) => {
        row.forEach((v, c) => { rows[r + r0][c + c0] = v === null ? "" : String(v); });
      });
      // A single missing cell would serialize as a blank line and lose its row.
      text = rows.map(row => row.length === 1 && row[0] === "" ? "null" : formatDelimitedRecord(row, sep, opts)).join("\n");
      // An entirely missing TSV needs a nonblank token for auto detection and redraw.
      if (!text.trim()) text = "null" + text;
    } else if (Array.isArray(parsed.source)) {
      text = before.includes("\n") ? "[\n" + raw.map(row => "  " + JSON.stringify(row)).join(",\n") + "\n]" : JSON.stringify(raw);
    } else {
      text = before.includes("\n") ? JSON.stringify(parsed.source, null, 2) : JSON.stringify(parsed.source);
    }
    el("source").value = text;
    draw();
  }

  function editCell(r, c, written) {
    const t = written.trim(), cellToken = parseCellToken(t);
    if (cellToken.kind === "label") { setStatus(`${colName(c)}${r + 1}: 数値か、= で始まる式を書いてください`, true); return; }
    sheet.raw[r][c] = cellToken.value;
    writeSheet();
  }

  // 🏷️ The names beside the cells — the table's, each column's and each row's ("" = not named) — are never cells: A1 stays
  // the first number. They stay where the text already keeps them: the first row and column of a table text (its corner is
  // the table's name), or name / x / y of JSON.
  function tableNames(source) {                              // of a parsed table text
    const { rows, r0, c0 } = source.text, blank = size => Array(size).fill("");
    return { name: r0 && c0 ? rows[0][0] : "", x: r0 ? rows[0].slice(c0) : blank(source.z[0].length),
             y: c0 ? rows.slice(r0).map(row => row[0]) : blank(source.z.length) };
  }
  function sheetNames() {
    const { parsed, raw } = sheet, m = parsed.matrixSource;
    if (parsed.source.text) return tableNames(parsed.source);
    const list = (value, size) => Array.isArray(value) && value.length === size ? value.map(v => v === null ? "" : String(v)) : Array(size).fill("");
    return Array.isArray(m) ? { name: "", x: list(null, raw[0].length), y: list(null, raw.length) }
      : { name: typeof m.name === "string" ? m.name : "", x: list(m.x, raw[0].length), y: list(m.y, raw.length) };
  }

  function writeNamed(names, raw) {                          // the names and the raw cells back into the input text
    const { parsed } = sheet, m = parsed.matrixSource, before = el("source").value;
    const head = !!names.name || names.x.some(Boolean), side = names.y.some(Boolean);
    const explicit = () => JSON.stringify({ ...(names.name ? { name: names.name } : {}), ...(names.x.some(Boolean) ? { x: names.x } : {}),
                                            ...(side ? { y: names.y } : {}), z: raw }, null, 2);
    let text = null;
    if (parsed.source.text) {                                // a table text stays one while reading it again gives the same table
      const { sep, opts, mode } = parsed.source.text;
      const rows = [...(head ? [[...(side ? [names.name] : []), ...names.x]] : []),
                    ...raw.map((row, r) => [...(side ? [names.y[r]] : []), ...row.map(v => v === null ? "" : String(v))])];
      // A single missing cell would serialize as a blank line and lose its row; an entirely missing TSV needs a nonblank token.
      const made = rows.map(row => row.length === 1 && row[0] === "" ? "null" : formatDelimitedRecord(row, sep, opts)).join("\n");
      const candidate = made.trim() ? made : "null" + made;
      try {
        const again = parseTableText(candidate, mode);
        if (JSON.stringify([tableNames(again), again.z]) === JSON.stringify([names, raw])) text = candidate;
      } catch { /* no longer a table text */ }
      if (text === null) {                                   // a name it cannot hold (a number, a corner with no row names): JSON holds it
        const format = el("format");
        if (format.value !== "auto" && format.value !== "json") format.value = "auto";
        text = explicit();
      }
    } else if (Array.isArray(m)) {
      text = head || side ? explicit()
        : before.includes("\n") ? "[\n" + raw.map(row => "  " + JSON.stringify(row)).join(",\n") + "\n]" : JSON.stringify(raw);
    } else {
      for (const [key, value, kept] of [["name", names.name, !!names.name], ["x", names.x, names.x.some(Boolean)], ["y", names.y, side]])
        if (kept) m[key] = value; else delete m[key];
      m.z = raw;
      text = before.includes("\n") ? JSON.stringify(parsed.source, null, 2) : JSON.stringify(parsed.source);
    }
    el("source").value = text;
    draw();
  }

  function renameSheet(kind, index, written) {               // ✏️ the table's name ("name"), a column's ("x") or a row's ("y")
    const names = sheetNames();
    if (kind === "name") names.name = written.trim(); else names[kind][index] = written.trim();
    writeNamed(names, sheet.raw);
  }

  // a formula follows its cells when a row or column comes or goes; `gone` hears of a reference to the removed one
  const refShift = (written, rows, at, delta, gone = () => {}) => !isFormula(written) ? written
    : written.replace(/(?<![A-Za-z0-9.])([A-Za-z]{1,3})([0-9]+)(?![A-Za-z0-9(])/g, (all, letters, digits) => {
      const col = [...letters.toUpperCase()].reduce((n, ch) => n * 26 + ch.charCodeAt(0) - 64, 0) - 1, here = rows ? digits - 1 : col;
      if (delta < 0 && here === at) gone();
      if (here < at || delta < 0 && here === at) return all;
      return rows ? letters + (Number(digits) + delta) : colName(col + delta) + digits;
    });

  function reshapeSheet(rows, at, delta) {                   // ➕ (delta 1) an empty, unnamed row or column at `at`, or ➖ (-1) that one
    const names = sheetNames(), width = sheet.raw[0].length, size = rows ? sheet.raw.length : width;
    if (delta < 0 && size < 2) return setStatus(rows ? "最後の1行は消せません" : "最後の1列は消せません", true);
    if (delta > 0 && (rows ? (size + 1) * width : sheet.raw.length * (size + 1)) > 4096) return setStatus("表は 4096 セルまでです", true);
    const edit = (line, blank) => { delta > 0 ? line.splice(at, 0, blank) : line.splice(at, 1); return line; };
    const reshaped = matrix => rows ? edit(matrix, Array(width).fill(null)) : matrix.map(row => edit(row, null));
    // ➖ a row or column a formula elsewhere still reads stays: the formula is the writer's to change first (nothing is
    // rewritten into an error for them)
    const readers = [];
    const shifted = sheet.raw.map((row, r) => row.map((v, c) => refShift(v, rows, at, delta, () => {
      const name = colName(c) + (r + 1);
      if ((rows ? r : c) !== at && !readers.includes(name)) readers.push(name);
    })));
    if (readers.length) return setStatus(`${readers.join("・")} の式がこの${rows ? "行" : "列"}を使っています。式を直してから消してください`, true);
    const raw = reshaped(shifted);
    edit(rows ? names.y : names.x, "");
    if (paint) paint = reshaped(paint.map(row => [...row]));
    if (delta < 0) pick = null;
    writeNamed(names, raw);
  }
  const growSheet = (rows, cols) => reshapeSheet(!!rows, rows ? sheet.raw.length : sheet.raw[0].length, 1);

  function toMarkdown(data, name = "") {
    const cell = v => String(v ?? "").replaceAll("|", "\\|");
    const lines = [[name, ...data.xlabels].map(cell), ["", ...data.xlabels].map(() => "---")];
    data.z.forEach((row, y) => lines.push([data.ylabels[y], ...row.map(v => v === null ? "" : fmtNum(v))].map(cell)));
    return lines.map(row => "| " + row.join(" | ") + " |").join("\n") + "\n";
  }

  // 🎨 Explicit cell paint is Ironmate's matrix `colors`: one #RRGGBB or null per authored cell, kept apart from the values,
  // the formulas and the value palette. Painting never touches z, and switching the palette never touches the paint.
  // strict: a saved file must match z exactly; otherwise (a draft, a grown or shrunk sheet) it is fitted to rows × cols.
  function cellPaint(colors, rows, cols, strict = true) {
    if (colors === undefined || colors === null) return null;
    const bad = () => fail("🎨 colors は z と同じ形で、#RRGGBB か null にしてください");
    if (!Array.isArray(colors) || strict && (colors.length !== rows || colors.some(row => !Array.isArray(row) || row.length !== cols)))
      return strict ? bad() : null;
    const out = Array.from({ length: rows }, (_, r) => Array.from({ length: cols }, (_, c) => {
      const value = Array.isArray(colors[r]) ? colors[r][c] : null;
      if (value === null || value === undefined || value === "") return null;
      if (typeof value === "string" && /^#[0-9a-f]{6}$/i.test(value)) return value.toUpperCase();
      return strict ? bad() : null;
    }));
    return out.some(row => row.some(Boolean)) ? out : null;
  }

  function transformData(data, transpose, flipY) {
    let z = clone(data.z);
    let xlabels = clone(data.xlabels);
    let ylabels = clone(data.ylabels);
    if (flipY) {
      z.reverse();
      ylabels.reverse();
    }
    if (transpose) {
      const rows = z.length, cols = xlabels.length;
      const tz = Array.from({ length: cols }, (_, c) => Array.from({ length: rows }, (_, r) => z[r][c]));
      z = tz;
      [xlabels, ylabels] = [ylabels, xlabels];
    }
    return { ...data, z, xlabels, ylabels };
  }

  function applyPalette() {
    const entry = PALETTES[el("palette").value] || PALETTES.white;
    PALETTE = el("reverse-palette").checked ? [...entry.stops].reverse() : [...entry.stops];
    return entry.name + (el("reverse-palette").checked ? "（反転）" : "");
  }

  const monochrome = () => PALETTE.every(stop => stop === "#FFFFFF");
  const scaleLabel = levels => monochrome() ? "値で色分けしない" : levels ? levels + "段階" : "連続色";

  const inkOn = fill => ui.contrast(fill, "#000000") >= ui.contrast(fill, "#FFFFFF") ? "#000000" : "#FFFFFF";
  function cellColors(data) {                                // 🌈 the value palette only: what the paint never changes
    return data.z.map(row => row.map(value => {
      const fill = heatColor(value, data.low, data.high, data.levels);
      return { fill, ink: value === null ? "currentColor" : inkOn(fill) };
    }));
  }

  function authored(y, x) {                                  // a shown cell's place in the authored z (A1 = [0, 0])
    const [r, c] = view.transpose ? [x, y] : [y, x];
    return [view.flipY ? sheet.raw.length - 1 - r : r, c];
  }

  const paintAt = (y, x) => { const [r, c] = authored(y, x); return paint?.[r]?.[c] ?? null; };

  function pickCell(place) {                                 // 🎯 the cell 🎨 / 🧽 act on, named as in a formula
    pick = place;
    const color = pick && paint?.[pick[0]]?.[pick[1]];
    el("paint-target").textContent = pick ? `🎯 ${colName(pick[1])}${pick[0] + 1}${color ? " 🎨 " + color : ""}` : "🎯 —";
    el("paint-cell").disabled = el("unpaint-cell").disabled = el("del-row").disabled = el("del-col").disabled = !(sheet && pick);
    el("unpaint-all").disabled = !paint;
  }

  function setPaint(color) {
    if (!sheet || !pick) return;
    const rows = sheet.raw.length, cols = sheet.raw[0].length;
    const next = paint ? paint.map(row => [...row]) : Array.from({ length: rows }, () => Array(cols).fill(null));
    next[pick[0]][pick[1]] = color;
    paint = cellPaint(next, rows, cols);
    draw();
  }

  function buildSVG(data, includeAxes, colors) {
    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    const rows = data.z.length, cols = data.xlabels.length;
    const cellH = 40, valueSize = 14, axisSize = 13;
    const drawCellBorders = monochrome();
    const font = ui.textFont({ font: "sans" });

    function append(tag, attrs, parent = svg) {
      const node = document.createElementNS(svgNS, tag);
      for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
      parent.append(node);
      return node;
    }

    // PSWB owns word/grapheme wrapping; the attached SVG supplies real font metrics.
    // The preview uses SVG text metrics without allocating a canvas.
    svg.setAttribute("xmlns", svgNS);
    el("view").append(svg);
    // Keep whitespace identical in SVG measurement, preview, and standalone XML export.
    const probe = append("text", { "font-family": font, "dominant-baseline": "central", x: 0, y: 0,
      style: "white-space:pre", visibility: "hidden", "aria-hidden": "true" });
    const measure = text => { probe.textContent = text; return probe.getComputedTextLength(); };
    probe.setAttribute("font-size", String(valueSize));
    // Preserve the complete numeric representation on one line, even for exponents.
    // Ordinary values retain 80px cells; wider values gain padding instead of shrinking.
    let cellW = 80;
    if (data.labels) for (const row of data.z) for (const value of row) {
      if (value !== null) cellW = Math.max(cellW, Math.ceil(measure(String(value))) + 16);
    }
    function wrap(label, width, fontSize) {
      probe.setAttribute("font-size", String(fontSize));
      const lines = ui.textLayout({ text: String(label), wrap: true, w: width, fontSize, font: "sans" }, measure).flat();
      let measuredWidth = 0, halfHeight = 0;
      for (const line of lines) {
        measuredWidth = Math.max(measuredWidth, measure(line));
        const box = probe.getBBox();
        halfHeight = Math.max(halfHeight, -box.y, box.y + box.height);
      }
      return { label: String(label), lines, width: measuredWidth, lineHeight: Math.ceil(2 * halfHeight) + 2 };
    }
    const yLabels = includeAxes ? data.ylabels.map(label => wrap(label, 160, axisSize)) : [];
    const xLabels = includeAxes ? data.xlabels.map(label => wrap(label, cellW - 12, axisSize)) : [];
    const legend = includeAxes ? wrap(`${fmtNum(data.low)} → ${fmtNum(data.high)} ・ ${scaleLabel(data.levels)} ・ 欠測は透明`, 200, 12) : null;
    const axisLine = Math.max(18, ...yLabels.map(label => label.lineHeight), ...xLabels.map(label => label.lineHeight));
    const legendLine = includeAxes ? Math.max(17, legend.lineHeight) : 17;
    probe.remove();

    const left = includeAxes ? Math.max(56, Math.ceil(Math.max(...yLabels.map(label => label.width))) + 20) : 0;
    const columnHeight = includeAxes ? Math.max(...xLabels.map(label => label.lines.length)) * axisLine : 0;
    const top = includeAxes ? 20 + columnHeight + 10 : 0, right = includeAxes ? 24 : 0;
    const rowHeights = data.z.map((_, y) => includeAxes ? Math.max(cellH, yLabels[y].lines.length * axisLine + 12) : cellH);
    let gridH = 0;
    const rowTops = rowHeights.map(height => { const start = gridH; gridH += height; return start; });
    const gridW = cols * cellW;
    const barW = Math.min(240, Math.max(120, gridW));
    const barY = top + gridH + 14;
    const vbW = left + Math.max(gridW, includeAxes ? Math.max(barW, legend.width) : 0) + right;
    const vbH = includeAxes ? barY + 14 + 10 + legend.lines.length * legendLine + 10 : gridH;
    svg.setAttribute("viewBox", `0 0 ${vbW} ${vbH}`);
    // Keep one SVG unit per CSS pixel. PSWB scroll.js provides overflow/keyboard access.
    svg.setAttribute("width", String(vbW));
    svg.setAttribute("height", String(vbH));

    function axisText(label, axis, index, x, y, anchor, fontSize = axisSize, lineHeight = axisLine) {
      const text = append("text", {
        x, "text-anchor": anchor, "dominant-baseline": "central", "font-family": font,
        "font-size": fontSize, fill: "currentColor", "data-axis-text": "1", "data-axis": axis,
        "aria-label": label.label, style: "white-space:pre",
      });
      if (index !== null) text.setAttribute("data-index", String(index));
      label.lines.forEach((line, i) => {
        // Blank labels/paragraphs retain their source and line position, not an empty paint node.
        if (line.trim()) append("tspan", { x, y: y + (i + 0.5) * lineHeight }, text).textContent = line;
      });
    }

    if (includeAxes) {
      const defs = append("defs", {});
      const grad = append("linearGradient", { id: "hm-grad", x1: "0%", y1: "0%", x2: "100%", y2: "0%" }, defs);
      PALETTE.forEach((c, idx) => {
        append("stop", { offset: `${(idx / (PALETTE.length - 1)) * 100}%`, "stop-color": c }, grad);
      });
    }

    data.z.forEach((row, y) => row.forEach((value, x) => {
      const { fill, ink } = colors[y][x];
      const rect = append("rect", {
        x: left + x * cellW,
        y: top + rowTops[y],
        width: cellW,
        height: rowHeights[y],
        fill,
        style: `--hm-cell-ink:${ink}`,
        tabindex: "0",
        "data-cell": `${y},${x}`,
      });
      const painted = paintAt(y, x);
      if (painted) {                                         // 🎨 a frame inside the cell: the value colour stays its fill
        rect.setAttribute("data-paint", painted);
        append("rect", { x: left + x * cellW + 2, y: top + rowTops[y] + 2, width: cellW - 4, height: rowHeights[y] - 4,
          fill: "none", stroke: painted, "stroke-width": 4, "pointer-events": "none", "data-paint-cell": `${y},${x}` });
      }
      const yName = data.ylabels[y], xName = data.xlabels[x];
      const paintNote = painted ? ` / 🎨 ${painted}` : "";
      const [rawRow, rawCol] = authored(y, x), written = sheet.raw[rawRow][rawCol];
      const formula = isFormula(written) ? ` / 式: ${written}` : "";
      const info = `${yName} / ${xName}: ${value === null ? "欠測 (null)" : value} (${fill === "none" ? "透明" : fill})${formula}${paintNote}`;
      append("title", {}, rect).textContent = `${yName} / ${xName} / ${value ?? "欠測"}${formula}`;
      const showInfo = () => {
        for (const prev of svg.querySelectorAll("rect[data-selected]")) prev.removeAttribute("data-selected");
        rect.setAttribute("data-selected", "");
        el("cell-info").textContent = `選択セル — 行: ${yName} / 列: ${xName} / 値: ${value === null ? "欠測 (null)" : value} / 色: ${fill === "none" ? "透明 (none)" : fill}${formula}${paintNote}`;
        pickCell([rawRow, rawCol]);
      };
      rect.addEventListener("click", showInfo);
      rect.addEventListener("focus", showInfo);
      rect.addEventListener("mouseenter", () => {
        if (!svg.querySelector("rect[data-selected]")) {
          el("cell-info").textContent = `カーソル位置 — ${info}`;
        }
      });

      if (data.labels && value !== null) {
        const label = append("text", {
          x: left + x * cellW + cellW / 2,
          y: top + rowTops[y] + rowHeights[y] / 2,
          "text-anchor": "middle",
          "dominant-baseline": "central",
          "font-family": font,
          "font-size": valueSize,
          fill: ink,
          "data-value-cell": `${y},${x}`,
          "aria-label": String(value),
          "pointer-events": "none",
        });
        label.textContent = String(value);
      }
    }));

    // The fill is the text's opaque background. Paint grid lines separately
    // so neither contrast measurement nor cell hit targets include the stroke.
    if (drawCellBorders) {
      const edges = ["M" + left + "," + top + "h" + gridW];
      for (let x = 0; x <= cols; x++) edges.push("M" + (left + x * cellW) + "," + top + "v" + gridH);
      for (let y = 0; y < rows; y++)
        edges.push("M" + left + "," + (top + rowTops[y] + rowHeights[y]) + "h" + gridW);
      append("path", {d: edges.join(" "), fill: "none", stroke: "#c0c0c0",
        "stroke-width": 1, "pointer-events": "none", "aria-hidden": "true"});
    }

    if (includeAxes) {
      yLabels.forEach((label, y) => {
        axisText(label, "row", y, left - 10,
          top + rowTops[y] + (rowHeights[y] - label.lines.length * axisLine) / 2, "end");
      });
      xLabels.forEach((label, x) => {
        axisText(label, "column", x, left + (x + 0.5) * cellW, 20 + (columnHeight - label.lines.length * axisLine), "middle");
      });

      if (data.levels) {
        const count = Math.min(data.levels, 32);
        const sw = barW / count;
        for (let k = 0; k < count; k++) {
          const val = data.low + (data.high - data.low) * (count === 1 ? 0.5 : k / (count - 1));
          append("rect", {
            x: left + k * sw,
            y: barY,
            width: sw + 0.5,
            height: 14,
            fill: heatColor(val, data.low, data.high, data.levels),
          });
        }
      } else {
        append("rect", { x: left, y: barY, width: barW, height: 14, fill: "url(#hm-grad)" });
      }
      append("rect", {
        x: left,
        y: barY,
        width: barW,
        height: 14,
        fill: "none",
        stroke: "currentColor",
        "stroke-opacity": "0.45",
      });
      axisText(legend, "legend", null, left, barY + 24, "start", 12, legendLine);
    }
    return svg;
  }


  function renderStatsAndLegend(data, paletteLabel) {
    const values = data.z.flat().filter(v => v !== null);
    const missing = data.z.length * data.xlabels.length - values.length;
    const sorted = [...values].sort((a, b) => a - b);
    const mean = values.length ? values.reduce((a, b) => a + b, 0) / values.length : null;
    const median = !sorted.length ? null : (
      sorted.length % 2 ? sorted[(sorted.length - 1) / 2] : (sorted[sorted.length / 2 - 1] + sorted[sorted.length / 2]) / 2
    );

    const [size, range, average, gaps] = el("stats").querySelectorAll(".ui-stat-value");   // stat_tiles() order
    size.textContent = `${data.z.length} × ${data.xlabels.length}`;
    range.textContent = `${fmtNum(data.low)} – ${fmtNum(data.high)}`;
    average.textContent = mean === null ? "—" : `${mean.toFixed(2)} / ${median.toFixed(2)}`;   // 📊 two places: one line beside the other tiles
    gaps.textContent = String(missing);
    el("stats").hidden = false;

    el("legend-low").textContent = `下限: ${fmtNum(data.low)}`;
    el("legend-high").textContent = `上限: ${fmtNum(data.high)}`;
    el("legend-note").textContent = `${paletteLabel} ・ ${scaleLabel(data.levels)} ・ 欠測は透明`;
    const bar = el("legend-bar");
    bar.replaceChildren();
    if (data.levels) {
      const count = Math.min(data.levels, 24);
      for (let k = 0; k < count; k++) {
        const val = data.low + (data.high - data.low) * (count === 1 ? 0.5 : k / (count - 1));
        const swatch = document.createElement("span");
        swatch.className = "hm-bar-step";
        swatch.style.background = heatColor(val, data.low, data.high, data.levels);
        bar.append(swatch);
      }
    } else {
      const grad = document.createElement("div");
      grad.className = "hm-bar-grad";
      grad.style.background = `linear-gradient(to right, ${PALETTE.join(",")})`;
      bar.append(grad);
    }
    el("legend").hidden = false;
    el("cell-info").textContent = "セルをクリックまたはカーソルを合わせると、行・列・元の値・表示色を確認できます。";
    el("cell-info").hidden = false;
  }

  function renderTable(data, colors, held) {   // held: what a formula's cell shows while it has no value (⏳, or — after an error)
    const table = el("data-table"), { transpose } = view, original = authored;
    const th = (text, attrs = {}) => { const cell = document.createElement("th"); cell.textContent = text; Object.assign(cell, attrs); return cell; };
    // 🏷️ a name is typed where it stands (the corner is the table's): Enter or leaving keeps it, Esc puts it back
    const names = sheetNames();
    // (an unnamed one of a table with no names shows the number the figure's axis shows; typing starts from the empty name)
    const named = (kind, index, label, attrs, shown) => {
      const now = kind === "name" ? names.name : names[kind][index], cell = th(now || shown, attrs);
      if (!now && shown) cell.onfocus = () => { cell.textContent = ""; };
      cell.contentEditable = "plaintext-only";
      cell.dataset.name = kind;
      cell.setAttribute("aria-label", label);
      cell.onkeydown = event => {
        if (event.isComposing || event.key !== "Enter" && event.key !== "Escape") return;
        event.preventDefault();
        if (event.key === "Escape") cell.textContent = now;
        cell.blur();
      };
      cell.onblur = () => {
        const typed = cell.textContent.trim();
        cell.textContent = now || shown;
        if (typed !== now) renameSheet(kind, index, typed);
      };
      return cell;
    };
    const letters = document.createElement("tr"), labels = document.createElement("tr");
    letters.append(th(""), th(""));
    labels.append(th(""), named("name", 0, "表の名前", { scope: "col" }, ""));
    data.xlabels.forEach((xl, x) => {
      const [r, c] = original(0, x), mark = transpose ? String(r + 1) : colName(c);
      const ref = th(mark); ref.dataset.ref = "";
      letters.append(ref);
      labels.append(named(transpose ? "y" : "x", transpose ? r : c, mark + " の名前", { scope: "col" }, String(xl)));
    });
    const thead = document.createElement("thead");
    thead.append(letters, labels);

    const tbody = document.createElement("tbody");
    data.z.forEach((row, y) => {
      const tr = document.createElement("tr");
      const [r0, c0] = original(y, 0), mark = transpose ? colName(c0) : String(r0 + 1);
      const ref = th(mark); ref.dataset.ref = "";
      tr.append(ref, named(transpose ? "x" : "y", transpose ? c0 : r0, mark + " の名前", { scope: "row" }, String(data.ylabels[y])));
      row.forEach((val, x) => {
        const [r, c] = original(y, x), written = sheet.raw[r][c];
        const shown = held && isFormula(written) ? held : val === null ? "欠測" : String(val);
        const td = document.createElement("td");
        td.setAttribute("data-num", "");
        td.contentEditable = "plaintext-only";
        td.title = colName(c) + (r + 1) + (isFormula(written) ? " " + written : "");
        if (isFormula(written)) td.dataset.formula = written;
        if (shown === "欠測") td.setAttribute("data-missing", "");
        const painted = paintAt(y, x), { fill, ink } = colors[y][x];
        if (painted) {                                       // 🎨 the paint is the cell's own; the value colour is the figure's
          td.dataset.paint = painted;
          td.style.backgroundColor = painted;
          td.style.color = inkOn(painted);
        } else if (val !== null) {
          td.style.backgroundColor = fill;
          td.style.color = ink;
        }
        const raw = written === null ? "" : String(written);
        td.textContent = shown;
        td.onfocus = () => { td.textContent = raw; pickCell([r, c]); };
        td.onkeydown = event => {
          if (event.isComposing) return;
          if (event.key === "Escape") {
            event.preventDefault();
            td.textContent = raw;
            td.blur();
            return;
          }
          if (event.key !== "Enter" && event.key !== "Tab") return;
          const width = row.length, step = event.shiftKey ? -1 : 1;
          const next = y * width + x + step * (event.key === "Enter" ? width : 1);
          const inside = next >= 0 && next < data.z.length * width;
          if (!inside && event.key === "Tab") return;
          event.preventDefault();
          td.blur(); // Committing can replace the entire tbody.
          if (inside) table.tBodies[0]?.rows[Math.floor(next / width)]?.cells[2 + next % width]?.focus();
        };
        td.onblur = () => {
          const now = td.textContent.trim();
          td.textContent = shown;
          if (now !== raw) editCell(r, c, now);
        };
        tr.append(td);
      });
      tbody.append(tr);
    });
    table.replaceChildren(thead, tbody);
    el("table-details").hidden = false;
  }

  function toCSV(data, name = "") {
    return [[name, ...data.xlabels], ...data.z.map((row, y) => [data.ylabels[y], ...row])]
      .map(row => formatDelimitedRecord(row) + "\n").join("");
  }

  // One shared records draft owns all table sources; the live fields project
  // only its selected table. Never persist a second copy of those fields.
  const scope = "dragowing-heatmap/2", tableStorageKey = scope + ":tables";
  const storeRoot = el("table-pages-storage"), tablesDraft = el("table-pages-draft");
  const appearanceDraft = el("table-appearance-draft"), paintDraft = el("cell-paint-draft");
  const tableFields = [...document.querySelectorAll("[data-table-field]")];
  const fieldValue = field => field.type === "checkbox" ? (field.checked ? "1" : "") : field.value;
  const captureFields = () => Object.fromEntries(tableFields.map(field => [field.dataset.tableField, fieldValue(field)]));
  const defaults = captureFields(), fieldKeys = Object.keys(defaults), maxTables = 32;
  function applyFields(fields) {
    for (const field of tableFields) {
      const value = fields[field.dataset.tableField];
      if (field.type === "checkbox") field.checked = value === "1";
      else {
        if (field.id === "trace-index" && value && ![...field.options].some(option => option.value === value))
          field.append(new Option(value, value));
        field.value = value;
      }
    }
    try { tableAppearance = tableAppearancePatch(JSON.parse(appearanceDraft.value)); } catch { tableAppearance = {}; }
    try { paint = JSON.parse(paintDraft.value); } catch { paint = null; }
    el("steps-range").value = el("steps").value;
    applyTableView();
  }
  function applyTableView() {
    const mode = el("table-page-view").value;
    document.querySelector("[data-simplex-workspace]").dataset.tableView = ["both", "raw", "heatmap"].includes(mode) ? mode : "both";
  }
  // The only old-data path is migration from the original single table.
  const legacy = Object.fromEntries(fieldKeys.map(key => [key, ui.keeper(scope + ":" + key)]));
  const [readTables] = ui.keeper(tableStorageKey);
  const stored = readTables();
  // A host may automatically mount records before this editor starts.
  // Claim this one field with its canonical scope before making it visible
  // to other mounts. The shared binder still owns the one storage key.
  tablesDraft.dataset.uiDraft = "tables";
  ui.bindDrafts(storeRoot, { scope });
  // The deck and its accepted storage bytes must describe the same read.
  // A second tab can change storage between that read and the binding.
  tablesDraft.value = stored ?? "";
  let acceptedStorage = stored, storageConflict = false;
  const legacySnapshot = new Map();
  let storedInvalid = false, tablePages = null, deck;
  function validDeck(value) {
    if (!value || value.version !== 1 || !Array.isArray(value.items) || !value.items.length || value.items.length > maxTables ||
        !Number.isSafeInteger(value.next) || value.next < 2 || typeof value.selected !== "string") return false;
    const seen = new Set();
    for (const item of value.items) {
      const match = typeof item?.id === "string" && /^table-([1-9][0-9]*)$/.exec(item.id);
      if (!match || seen.has(item.id) || Number(match[1]) >= value.next || typeof item.name !== "string" ||
          !item.fields || typeof item.fields !== "object" || Object.keys(item.fields).length !== fieldKeys.length ||
          !fieldKeys.every(key => typeof item.fields[key] === "string")) return false;
      seen.add(item.id);
    }
    return seen.has(value.selected);
  }
  if (stored !== null) {
    try { deck = JSON.parse(stored); if (!validDeck(deck)) throw Error("table draft"); }
    catch { storedInvalid = true; deck = null; }
  }
  if (!deck) {
    const fields = { ...defaults };
    for (const key of fieldKeys) {
      const old = legacy[key][0]();
      if (old !== null) { fields[key] = old; legacySnapshot.set(key, old); }
    }
    deck = { version: 1, selected: "table-1", next: 2, items: [{ id: "table-1", name: "", fields }] };
  }
  const selectedTable = () => deck.items.find(item => item.id === deck.selected);
  const note = el("draft-note"), defaultNote = note.textContent, warning = el("table-pages-warning");
  const conflictText = "別の画面で表の保存内容が変更されました。この画面の編集は一時状態に保持し、保存済みの表は上書きしません。必要な表を個別に保存（未完成の入力はコピー）してから、このページを再読込してください。";
  function draftNotice(message = "") {
    note.textContent = message || defaultNote;
    if (warning.textContent !== message) warning.textContent = message;
    warning.hidden = !message;
  }
  function detectStorageConflict() {
    if (!storedInvalid && readTables() !== acceptedStorage) storageConflict = true;
    if (storageConflict) draftNotice(conflictText);
    return storageConflict;
  }
  // This is conflict detection, not atomic multi-window collaboration.
  // The event is advisory; each write also compares the current stored bytes.
  window.addEventListener("storage", event => {
    if (event.key === tableStorageKey || event.key === null) detectStorageConflict();
  });
  applyFields(selectedTable().fields);
  function saveDraft() {
    appearanceDraft.value = JSON.stringify(tableAppearance);
    paintDraft.value = JSON.stringify(paint);
    selectedTable().fields = captureFields();
    if (storedInvalid) draftNotice("保存された表構成を読み取れません。元の保存内容は上書きせず、編集内容は端末の一時状態だけに保持します。必要な表は個別に保存してください。");
    else if (!detectStorageConflict()) {
      const next = JSON.stringify(deck);
      if (acceptedStorage !== next) {
        tablesDraft.value = next;
        tablesDraft.dispatchEvent(new Event("input"));
      }
      const actual = readTables();
      if (actual === next) {
        acceptedStorage = next;
        // Only delete the legacy bytes this migration actually consumed.
        // An older still-open document may have changed a legacy field.
        for (const [key, old] of legacySnapshot) {
          const [read, write] = legacy[key];
          if (read() === old) write(null);
        }
        legacySnapshot.clear();
        draftNotice();
      } else if (actual !== acceptedStorage) {
        storageConflict = true;
        draftNotice(conflictText);
      } else draftNotice("このブラウザに表を保存できません。必要な表を個別に保存してください。");
    }
    tablePages?.render();
  }
  // The shared backup flush normally writes each bound field. On this
  // multi-table deck its full contents must pass the same conflict guard
  // first; do not let a stale or unsaved RAM deck become a saved backup.
  document.addEventListener("pswb-before-backup", event => {
    const keys = event.detail?.keys;
    if (!Array.isArray(keys) || !keys.some(key => typeof key === "string" &&
        (key === tableStorageKey || (key.endsWith("*") && tableStorageKey.startsWith(key.slice(0, -1)))))) return;
    saveDraft();
    if (storedInvalid || storageConflict || readTables() !== acceptedStorage || tablesDraft.value !== acceptedStorage) {
      event.preventDefault();
      event.stopImmediatePropagation();  // the rejected backup must not flush this field
    }
  }, true);
  for (const field of tableFields) field.addEventListener("input", saveDraft);
  el("table-page-view").onchange = () => { applyTableView(); saveDraft(); ui.refreshScroll(); };
  function activateTable(id) {
    deck.selected = id;
    ++importSequence;
    el("file").value = "";
    pick = null;
    sheet = null;
    applyFields(selectedTable().fields);
    syncTable();
    draw();
  }
  function selectTable(id) {
    if (id === deck.selected) return;
    if (document.activeElement?.matches("[contenteditable]")) document.activeElement.blur();
    saveDraft();
    activateTable(id);
  }
  function addTable() {
    if (deck.items.length >= maxTables || !Number.isSafeInteger(deck.next + 1)) return;
    if (document.activeElement?.matches("[contenteditable]")) document.activeElement.blur();
    saveDraft();
    const id = "table-" + deck.next++;
    deck.items.push({ id, name: "", fields: { ...defaults, source: library.empty, format: "auto" } });
    activateTable(id);
  }
  function closeTable(id) {
    if (deck.items.length <= 1 || id !== deck.selected || !window.confirm("選んだ表を閉じますか？")) return;
    const at = deck.items.findIndex(item => item.id === id);
    deck.items.splice(at, 1);
    activateTable(deck.items[Math.min(at, deck.items.length - 1)].id);
  }
  tablePages = ui.bindArtifactTabs(el("table-tabs"), {
    read: () => ({ items: deck.items.map(item => {
      const label = item.name || "表 " + item.id.slice(6);
      return { id: item.id, label, name: label, ...(deck.items.length > 1 ? { closeLabel: label + "を閉じる" } : {}) };
    }), selected: deck.selected, canAdd: deck.items.length < maxTables, blocked: excelBusy }),
    select: selectTable, add: addTable, close: closeTable, wrap: true,
  });

  async function doCopy(text, label) {
    if (!text) return;
    try {
      await ui.copyText(text);
      el("copy-status").textContent = `${label}をコピーしました。`;
    } catch {
      el("copy-status").textContent = `${label}をコピーできませんでした。`;
    }
  }
  el("copy-csv").onclick = () => lastState && doCopy(lastState.csvText, "CSV");
  el("copy-md").onclick = () => lastState && doCopy(lastState.mdText, "Markdown 表");
  // ➕ after the 🎯 cell's row or column (at the end with no 🎯), ➖ that row or column; a turned table (転置) turns these too
  const reshape = (shownRows, delta) => {
    if (!sheet) return;
    const rows = view.transpose ? !shownRows : shownRows, size = rows ? sheet.raw.length : sheet.raw[0].length;
    const at = pick ? pick[rows ? 0 : 1] : size - 1;
    if (delta < 0 && !pick) return;
    reshapeSheet(rows, delta > 0 ? at + (rows && view.flipY && pick ? 0 : 1) : at, delta);
  };
  el("add-row").onclick = () => reshape(true, 1);
  el("add-col").onclick = () => reshape(false, 1);
  el("del-row").onclick = () => reshape(true, -1);
  el("del-col").onclick = () => reshape(false, -1);
  el("paint-cell").onclick = () => setPaint(el("paint-color").value.toUpperCase());
  el("unpaint-cell").onclick = () => setPaint(null);
  el("unpaint-all").onclick = () => { paint = null; draw(); };

  // 📂 A saved original carries its appearance and 🎨 colors beside the matrix: they go back into their own state, and
  // only the matrix into the input text. Checked before anything changes. null: nothing to take apart (the text stays as written).
  function takeSaved(value) {
    if (!value || typeof value !== "object" || Array.isArray(value) || !("appearance" in value || "colors" in value)) {
      tableAppearance = {};
      paint = null;
      return null;
    }
    const { appearance, colors, ...matrix } = value, z = matrix.z;
    const nextPaint = cellPaint(colors, Array.isArray(z) ? z.length : 0, Array.isArray(z?.[0]) ? z[0].length : 0);
    tableAppearance = tableAppearancePatch(appearance);
    paint = nextPaint;
    return matrix;
  }
  let draftRevision = 0, importSequence = 0;
  function draw() {
    const revision = ++draftRevision;
    try {
      const paletteLabel = applyPalette();
      const parsed = parseInputSource(el("source").value, el("format").value, Number(el("trace-index").value || 0));
      const { source, matrixSource = source } = parsed;
      parsed.matrixSource = matrixSource;
      const raw = matrixOf(matrixSource);
      if (!Array.isArray(raw) || !raw.every(Array.isArray)) fail("行列は行の配列にしてください");
      if (!raw.length || !raw[0].length || raw.length * raw[0].length > 4096 || raw.some(row => row.length !== raw[0].length))
        fail("1〜4096セルの長方形の数値行列が必要です");
      const formulas = raw.flat().filter(isFormula).length, answer = formulas ? answers.get(JSON.stringify(raw)) : {};
      clearOutput(!answer);
      sheet = { parsed, raw };
      selectedTable().name = sheetNames().name.slice(0, 100);
      paint = cellPaint(paint, raw.length, raw[0].length, false);
      if (pick && (pick[0] >= raw.length || pick[1] >= raw[0].length)) pick = null;
      view = { transpose: el("transpose").checked, flipY: el("flip-y").checked };
      let data = ui.matrix(withMatrix(matrixSource, valued(raw, answer)));
      // A view transform never changes the authored formula coordinate system.
      const rawMatrix = { z: clone(raw), x: clone(data.xlabels), y: clone(data.ylabels) };
      data = transformData(data, el("transpose").checked, el("flip-y").checked);

      const zminRaw = el("zmin").value.trim(), zmaxRaw = el("zmax").value.trim();
      if (zminRaw !== "") {
        const n = Number(zminRaw);
        if (!Number.isFinite(n)) fail("色の下限には有限の数値を指定してください");
        data.low = n;
      }
      if (zmaxRaw !== "") {
        const n = Number(zmaxRaw);
        if (!Number.isFinite(n)) fail("色の上限には有限の数値を指定してください");
        data.high = n;
      }
      if (data.low > data.high) fail("色の下限は上限以下にしてください");

      const stepsVal = el("steps").valueAsNumber;
      data.levels = Number.isInteger(stepsVal) ? stepsVal : Number(el("steps").value);
      el("steps-range").value = String(Math.max(0, Math.min(256, Number.isFinite(data.levels) ? data.levels : 0)));
      data.labels = el("labels").checked;
      heatColor(data.low, data.low, data.high, data.levels);

      const includeAxes = el("export-axes").checked;
      const colors = cellColors(data);
      if (!answer || answer.error) {                         // 🧮 the cells stay there to edit; no figure, statistics or file from half a sheet
        renderTable(data, colors, answer ? "—" : "⏳");
        pickCell(pick);
        paintTableAppearance();
        saveDraft();
        if (answer) return setStatus(answer.error, true);
        setStatus(room?.ready ? "⏳ 式を計算しています…" : "⏳ 🐍 計算の準備をしています（Pyodide）。初回は数十秒かかることがあります…");
        const text = el("source").value, current = () => revision === draftRevision && text === el("source").value;
        calculate(raw).then(() => { if (current()) redraw(revision); },
          error => { if (current()) setStatus("式を計算できませんでした: " + error.message, true); });
        return;
      }
      buildSVG(data, includeAxes, colors);

      const tableName = sheetNames().name, csvText = toCSV(data, tableName);
      // Render and persist only established matrix fields in XLSX. The editable
      // original retains its optional presentation metadata in TOON/JSON.
      // 🎨 colors is the workbook's own cell fill too (Ironmate's matrix_workbook); the appearance stays in TOON/JSON.
      // 🏷️ the table's name is Ironmate's matrix `name`: the workbook's A1 corner and its sheet name, the corner of the CSV /
      // Markdown, and a field of the editable original (TOON/JSON)
      const workbook = { ...(tableName ? { name: tableName } : {}), ...rawMatrix, ...(paint ? { colors: clone(paint) } : {}) };
      const original = Object.keys(tableAppearance).length ? { ...workbook, appearance: { ...tableAppearance } } : workbook;
      const visible = { z: data.z, x: data.xlabels, y: data.ylabels };
      lastState = { csvText, mdText: toMarkdown(data, tableName), rawMatrix, workbook, original, visible };
      refreshIntermediate();
      el("xlsx-save").disabled = excelBusy;
      download("heatmap.csv", new Blob([csvText], { type: "text/csv;charset=utf-8" }));
      matrixSave(original);

      renderStatsAndLegend(data, paletteLabel);
      renderTable(data, colors);
      pickCell(pick);
      paintTableAppearance();
      syncTableAppearance();
      el("copy-actions").hidden = false;
      setStatus(`${paletteLabel} · ${scaleLabel(data.levels)}`   // 📏 the size is the サイズ tile's, not the line's too
        + (formulas ? ` · 🧮 式 ${formulas}` : "")
        + (paint ? ` · 🎨 ${paint.flat().filter(Boolean).length}` : ""));
      saveDraft();
      ui.refreshScroll();
    } catch (error) {
      clearOutput();
      saveDraft();
      setStatus(error.message, true);
    }
  }

  // ⌨️ the values can arrive while the next cell is being typed in: that cell keeps its focus, text and caret
  function redraw(revision) {
    const cell = el("data-table").querySelector("td:focus"), place = cell && [cell.parentNode.rowIndex, cell.cellIndex];
    const typed = cell?.textContent, caret = getSelection().anchorOffset;
    if (cell) cell.onblur = null;
    draw();
    draftRevision = revision;                                // the same input, now with its values: a file being opened is not refused
    const next = place && el("data-table").rows[place[0]]?.cells[place[1]];
    if (!next) return;
    next.focus();
    next.textContent = typed;
    getSelection().collapse(next.firstChild ?? next, next.firstChild ? Math.min(caret, typed.length) : 0);
  }

  el("heatmap-form").onsubmit = event => { event.preventDefault(); draw(); };
  // 📚 a table picked at the top of the page becomes the matrix's text, drawn at once (its 🎨 paint starts empty)
  const library = JSON.parse(el("table-library-tables").textContent);
  // ✋ a table typed over is kept unless the visitor says to replace it; the pull-down shows the table in the box (none when typed)
  const tableShown = () => Object.keys(library).find(key => library[key] === el("source").value) ?? "";
  const syncTable = () => { el("table-library").value = tableShown(); };
  el("source").addEventListener("input", syncTable);
  el("table-library").onchange = () => {
    const next = library[el("table-library").value];
    if (next === undefined || (!tableShown() && !window.confirm("編集中の表を、選んだ表で置き換えますか？"))) {
      syncTable();
      return;
    }
    el("source").value = next;
    el("format").value = "auto";
    paint = pick = null;
    el("source").dispatchEvent(new Event("input", { bubbles: true }));
    draw();
  };
  syncTable();                       // 📝 a restored draft is not one of the tables
  el("steps").onchange = () => { el("steps-range").value = el("steps").value; draw(); };
  el("steps-range").oninput = () => { el("steps").value = el("steps-range").value; draw(); };
  el("continuous").onclick = () => { el("steps").value = "0"; el("steps-range").value = "0"; draw(); };
  el("auto-range").onclick = () => { el("zmin").value = ""; el("zmax").value = ""; draw(); };
  for (const id of ["format", "trace-index", "palette", "reverse-palette", "labels", "transpose", "flip-y", "export-axes", "zmin", "zmax"]) {
    el(id).onchange = draw;
  }

  el("reset-draft").onclick = () => {
    tableAppearance = {};
    paint = pick = null;
    el("heatmap-form").reset();        // HTML's own: every field of the form goes back to what the page was built with
    el("table-page-view").value = "both";
    applyTableView();
    draw();
  };

  // 🐍 PySaiyanWeBoo's shared room, started by the first formula of the visitor's own or the first Excel file; a table of numbers never needs it.
  async function python(name, arg) {
    if (location.protocol === "file:") fail("式の計算と Excel の入出力は HTTP(S) で開いてください");
    room ??= ui.pythonRoom({runtime: "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/", module: "room",
      sources: URL.createObjectURL(new Blob([el("sheet-room-sources").textContent], {type: "application/json"}))});
    await room.boot();
    return room.call(name, [arg]);
  }

  async function excelOperation(work) {
    if (excelBusy) return;
    excelBusy = true;
    tablePages.render();
    el("file").disabled = el("xlsx-save").disabled = true;
    setStatus("Excel を処理しています…");
    try { await work(); }
    catch (error) { setStatus(error.message, true); }
    finally {
      excelBusy = false;
      tablePages.render();
      el("file").disabled = false;
      el("xlsx-save").disabled = !lastState;
    }
  }

  el("xlsx-save").onclick = () => lastState && excelOperation(async () => {
    const snapshot = lastState;
    const b64 = await python("matrix_to_base64", JSON.stringify(snapshot.workbook));
    if (snapshot !== lastState) fail("行列が変更されました。もう一度保存してください");
    const bytes = Uint8Array.from(atob(b64), ch => ch.charCodeAt(0));
    const link = document.createElement("a");
    link.download = "heatmap.xlsx";
    link.href = URL.createObjectURL(new Blob([bytes], {type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}));
    try { link.click(); } finally { setTimeout(() => URL.revokeObjectURL(link.href), 1000); }
    setStatus("Excel を保存しました（元の行列順・数式・🎨 塗り付き）");
  });

  async function openExcel(file, canApply) {
    const b64 = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(",")[1]);
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(file);
    });
    const { colors, ...source } = JSON.parse(await python("matrix_from_base64", b64));
    // Validate before replacing the input/draft. A circular or otherwise
    // unsupported formula keeps the previous source and its output intact.
    const answer = await calculate(source.z);
    if (answer.error) fail(answer.error);
    ui.matrix(withMatrix(source, valued(source.z, answer)));
    const nextPaint = cellPaint(colors, source.z.length, source.z[0].length);   // 🎨 the workbook's own cell fills
    if (!canApply()) return;
    tableAppearance = {};
    paint = nextPaint;
    el("source").value = JSON.stringify(source, null, 2);
    el("format").value = "json";
    draw();
  }

  el("file").onchange = async event => {
    const file = event.target.files[0];
    if (!file) return;
    const sequence = ++importSequence, revision = draftRevision;
    const source = el("source").value, format = el("format").value;
    const canApply = () => {
      if (sequence !== importSequence) return false;
      if (revision === draftRevision && source === el("source").value && format === el("format").value) return true;
      setStatus("入力が変更されました。もう一度開いてください", true);
      return false;
    };
    try {
      const name = file.name.toLowerCase();
      if (name.endsWith(".xlsx")) {
        await excelOperation(() => {
          if (file.size > 2000000) fail("ファイルは2MB以下にしてください");
          return openExcel(file, canApply);
        });
        return;
      }
      if (file.size > 2000000) fail("ファイルは2MB以下にしてください");
      if (name.endsWith(".toon")) {                    // 📜 a TOON original is read by the host and shown as its JSON
        const value = await toonAsk("parse", await file.text()).catch(() => fail("TOON を読めませんでした（JSON・CSV・Excel は開けます）"));
        if (!canApply()) return;
        el("source").value = JSON.stringify(takeSaved(value) ?? value, null, 2);
        el("format").value = "json";
        draw();
        return;
      }
      const contents = await file.text();
      if (!canApply()) return;
      if (name.endsWith(".csv")) el("format").value = "csv";
      else if (name.endsWith(".tsv")) el("format").value = "tsv";
      else if (name.endsWith(".json")) el("format").value = "json";
      else el("format").value = "auto";
      let opened;
      if (name.endsWith(".json")) {
        try { opened = JSON.parse(contents); } catch { /* draw reports invalid JSON */ }
      }
      const matrix = takeSaved(opened);
      el("source").value = matrix ? JSON.stringify(matrix, null, 2) : contents;
      draw();
    } catch (error) {
      if (canApply()) {
        clearOutput();
        setStatus(error.message, true);
      }
    } finally {
      if (sequence === importSequence) event.target.value = "";
    }
  };

  draw();
})();
"""

def sheet_values(source: str) -> str:
    """🧮 What each formula of a sheet (its rows, as JSON) comes to: JSON ``{"C1": 3.0}`` (null: a blank) or ``{"error": "C1: …"}``.

    The page's Python room runs this very text (``inspect.getsource``), so it imports what it needs. ``+ - * / ^`` run left to right
    and a sign binds first, as in Excel; Decimal keeps 0.1+0.2 at 0.3, passes a blank (NaN) on and stops 9^9^9^9."""
    import graphlib, json, math, operator, re
    from decimal import ROUND_HALF_UP, Decimal
    blank, column = Decimal("nan"), lambda n: (column(n // 26 - 1) if n > 25 else "") + chr(65 + n % 26)
    rows = json.loads(source, parse_int=Decimal, parse_float=Decimal)
    names = [[column(c) + str(r + 1) for c in range(len(row))] for r, row in enumerate(rows)]
    place = {name: (r, c) for r, row in enumerate(names) for c, name in enumerate(row)}
    cells = {name: blank if rows[r][c] in (None, "") else rows[r][c] for name, (r, c) in place.items()}
    formulas = {name: re.findall(r"[0-9]+\.?[0-9]*(?:E[+-]?[0-9]+)?|\.[0-9]+(?:E[+-]?[0-9]+)?|"      # a number; a cell or a range;
                                 r"[A-Z]{1,3}[0-9]+(?:\s*:\s*[A-Z]{1,3}[0-9]+)?|[A-Z]+|\S", text.strip()[1:].upper())   # a name; a sign
                for name, text in cells.items() if isinstance(text, str) and text.strip()[:1] == "="}
    signs = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv, "^": operator.pow}
    several = {"SUM": sum, "COUNT": len, "AVERAGE": lambda v: sum(v) / (len(v) or blank),
               "MIN": lambda v: min(v, default=blank), "MAX": lambda v: max(v, default=blank)}
    single = {"ABS": abs, "SQRT": Decimal.sqrt,
              "ROUND": lambda x, n=Decimal(0): x.scaleb(n // 1).to_integral_value(ROUND_HALF_UP).scaleb(-(n // 1))}

    def fail(text):
        raise ValueError(text)

    def within(token):                                        # B1:A2 → A1 B1 A2 B2
        ends = [place.get(end) or fail(f"{end} は表の外です") for end in "".join(token.split()).split(":")]
        (top, bottom), (left, right) = (sorted((ends[0][i], ends[-1][i])) for i in (0, 1))
        return [name for row in names[top:bottom + 1] for name in row[left:right + 1]]

    def read(token):
        return [cells[name] if isinstance(cells[name], Decimal) else fail(f"{name} は数値ではありません") for name in within(token)]

    def take(sign):
        return tokens.pop(0) if tokens[:1] == [sign] else fail(f"「{sign}」がありません")

    def argument():                                           # a range gives all its cells
        return read(tokens.pop(0)) if tokens and ":" in tokens[0][1:] else [work()]

    def work(level=0):                                        # + -, then * /, then ^, then one value
        if level < 3:
            value = work(level + 1)
            while tokens and tokens[0] in ("+-", "*/", "^")[level]:
                sign, other = tokens.pop(0), work(level + 1)
                value = fail("0 で割っています") if sign == "/" and other == 0 else signs[sign](value, other)
            return value
        token = tokens.pop(0) if tokens else fail("式が途中で終わっています")
        if token in "+-":
            return -work(3) if token == "-" else work(3)
        if token[0] in ".0123456789":
            return Decimal(token)
        if token[-1] in "0123456789":
            return fail("「:」から先が読めません") if ":" in token else read(token)[0]
        if token not in ("(", *several, *single):
            fail(f"{token} は使えない関数です（{'・'.join([*several, *single])}）" if re.match("[A-Z]", token) else f"「{token}」が読めません")
        token == "(" or take("(")
        found = [argument()]
        while token != "(" and tokens[:1] == [","]:
            found.append(take(",") and argument())
        take(")")
        if token in several:
            return Decimal(several[token]([value for one in found for value in one if not value.is_nan()]))
        return single.get(token, lambda value: value)(*(one[0] for one in found))

    at, used = "", {}                                         # at: the cell an error names
    try:
        for at, tokens in formulas.items():
            used[at] = [name for token in tokens if re.match("[A-Z]+[0-9]", token) for name in within(token) if name in formulas]
        for at in graphlib.TopologicalSorter(used).static_order():
            tokens = formulas[at]
            cells[at] = work()
            tokens and fail(f"「{tokens[0]}」から先が読めません")
            math.isinf(float(cells[at])) and fail("値が有限ではありません")
        return json.dumps({at: None if cells[at].is_nan() else float(cells[at]) for at in formulas})
    except graphlib.CycleError as error:
        at, text = min(error.args[1], key=place.get), "循環参照です"
    except (ArithmeticError, TypeError) as error:
        text = "値が有限ではありません" if isinstance(error, ArithmeticError) else "関数に渡す値の数が違います"
    except ValueError as error:
        text = error
    return json.dumps({"error": f"{at}: {text}"}, ensure_ascii=False)


def page(title: str = "🌡️ ヒートマップ", cells: str = "🧮 セル（数値・= で始まる式を直接書ける）", data: str = "データ入力",
         preview: str = "プレビューと統計", palette: str = "white", first: str = "empty", alone: bool = True) -> str:
    """The whole page: PySaiyanWeBoo's sheet, theme switch, stat tiles and modules around the heatmap's own markup and script.

    A host names it: its title and headings, the ``palette`` and the 📚 table (``first``: empty, formulas, kuku) it opens with and
    既定に戻す returns to; not ``alone``, it has the host's theme picker and its settings folded."""
    css = bundleslib.bundle_css(theme="modern", extra_css="".join(sourceslib.css_source(name) for name in (
        "themes/github-like.css", "themes/terminal.css", "scroll.css", "records.css", "studio.css", "artifact-tabs.css")) + HEATMAP_CSS
        + element_appearance_controls_css(host_selector='[data-studio-inspector="table-studio"]'))
    appearance = element_appearance_controls_html(
        scope="table-studio", object_label="表", elements=({"id": "table", "label": "表"},),
        font_options=(("Meiryo", "Meiryo"), ("Yu Mincho", "游明朝"), ("Yu Gothic", "游ゴシック"), ("mono", "等幅")),
        reset_all=False,
    )
    matrix_input = """<div data-table-source>
    <label for="source">数値行列 / CSV / TSV / Plotly JSON</label>
    <textarea class="ui-input hm-source" id="source" form="heatmap-form" data-table-field="source" rows="5" spellcheck="false">__FIRST__</textarea>
    <div class="ui-grid hm-grid">
      <div>
        <label for="format">入力形式</label>
        <select class="ui-input" id="format" form="heatmap-form" data-table-field="format">
          <option value="auto" selected>自動判定</option>
          <option value="json">JSON（行列 / Plotly）</option>
          <option value="csv">CSV（カンマ区切り）</option>
          <option value="tsv">TSV（引用符を確認）</option>
          <option value="tsv-literal">TSV（引用符を文字として残す）</option>
          <option value="tsv-quoted">TSV（引用符を区切りの記法として使う）</option>
        </select>
      </div>
      <div id="trace-wrap" hidden>
        <label for="trace-index">Plotly トレース</label>
        <select class="ui-input" id="trace-index" form="heatmap-form" data-table-field="trace-index"></select>
      </div>
    </div>
    <button class="ui-button" type="submit" form="heatmap-form">中間データを反映</button>
</div>"""
    intermediate = """<label for="table-intermediate">🔍 中間データ</label>
<select id="table-intermediate" class="ui-input">
  <option value="">📄 仕上がり（プレビュー）</option>
  <option value="source">元の行列（数式付き）</option>
  <option value="visible">表示順の計算値</option>
</select>
<pre id="table-intermediate-view" tabindex="0" data-chrome-copy="表の中間データ" hidden></pre>"""
    inspector = studio_inspector_html(scope="table-studio", appearance_html=appearance, intermediate_html=matrix_input + intermediate)
    stats = formslib.stat_tiles((("サイズ", "—", "行 × 列"), ("色範囲", "—", "下限 – 上限"), ("平均 / 中央値", "—", "有限値のみ"),
                           ("欠測 (null)", "—", "透明セル")))
    modules = "".join(sharedlib.module_script(sourceslib.js_source(name) + (
        f"\nObject.assign(globalThis.PySaiyanWeBoo ??= {{}}, {{ {', '.join(names)} }});\n" if names else "")) for name, names in MODULES)
    modules += sharedlib.module_script("const {once, pagerIndex} = globalThis.PySaiyanWeBoo;\n" +
        sourceslib._js_take("artifact-tabs.js", "bindArtifactTabs") +
        "\nObject.assign(globalThis.PySaiyanWeBoo, {bindArtifactTabs});")
    ironmate = ROOT / "vendor" / "ironmate" / "ironlib"
    sources = {f"ironlib/{file}": (ironmate / file).read_text(encoding="utf-8")
               for file in ("__init__.py", "xlsx_spec.py", "xlsx_ooxml.py", "xml_structure.py", "json_structure.py")}
    sources["room.py"] = ("from ironlib.xlsx_ooxml import matrix_from_base64, matrix_to_base64  # noqa: F401\n\n\n"
                          + inspect.getsource(sheet_values))
    # A standalone page (including Portfolio embedding) carries only reviewed
    # provider source, not an additional document, API endpoint or Python engine.
    records = (ironmate / "delimited.mjs").read_text(encoding="utf-8")
    script = records + "\n" + SCRIPT.replace("__PALETTE__", json.dumps(PALETTE)).replace("__FONT__", json.dumps(FONT, ensure_ascii=False))
    # 📚 the tables to try, in the pull-down at the top of the page that the Portfolio's studios share (📄 PDF工房's):
    # PySaiyanWeBoo's labeled native select
    kuku = {"z": [[row * col for col in range(1, 10)] for row in range(1, 10)], "x": [str(n) for n in range(1, 10)],
            "y": [str(n) for n in range(1, 10)]}
    tables = {"empty": "[[null,null,null],[null,null,null]]",
              "formulas": json.dumps({"z": [[2, "=A1*3", None], [4, 5, "=SUM(A1:B2)"]], "x": ["朝", "昼", "夜"], "y": ["月", "火"]},
                                     ensure_ascii=False, indent=2),
              "kuku": json.dumps(kuku, ensure_ascii=False)}
    # 🧮 the sample's formulas are worked out here, by the same function, so the page opens on their values without starting Python
    sample = json.dumps(json.loads(tables["formulas"])["z"], separators=(",", ":"))      # as JSON.stringify writes its cells
    library = ('<p class="library-picker">' + formslib.select((("empty", "🧮 空の表（2×3）"), ("formulas", "🧮 数式の例（朝・昼・夜）"),
                                                        ("kuku", "✖️ 九九（9×9）")), id="table-library", label="📚 ライブラリから選択")
               + '</p><script type="application/json" id="table-library-tables">'
               + json.dumps(tables, ensure_ascii=False).replace("<", r"\u003c") + "</script>")
    markup = PAGE.replace(f'<option value="{palette}">', f'<option value="{palette}" selected>')
    if markup == PAGE or first not in tables:
        raise ValueError(f"no palette {palette} or table {first} to open with")
    for label in ("➕ 行", "➕ 列", "🎨 塗る"):                 # 🎨 a host's design may show these as words alone
        markup = markup.replace(f">{label}</button>", f"{themelib.design_label_attrs(label)}>{label}</button>")
    for name, text in {"STYLE_CSS": css, "TITLE": html.escape(title), "CELLS_LABEL": themelib.design_label_attrs(cells), "CELLS": html.escape(cells),
                       "DATA": html.escape(data), "PREVIEW": html.escape(preview), "OPEN": " open" * alone, "LIBRARY": library,
                       "THEME_SWITCH": themelib.theme_switch_html(control="select", legend="テーマ") if alone else "",
                       "TABLE_INSPECTOR": inspector, "FIRST": html.escape(tables[first]), "STATS": f'<div id="stats" hidden>{stats}</div>',
                       "ROOM_SOURCES": json.dumps(sources).replace("<", r"\u003c"),
                       "SCRIPTS": modules + sharedlib.module_script(element_appearance_client_js() + "\n" + script),
                       "SHEET_VALUES": json.dumps({sample: json.loads(sheet_values(sample))})}.items():
        markup = markup.replace(f"__{name}__", text)
    return markup


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=page.__doc__)
    parser.add_argument("host", nargs="?", type=json.loads, default={}, help="page()'s parameters as JSON")
    print(page(**parser.parse_args().host))

