"""🖼️ static_svg（dragolib/static_svg.py）: DRAgoWing's standard-library static SVG renderer for Plotly-format figure JSON (Chrome-free).

Moved here with the provider from the parent's tests/test_tools.py when DRAgoWing became its owner."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _static_svg():
    spec = importlib.util.spec_from_file_location("static_svg", ROOT / "dragolib" / "static_svg.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _scales(seed: int, count: int) -> list[float]:
    """A×10^-N with A in [1, 10) and N in 0..3 picked at random (not hand-picked powers of ten)."""
    import random
    rng = random.Random(seed)
    return [round(rng.uniform(1, 10), 3) * 10 ** -rng.randint(0, 3) for _ in range(count)]


def _svg_tree(fig):
    import xml.etree.ElementTree as ET
    return ET.fromstring(fig.to_image("svg").decode("utf-8"))


_SVG = "{http://www.w3.org/2000/svg}"


def test_static_svg_figure_json_is_plotly_shaped():
    pm = _static_svg()
    go = pm.graph_objects
    fig = go.Figure(go.Scatter(x=[1, 2], y=[3, 4], line_color="red", line_dash="dash", name="a"))
    fig.update_layout(title="題", xaxis_title="x [s]", paper_bgcolor="white", font_size=14)
    fig.add_vline(1.5, line_width=1)
    data = fig.to_dict()
    assert data["data"] == [{"type": "scatter", "x": [1, 2], "y": [3, 4], "line": {"color": "red", "dash": "dash"},
                             "name": "a"}]
    assert data["layout"] == {"title": {"text": "題"}, "xaxis": {"title": {"text": "x [s]"}},
                              "paper_bgcolor": "white", "font": {"size": 14},
                              "shapes": [{"type": "line", "x0": 1.5, "x1": 1.5, "xref": "x", "y0": 0, "y1": 1,
                                          "yref": "y domain", "line": {"width": 1}}]}
    assert pm.Figure(json.loads(fig.to_json())).to_dict() == data  # Figure(dict) round trip
    assert "題" in fig.to_json()
    with pytest.raises(ValueError):
        pm.Figure([{"type": "scatter3d"}])
    with pytest.raises(ValueError):
        fig.to_image("png")  # SVG only: plotly needs Kaleido + Chrome for raster formats


def test_static_svg_svg_is_deterministic_and_meiryo(tmp_path):
    pm = _static_svg()
    go = pm.graph_objects
    fig = go.Figure([go.Bar(x=["燃料", "電気"], y=[100, 41], text=["100", "41"]),
                     go.Scatter(x=["燃料", "電気"], y=[90, 40], name="線")])
    fig.update_layout(title="🔀 テスト <&>", width=640, height=360)
    assert fig.to_image() == fig.to_image()
    root = _svg_tree(fig)
    assert (root.get("width"), root.get("height")) == ("640", "360")
    texts = root.iter(_SVG + "text")
    families = {t.get("font-family") for t in texts}
    assert families == {pm.FONT} and pm.FONT.startswith("Meiryo")
    assert any(t.text == "🔀 テスト <&>" for t in root.iter(_SVG + "text"))  # escaped, then parsed back
    fig.write_image(tmp_path / "f.svg")
    assert (tmp_path / "f.svg").read_bytes() == fig.to_image()
    fig.update_layout(font_family="serif")
    assert {t.get("font-family") for t in _svg_tree(fig).iter(_SVG + "text")} == {"serif"}


def test_static_svg_inline_svg_clip_ids_are_scoped_to_each_figure(tmp_path):
    import xml.etree.ElementTree as ET

    pm = _static_svg()
    # Two inline plots of different heights: a duplicate clip ID can clip the
    # lower bars of the taller plot to the first plot's shorter rectangle.
    first = pm.Figure(pm.Bar(x=["A", "B"], y=[1, 2]), {"width": 480, "height": 320})
    second = pm.Figure(pm.Bar(x=[1] * 7, y=list("abcdefg"), orientation="h"),
                       {"width": 480, "height": 376})
    images = [first.to_image(id_prefix="distance"), second.to_image(id_prefix="kinds")]
    root = ET.fromstring(b"<div>" + b"".join(images) + b"</div>")
    clips = {node.get("id"): node.find(_SVG + "rect") for node in root.iter(_SVG + "clipPath")}
    assert list(clips) == ["distance-plot-area-0", "kinds-plot-area-0"]
    assert float(clips["distance-plot-area-0"].get("height")) < float(clips["kinds-plot-area-0"].get("height"))
    for fig, prefix, data, element in zip((first, second), ("distance", "kinds"), images, root):
        assert data == fig.to_image(id_prefix=prefix)
        assert data.replace((prefix + "-plot-area-").encode(), b"plot-area-") == fig.to_image()
        refs = {node.get("clip-path") for node in element.iter() if node.get("clip-path")}
        assert refs == {"url(#" + prefix + "-plot-area-0)"}
        clip = clips[prefix + "-plot-area-0"]
        bottom = float(clip.get("y")) + float(clip.get("height"))
        points = [node for node in element.iter(_SVG + "rect") if node.get("class") == "point"]
        assert points and all(float(node.get("y")) + float(node.get("height")) <= bottom + .02 for node in points)
    for invalid in ("a b", 'a"b', "1bad", "#x", "a)", None):
        with pytest.raises(ValueError, match="id_prefix"):
            second.to_image(id_prefix=invalid)
    second.write_image(tmp_path / "scoped.svg", id_prefix="kinds")
    assert (tmp_path / "scoped.svg").read_bytes() == images[1]


def test_static_svg_pie_and_donut_geometry():
    pm = _static_svg()
    layout = {"width": 400, "height": 400, "margin": {"l": 0, "r": 0, "t": 0, "b": 0},
              "showlegend": False}
    trace = pm.Pie(labels=["A<&>", "B", "zero"], values=[1, 3, 0], sort=False,
                   marker_colors=["#123456", "#abcdef", "#000000"], textinfo="label+percent")
    fig = pm.Figure(trace, layout)
    original = fig.to_dict()
    assert pm.Figure(json.loads(fig.to_json())).to_dict() == original
    root = _svg_tree(fig)
    paths = list(root.iter(_SVG + "path"))
    assert len(paths) == 2
    assert paths[0].get("d") == "M200 0 A200 200 0 0 1 400 200 L200 200 Z"
    assert [p.get("fill") for p in paths] == ["#123456", "#abcdef"]
    texts = [t.text for t in root.iter(_SVG + "text")]
    assert "A<&>" in texts and "25.0%" in texts and "75.0%" in texts and "zero" not in texts
    assert fig.to_dict() == original and fig.to_image() == fig.to_image()

    full = pm.Figure(pm.Pie(labels=["all"], values=[1], hole=0.5, textinfo="none"), layout)
    path = next(_svg_tree(full).iter(_SVG + "path")).get("d")
    assert path == ("M200 0 A200 200 0 0 1 200 400 A200 200 0 0 1 200 0 "
                    "L200 100 A100 100 0 0 0 200 300 A100 100 0 0 0 200 100 Z")
    reverse = pm.Figure(pm.Pie(labels=["A", "B"], values=[1, 3], sort=False,
                              direction="counterclockwise", rotation=90, textinfo="none"), layout)
    assert next(_svg_tree(reverse).iter(_SVG + "path")).get("d") == (
        "M400 200 A200 200 0 0 0 200 0 L200 200 Z")

    # Overflow-safe normalization, default sorting, legend colors and labels.
    big = pm.Figure(pm.Pie(labels=["small", "big"], values=[1e308, 1.5e308],
                           marker_colors=["red", "blue"]))
    root = _svg_tree(big)
    assert [p.get("fill") for p in root.iter(_SVG + "path")] == ["blue", "red"]
    texts = [t.text for t in root.iter(_SVG + "text")]
    assert all(label in texts for label in ("small", "big", "40.0%", "60.0%"))


@pytest.mark.parametrize("args", [
    {"labels": [], "values": []},
    {"labels": ["a"], "values": [0]},
    {"labels": ["a"], "values": [-1]},
    {"labels": ["a"], "values": [float("nan")]},
    {"labels": ["a"], "values": [float("inf")]},
    {"labels": ["a"], "values": [True]},
    {"labels": ["a"], "values": [1, 2]},
    {"labels": ["a", "a"], "values": [1, 2]},
    {"labels": ["a"], "values": [1], "hole": 1},
    {"labels": ["a"], "values": [1], "hole": -0.1},
    {"labels": ["a"], "values": [1], "rotation": float("inf")},
    {"labels": ["a"], "values": [1], "direction": "other"},
])
def test_static_svg_pie_rejects_invalid_geometry(args):
    pm = _static_svg()
    with pytest.raises(ValueError):
        pm.Figure(pm.Pie(**args)).to_image()


def test_static_svg_pie_rejects_mixed_traces():
    pm = _static_svg()
    with pytest.raises(ValueError, match="one pie"):
        pm.Figure([pm.Pie(labels=["a"], values=[1]), pm.Bar(x=[1], y=[2])]).to_image()


def test_static_svg_scatter_is_linear_in_the_data():
    pm = _static_svg()
    go = pm.graph_objects
    xs, ys = [0.0, 1.0, 2.5, 4.0], [1.0, -2.0, 0.5, 3.0]

    def path(scale: float) -> str:
        fig = go.Figure(go.Scatter(x=[x * scale for x in xs], y=[y * scale for y in ys], mode="lines"))
        fig.update_layout(xaxis_range=[0, 4 * scale], yaxis_range=[-2 * scale, 3 * scale], width=480, height=320,
                          margin=dict(l=40, r=40, t=40, b=40))
        return next(p.get("d") for p in _svg_tree(fig).iter(_SVG + "path") if p.get("fill") == "none")

    base = path(1.0)
    pts = [tuple(map(float, part.split())) for part in base[1:].split(" L")]
    assert pts == [(40 + x / 4 * 400, 280 - (y + 2) / 5 * 240) for x, y in zip(xs, ys)]
    for scale in _scales(41, 3):  # the picture does not depend on the units
        assert path(scale) == base, scale


def test_static_svg_bars_and_waterfall():
    pm = _static_svg()
    go = pm.graph_objects
    fig = go.Figure(go.Bar(y=["a", "b"], x=[3.0, 2.0], base=[-1.0, 0.5], orientation="h", marker_color="#123456"))
    fig.update_layout(xaxis_range=[-1, 3], width=500, height=300, margin=dict(l=50, r=50, t=50, b=50))
    bars = [r for r in _svg_tree(fig).iter(_SVG + "rect") if r.get("fill") == "#123456"]
    assert [(float(r.get("x")), float(r.get("width"))) for r in bars] == [(50.0, 300.0), (50 + 1.5 * 100, 200.0)]
    steps = [100.0, -6.0, -49.0, -4.0, 0.0]
    wf = go.Figure(go.Waterfall(x=list("abcde"), y=steps, measure=["absolute", "relative", "relative", "relative", "total"]))
    wf.update_layout(yaxis_range=[0, 100], width=500, height=300, margin=dict(l=50, r=50, t=50, b=50))
    rects = [r for r in _svg_tree(wf).iter(_SVG + "rect") if r.get("fill") in pm._WATERFALL.values()]
    heights = [round(float(r.get("height")), 2) for r in rects]
    assert heights == [200.0, 12.0, 98.0, 8.0, 82.0]  # 1 unit = 2 px; the total is 100 − 6 − 49 − 4 = 41
    assert [r.get("fill") for r in rects] == ["#4499FF", "#FF4136", "#FF4136", "#FF4136", "#4499FF"]
    two = go.Figure([go.Bar(x=list("abc"), y=[1, 0, 2]), go.Bar(x=list("abc"), y=[3, 4, 0])])   # 🖱 plotly's point identity
    marks = [(r.get("class"), r.get("data-curve"), r.get("data-point")) for r in _svg_tree(two).iter(_SVG + "rect")
             if r.get("class") == "point"]
    assert marks == [("point", "0", "0"), ("point", "0", "2"), ("point", "1", "0"), ("point", "1", "1")]   # zero bars: none


def test_static_svg_sankey_keeps_flows_and_ignores_units():
    pm = _static_svg()
    go = pm.graph_objects
    src, dst, val = [0, 1, 1, 2, 2], [1, 3, 2, 4, 5], [100.0, 6.0, 94.0, 45.0, 49.0]

    def svg(scale: float) -> bytes:
        fig = go.Figure(go.Sankey(node=dict(label=["燃料", "ボイラ", "蒸気", "煙突", "送電", "海"]),
                                  link=dict(source=src, target=dst, value=[v * scale for v in val])))
        return fig.update_layout(width=600, height=400).to_image()

    base = svg(1.0)
    for scale in _scales(42, 3):
        assert svg(scale) == base, scale
    import xml.etree.ElementTree as ET
    root = ET.fromstring(base.decode("utf-8"))
    nodes = [r for r in root.iter(_SVG + "rect") if r.get("stroke") == "#444"]
    heights = [float(r.get("height")) for r in nodes]
    ky = heights[0] / 100.0
    for got, want in zip(heights, [100, 100, 94, 6, 45, 49]):  # node height = max(in, out)
        assert abs(got - want * ky) < 0.02
    bands = [p for p in root.iter(_SVG + "path") if p.get("fill") == "rgba(0,0,0,0.2)"]
    assert len(bands) == len(val)
    for band, v in zip(bands, val):  # a band keeps its width from end to end
        nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", band.get("d"))]
        assert abs((nums[15] - nums[1]) - v * ky) < 0.02 and abs((nums[9] - nums[7]) - v * ky) < 0.02


def test_static_svg_heatmap_and_html():
    pm = _static_svg()
    go = pm.graph_objects
    fig = go.Figure(go.Heatmap(z=[[0.0, 1.0], [2.0, 3.0]], colorscale="viridis", showscale=False))
    fills = [r.get("fill") for r in _svg_tree(fig).iter(_SVG + "rect")]
    assert pm._SCALES["viridis"][0] in fills and pm._SCALES["viridis"][-1] in fills
    html = go.Figure(go.Scatter(y=[1, 2], name="water < steam")).to_html()
    assert f"https://cdn.plot.ly/plotly-{pm.PLOTLY_JS}.min.js" in html
    payload = json.loads(html.split("const f = ", 1)[1].split(";Plotly.newPlot", 1)[0])
    assert payload["layout"]["font"]["family"] == pm.FONT and payload["data"][0]["name"] == "water < steam"
    assert "<script src" not in go.Figure().to_html(include_plotlyjs=False, full_html=False)


@pytest.mark.parametrize("text", ["water < steam", "water & steam", 'say "hello"', "single 'quote'"])
@pytest.mark.parametrize("target", ["figure", "div_id"])
def test_static_svg_html_json_preserves_text_without_html_metacharacters(text, target):
    from html.parser import HTMLParser

    pm = _static_svg()
    name = text if target == "figure" else "water"
    div_id = text if target == "div_id" else "figure"
    fig = pm.Figure(pm.Scatter(y=[1, 2], name=name))
    html = fig.to_html(include_plotlyjs=False, full_html=False, div_id=div_id)

    class Document(HTMLParser):
        def __init__(self):
            super().__init__()
            self.div_ids = []
            self.script_count = 0

        def handle_starttag(self, tag, attrs):
            if tag == "div":
                self.div_ids.append(dict(attrs)["id"])
            if tag == "script":
                self.script_count += 1

    document = Document()
    document.feed(html)
    assert document.div_ids == [div_id]
    assert document.script_count == 1
    inline = html.split("<script>", 1)[1].rsplit("</script>", 1)[0]
    assert not any(char in inline for char in "<>&")
    decoder = json.JSONDecoder()
    figure, end = decoder.raw_decode(inline.removeprefix("const f = "))
    rest = inline.removeprefix("const f = ")[end:]
    identifier, end = decoder.raw_decode(rest.removeprefix(";Plotly.newPlot("))
    assert rest.removeprefix(";Plotly.newPlot(")[end:] == ", f.data, f.layout);"
    assert figure["data"] == fig.to_dict()["data"]
    assert figure["layout"]["font"]["family"] == pm.FONT
    assert identifier == div_id


def test_static_svg_subplots_and_scaleanchor():
    pm = _static_svg()
    go = pm.graph_objects
    fig = go.Figure([go.Scatter(x=[1, 6], y=[1, 6], mode="markers", marker_color="#111111"),
                     go.Scatter(x=[1, 6], y=[1, 6], mode="markers", xaxis="x2", yaxis="y2", marker_color="#222222")])
    fig.update_layout(width=800, height=400, margin=dict(l=40, r=40, t=40, b=40), showlegend=False, template={},
                      xaxis=dict(domain=[0, 0.4], range=[0, 7]), yaxis=dict(range=[0, 7]),
                      xaxis2=dict(domain=[0.6, 1], range=[0, 7]), yaxis2=dict(range=[0, 7]))
    root = _svg_tree(fig)
    dots = {c.get("fill"): [] for c in root.iter(_SVG + "circle")}
    for c in root.iter(_SVG + "circle"):
        dots[c.get("fill")].append(float(c.get("cx")))
    assert dots["#111111"] == [round(40 + 1 / 7 * 288, 2), round(40 + 6 / 7 * 288, 2)]  # first area: 0–40 % of 720 px
    assert dots["#222222"] == [round(40 + 432 + 1 / 7 * 288, 2), round(40 + 432 + 6 / 7 * 288, 2)]
    grids = {l.get("stroke") for l in root.iter(_SVG + "line")}
    assert "#eee" in grids  # template={} draws plotly.js's own look (white, #eee grid), not plotly.py's default
    sq = go.Figure(go.Scatter(x=[0, 10], y=[0, 1], mode="markers"))
    sq.update_layout(width=600, height=400, margin=dict(l=0, r=0, t=0, b=0), xaxis_range=[0, 10], yaxis_range=[0, 1],
                     yaxis=dict(scaleanchor="x", scaleratio=1))
    xs = [float(c.get("cx")) for c in _svg_tree(sq).iter(_SVG + "circle")]
    ys = [float(c.get("cy")) for c in _svg_tree(sq).iter(_SVG + "circle")]
    assert abs((xs[1] - xs[0]) / 10 - (ys[0] - ys[1]) / 1) < 1e-6  # one unit is the same length on both axes


def test_static_svg_stacks_heatmap_text_and_markup():
    pm = _static_svg()
    go = pm.graph_objects
    fig = go.Figure([go.Bar(y=["a", "b"], x=[2, 1], orientation="h", marker=dict(color="#000001", line=dict(color="#fff", width=2))),
                     go.Bar(y=["a", "b"], x=[3, 1], orientation="h", marker_color="#000002")])
    fig.update_layout(barmode="stack", width=500, height=300, margin=dict(l=50, r=50, t=50, b=50), xaxis_range=[0, 5],
                      yaxis=dict(categoryorder="array", categoryarray=["b", "a"], autorange="reversed"), showlegend=False)
    rects = {r.get("fill"): [] for r in _svg_tree(fig).iter(_SVG + "rect")}
    for r in (r for r in _svg_tree(fig).iter(_SVG + "rect") if r.get("x") is not None):
        rects[r.get("fill")].append((float(r.get("x")), float(r.get("width")), float(r.get("y")), r.get("stroke")))
    assert [(x, w) for x, w, _y, _s in rects["#000002"]] == [(50 + 2 * 80, 3 * 80), (50 + 80, 80)]  # on top of the first
    assert rects["#000001"][0][3] == "#fff"  # marker.line draws the edge
    assert rects["#000001"][0][2] > rects["#000001"][1][2]  # categoryarray b, a then reversed: "a" below "b"
    heat = go.Figure(go.Heatmap(z=[[1, 20]], x=[0, 1], y=[0], texttemplate="%{z}", xgap=4, showscale=False,
                                colorscale=[[0, "#ffffff"], [1, "#000000"]]))
    heat.update_layout(width=400, height=300, margin=dict(l=0, r=0, t=0, b=0), xaxis=dict(tickvals=[0, 1], ticktext=["左", "右"]))
    root = _svg_tree(heat)
    texts = [(t.text, t.get("fill")) for t in root.iter(_SVG + "text")]
    assert ("1", "#000000") in texts and ("20", "#ffffff") in texts  # cell text: black or white, whichever contrasts more
    assert {"左", "右"} <= {t for t, _f in texts}
    cells = [r for r in root.iter(_SVG + "rect") if r.get("fill") in ("#ffffff", "#000000")]
    assert [round(float(r.get("width")), 2) for r in cells][-2:] == [196.0, 196.0]  # 200 px cells, 2 px gap each side
    note = go.Figure(go.Scatter(x=[0], y=[0]))
    note.update_layout(title="一行目<br><b>二行目 &gt; 0</b>")
    note.add_annotation(x=0.5, y=0.5, xref="paper", yref="paper", text="<b>S1</b>", showarrow=False,
                        bgcolor="#ffffff", bordercolor="#2a78d6", borderwidth=2)
    root = _svg_tree(note)
    lines = [(t.text, t.get("font-weight")) for t in root.iter(_SVG + "text")]
    assert ("一行目", None) in lines and ("二行目 > 0", "bold") in lines and ("S1", "bold") in lines
    assert any(r.get("stroke") == "#2a78d6" for r in root.iter(_SVG + "rect"))  # the annotation's box
    # 🖍️ a part of a line in <b> is that run alone in bold (plotly's markup), the rest of the line as it was
    part = go.Figure(go.Scatter(x=[0], y=[0]))
    part.update_layout(title="速さ (<b>m/s</b>) &amp; 向き", xaxis_title="<b>全部</b>")
    texts = {"".join(t.itertext()): t for t in _svg_tree(part).iter(_SVG + "text")}
    run = texts["速さ (m/s) & 向き"]
    assert run.get("font-weight") is None and run.text == "速さ (" and [(c.text, c.get("font-weight"), c.tail) for c in run] == [
        ("m/s", "bold", ") & 向き")]
    assert texts["全部"].get("font-weight") == "bold" and not list(texts["全部"])


@pytest.mark.skipif(importlib.util.find_spec("plotly") is None, reason="plotly is a reference only, not installed")
def test_static_svg_matches_plotly_figure_json():
    import plotly.graph_objects as real
    pm = _static_svg()
    go = pm.graph_objects
    cases = [(go.Scatter, real.Scatter, dict(x=[1, 2], y=[3, 4], line_color="red", mode="lines")),
             (go.Bar, real.Bar, dict(y=["a"], x=[2], base=[1], orientation="h", marker_color="#123456")),
             (go.Waterfall, real.Waterfall, dict(x=["a", "b"], y=[1, -1], measure=["absolute", "relative"])),
             (go.Sankey, real.Sankey, dict(node=dict(label=["a", "b"]), link=dict(source=[0], target=[1], value=[1]))),
             (go.Heatmap, real.Heatmap, dict(z=[[1, 2]], colorscale="viridis"))]
    for mine, theirs, kwargs in cases:
        assert go.Figure(mine(**kwargs)).to_dict()["data"] == real.Figure(theirs(**kwargs)).to_dict()["data"]
