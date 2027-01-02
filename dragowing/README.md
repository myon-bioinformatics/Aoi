# DRAgoWing

<p align="center">
  <img src="https://myon-bioinformatics.github.io/DRAgoWing/icon.png" alt="DRAgoWing icon" width="160" />
</p>

[Icon](https://myon-bioinformatics.github.io/DRAgoWing/icon.png) · [Favicon](https://myon-bioinformatics.github.io/DRAgoWing/favicon.png)

> Lay down the record without re-judging it.
>
> Turns supplied numbers and relations into reusable Plotly figures, rich Markdown and optional SVG/GIF output using the standard library. Research-record adapters share these outputs. Split out from Aoi's dragowing/ (git subtree).

![DRAgoWing](https://github.com/myon-bioinformatics/Aoi/raw/main/docs/images/dragowing.webp)

*Concept image (a figure for sharing the idea; not the actual data or HTML structure)*

## Project artwork

`icon.png` is cropped directly from the user-supplied project artwork sheet (2026-10-23), with its colors and light background preserved. `favicon.png` is `icon.png` resampled to 64x64 px (a multiple of 8) with the same background colour (#fafbf9); it is not a redrawn or AI-generated replacement.

The root README previews the project icon and links to both PNG assets. A README cannot change GitHub’s browser-tab favicon.

♻️ The images themselves now live in [CaChereCyCle](https://github.com/myon-bioinformatics/CaChereCyCle) as `DRAgoWing.icon` / `DRAgoWing.favicon` (the same bytes; the sha256 here still match), and Pages publishes them as [`icon.png`](https://myon-bioinformatics.github.io/DRAgoWing/icon.png) / [`favicon.png`](https://myon-bioinformatics.github.io/DRAgoWing/favicon.png).

Crop coordinates, exact image SHA-256 values, and resampling details: [native artwork manifest](docs/brand/manifest.toon).

## Overview

DRAgoWing は、渡された数値・節点・辺を図にする標準ライブラリの描画担当です。PNG と APNG の読み書きは [`dragolib/png.py`](docs/png.md) が持ち、`dragowing.png()` から同じ正規モジュールを利用できます。図の SVG 描画経路は引き続き PNG へ変換しません。
まず表示したい情報を選び、下表の既存APIへ渡します。図は Plotly の
`data` / `layout` を持つ辞書となり、同じ構築関数を Python とリッチMarkdownから使えます。

| 表したい情報 | Python の入口 | `dragowing-figure` の `kind` |
| --- | --- | --- |
| 1系列の推移・散布図・基準線 | `series_figure` | `series` |
| 複数系列の比較・軌跡 | `multi_series_figure` | `multi-series` |
| 連結物体の節点を全コマ追う | `gif_chain_figure` | `gif-chain` |
| 系列を順にたどるアニメーション | `gif_series_figure` | `gif-series` |
| カテゴリごとの数値 | `bar_figure` | `bar` |
| 内訳・正負の増減・横並びの比較（`barmode`: `stack` / `relative` / `group`） | `stacked_bar_figure` | `stacked-bar` |
| 全体に占める割合（円・ドーナツ） | `pie_figure` | `pie` |
| 範囲内の現在値 | `needle_figure` | `needle` |
| 観測時刻のアナログ時計 | `clock_figure` | `clock` |
| 行列・共通の色範囲による比較 | `matrix_figure`、`matrix_colors`（色のみ） | `matrix` |
| 関係・対応・中心と周辺・列配置 | `graph_figure`、座標用の `graph_spine_positions` / `graph_lane_positions` | `graph` |
| 行列の値を高さとして表示 | `grid_height_figure` | `grid-height` |
| 基準点と図形要素による 2D/3D 空間描写（座標計算は SSIS） | `spatial_figure` | `spatial` |
| 名前つきの流れ（サンキー図。出てきた順、循環は拒否） | `sankey_figure` | `sankey` |
| 合計から次の合計までの段（ウォーターフォール） | `waterfall_figure` | `waterfall` |
| 表の行の XYZ 座標（3D） | `xyz_rows_figure`（区切り文字のテキストは `xyz_figure`） | `xyz` |
| SSIS の構造グラフ（実測座標と渡された接触・主鎖、3D） | `structure_figure` | `structure` |
| SSIS の接触距離の分布 | `contact_distance_figure` | `contact-distance` |
| 条件の重なり（2^n 領域の格子） | `grid_figure` | `region-grid` |
| 条件の重なりの内訳（積み上げ棒） | `breakdown_figure` | `region-breakdown` |
| 得点順位 × 失点順位の軌跡 | `trajectory_figure` | `rank-trajectory` |
| 球団 × 年の色分け | `heatmap_figure` | `team-heatmap` |
| PythDRagoras の範囲スクリーニングの記録 | `range_screen_figure` | `range-screen` |

単一・複数の系列は同じ系列構築処理、単独・積み上げ棒は同じ棒の構築処理を使います。
中心付きの図や前後の対応図も `graph` の配置・表示設定です。
画像ごとの専用APIを増やさず、ラベル、数値、辺の向き、欠測、対応関係を保持します。
通常のMarkdown表で伝わる場合はそれを使い、図が必要な部分だけをフェンスにします。

GIF の重要な観測点は、既存の `gif_series_figure` / `gif-series` の
`highlights` に `{"series": 0, "point": 2, "style": "ring", "label": "頂点"}`
のようなレコードを渡して指定できます（系列と点は 0 始まり、形は
`ring` または `box`）。最大64点、同一系列・同一点の重複は禁止です。
到達した観測点にだけ枠を描き、以後のフレームでも保持します。
元の観測値・フレーム数・間隔は変更しません。HTML の図注と色なしの端末にも
系列・点・座標・ラベルを残します。GIF 自体に文字を焼き込む機能ではなく、
静的 SVG への枠描画も対象外です。

スクリーンショットは伝えたい情報の参考です。書体、装飾、余白までの完全再現は前提にしません。
集計・科学的判定・依存関係の推論は入力の提供元、文書や画面の組み立てはMarkdownや
PySaiyanWeBooが担当します。Aoi・FFSS・SSISの記録用アダプタは後半にまとめています。

## Installation and usage

### Standalone HTML inspection

🐉 `dragowing.py` is the public standard-library entry for figures, reports, four forms, FFSS records and element counts. Counting elements in any saved UTF-8 HTML document and rendering the four-form text from JSONL records need no sibling modules:

```bash
python dragowing.py page.html --tag p --tag img
cat page.html | python dragowing.py - --tag p
uv tool install .   # or: uv tool install git+https://github.com/myon-bioinformatics/DRAgoWing.git
dragowing page.html --tag p
```

The wheel includes `dragowing.py`, `dragolib` and locked standard-library providers under private package paths. Ironmate parses the JSON or 📜 TOON supplied to `--heatmap` / `--range-screen` / `--structure-graph` (and `dragowing-figure` fences) and the JSONL records for FFSS and overlap reports. HTML and SVG work outside the checkout. Copying only `dragowing.py` supports element counting and `--forms`. Case-specific docs, reports and tests are not installed.

For example, after installing the tool:

```bash
printf '<p>one</p><p>two</p><img src="x">' | dragowing -
# {"img": 1, "p": 2}
printf '<p>one</p><p>two</p><img src="x">' | dragowing --tag p
# {"p": 2}
dragowing missing.html  # reports a read error; exit 1
```

Without installation, replace `dragowing` with `python dragowing.py`. A path ending in `.html` / `.htm` (or `-` for stdin, or `--tag` alone) counts opening tags; a directory is `RESULTS` for the reports below.

### PNG / SVG の共通入口

Python では `dragowing.py` から正規の PNG/APNG コーデックと SVG 描画器を呼べます。

```python
import dragowing

png = dragowing.png()  # dragolib.png と同じモジュール。画素数制限、Image、例外も共有する
image = png.Image.new("RGBA", (2, 2), (10, 20, 30, 255))
encoded = png.encode_png(image)
assert png.open_bytes(encoded).size == (2, 2)

figure = dragowing.series_figure([0, 1], [1, 2])
svg = dragowing.figure_svg(figure)  # bytes
# dragowing.static_svg() でも既存の Figure API をそのまま使用可能
```

CLI も同じ実装に委譲します（バイナリ出力はリダイレクト先に保存）。

```bash
dragowing --png-info image.png
dragowing --png-diff before.png after.png
dragowing --png-reencode image.png > reencoded.png
dragowing --figure-svg figure.toon > figure.svg
```

`--png-info` は先頭画像の寸法・元の mode・コマ数を JSON で返します。`--png-diff` は
同寸法の先頭画像を RGB 比較します（alpha は無視）。`--png-reencode` は静止 PNG の
RGBA 画素のみを再符号化し、メタデータは保存しません（APNG は拒否）。元ファイルへの
書き込みは行いません。API `png().iter_apng_frames()` は全コマを取得できます。
`--figure-svg` の入力は Plotly 形式の figure JSON/TOON (`data`/`layout`) です。任意の SVG を
PNG へ変換する機能ではありません。`-` は標準入力（比較時は片方だけ）。既存の
`RESULTS --svg` は従来のレポート SVG 出力のままです。

Requires Python 3.12+ (✅ 3.12 confirmed by SHA comparison / 🧪 built and tested on the newest 3.x / ⭐ recommended: the newest 3.x) and [uv](https://docs.astral.sh/uv/). 📦 There are no runtime dependencies: page text goes through our own [`markdown.py`](https://github.com/myon-bioinformatics/markdown) (`vendor/markdown/markdown.py`, locked in `vendor.lock.json`) and SVG through the parent's `static_svg`. Figures use the browser's plotly.js; neither matplotlib nor Python plotly is installed. HTTP uses only the standard library's urllib (no httpx).

```bash
git clone https://github.com/myon-bioinformatics/DRAgoWing.git
cd DRAgoWing
uv sync
```

## 数値・時系列

### 系列・散布図

`series_figure(x, y)` は入力順と `None` の欠測を保ち、欠測をまたぐ線を引きません。
`mode="lines"` / `"markers"` / `"lines+markers"` を選べます。
`point_labels` は点と同順の表示名、`x_guides` / `y_guides` は呼び出し側が決めた
`(下限, 中心, 上限)` です。基準線から観測値を再計算しません。

`multi_series_figure(series)` は `x` / `y` を持つ辞書を並べ、同じ系列構築処理で
1枚にまとめます。系列ごとに `name`、`mode`、`color`、`dash`、`point_labels` を指定できます。
単一系列の既定は `lines+markers`、複数系列の既定は `lines` です。
`mode` は `lines`・`markers`・`lines+markers`、`color` は `#RRGGBB`、`dash` は
`solid`・`dash`・`dot`・`dashdot`・`longdash` で、それ以外の値や知らない項目は拒否します。
`shapes`（最大64）は `rect`・`circle`・`line` の3種で、`x0`・`x1`・`y0`・`y1` が必須、省けるのは
`xref`（`x`・`x domain`・`paper`）、`yref`（`y`・`y domain`・`paper`）、`fillcolor`（`#RRGGBB`、`line` には無い）、
`opacity`（0〜1）、`layer`（`above`・`below`）、`line`（`color`・`width` 0〜16 px・`dash`）です。
座標は有限の数値、または軸の値で測るときに限り系列が持つ名前（カテゴリ）です。

軸名・凡例・注記など、観測そのものではない表示用の要素も同じ構築関数に渡せます。
`x_title` / `y_title`（または `axes` の `label` / `unit`）が軸名、系列の `name` が凡例、
`annotations=[{"x": 0.1, "y": 0.9, "text": "step 0"}]` が紙面座標（0..1）の注記です。
行列では `colorbar_title` が色凡例の題です。値や欠測は変えません。端末テキストでも
`x軸` / `y軸` / `凡例` / `色凡例` / `注記` として残ります。
`axes` の `unit` は軸名のあとに `(単位)` と付き、図では太字で目立ちます（Plotly は `<b>`、静的 SVG は同じ部分だけ太字、端末テキストはそのままの文字）。

```python
from dragowing import multi_series_figure, matrix_figure, figure_svg

spec = multi_series_figure([
    {"name": "A", "x": [0, 1, 2], "y": [2, None, 4]},
    {"name": "B", "x": [0, 1, 2], "y": [1, 3, 2], "dash": "dash"},
], x_title="時点", y_title="観測値",
   annotations=[{"x": 0.08, "y": 0.92, "text": "memory c_t"}])
heat = matrix_figure(["a", "b"], ["x"], [[1, 2]], x_title="列", y_title="行",
                     color_range=[0, 3], colorbar_title="件数")
svg = figure_svg(spec)
```

`gif_series_figure(series)` は複数系列の図にGIFの幅・高さ・フレーム数・間隔を付け、
`figure_gif(spec)` へ渡します。GIFは有限座標を持つ各2点以上の系列が対象です。
静止図の `None` 欠測やPlotlyの全装飾をGIFへ変換する機能ではありません。
🎨 GIF の系列は `x`・`y` と、省ける `name`・`color` だけを受け取ります。`color` は `#RGB`・`#RRGGBB`、または
`cyan`・`amber`（`yellow`）・`emerald`（`green`）・`red`・`violet`（`purple`）の名前で、書いた色のまま描きます
（基本16色に無い色は GIF の色表へ足す）。それ以外の色は拒否し、既定の色へ置き換えません。
GIF は実線と動く点だけを描くので、系列の `mode`・`dash`・`point_labels` も拒否します。
`gif_chain_figure` の `color` も同じ書き方です。

### 連結物体の座標と再生間隔

FFSS の `simulate_link_chain(...)["frames"]` を `gif_chain_figure(frames, x_title="水平 (m)", y_title="高さ (m)", delay_cs=8)` に渡す（`delay_cs` は 1/100 秒単位）。
空間軸は `axes` の連続軸でも指定できる。座標の単位変換は行わない。
`step` は昇順の非負整数で、省略時は入力位置（0 始まり）を使う。
各コマの節点数は一定で、#0 が先頭。停止や往復も入力順に一コマずつ残す。
HTML では座標欄を開いて横に送り、端末では同じ順で全点を読む。
表示の ms は GIF の再生開始からの経過時間で、物理時刻とは独立する。
`figure_gif` の GIF コメントは UTF-8 の図フェンス JSON。画素から復元できない元座標も保持する。
静止画用の scatter は最終姿勢を示す。

### 汎用の棒グラフ：数値ラベルの接頭・接尾

```python
from dragowing import bar_figure, figure_svg

spec = bar_figure(["UTF-8", "o200k", "cl100k", "Qwen3"],
                  [35, 40, 35, 42], value_suffix="/90")
# 数値データは [35, 40, 35, 42] のまま。
# 表示だけ 35/90, 40/90, 35/90, 42/90。
svg = figure_svg(spec)
```

`value_prefix="¥"`、`value_suffix=" MiB"`、`value_format=",.2f"`、`orientation="h"` も指定できます。文字列は棒のラベルと Plotly の hover に使い、数値軸・元データは変換しません。既存の Plotly.js と固定済み static_svg SVG が同じ trace.text を利用します。

### 差分・内訳を比較する静的な図

`stacked_bar_figure(labels, series)` は明示された非負の値を、同じ軸の
積み上げ棒にする。値を100%へ正規化せず、元の数値を残す。100カテゴリ・16系列
まで、系列名は一意、色は任意の `#RRGGBB`。0は0のまま。数値カード・凡例の
詳細な説明はホストが組み合わせる。SVGの積み上げは既存static_svgを使う。
🔢 書式化した値（`value_prefix`・`value_format`・`value_suffix`）は図にも描く。`stack`・`relative` は
各区画の中央に置き、文字が収まらない小さな区画では省く（隣の区画に重ねない。Plotly も
`uniformtext` の `hide` で同じ）。文字は区画の色に対して黒か白の読める方。`group` は `bar` と同じく棒の先に置く。
端末の表示とホバーには全部の値が出る。

`barmode="relative"` を明示すると、正と負の値をそれぞれゼロから別々に
積み上げる（縦・横の両方）。値の符号を反転・相殺・正規化せず、ゼロは
ゼロのまま。既存の Plotly と static_svg、および `stacked-bar` フェンスを
そのまま利用できる。正負を別々に合計して有限性を確認する。

```python
from dragowing import figure_markdown

# 説明用の架空データ。増加・減少の実数値は呼び出し側から渡す。
print(figure_markdown("stacked-bar", labels=["11/27", "11/28", "11/29"],
    series=[
        {"name": "増加", "values": [9, 31, 72], "color": "#198fe0"},
        {"name": "減少", "values": [-8, -32, -52], "color": "#fa1935"},
    ], title="増減の推移", orientation="v", barmode="relative"))
```

既存の部品を配置済みの利用側では、ascii_artist の数値行列を正本として
同じ符号付き数値を DRAgoWing に渡し、PySaiyanWeBoo で表示することもできる。
次は ascii_artist #143（`7e8d434a719839a12ed61ccfe837d012eb9a20ba`）の
行列契約を使う例であり、DRAgoWing 自身の依存は増やさない。

```python
from ascii_artist import make_figure
from dragowing import stacked_bar_figure
from pswlib.browser import mount_html
from pysaiyanweboo import render_document

rows = make_figure("grid", matrix=[[9, 31, 72], [-8, -32, -52]])["data"]["matrix"]
spec = stacked_bar_figure(["11/27", "11/28", "11/29"], [
    {"name": "増加", "values": rows[0], "color": "#198fe0"},
    {"name": "減少", "values": rows[1], "color": "#fa1935"},
], title="増減の推移", orientation="v", barmode="relative")
chart = mount_html("div", id="plot", module="./assets/plotly.js",
                   entry="renderFigure", args=[spec, {"layout": {"height": 400}}],
                   attrs={"class": "ui-panel"})
print(render_document(trusted_html=chart))
```

`assets/plotly.js`（公式の全部入り Plotly.js を圧縮したもの。上流 `dist/plotly.min.js` と同じバイト）は利用側が [MAKIMONO の既存 builder](https://github.com/myon-bioinformatics/MAKIMONO/blob/d0ace5857bce6063f90919588c86982ade3c865e/docs/browser-modules.md#plotly-plotlyjs-the-official-full-bundle-minified-as-esm)
で検証・生成して配置し、HTML とともに HTTP(S) で配信する。
図のフォントは DRAgoWing の figure JSON、400 px の高さは呼び出し側の options が指定する。
PySaiyanWeBoo は HTML とモジュール呼び出しを組み立て、ブラウザでの描画は MAKIMONO の `renderFigure` が担う。

行・系列名の対応は呼び出し側が明示し、色は表示情報として扱う。
静止画像が必要な場合は同じ spec を `figure_svg(spec)` へ渡せばよい。

非負の内訳は既定の `barmode="stack"`、正負の増減は `barmode="relative"` を使います。
グラフ差分の抽出や証跡判定は入力の提供元、構造カードはascii_artist、
文書・画面全体はMarkdownとPSWBの担当です。

### 🧭 静止した針メーター

`needle_figure(value, lo, hi)` は半円の目盛り・目盛りの数字・針 1 本・数値の表示だけを描く、動きのないメーターです。左端が `lo`、右端が `hi`。Plotly の figure JSON を返し、HTML は plotly.js、SVG は `figure_svg`（固定済み static_svg、Chrome なし）が同じ JSON から描きます。

```python
from dragowing import needle_figure, figure_svg

spec = needle_figure(72.5, 0, 100, title="CPU", unit=" %")
svg = figure_svg(spec)
```

- `value` が `lo..hi` の外、`lo >= hi`、NaN・inf・bool・数値でない値は `ValueError`。切り詰めも丸めもしません（呼び出し側が直す）。
- 入力値は針の trace の `meta`（`value`・`min`・`max`）にそのまま残ります。表示は `str(値)`、書式を変えるときだけ `value_format` / `tick_format`（Python の数値書式）。
- `ticks` を省くと `lo` から `hi` まで 5 つの等間隔（割り切れれば整数）。`ticks=[0, 50, 100]` のように 2〜50 個の増加列も渡せます。
- 動き・`:hover` に頼る情報はなく、図の中の座標は針の角度から計算した幾何だけです。温度計や波の仕組みはここにありません。
- `figure_markdown("needle", value=72.5, lo=0, hi=100)` で `dragowing-figure` フェンスからも同じ構築関数を使えます。

### Shared color range for matrix comparisons

Use `matrix_figure(x, y, rows, color_range=[low, high])` on each array with the same finite increasing interval. Existing Plotly/static_svg render the common five-stop palette. `matrix_colors(rows, color_range=[low, high])` returns same-shaped literal #RRGGBB colors using existing `heat_color`; pass these to ascii_artist's explicit cell-color rows rather than recomputing the scale. Out-of-range or nonfinite values are rejected; matrix_figure retains existing `None` gaps. Row values are not quantized. Browser and SVG interpolation may differ in channel rounding; no pixel parity claim. The default matrix figure without color_range is unchanged.

### Numeric grids as 3D heights

`grid_height_figure(matrix, title="", connect=False)` consumes a row-major
matrix directly, including zero and negative values. Every cell is a point
(column, row, value); optional `connect=True` adds only orthogonal grid edges.
This uses the existing `graph_figure` / Plotly 3D path. It is not a voxel
solid, raster reconstruction or numerical approximation.

The same rows from ascii_artist's grid figure can go to the existing 2D
`matrix_figure` or to this 3D projection. PythDRagoras owns optional
approximation and error acceptance; no sibling imports or duplicate solvers.

~~~python
from dragowing import grid_height_figure, figure_markdown
rows = [[0, 1, 2], [3, 0, 1]]
spec = grid_height_figure(rows, connect=True)
source = figure_markdown("grid-height", matrix=rows, connect=True)
~~~

The fence can be decoded to a figure spec by the existing 3D host path; the
static HTML fence renderer continues to reject 3D instead of rasterizing it.

### ヒートマップ

[ヒートマップを開く](https://myon-bioinformatics.github.io/tools/#simplex-cells)（ポートフォリオの 🧰 Tools。公開時に `scripts/build_heatmap_page.py` で組む）。このリポジトリの Pages は [利用ガイド](https://myon-bioinformatics.github.io/DRAgoWing/)（🎞 GIF デモ / 🧩 機能一覧）。

![ヒートマップ: 行列を貼って描画し、色の段階と値の表示を切り替え、🎨 セルを塗っても 🌈 配色を変えても値と式はそのまま、Plotly の heatmap を読み、スマホ幅でも描く](docs/evidence/heatmap.gif)

行列・CSV/TSV または Plotly heatmap を貼り付けるか、ファイルを開く（サンプルデータ切替・ブラウザ内下書き保存対応）。
配色パレット・段階数・`zmin`/`zmax`・値の表示・転置/上下反転・軸ラベル/凡例を調整し、統計サマリー・セル詳細を確認し、🧮 セルに数値や `=A1+B1`・`=SUM(A1:C2)` のような式を直接書いて（入力欄の行列にそのまま書き戻る。➕ で行・列を足せる。計算は `sheet_values()`、十進数なので `=0.1+0.2` は 0.3）、SVG / CSV / Markdown 表 / PNG / PNG Base64 または Image Studio で編集できるシーン JSON を保存・コピーする。欠測セルは透明のまま書き出す（見た目は PySaiyanWeBoo のテーマ切替に対応）。
🏷️ 表の名前（左上の角）・列の名前・行の名前は、その場で書き換えられる。名前はセルではないので、`A1` は最初の数値のまま。表の名前は CSV・Markdown の角、TOON / JSON の `name`、Excel の A1 の角とシート名（Ironmate）に入る。➕ 行 / ➕ 列 は 🎯 のセルの次（🎯 がなければ最後）に名前のない空の行・列を足し、➖ 行 / ➖ 列 は 🎯 の行・列を消す。式は動いたセルを追う。ほかのセルの式が使っている行・列は消さず、どのセルの式かを知らせる（先に式を直す）。表の文字（CSV/TSV）が持てない名前（数字だけの列名など）を付けたときは、入力欄が `name`・`x`・`y`・`z` の JSON に切り替わる。
🎨 セルの塗りは値の配色（🌈 パレット・段階・`zmin`/`zmax`）とは別の操作で、🧮 セルを選んで 🎨 塗る / 🧽 消す。塗りは Ironmate の行列 `colors`（`z` と同じ形の `#RRGGBB` か `null`）として `matrix.json`・`matrix.toon`・Excel のセル背景に入り、値・式・CSV・Markdown 表は変わらない。図では値の色の内側の枠、表ではセルの背景になり、転置・上下反転しても元のセルについて行く。
Excel (`.xlsx`) は数式・行列ラベルを保持する編集用の入出力（1シート・最大4096データセル・2 MB）。式の計算と同じ PSWB/MAKIMONO Python room（HTTP(S) 上で、自分の式を書いたときか Excel 操作のときに起動。数字だけの表と 📚 の見本は起動しない）で、固定SHAの[Ironmate](https://github.com/myon-bioinformatics/Ironmate/blob/main/docs/xlsx-exceljs.md#labelled-matrix-interchange)で読み書きする。CSV・Markdown表は従来どおり計算結果/表示順、Excel・`matrix.json` は転置や上下反転の前の編集原本 `{z,x,y}`（TOONにも変換できる通常の構造）である。ExcelのA1は空欄、行・列ラベルはA列と1行目、数値部分のA1はExcelのB2へ変換される。セルの式は範囲参照も相対座標で往復する。循環参照、表外参照・未対応式は拒否する。欠測セルを直接参照した場合のヒートマップのnull伝播はExcelの空白=0とは異なる。Excelで計算されたキャッシュ値は取り込まず、原本の式を評価し直す。絶対参照・他シート・共有/配列式は非対応。

数値行列から同じシーンを CLI で生成するには `python -S dragowing.py --heatmap matrix.json > scene.json`。📜 `matrix.toon` も読め、`--to toon` で TOON を書く（🔢 要素数も同じ）。
`heatmap_scene(source)` が数値行列・Plotly heatmap から編集用シーンへの正規変換口。原本を保持し、編集用の値と軸ラベルは独立したコピーにする。軸ラベルが未指定または null の場合は位置番号を使用する。

### 3D 空間図で複数の軌跡を同時に追う

`spatial_figure(dims=3, elements=..., timeline=...)` の各観測は
`{"label":"1 s・流速 1 m/s・流量 2 L/s","paths":{"水":[[1,0,1.5],[2,0,1]],"麺":[[0,0,2],[1,0,1.5]]}}`
の形でリストに並べる。各キーは一意な名前を付けた polyline とし、先頭の座標は初期図に合わせる。
全観測で同じ系列を指定する。樋など paths に入れない要素と軸の範囲は固定される。
流速と流量は呼出元の観測値を使う。表示順は入力順で、秒以外にターンも使える。
Plotly ホスト（figure_block）では標準スライダーで観測を選び、端末では全観測を表で読む。
自動再生や静的 HTML フェンスの 3D 投影は行わない。

3D 箱の辺の比は既定でデータの実寸比（`aspectmode: "data"`）。半径 1 の円に θ 0..4π を重ねる螺旋のように軸の単位が違うときは `aspect={"x":1,"y":1,"z":1.6}`（dims=3 のみ、x/y/z すべて正の数）で `aspectmode: "manual"` の比を指定する。`legend_orientation="h"` は凡例を横並びにする（Plotly ホスト向け。端末表示と静的 SVG は凡例の並びを変えない）。

## 🕸️ 節点と辺（2D / 3D）

`graph_figure(nodes, edges, values, dims=2|3)` は分野を問わない節点と辺の図（Plotly の `scatter` / `scatter3d`）。FFSS の槽と管、ONTO の概念と関係を同じ形で描きます。量は色（`heat_color`）とホバー、位置は省くと 2D は円周・3D は球面。2D は `figure_svg` で SVG にもなります。

| 配置の意図 | 指定 |
| --- | --- |
| 順序だけを決めて並べる | 既定：2Dは円周、3Dは球面 |
| 中心と周辺を分ける | 2Dで `center="節点ID"` |
| 明示した軸とその枝を並べる | `spine=[...]` |
| 概念を脳に見立てた静止シルエットへ置く | `layout="brain"`（2D/3D）。任意で `shell=128` などの点群殻 |
| 提供元・概念・利用先などの列を並べる | `graph_lane_positions(...)` の結果を `positions` に渡す |
| 対応図など、位置を明示する | `positions={節点ID: 座標}` |

`center` / `spine` / `layout` / `positions` は代替の配置指定です。
どの配置でも節点・辺の描画は同じ `graph_figure` が担当し、辺を自動追加しません。
`shell` は表示用の点群だけで、節点IDにも辺にもなりません（アニメーションなし）。

```python
from dragowing import graph_figure
graph_figure(["A", "B", "C"], [("A", "B"), ("A", "C")], [3, 0, 0], dims=3)
graph_figure(["plan", "memory", "render"], [("plan", "memory"), ("memory", "render")],
             dims=3, layout="brain", shell=96, labels="all")
```


余白は `graph_figure(..., margin={"l": 80, "r": 80, "t": 96, "b": 80})` で指定できます。
`l/r/t/b` は非負の整数ピクセルで、8px単位を推奨しますが強制しません。
省略した辺は描画側の既定値を使います。節点・辺・座標・IDは変更せず、Markdownフェンスにも同じ引数を渡せます。
描画余白と重なりの許容・検証条件は別の責務です。
2Dグラフの節点・関係ラベルは `cliponaxis=False` で余白にも描画し、辺の軸クリップは維持します。
SVG全体の境界、文字の実効寸法、コントラスト、重なりは既存の実ブラウザ検査で観測します。
重なりを許容しても、はみ出し・未観測・クリッピングは合格扱いしません。

既存Pages CIの `graph-browser-evidence` 成果物に `review.html` を生成します。
同じ入力のクリップ有無のSVG、8px刻みの余白（各辺2候補・16組合せ）の生成プレビューと設定JSONコピー、
実ブラウザ4条件の撮影・重なり領域・観測JSON・厳格/許容判定をPSWBの既存部品で表示します。
余白プレビューは未計測であり、許容設定は保存済みBTK判定を切り替えるだけです。
新規公開ページや描画/観測エンジンは追加しません。

🐺🎭 graph の Chrome 検査は Err-o-RoadRunner の見張り（`erroroadrunner.py run`）の内側で走ります。
300 秒で止まった・時間切れになったときは、待っていた相手（last words）と事実が成果物 `graph-sentinel` に残り、
宣言した命題（`finishes`・`not_hung` は必須、`keeps_talking` は報告だけ）を NagoyAction の `role-report` が判定します。
見張りと関門の取り寄せ・判定・保存は親の共有アクション `.github/actions/sentinel`（fetch / gate）です。
検査のコマンドと終了コードは変わりません。

### 枢軸・枝分かれ配置（spine）

```python
from dragowing import graph_figure, figure_svg
nodes = ["core", "render", "domain-a", "domain-b", "report"]
edges = [("core", "domain-a"), ("core", "domain-b"), ("render", "report")]
spec = graph_figure(nodes, edges, spine=["core", "render"],
                    labels="spine", directed=True, dims=2)
svg = figure_svg(spec)
```

`spine` は呼び出し側が指定する枢軸の順序です。枝は既存の辺を無向として
見た最短距離で配置するだけで、責務や依存の向きを推論しません。
同距離なら枢軸の指定順、未接続の節点は別の領域へ配置。元の有向辺・
交差リンク・循環は維持し、軸をつなぐ架空の辺は追加しません。
`dims=3` も同じ関係を立体表示できます。`labels="spine"` では密な枝の
常時ラベルを省略し、HTMLのホバーではすべての節点名が読めます。
`graph_spine_positions()` は座標だけが必要な場合の共通入口です。
`graph_brain_positions()` / `graph_brain_shell()` は脳シルエット座標だけが
必要な場合の共通入口です。解剖学アトラスやボクセル再構成ではありません。

リポジトリ横断では親の [fleet records](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/main/docs/fleet-records.md)
が既存の関係・来歴・検証状態を所有します。既存の `fleet.jsonld` から必要な
観測範囲を選び、その節点・辺を渡してください。RFPの枢軸は利用目的に応じて
指定し、表示上の近さ・中心性を責務の証明と混同しません。ONTOが扱う
グラフ構造・関係の意味は描画側で変更しません。ONTO の `concept_view` /
`concept_memberships` が返す節点・辺・spine を、必要なら `layout="brain"` や
既存の lane/spine 配置へ渡してリッチMarkdownの図にできます。

### Ordered lanes for graph views

`graph_lane_positions(lanes, x_coordinates=None)` is the shared placement
transform for explicit columns of nodes, including source/topic/target or
workflow/job/run/evidence views. Lane order and member order are supplied
by the consumer; empty lanes reserve space. The transform does not infer
relations, modify IDs, or change source coordinates.

```python
from dragowing import graph_lane_positions, graph_figure

positions = graph_lane_positions([["source:a"], ["topic:x"], ["target:a"]],
                                 x_coordinates=[-1, 0, 1])
spec = graph_figure(list(positions), [("source:a", "topic:x")],
                    positions=positions)
```

A node may be represented by explicitly distinct display-role IDs; the
consumer retains the canonical identity and relation provenance. Use the
same graph_figure and SVG/Plotly output paths instead of a lane renderer.

### 中心付きの関係図と対応関係（模式図）

既存の `graph_figure` に `center="OLNM"` を指定すると、2D円周配置の中心へ
その節点を置く。`labels="center"` で中心以外の常時ラベルを省略できる。
`positions` / `spine` と併用せず、節点・辺は必ず明示する。
例えば次は30個の匿名節点を持つ模式図（実測した依存グラフではない）。

```python
from dragowing import figure_markdown

spokes = [f"r{i:02}" for i in range(30)]
source = figure_markdown("graph", nodes=["OLNM", *spokes],
    edges=[["OLNM", node] for node in spokes], center="OLNM",
    labels="center", title="30リポジトリの共通操作窓口")
```

入れ替え前後の対応も同じ `graph` の明示座標、節点表示名、
辺の色・破線・注釈を使う。交差する辺や同名表示の節点を別IDで保持し、
対応関係を推測しない。専用の描画器・HTML・SVG記述は不要。

```toon
graph:
  nodes[4]: before-a,before-b,after-b,after-a
  edges[2]:
    - [2]: before-a,after-a
    - [2]: before-b,after-b
  positions:
    before-a[2]: 0,1
    before-b[2]: 0,0
    after-b[2]: 2,1
    after-a[2]: 2,0
  node_labels:
    before-a: A
    before-b: B
    after-b: B
    after-a: A
  node_colors[4]: "#16a34a","#2563eb","#2563eb","#16a34a"
  edge_colors[2]: "#16a34a","#2563eb"
  edge_dashes[2]: dash,dash
  annotations[2]{x,y,text}:
    0.1,0.95,変更前
    0.9,0.95,変更後
```

この図は画像比較の対応条件を表すもので、比較の成功や実際の画素一致を
証明するものではない。両方とも既存のフェンス（JSON・TOON）とSVG/Plotly経路を再利用する。

### 関係グラフの表示名と辺ラベル

`graph_figure` の `node_labels` は節点ID→表示名、`edge_labels` は入力辺の順番に対応する関係名です。既存のSVG/PlotlyとMarkdownフェンスを使います。
ONTOの `build_graph` / `slice_graph` から節点ID、名前、辺の向き、関係名を渡せます。例えば：

```python
nodes = [n["id"] for n in graph["nodes"]]
edges = [(e["source"], e["target"]) for e in graph["edges"]]
names = {n["id"]: n.get("name", n["id"]) for n in graph["nodes"]}
relations = [e["relation"] for e in graph["edges"]]
spec = graph_figure(nodes, edges, node_labels=names, edge_labels=relations, directed=True)
```

同じ表示名でもIDは別のまま。循環をDAGに変換せず、関係名から実行条件や意味を推論しません。
並列辺は別々の曲線、逆方向の辺は反対側の曲線、自己辺は閉じたループとして描画します。複数の自己辺は半径を変え、`directed=True` の矢印は経路の接線に沿います。明示した節点位置は変更せず、単一の非自己辺は従来の直線です。2D/3Dとも辺のtraceの `meta.edges` に元の辺を、節点のtraceの `ids` に節点IDを残します。関係名を省略しても辺の分離は有効です。SVGでは共通の `static_svg` が欠損座標で線分を分けます。全グラフの交差・ラベル衝突の回避や、3Dの静的SVG投影はこの機能の対象外です。

Portfolioの [N対N概念地図（#349）](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/pull/349) のように提供側・概念・利用側の表示IDと座標を指定する場合も、全ての描画対象の辺を一度に渡せば同じ描画機構を使えます。表示用の別名を元のIDへ置き換えたり、同一概念を共有する提供元と利用先を直接結んだりしません。現行地図は役割ごとの色と観測のstatement IDを持つ個別の `series_figure` を使うため、描画機構の切り替えにはそのメタデータを保持したアダプタの更新と固定SHAの更新が必要です。
ONTOの実装を固定SHA/BlobでCIに用意して、実際の切り出しと循環検査後のグラフをSVGで検証します。
DRAgoWingはONTOを実行時にimportせず、意味・推論・問い合わせは元の担当に残します。

### 🕸️ Mermaid の関係図（`dragolib/relation_mermaid.py`）

ONTO の型付きグラフ（`nodes` / `edges`、OTL の `rels`）や読み込み済みの RDF グラフを、Mermaid の `flowchart TD` フェンスにする。
節点は ID 順、辺は（始点・関係・終点）順。`focus` はその節点と隣だけを残す。関係名に `basis` があれば括弧で添える。
ページで描くときは `mermaid_renderer_js()` を一度 ES モジュールとして書き出し、`renderDiagram(id, source)` を import する（固定版の Mermaid を最初の描画で CDN から読む）。
標準ライブラリだけで import もないので、使う側はこの 1 ファイルを vendor.lock.json で固定する（ONTO・OnTautoLogy・Err-o-RoadRunner・TopOntoLogy）。グラフの検査・切り出しは ONTO に残る。

```python
from dragolib.relation_mermaid import graph_mermaid
graph_mermaid({"nodes": [{"id": "A"}, {"id": "B"}], "edges": [{"source": "B", "target": "A", "relation": "is-a"}]}, focus="A")
```

### 図中の注釈・辺の線種

既存の `graph` フェンスの任意引数 `edge_dashes` は辺と同順の
`solid` / `dash` / `dot` / `dashdot` / `longdash` を受け取る。
`annotations` は2Dの描画領域内の相対座標（0〜1）と短い文字列であり、
節点や辺を追加しない。区間名、比較図の見出し、説明用の矢印文字などに使える。
既存の Plotly JSON と static_svg の SVG を再利用する。

中心付きの関係図と対応関係の節に、`edge_dashes` と `annotations` の組合せ例があります。
図の下の説明文は通常のMarkdownに書きます。
`node_colors` / `edge_colors` は入力順の `#RRGGBB` で、辺の色は最大16色です。
色・線種を指定した辺は表示設定ごとにまとめ、各線traceの `meta.edges` と
`meta.edge_indices` に入力の対応を残します。色から追加・削除や重要度を推論しません。

### 辺の太さ・透明な背景

`graph` の任意引数 `edge_widths` は辺と同順の線の太さ（px、0.5〜16）。遷移確率などを呼び出し側が太さに直して渡す。
矢じりも同じ太さで描き、太さから関係の強さは推論しない。`node_size` は節点の点の大きさ（px、2〜32、既定 16）。🪟 背景はすべての図で既定で透明（紙・描画域・3D の `scene`）で、
ページの色（明・暗）が透けて見える（Plotly と static_svg の SVG で同じ。呼び出し側が色を置けばそれが勝つ。GIF は暗い地のまま）。🖋️ どの種類も `args` に `ink: "#e6edf3"`（#RRGGBB）を足すと、文字（題・軸・目盛・凡例・注記・3D）と格子・ゼロ線・基準点などの濃い線がその色になり、注記の白い箱は透ける（暗いページ向け。置かなければ今までと同じ出力）。🌗 HTML（`figure_fence_html` と、図の JSON から直に作る `figure_themed_svg(spec)`）はページの中に立つ SVG 1 つで、どのテーマでも読める色に自分で合わせる（JS なし。端末の明暗ではなくページの文字色と `color-scheme` に従う）。文字・軸・目盛りは `currentColor`、色つきの線と小さい点は色相を保って明るさだけを動かし（3:1、文字は 4.5:1 に届くまで。足りていれば動かさない）、棒・扇・マスなどの面はデータの色のまま、見えにくい組み合わせのときだけ細い縁を足す。`ink` を置いた図は、その色のまま同じ補正を受ける。TOON で書くと次のとおり。

💡 どの種類も `args` に `illumination: true` を足すと、夜のイルミネーション風になる（表示だけ。データと形はそのまま）: 地は夜の色 `night`（既定 `#0b1030`、不透明）、文字と軸は淡い 1 色、ほかの色は色相を保ったまま管の光の明るさへ。色を変えたいときは `illumination:` の下に `colors[n]: "#ffffff","#4d7cff",…`（1〜24 色）を置くと、図に出てくる色が出た順にその色を順番に使う（同じ色の印はどこでも同じ色）。`glow`（0〜12 px、既定 3）はそれぞれの印が自分の色でにじむ幅、`cycle_s`（1〜600 秒、既定なし）を置くと色相がその時間で 1 周する（動きを減らす設定の人には止まった図）。棒人間・グラフ・棒・円・地図のどれでも同じ指定で、Python からは `figure_illumination(spec, colors=…, night=…, glow=…, cycle_s=…)`。にじみと色の周回は static_svg の SVG が描き、Plotly の画面は色だけ変わる。GIF は今までどおり。 🖼️ 図の仕様でなく描き上がった SVG（顔・模式図・他の道具の絵など）には、同じ色の規則とにじみを `static_svg().illuminate_svg(svg, colors=…, night=…, glow=…, cycle_s=…)` でかける（タグの色だけを替え、形と文字はそのまま。`<style>` のクラスで付けた色は替えない）。色の規則・にじみ・コントラスト比の実装は `dragolib/static_svg.py` の 1 か所。

```toon
graph:
  nodes[3]: a,b,c
  edges[3]:
    - [2]: a,a
    - [2]: a,b
    - [2]: b,c
  directed: true
  edge_labels[3]: 90%,10%,100%
  edge_widths[3]: 11.1,3.9,12
  edge_opacity: 0.3
  edge_outline: auto
```

🫥 `edge_opacity`（0〜1）は辺の線・矢じり・自己ループを透かし、上に描く数字（`edge_labels`）と節点名を読みやすくする（線 trace ごとの `opacity` なので線と矢じりの重なりは濃くならない。Plotly と static_svg の SVG の `<g opacity>` で同じ。節点・文字は不透明、端末は変わらない）。省くと `edge_labels` があるとき 0.45 で、`edge_widths` のない辺は 3 px（太く薄く。2D は下の `edge_outline: auto`）、ないとき 1 と 2 px（構造図は今までどおり）。2 px 未満の細い線は 0.8 未満に下げない。確率を太さにするなら `3 + 9p`（3% でも 3.3 px、100% で 12 px）がおすすめ。

🖍️ `edge_outline`（#RRGGBB）は辺の線・矢じり・自己ループに枠線を付ける（同じ道の不透明な下敷きを線の直前に片側 2 px 太く、破線の下も実線。線は透明度のぶん白へ寄せた不透明な色で上に描くので、枠の色が透けて濁らず、矢じりとの継ぎ目も出ない。Plotly と static_svg の SVG で同じ、端末は変わらない）。明るいページは `#ffffff`（線どうし・数字との間に白い縁）、色付きの枠もそのまま。
🎀 `edge_outline: auto` は 4 px 以上の実線（帯）を 2D では閉じた 1 つの形（`fill: toself`）で描く: 中心線から両側へ太さの半分 + ½ px、矢じりは同じ輪の中のふくらみ、輪郭は色を 2 割暗くした 1 px、中は色相そのものを本物の透明度 `edge_opacity`（既定 0.25）で塗る。白・灰・黒・写真など、どんなページでも下が透けて見える（もう白へ寄せた不透明色ではない）。辺ごとに 1 つの輪で、輪はみな同じ向きに回るので、矢じりと線・自己ループの重なり・同じ色の帯どうしは 1 回しか塗られず濃くならない。塗りの下に輪郭がないので濁らない。太さは static_svg の描画画面での px（既定は 700×500、数字をずらす計算と同じ物差し）で、native サイズを指定すればそのサイズに合わせて帯と数字を計算する。CSS 拡大だけなら帯と矢じりが一緒に拡大する。4 px 未満の線はそれ自体が輪郭なので輪にせず、色相のまま線 trace の透明度（枠なしと同じ 0.45）。破線は色そのまま（隙間が淡さの代わり）。3D は今までどおり不透明な下敷きと白へ寄せた色。2D で `edge_labels` があり `edge_opacity`・`edge_outline` をどちらも置かないときの既定（`edge_opacity` だけ置けば今までの透かし）。`ink` が中間の灰より明るい（暗いページ）と、輪郭は 2 割明るくし、塗りの透明度はそのまま（4 px 未満の線は 0.8 以上）。`node_colors`・`edge_colors` の色相は変えず、凡例は色そのもの（節点と同じ）。それ以外で省くと枠なしで今までと同じ出力。

🔤 2D の `edge_labels` があると、文字（節点名・辺の数字）を機械的に読みやすくする。各文字の箱が覆うもの（線が 4 px 以上横切る、帯の内側、節点）を`meta.under` に持ち、ページとそれぞれ・全部重ねた色に対する WCAG のコントラスト比が 4.5:1（AA、通常の文字）に届かない文字が 1 つでもあれば、その種類（節点名／辺の数字）を全部そろえて 1 段ずつ上げる: ① 文字色 `#1a1a1a`（`ink` を置いたときはその色のまま）② 縁取り（文字の輪郭）を弱 → 中 → 強のうち、届くいちばん弱いもの。届いている種類は縁取りなし。縁取りの色は図が透明なのでページからではなく文字色から決め、白と黒のうち文字色から遠いほう（濃い文字に白、`ink: "#e6edf3"` のような明るい文字に黒）。段 k（弱 1・中 2・強 3）は 0.75 px おきの輪 k 本（輪ごとに 8 方向の影、ぼかし 0.5 px × 輪の番号）で、Plotly は `textfont.shadow`、static_svg は文字の下に 1.5k px（1.5 / 3 / 4.5 px）の線で縁取った同じ文字（cairosvg などが `paint-order` を読まないため別の要素。影の幅は「いちばん遠い影のずれ、またはぼかしの半分」の 2 倍で読むので、ほかの `textfont.shadow` も同じ物差し）。判定は、段 k の縁取りが文字のすぐ周りの k/3 を覆うとみなし、下の色それぞれに縁取りの色を k/3 混ぜた色と文字色の比で見る（強は縁取りの色そのものとの比で、どの文字色でも 4.58 以上。白黒どちらからも遠い中間の灰が最小）。強で必ず届くので、太字・大きさ・フォントの段は使わない（12 px では比が変わらず、WCAG の大きい文字は 18.66 px 太字から。ずらし計算の箱もはみ出す）。フォントはメイリオのまま。`text_halo: none | weak | medium | strong`（既定 `auto`）で両方の種類の縁取りを固定でき、届いていても付け、`none` なら付けない（色の段は自動のまま。2D の `edge_labels` が必要）。`ink` が明るいと暗いページ（黒）で判定し直す。凡例はページの上だけなので変えない。節点名は static_svg でも Plotly と同じく点の半径 / 0.8 + 1 px + 0.6 em 上に置き、自分の点に重ならない。

```toon
graph:
  nodes[3]: a,b,c
  edges[3]:
    - [2]: a,a
    - [2]: a,b
    - [2]: b,c
  directed: true
  edge_labels[3]: 90%,10%,100%
  edge_widths[3]: 11.1,3.9,12
  edge_opacity: 0.35
  edge_outline: auto
  text_halo: medium
```

🏷️ 2D の `edge_labels` は、節点・節点名・線や矢じり（自分の辺も）・ほかの数字に重なったものだけを自動でずらす（数字どうしは 8 px、節点名とは上下 16 px 空ける。自分の辺に沿って t ±0.05〜0.2、横へ 8〜40 px のうち、自分の線が 16 px 以内でほかの線より 8 px 以上近い、いちばん近い空き場所）。重ならない数字は動かず、ずらした先もデータ座標なので Plotly と static_svg の SVG で同じ位置、端末は変わらない。

描画条件を変える場合は 2D の構築時に `width: 624`、`height: 512`、`font_size: 16`（どれも px）のように指定する（省略した各値は 700×500 px・12 px、既存の指定なしの図は従来どおり）。指定したサイズ・フォント・margin・凡例の行高から静止 SVG と同じ描画領域・等倍の軸範囲を決め、帯・文字のずらし・文字の下の描画物の判定に使う。図の端と凡例、文字縁取りの余裕も障害として扱う。描画領域がなくなる組み合わせは拒否する。指定後に layout や CSS だけを変更しても衝突計算は再実行されないため、異なる native サイズでは同じ入力から再構築する。Plotly も同じ範囲と文字の座標を読むが、実フォントや凡例の配置は描画器の差があり、衝突を完全に回避できる保証ではない。

🏷️ 色に意味があるときは `legend` に `{color, label}` を表示順で並べる（`color` は `node_colors` / `edge_colors` のどれか）。
Plotly のふつうの凡例に、節点の色は点・辺の色は線（両方なら両方）で 1 行ずつ出る（描画域には何も足さない。static_svg の SVG も同じ凡例、
`ink` が文字色、背景は透明のまま）。`legend_orientation: h` で横並び。端末（`figure_fence_text`）は `凡例: #d62728 mainのCIが赤` の行。置かなければ今までと同じ出力。

```toon
graph:
  nodes[2]: a,d
  edges[3]:
    - [2]: a,d
    - [2]: d,d
    - [2]: d,a
  directed: true
  node_colors[2]: "#d62728","#1f77b4"
  edge_colors[3]: "#d62728","#1f77b4","#1f77b4"
  legend[2]{color,label}:
    "#d62728",mainのCIが赤
    "#1f77b4",EoRR強化が未済
```

### 名前付きの図スタイル

同じ色・線種・太さを繰り返すときは `styles` に名前を付け、
`node_styles` と `edge_styles` に節点・辺と同じ順でその名前を書けます。
節点のスタイルは `color` のみ、辺は `color` に加え `dash` と `width`。
`dash` を省くと実線、どれかの辺スタイルに `width` を書く場合は
全辺に書き、色・線種・太さは既存の範囲と同じです。未使用・未定義名、
同じ属性の明示配列との併記は拒否します。図の形や辺の意味は変わりません。
旧明示配列と同じ Plotly 仕様・HTML・端末文字を出力します。48 節点・47 辺の
1 色ずつ（辺は破線、幅 3 px）を繰り返す TOON 例では 2,496 → 1,471 バイト
（UTF-8、`figure_markdown(..., to="toon")` の出力、41.1% 減）でした。

```toon
graph:
  title: 原稿から公開へ
  nodes[3]: 原稿,確認,公開
  edges[3]:
    - [2]: 原稿,確認
    - [2]: 確認,公開
    - [2]: 確認,原稿
  directed: true
  styles:
    完了:
      color: "#16a34a"
    作業:
      color: "#2563eb"
    進む:
      color: "#16a34a"
      width: 3
    戻す:
      color: "#b87c2d"
      dash: dash
      width: 2
  node_styles[3]: 作業,作業,完了
  edge_styles[3]: 進む,進む,戻す
  legend[2]{color,label}:
    "#16a34a",進む・完了
    "#b87c2d",再確認
```

### 📨 手順ごとに点が辺を進む（steps）

`graph` の任意引数 `steps` は `{from, to, text[, color]}` の列で、パケット・受け渡し・信号などの順番を表す。
`to` は節点IDか、その列（同時に複数へ）。各 `from → to` は入力の辺（逆向きも可）に限り、点はその辺の曲線を通る。
HTML（`figure_fence_html`）では図の下の横スクロール1本が「出発前・①・②…」のカードになり、
スクロールに合わせて点が進む（scroll-snap と `animation-timeline`、JSなし）。図の画像は変えない。
端末（`figure_fence_text`）では手順を番号付きの行で並べる。

```toon
graph:
  nodes[2]: pc,dhcp
  edges[2]:
    - [2]: pc,dhcp
    - [2]: dhcp,pc
  positions:
    pc[2]: 0,0
    dhcp[2]: 4,0
  directed: true
  steps[2]{from,to,text,color}:
    pc,dhcp,Discover 探す・全員へ,"#f97316"
    dhcp,pc,Offer このIPどう？,"#2563eb"
```

## Rich Markdown: 既存の図を文書に渡す

```python
from dragowing import figure_markdown, figure_fence_html
from markdown import markdown_to_html

source = figure_markdown("bar", labels=["改善前", "改善後"],
                         values=[12.8, 3.2], orientation="h",
                         value_suffix=" 秒")
html = markdown_to_html(source, fence_renderers={"dragowing-figure": figure_fence_html})
```

`dragowing-figure` は `{"kind": "...", "args": {...}}` のJSONフェンスです。
対応する `kind` は冒頭の用途表のとおりで、`FIGURE_KINDS`（kind から構築関数への読み取り専用の対応）が正本です。

### 図の余白・軸ラベルの間隔

`args.spacing`（`narrow` / `normal` / `wide`）で表示上の余白を選べる。
無指定の提供元既定は従来の `normal`。ホストは
`figure_fence_html(source, spacing="narrow")` で既定を指定でき、
原稿内の選択がホストの既定に優先する。たとえば：

~~~toon
kind: series
args:
  x[3]: 1,2,4
  y[3]: 2,3,5
  x_title: 標本数 n
  y_title: 値
  spacing: narrow
~~~

ネイティブの描画余白は左右上下（px）で `narrow = 40,32,48,40`、
`normal = 80,80,100,80`、`wide = 112,112,128,112` が基準。
構築関数自身の既定余白がある図はその差分を用い、軸目盛・長い日本語・凡例の
実際の寸法に必要な範囲は縮めない。狭い設定では目盛と題の距離を控えめにし、
題の既定文字を 12 px にできるが、指定済みの文字サイズ、単位、文字列や数値は変えない。
固定サイズに余裕がない場合は無理に押し込まず元の描画を保つ。
数値で指定した `margin` はどの設定でも優先。関係図は `graph_figure(..., spacing="narrow")`
でラベル衝突の計算前に余白を決める。すでに配置済みの関係図・GIF の座標は変更しない。
一般の Plotly JSON は `figure_spacing(spec, "narrow")`（入力非破壊）で指定でき、
SVG も Plotly も同じ解決済み layout を用いる。ホスト用の選択肢は `figure_spacing_options()`、
HTML の外側の表示領域には `data-figure-spacing` を付ける（原稿明示は
`data-figure-spacing-explicit="true"`）。表のセル余白や画面上の外余白は
Markdown / PSWB の共有表示側の責務であり、図の数値余白とは別。

2D の空間図も `spatial_figure(..., width=280, height=420, font_size=12, spacing="narrow")`
（TOON では同じ `args`）でネイティブ寸法・文字サイズを選べる。無指定の
700×460 px の既定、座標、等縮尺、指定済み `margin` は変えない。
系列図と同じ 240〜4096 px / 8〜48 px の検査を行い、明示寸法にデータ・題・凡例が
収まらない場合は拒否する。3D は既存の Plotly host に任せる。

ホストは種類の一覧を自分で持たず、ここから読みます。図の配置・数値・単位・欠測の扱いは
それぞれの構築関数が正本です。
静止2Dは既存のstatic_svgによるSVGを画像として埋め込むため、
ブラウザJavaScriptや別ファイルは不要。3Dは静止2Dに偽装せず、
`figure_fence_spec(body)` の結果をホストが既存のPlotly表示関数に渡します。
Markdownは描画関数を明示登録するだけで、DRAgoWingを自動importしません。
このフェンスは生のPlotly JSONや任意の関数を実行する入口ではありません。

Pythonから画像が必要なら `figure_svg(spec)`、系列のアニメーションなら
`figure_gif(spec)` を使います。`gif-series` フェンスはGIF画像として埋め込みます。
SVG/GIFの文書への埋め込みは同じHTML入口が担当し、Markdown側に描画処理を複製しません。

端末では同じフェンスを `figure_fence_text(body, width=80)` が文字の図にします
（`markdown_to_terminal(source, fence_renderers={"dragowing-figure": figure_fence_text})`）。
入口は同じ `figure_fence_spec` で、棒は █、系列は ▁▂▃▄▅▆▇█、行列と高さは濃淡、
メーターは目盛りの ●、関係図は辺の一覧です。色は付けません。
空間図（`spatial`）では、SSIS が解決・標本化した描画座標を図形ごとに全点表示し、
2D/3D の軸名・単位、点順、重複点を保持します。端末用に再計算は行いません。

🎚️ `series` と `multi-series` の線グラフは、x をボタンで選ぶのではなく、図の下の読み値の帯を
横にスクロールしてなめらかに動かします（スクロールの位置がそのまま x。`scroll-snap` で各点に止まる）。
HTMLとCSSだけでJSは使わず、同じスクロールで縦線と各系列の点が線の上を進みます（CSS標準の `animation-timeline`。旧ブラウザ向けの分岐は持ちません）。
帯の共通CSSは図ごとに同じ `<style>` として出し、図ごとの差分（`@keyframes` と系列の色）は別の `<style>` に分けます。凡例の ● は読み値ごとに色を持たず、帯の `--dw-c0`, `--dw-c1`… を系列ごとの1規則で引きます。同じページに何度も埋め込むホストは、組んだHTMLを `figure_css_once(html)` に1回通すと、DRAgoWing の `<style>` が1つずつになります（他の `<style>` には触れません）。
端末では同じ原稿の x ごとの読み値を1つの表にします（1行が1つの x、列が系列。値は丸めず間引かず、同じ x の点は並べて出す）。

インタラクティブな表示では同じspecをホストのPlotly表示へ渡します。
前述のPSWB `mount_html` とMAKIMONO `renderFigure` は、その既存の組み立て例です。
PNGの画面撮影とブラウザでの寸法・重なり検査は
[BrowserTestKit](https://github.com/myon-bioinformatics/BrowserTestKit)の担当です。

## 記録形式ごとのアダプタ

汎用の図に加え、既存の記録形式を読む入口があります。
入力のID、単位、欠測、来歴を保持するための契約は各アダプタで検証します。
実測の原子座標を自動配置へ置き換えるなど、情報を失う統合はしません。

### Role in Aoi

Aoiの `season.jsonl` / `propositions.jsonl` を図・表へ移します。
再判定、回帰、平滑化、値の丸めによる区分分けは行いません。
四つの形の表は [docs/forms.md](docs/forms.md)、HTMLの軌跡・球団×年・条件の重なり・
命題一覧は [docs/figures.md](docs/figures.md) を参照してください。

出力は `index.html` と `propositions.html` です。`index.html` の図はブラウザの
plotly.js（jsDelivrのdist）を使い、`--embed` で取得したJSを埋め込めます。
命題一覧はMarkdownの表です。`--svg` は
[static_svg](docs/static-svg.md)
からSVGを追加出力します。

```bash
python -m dragowing RESULTS [--out DIR] [--id ID ...] [--column COLUMN] [--cond col,op,VALUE ...] [--breakdown COLUMN] [--breakdown-keep VALUE ...] [--svg] [--embed]
python dragowing.py RESULTS ...        # the same main
python dragowing.py RESULTS --forms --id P1   # 🧾 four-forms 2×2 as text (docs/forms.md)
```

- `RESULTS` is a directory containing `season.jsonl` and `propositions.jsonl`. Without `--out`, HTML goes to a new temporary directory. Each written file is printed as a `file://` link with its size (📄), after a 📦 line naming the vendored `markdown.py`. `--id` narrows propositions, and `--column` chooses the numeric column for team × year (default `wins_vs_pythag`).
- Repeat `--cond` to display 2–8 sets including class B. `--breakdown` selects the breakdown column (default `team`); repeat `--breakdown-keep` to keep values separate from “Other”. See [docs/figures.md](docs/figures.md).
- Overlap consumes validated rows and the locked PythDRagoras finite partition; rendering recorded four-form results does not run the proposition evaluator. QueRyu registration labels are checked in tests.
- Run `python -m dragowing` from the DRAgoWing checkout root, or `python aoi.py dragowing RESULTS` from Aoi. Use the checkout root as the import path, never a synthetic package.

### Using it in Aoi's research cycle (Chunichi, NPB)

An example of building HTML from the c001 (Chunichi) output at Aoi's root.

```bash
python aoi.py dragowing cycles/c001-chunichi/outputs \
  --team-order d,g,s,db,t,c,h,f,b,e,l,m   # order is Aoi's setting (TEAM_ORDER in aoi_npb.py)
```

### Connecting with the existing Markdown implementation

The [DRAgoWing reports workflow](https://github.com/myon-bioinformatics/Aoi/blob/main/.github/workflows/dragowing.yml) checks out the latest main of `myon-bioinformatics/markdown` once on PRs, main updates, and manual runs, then renders research documents with `dragowing/reports/build_reports.py`. The docs-only skip for regular pytest is kept, and report generation runs even for docs-only changes.

Local example (point the output at an empty directory):

```sh
git clone https://github.com/myon-bioinformatics/markdown.git .deps/markdown
python -S dragowing/reports/build_reports.py --markdown-root .deps/markdown --output build/dragowing --previous-ref HEAD~1
```

### 📊 FluidFullSpeedSimulation's still figures

[FluidFullSpeedSimulation](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation) draws flows that change over time as GIFs, and leaves its still figures to this repository as records (`run E30` / `E31` / `E32 --jsonl`). `python dragowing.py --ffss RECORDS.jsonl --out DIR` writes `ffss.html` (plotly.js from the CDN) and `svg/F01_energy-coal.svg` … `F09_blood-flow.svg` without Chrome: the SVG is drawn by the parent's standard-library [`static_svg`](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/main/docs/static-svg.md), locked at `vendor/tools/stdlib_min/static_svg.py`. The figures lay down the record values as they are (fuel 100% Sankey diagrams, losses waterfall, HRSG T–Q, heat-pump balance point, start-up Gantt, sensitivity tornado, warm-up window heatmap, cardiac output Sankey); a record that is missing just leaves its figure out. `--no-svg` writes the HTML only. This uses the locked renderer from either the installed distribution or the checkout. See [FFSS input contract and verification](docs/ffss.md).

### 📜 FFSS の計算記録をリッチMarkdownにする

FFSS の `run --jsonl` / `verify --jsonl` が出す記録のうち、実験 ID と描く数値列を指定する。既存の `dragowing-figure` の系列記法を出力し、描画は Markdown / PSWB RenderMarket に委譲できる。実験の再実行、HTML や SVG の別ファイル生成は行わない。

```sh
python -S dragowing.py --ffss daniell.jsonl --markdown --to toon --id E34 --x step --y external_electrons > daniell.md
```

各 run の観測順と数値は変更しない。存在しない列や非有限値はエラーとし、欠測を 0 に置き換えない。📜 `--to toon`（Python は `ffss_series_markdown(..., to="toon")`・`figure_markdown(kind, to="toon", ...)`）でフェンスの中身を TOON で書く。JSON と同じ図にならないもの（TOON は 2.0 を 2 と書く）はエラー。

### 核酸・タンパク質の原子座標

SSIS の `structure --output graph` が出力する JSON を回転・拡大できる 3D 図にします。

```sh
python -S dragowing.py --structure-graph model.json --embed > model.html
```

`-` で標準入力からも読み込めます。各点は元素別の原子、線は SSIS が抽出した残基間の接触候補です。点にカーソルを置くと鎖・残基・原子名と座標（Å）、線では候補の種類と距離が読めます。`--embed` は生成時に Plotly.js を取得して HTML に含めます。

### DNA・タンパク質の実測主鎖ガイド（3D）

`structure_figure(graph, group_by="chain", backbone_paths=paths)` は、既存の
SSIS structure-graph/1 と SSIS が選んだ順序付き原子 ID のガイドを表示します。
全ての点は元の Å 座標で、チェーンごとに色と凡例を分けます。
不連続区間は Plotly の null 区切りのまま保持し、結合・二次構造・塩基対を推論しません。
`group_by="element"` は従来の元素別表示です。3D は既存の Plotly HTML を使用し、
static_svg の静的2D SVGに投影しません。SSIS の PDB 3KMD を使った例を参照してください。

`contact_distance_figure(geometry)` は、SSIS structure-geometry/1（または 1 モデルの structure-graph/1）の
`distance_histogram`（`distance_bin=0.1`（Å）：上位に絞る前の全接触）を棒にします。棒の名前は各ビンの下端、
目盛りは約 0.5 Å ごと、件数が `contact_count` と合わない入力は拒みます。Plotly HTML と static_svg の SVG の
どちらでも描け、SSIS の構造レポートとポートフォリオの ⚛️ 分子ビューアが使います。

### Standard-library overlap

`load_overlap(path, conds)` is the sole path, with validated scalar input and the vendored PythDRagoras finite-signature partition (0–8 conditions). Source row indices, empty regions and region order are preserved. Unsupported input fails explicitly; there is no native fallback. See [docs/overlap-stdlib.md](docs/overlap-stdlib.md) for the supported domain and historical comparison.

## Responsibility-first placement

`dragowing.py` owns generic figure construction and rendering adapters and remains the
copyable stdlib entry. It delegates finite partitioning to the locked PythDRagoras
source, without an alternative scientific backend. The isolated import and
distribution tests reject accidental scientific dependencies. This follows the parent's
[responsibility-first policy](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/main/docs/small-runtime-principles.md#responsibility-first-module-placement-rfp).

## Layout

| File | Contents |
|---|---|
| `dragowing.py` | 🐉 The single file (standard library only). 📈 `RESULTS` → `index.html` / `propositions.html` (and `svg/` with `--svg`), 🧾 `--forms` (four-forms 2×2 as text), 📊 `--ffss RECORDS`, 🔢 `PAGE.html` (element counts). Sections: records, Plotly.js CDN, four forms, overlap (stdlib path), figures (trajectory, team × year, FFSS, SVG via `static_svg`), Venn grid, HTML (`markdown.py`), research report, CLI. Every function is callable by name (`main`, `load_overlap`, `heatmap_figure`, `render_report`, `write_ffss`, …) |
| `dragolib/` | Canonical source loading, GIF encoding, 🕸️ Mermaid relation diagrams (`relation_mermaid.py`), packaged providers and 🖼️ `static_svg.py`, the Chrome-free static SVG renderer for Plotly-format figure JSON this repository owns ([docs/static-svg.md](docs/static-svg.md)). |
| `conftest.py`, `tests/` | pytest with the checkout root on the import path |
| `vendor/` | Our `markdown.py` (`vendor/markdown/`), the parent's shared contract checks, and PythDRagoras's standalone `finite_partition.py`; locked in `vendor.lock.json` |
| `scripts/`, `reports/`, `docs/` | Vendor-lock check and benchmarks; Aoi-side report building; docs |

## Tests

Historical measurements: [Batched result selection](#batched-result-selection).

[Formal overlap checks](docs/formal-verification.md) connect this consumer to
PythDRagoras's finite partition model, which proves that every original row index
belongs to exactly one signature region. DRAgoWing retains independent tests of
the actual stdlib output; the mathematical proof and algorithm have one provider.
Rendering and scientific interpretation remain separate checks.

Cycle data (outputs in `cycles/`), [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) (`propositions` and `rule_search`), and [QueRyu](https://github.com/myon-bioinformatics/QueRyu) (`queryulib.ask`) stay in Aoi. They are not copied; Aoi's main is checked out and passed in.

```bash
git clone https://github.com/myon-bioinformatics/Aoi.git .test-deps/aoi
git -C .test-deps/aoi checkout main   # CI resolves main's SHA at run time and checks it out
AOI_ROOT=$PWD/.test-deps/aoi uv run --locked pytest -q --junitxml=reports/junit.xml
```

- DRAgoWing does not know Aoi's layout. It takes the results directory and (if needed) `--team-order` explicitly. Tests use `aoi_paths.py` from the Aoi at `AOI_ROOT` to locate data.
- If `AOI_ROOT` does not point to Aoi (no `cycles/`), pytest stops first and prints the reason.
- Tests import the single-file `dragowing` module and `dragolib` directly from this checkout root. No dynamic package registration.
- To run the CLI outside pytest, run Aoi's `aoi.py` first to configure the sibling paths and then run `python -m dragowing` from this checkout.

```bash
eval "$(python .test-deps/aoi/aoi.py)"
uv run --locked python -m dragowing "$AOI_ROOT/cycles/c001-chunichi/outputs"
```

- In addition, the tests use the following from the Aoi at `AOI_ROOT`:
  - Output in `cycles/` (`cycles/c001-chunichi/outputs`).
  - `aoi.py`: `conftest.py` appends the import paths it gives (`aoi.environment()`, the same list as Aoi's pytest `pythonpath`) after this repository, so QueRyu's `queryulib.ask` imports by name. DRAgoWing names neither directory.
  - `tests/test_no_sibling_imports.py` checks that no other Aoi sibling subprojects or `scripts/` are used (imports of `queryulib.ask` in the tests are known exceptions).
- Test files are named by purpose (`tests/test_<topic>.py`, e.g. `test_figures.py`, `test_venn.py`, `test_forms.py` for those sections of `dragowing.py`; `test_dragowing.py` for the standalone file and FFSS), `tests/test_fleet.py` for the contracts shared across repositories (vendor lock, parent pins, benchmark guards, CI jobs) through `vendor/fleet_check.py`.
- `reports/build_reports.py` is an Aoi-side tool (Aoi's DRAgoWing reports workflow checks out `myon-bioinformatics/markdown` and calls it). This repository's CI does not run that workflow.
- 🖼️ The Python matrix installs no browser: SVG comes from `static_svg`, and the tests check that the CI job has no Chrome / Chromium step.

CI (`.github/workflows/ci.yml`) runs pytest on Python 3.12 and 3.15. Python is provisioned with `astral-sh/setup-uv`; the fixed `vendor-dispatch` lane runs on 3.15 and the matrix keeps the compatibility range. `vendor.lock.json` (`vendor-lock/1`) records repository, ref, commit, source, destination, blob_sha, and sha256, and `vendor_sync follow-main` keeps the copies on each owner's main. CI resolves Aoi's main with `gh_identity repo-identity` and checks repository id `1402862784` for the Aoi test checkout. It also resolves the main of the parent myon-bioinformatics/myon-bioinformatics with the same identity tool (repository id `638801160`) and verifies that SHA's `pilot/vendor_dispatch.py` against `vendor.lock.json`. `--record` is not passed. Skips are recorded, and it fails if the recorded commit's digest differs.

### Batched result selection

`dragowing.select_items` builds a temporary ID index for batches of eight or more
lookups when record IDs are strings or absent/None. Smaller batches retain the
original scan path. Unusual record IDs retain equality-based scanning.
Duplicate records, duplicate requested IDs, input order within each ID, object
identity and the sequential missing-file/missing-ID errors are preserved.
No dependencies or public API changes.

The threshold is a conservative heuristic, not a universal crossover. Indexing
trades memory for fewer repeated scans: typical indexed work is O(rows + IDs +
output) rather than O(rows times IDs), using O(rows) temporary references.

```sh
python -S -m unittest discover -s tests -p test_records.py -v
```

The existing `tests/test_records.py` covers fixed-seed records, duplicates,
identity, empty selection, unusual IDs and error ordering. The retired
`scripts/benchmark_record_selection.py` used `exec(git show ... records.py)`
to re-run a superseded source. It is deleted; current tests do not depend on
git history or the old implementation. The benchmark below is **historical**:
CPython 3.12.14/Linux, 10000 synthetic records, seven alternating timing
samples after warmup and one separate traced-memory run. Its raw measurements
and baseline SHA remain unchanged in the [historical receipt](#record-selection-measurement-toon).

100 requested IDs: median 27.292 → 1.831 ms; temporary peak 8576 → 214056 bytes.
One/two-ID scans showed small timing variation (0.209/0.445 ms baseline versus
0.244/0.479 ms current), without indexing. No memory reduction, build-time benefit,
CI acceleration or general rendering speedup is claimed.

#### Record selection measurement (TOON)

Original [JSON receipt](https://github.com/myon-bioinformatics/DRAgoWing/blob/8bf822ccd15750a567badd390690e68353e37ab0/docs/record-selection-measurement.json); historical values, frozen by CI SHA-256.

```toon
python: "3.12.14 (main, Aug 25 2026, 14:00:49) [Clang 22.1.3 ]"
baseline_sha: 7aade656bd427254ad4e567c04739cce1c9a3bc8
rows: 10000
results[3]:
  - ids: 1
    samples_ns:
      baseline[7]: 207372,207723,209155,208775,320623,209385,233672
      indexed[7]: 244178,209536,223406,294484,209416,330078,368085
    median_ns:
      baseline: 209155
      indexed: 244178
    one_run_peak_bytes:
      baseline: 320
      indexed: 256
  - ids: 2
    samples_ns:
      baseline[7]: 427965,1864581,454806,414255,561596,413223,445412
      indexed[7]: 1944841,425301,495557,478922,450930,467865,510700
    median_ns:
      baseline: 445412
      indexed: 478922
    one_run_peak_bytes:
      baseline: 496
      indexed: 432
  - ids: 100
    samples_ns:
      baseline[7]: 27614220,26943511,25857173,26676858,27292216,42282048,28451523
      indexed[7]: 1405999,1302683,1831340,1894826,1925292,1990851,1501654
    median_ns:
      baseline: 27292216
      indexed: 1831340
    one_run_peak_bytes:
      baseline: 8576
      indexed: 214056
```

## Relationship with Aoi

This repository was split out from the [Aoi](https://github.com/myon-bioinformatics/Aoi) subproject [`dragowing/`](https://github.com/myon-bioinformatics/Aoi/tree/main/dragowing).
Its parent is Aoi (Aoi's parent is [myon-bioinformatics](https://github.com/myon-bioinformatics/myon-bioinformatics)). It is registered in Aoi's [`child-heads.json`](https://github.com/myon-bioinformatics/Aoi/blob/main/child-heads.json), and its tree is the same as Aoi's `dragowing/` at the time of registration (including `.github/`, `pyproject.toml`, `uv.lock`, `conftest.py`, `.gitignore`, `LICENSE`, and this README). It is synced with `git subtree` (see "Syncing with Aoi" below; the full procedure is in Aoi's [docs/child-repositories.md](https://github.com/myon-bioinformatics/Aoi/blob/main/docs/child-repositories.md)).
This README starts from the same file as Aoi's `dragowing/README.md`. Links to documents and data inside Aoi are written as GitHub URLs so they open from either place.

### Syncing with Aoi

This repository is a subtree of Aoi's `dragowing/`. No files are excluded, and the tree of Aoi's `dragowing/` is the same as this repository's tree. Inside Aoi, `dragowing/.github/` does not run (GitHub reads only the repository's top-level `.github/`), and `dragowing/conftest.py` checks `AOI_ROOT` in Aoi's pytest the same way without package registration.

- History was split out, preserving history, from `dragowing/` at Aoi `a8dc4997f43236b24a23df56e21f143fa0e233d8` (main) (main `c789da2e30b33144f3110506f90f91ea579b9a6b`; the tree at split time, `70424b5a2768f43633766435cc9552f77c1b2ba7`, is the same as Aoi's `dragowing/`).
- This history is not connected to Aoi's history, so a join is added to Aoi once. A squash commit with this repository's main commit in `git-subtree-split:` (tree the same as this repository) becomes the second parent of a merge that does not change Aoi's tree. After the join, `git subtree` uses it as the starting point.
- The join must remain as the second parent. Aoi PRs containing the join are merged with a merge commit, not squashed (squashing drops the second parent, and `git subtree pull` and `split` stop working).
- The `git-subtree-split:` commit must be on this repository's main. Merge this repository's PRs with a merge commit too, not squash (squashing changes main's sha, so the sha written in `git-subtree-split:` doesn't stay on main).

Child → Aoi (on a branch created from Aoi's main):

```bash
git subtree pull --prefix=dragowing https://github.com/myon-bioinformatics/DRAgoWing.git main --squash
test "$(git rev-parse HEAD:dragowing)" = "$(git rev-parse FETCH_HEAD^{tree})"   # when Aoi has no unsynced changes
```

Aoi → child (on Aoi's main):

```bash
git fetch https://github.com/myon-bioinformatics/DRAgoWing.git main   # have the split's starting commit locally
git subtree split --prefix=dragowing -b sync/dragowing
test "$(git rev-parse sync/dragowing^{tree})" = "$(git rev-parse HEAD:dragowing)"
git push https://github.com/myon-bioinformatics/DRAgoWing.git sync/dragowing:refs/heads/<new-branch>
```

- Open a PR in this repository from the pushed branch. After merging, do the "Child → Aoi" pull in Aoi to re-anchor Aoi's starting point to this repository's main (a squash merge would not keep the split commit on main).
- Aoi's `scripts/check_child_heads.py --fail-on-diff` compares the tree of the sha registered in Aoi's `child-heads.json` with Aoi's `dragowing/`.

## Related subprojects

Each subproject of the parent [Aoi](https://github.com/myon-bioinformatics/Aoi) is its own repository. They are listed with their location in Aoi (subtree). The list and registration details are in Aoi's [docs/child-repositories.md](https://github.com/myon-bioinformatics/Aoi/blob/main/docs/child-repositories.md).

| Repository | Location in Aoi | Role |
|---|---|---|
| [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) | [`blueprobe/`](https://github.com/myon-bioinformatics/Aoi/tree/main/blueprobe) | Observation and extraction (reads saved HTML/CSS/DOM and records what is there) |
| [QueRyu](https://github.com/myon-bioinformatics/QueRyu) | [`queryu/`](https://github.com/myon-bioinformatics/Aoi/tree/main/queryu) | Fetching and building observation datasets (caches with provenance) |
| [SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics) | [`sakanalytics/`](https://github.com/myon-bioinformatics/Aoi/tree/main/sakanalytics) | Metrics and statistics from observation data (team × season metrics, outlook for remaining games) |
| [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) | [`pythdragoras/`](https://github.com/myon-bioinformatics/Aoi/tree/main/pythdragoras) | Verifying explanations (propositions, counterexamples, objections) |
| [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) | [`nagoyaction/`](https://github.com/myon-bioinformatics/Aoi/tree/main/nagoyaction) | Pipeline execution and automation (the same definition locally and on GitHub Actions) |
| **DRAgoWing** (this repository) | [`dragowing/`](https://github.com/myon-bioinformatics/Aoi/tree/main/dragowing) | Figures and reports (Plotly.js HTML, the four-forms table) |

## License

MIT License ([LICENSE](LICENSE)). `LICENSE` has the same contents as the MIT LICENSE at Aoi's root (blob `4ec4989b801bf1a3df6184d21f79e6e7ed5931f6`, 1061 bytes; Copyright (c) 2026 myon).


### Clock snapshots

Pass an explicit offset-aware ISO timestamp (for example
`clock_figure("2026-12-16T00:05:59+05:45", timezone="Asia/Kathmandu")`).
Use the `local_time` and `timezone` from yourself's clock observation when
displaying host time. The clock figure, SVG, TOON/Markdown and terminal
text share that observation; the caller supplies subsequent samples.

### 座標平面：実部・虚部や2次元軌跡

`series` / `multi-series` の `equal_axes: true` は、数値の横軸と縦軸を同じ縮尺で描く。
既存の Plotly / static SVG が同じ `scaleanchor` を使い、座標・欠測・系列順を変えない。
複素平面では Aoi の `grouplib.cyclotomic` が生成した群要素、または FFSS の
`simulate_complex_monomial_orbit` の観測値を実部・虚部へ投影して渡す。
例えば正規の Aoi / FFSS を利用できる呼出側で、実部・虚部を系列に取り出す
（DRAgoWing 自体は計算器を import しない）:

```python
from grouplib.cyclotomic import cyclic_phase_group

components = {f"C{n}": [(z.real, z.imag) for z in cyclic_phase_group(n)["elements"]]
              for n in (4, 6)}
multi_series_figure([
    {"name": name, "x": [p[0] for p in points], "y": [p[1] for p in points],
     "mode": "markers"}
    for name, points in components.items()
], equal_axes=True, x_title="実部 Re", y_title="虚部 Im")
```

系列図では必要に応じて `width`・`height`（240〜4096 px）と
`font_size`（8〜48 px）を整数で指定できる。省略時は従来の寸法・文字サイズを維持する。
例えば `width: 384`・`height: 420`・`font_size: 22` は狭い表示領域でも文字を読みやすくする。
明示寸法でデータと文字のための領域が不足する場合は拒否し、座標・系列順を変えない。
自動数値目盛りは実際の描画領域と文字幅から本数を選び、指定済みの刻み・カテゴリは変更しない。

標本点を結ぶ `lines+markers` の線は観測順を示し、その間の連続時間の計算を意味しない。
FFSS の `observations` の各行から `z[i][0]`、`z[i][1]` を成分 i ごとに取り出せば、
同じ系列 API で軌跡を描ける。
複素ベクトルの各成分は別系列として表示し、一つの複素平面への投影を高次元空間そのものとしない。
演算子の位数（Aoi）と初期ベクトルの帰還ステップ（FFSS）は別々の値として呼出側で表示する。
既存の x ごとの時系列スクロールを付けず、端末の表は入力順の全座標を保持する。
Bloch リングの SSIS の各モード `levels_by_k` は通常の `series`（`mode="markers"`、縦軸は eV）で描ける。

### 軸と行列の対応

`multi-series` の各系列には `series` と同じ `point_labels`（点数と同じ長さの文字列配列）を指定できる。端末の観測表では対象系列の隣に点ラベルを表示する。

`series`・`multi-series`・`matrix` の args に共通の `axes` を指定できる。
横軸 x と縦軸 y にそれぞれ label と type を指定し、単位がある場合だけ unit を添える。
従来の x_title / y_title と併用しない。再生速度は軸から推定しない。

```python
series_figure([1, 2, 3], [100, 80, 90], axes={
    "x": {"label": "ターン", "type": "category"},
    "y": {"label": "HP", "type": "discrete", "min": 0, "max": 100, "step": 20},
})
matrix_figure([0, 1, 5], ["上", "下"], [[1, 2, 3], [4, None, 6]], axes={
    "x": {"label": "位置", "unit": "m", "type": "continuous"},
    "y": {"label": "層", "type": "category", "reverse": True},
})
```

- continuous は数値間隔、discrete は整数座標。行列の数値座標は昇順。
  範囲は min と max の組で指定し、必要なら step を加える（最大500区間）。
- `type` は `category`・`discrete`・`continuous` の3つだけ（ほかの語は拒否する）。
  category は初出順の等間隔。reverse は表示方向のみを反転する。
- 行列の既定は `matrix_order="yx"` で z[行y][列x]。
  `"xy"` は z[列x][行y] を受け取り、描画前に転置する。正方行列でも自動推測しない。
  端末の表は表示方向にかかわらず元の座標順を保持する。

### Archify の階層図

明示した親子関係を `archify_tree(nodes, edges, title=..., node_labels=...)` に渡すと、
同じ入力を `graph_figure` と共有できる。閉路、複数の親、重複辺、孤立した別の根は拒否する。
Archify で使える ID は維持し、それ以外は表示名を保ったまま図内の ID を割り当てる。

```python
from dragowing import archify_tree
from pswlib.browser import mount_html

diagram = archify_tree(["tank", "level", "flow"], [("tank", "level"), ("tank", "flow")],
                       title="水槽の観測", node_labels={"tank": "水槽", "level": "水位（m）", "flow": "流量（m³/s）"})
chart = mount_html("div", diagram["meta"]["title"], id="tank", module="./archify-svg.mjs",
                   entry="renderDiagram", args=[diagram, "light"])
```

[makimono の archify-svg](https://github.com/myon-bioinformatics/MAKIMONO/pull/376) を配置する。
TOON 入力はホストで復号し、構造化した値を渡す。ブラウザは公式コンパイラで SVG を生成する。
