# static_svg.py

`static_svg.py` is DRAgoWing's own static SVG renderer for Plotly-format figure JSON, behind the plotly `graph_objects` calls our consumers make. It is not a minified Plotly. It is a single file using only standard modules and runs on Python 3.9+. The source of truth is DRAgoWing's `dragolib/static_svg.py` (moved from the parent's `tools/stdlib_min/` on 2026-12-23, when drawing was handed to DRAgoWing). Consumers (the parent, Ironmate, SciSeqInfSuites, MAKIMONO, the portfolio) lock the exact bytes from here. DRAgoWing draws the static figures (Sankey, T–Q, tornado, heatmap and so on) with it and needs no Chrome or Kaleido for SVG export. FluidFullSpeedSimulation keeps to animated GIFs of flows and does not lock this file.

The figure is plotly's own JSON, so `to_dict` / `to_json` / `write_html` feed plotly.js unchanged. Static export is the difference. In plotly.py, `write_image` needs Kaleido 1.x, which drives a Chrome install. Here `to_image` / `write_image` draw SVG with the standard library, in plotly's default look (colorway, `#E5ECF6` plot area, white grid, U+2212 minus on tick labels).

When inserting multiple SVGs inline into one HTML document, give each figure a distinct stable `id_prefix` (`fig.to_image(id_prefix="distance")` or `fig.write_image(path, id_prefix="kinds")`). It scopes clip definitions and their references together without changing geometry. Standalone exports remain deterministic with the empty default; the embedding caller owns uniqueness.

## Scope

| Category | API |
|---|---|
| Figure | `Figure(data, layout)` (also `Figure(dict)`), `add_trace`, `update_layout`, `add_shape`, `add_annotation`, `add_vline`, `add_hline`, `to_dict` / `to_plotly_json`, `to_json` |
| Traces | `Scatter` (`mode` lines / markers / text, `line`, `marker` with `symbol` circle / square / diamond / cross / x, one or one per point, hollow with a `-open` suffix, `fill` `tozeroy` / `toself`, `cliponaxis`, trace `opacity` as one `<g opacity>` so overlaps within the trace do not darken), `Bar` (`orientation`, `base`, `marker.color`, `marker.line`, `text` past the bar's end, or with `textposition` `inside` centred in the bar in black or white by its colour and left out where it does not fit), `Waterfall` (`measure` absolute / relative / total), `Sankey` (`node.label` / `color` / `pad` / `thickness`, `link.source` / `target` / `value` / `color`), `Heatmap` (`z`, `x`, `y` on numeric or category axes, `zmin` / `zmax`, `colorscale` name or list, `xgap` / `ygap`, `texttemplate` `%{z}` / `%{text}` with a contrasting colour, colour bar), `Pie` (see static pie / donut below) |
| Keywords | plotly's magic underscores (`line_color=...` → `{"line": {"color": ...}}`), bare string titles (→ `{"text": ...}`) |
| Layout | Subplots: every (`xaxis`, `yaxis`) pair the traces name (`xaxis="x2"` → `layout.xaxis2`, as plotly.js; `x2axis` is not read) is a plot area placed by the axes' `domain`; `scaleanchor` / `scaleratio`; `barmode` group / overlay / stack / relative, `bargap`; `legend` `x` / `y` / `xanchor` / `yanchor` / `font`; `template={}` or `"none"` gives plotly.js's own look (white, `#eee` grid, d3 colours), otherwise plotly.py's default |
| Text | plotly's markup in titles, names, ticks and annotations: `<br>` lines, `<b>` bold, the other markup tags (`<i>`, `<sup>`, `<span>`, …) keep their text, HTML entities decode |
| Output | `to_image` / `write_image` (SVG only), `to_html` / `write_html` (plotly.js from `cdn.plot.ly`, version `PLOTLY_JS`; `include_plotlyjs=False` leaves the script tag out) |
| Namespace | `graph_objects` (`go = static_svg.graph_objects`) |

Text uses `FONT` (`Meiryo, メイリオ, sans-serif`, the same stack as DRAgoWing) unless `layout.font.family` is set. `write_html` also puts `FONT` into the layout when the figure sets no font, so the browser view matches the SVG. Meiryo cannot be bundled; other systems fall back to their sans-serif.

### Scatter clipping

By default all Cartesian scatter geometry stays clipped to its own plot area. An explicit `cliponaxis=False` removes that clip only from the trace's markers and text, keeping line paths, fills, other traces, and the outer SVG viewport unchanged. This lets graph labels extend into reserved margins without changing their data coordinates, text, or identity. It is not a guarantee of text fit, contrast, or overlap; those still need real-browser observations.

### Static pie / donut

`Pie(labels=[...], values=[...], hole=0.5, sort=False)` accepts one pie trace per figure, with unique string labels, finite nonnegative values and a positive total. Set `hole=0` for a pie. Static SVG uses circular arcs (including a single 100% slice), normalized weights, optional `marker.colors`, `sort`, `rotation`, `direction`, and `textinfo` (label, value, percent, combinations, or none). The existing legend and font renderer are reused. SVG draws labels inside the sectors; domain subplots, automatic outside label placement, pull, and interactive selection are outside this static subset. HTML keeps the original Plotly JSON. Gauge/indicator traces are not covered.

## Intentional differences from plotly

| Item | plotly | static_svg |
|---|---|---|
| Static export | Kaleido 1.x + Chrome; PNG / JPEG / WebP / SVG / PDF | SVG only, drawn in Python; other formats raise `ValueError` |
| Layout engine | plotly.js (auto margins, text measurement in the browser) | Fixed margins (`l` 80, `r` 80, `t` 100, `b` 80 px, overridable); the right margin grows for the legend; text width is estimated (CJK = 1 em, others 0.58 em) |
| Axes | Many types and tick formats | `linear` or `category` (any string value makes a category axis; `categoryorder="array"` + `categoryarray`); `range`, `autorange="reversed"`, `rangemode="tozero"`, `nticks`, `dtick` / `tick0`, `tickvals` / `ticktext`, `tickformat="d"`, `tickangle`, `tickfont.size`, `ticks` / `ticklen`, `side="top"` (x), `showgrid`, `zeroline`, `gridcolor`; `automargin` widens only the left margin for long y labels; 1 / 2 / 2.5 / 5 steps |
| Sankey placement | Iterative relaxation (d3-sankey) | Column = longest path from a source, sinks in the last column, nodes in input order, each column centred; `node.x` / `node.y` are not read |
| Annotations | Full arrow styling | Text in data, axis-domain or paper coordinates with an optional straight pointer (`showarrow`, `ax`, `ay`), `xanchor` / `yanchor`, and a box (`bgcolor`, `bordercolor`, `borderwidth`, `borderpad`) |
| Not covered | — | 3D / geo / polar, templates other than the two looks above, animation, hover (`hovertemplate` and `customdata` are kept in the JSON only), legend groups, `tonexty` fills, other trace types (they raise `ValueError` when added as dicts) |

## Verification

- `test_static_svg_pie_*`: exact arc geometry for quarter/full slices, donut holes, direction/rotation, zero weights, large finite weights, deterministic SVG, unchanged JSON, escaping, legend labels and invalid inputs.

- `tests/test_static_svg.py` (`test_static_svg_*`): figure JSON (magic underscores, titles, shapes, `Figure(dict)` round trip); SVG is byte-stable, escaped, and every text node carries the font; scatter paths are linear in the data and unchanged when the data and ranges are scaled by random A×10^-N factors; bar `base` and waterfall running totals map to the expected rectangles and colours; Sankey node heights are max(in, out), each band keeps its width end to end, and the picture is unchanged when all values are scaled by A×10^-N; heatmap colours reach both ends of the colour scale; HTML loads the pinned CDN build and cannot be closed by a `</script>` in the data.
- `test_static_svg_matches_plotly_figure_json` compares `to_dict()["data"]` with plotly.py for each trace type when plotly is installed. plotly is a reference only and is not installed by default, so the test is skipped there.
- `test_static_svg_subplots_and_scaleanchor` / `test_static_svg_stacks_heatmap_text_and_markup`: two plot areas side by side by `domain`, one unit equal on both axes with `scaleanchor`, `template={}` look, stacked bars on top of each other with `categoryarray` and reversed order, `marker.line`, heatmap cell text in a contrasting colour and `xgap`, `tickvals` / `ticktext`, `<br>` / `<b>` / entities, an annotation box. DRAgoWing's four NPB figures (trajectory subplots, team × year heatmap, condition overlap grid, stacked breakdown) were drawn with it before switching DRAgoWing's SVG export from Chrome.
- `test_stdlib_min_stand_ins_import_only_the_standard_library` runs the file with nothing installed.

## Small pictures: pixel grids and icons

Drawing an SVG is DRAgoWing's, also for a picture that is not a chart. Two functions take a shape its owner gives and write the SVG:

| Function | Takes | Writes |
|---|---|---|
| `pixel_grid_svg(grid, scale=1)` | Ironmate's pixel grid (`ironmate-pixel-grid/1`: `width`, `height`, `colors` as `#RRGGBBAA`, `pixels`) | one 1 x 1 `<rect>` a cell, `viewBox` in cells, `scale` (1 to 16) times as large; what Ironmate's browser tools write for the same grid |
| `icon_svg(icon, size=24)` | an outline (`taxontoy-icon-path/1`: `size` of its view box, `fill`, path data `d`) or a square pixel grid | the icon `size` px square (8 to 512) |
| `qr_svg(rows)` | a QR code's modules as its encoder gives them (a string of `0` and `1` a row, 21 to 177 a side) | black on white with the 4 light modules around it, `viewBox` in modules; `QR_SVG_JS` is the same drawing (`qrSvg(rows)`) for a page that makes the code in the browser |

```python
import dragowing
draw = dragowing.static_svg()
draw.icon_svg(emoji_signs.icon("switch.warm", table))     # TaxOntOy's sign → <svg …><path …/></svg>
draw.pixel_grid_svg(grid, 6)                               # dot art, 6 px a cell
```

The shapes stay their owners' (TaxOntOy says which sign has which icon; Ironmate and PySaiyanWeBoo own the grid's schema, its checks, resizing and PNG). The functions refuse what is not that shape with `ValueError`, and the markup holds only numbers, colours and path letters. `pixel_grid_svg` came from PySaiyanWeBoo (`pswlib.pixel_grid.pixel_grid_svg`, removed there); its output is unchanged byte for byte. Verified by `tests/test_icon_svg.py`.
