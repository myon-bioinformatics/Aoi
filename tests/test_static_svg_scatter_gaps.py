"""Scatter gaps are topology, not a request to connect unrelated points."""
import importlib.util
from pathlib import Path
import xml.etree.ElementTree as ET


def test_scatter_disjoint_paths_and_explicit_connectgaps():
    path = Path(__file__).resolve().parents[1] / "dragolib/static_svg.py"
    spec = importlib.util.spec_from_file_location("static_svg_scatter_gaps", path)
    pm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pm)
    trace = dict(type="scatter", mode="lines", x=[None, 0, 1, None, 2, 3, 4, 5, None],
                 y=[None, 0, 1, None, 3, 2, None, 0, None], line=dict(color="#123456"))
    def paths(**kwargs):
        fig = pm.Figure(dict(data=[{**trace, **kwargs}], layout=dict(showlegend=False)))
        root = ET.fromstring(fig.to_image("svg"))
        return [p.get("d") for p in root.iter("{http://www.w3.org/2000/svg}path")
                if p.get("stroke") == "#123456" and p.get("fill") == "none"]

    separated = paths()
    assert len(separated) == 3
    assert [p.count(" L") for p in separated] == [1, 1, 0]
    assert paths(connectgaps=False) == separated
    joined = paths(connectgaps=True)
    assert len(joined) == 1
    assert joined[0].count(" L") == 4


def test_scatter_cliponaxis_false_releases_only_markers_and_text():
    """Explicit opt-out does not remove clipping of lines, fills or other traces."""
    path = Path(__file__).resolve().parents[1] / "dragolib/static_svg.py"
    spec = importlib.util.spec_from_file_location("static_svg_scatter_clip", path)
    pm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pm)
    ns = "{http://www.w3.org/2000/svg}"
    trace = dict(type="scatter", mode="lines+markers+text", x=[0, 1], y=[0, 1],
                 text=["申請状態ABC123", "審査"], line=dict(color="#123456"),
                 marker=dict(color="#234567"), fill="tozeroy", fillcolor="#345678")
    following = dict(type="scatter", mode="markers+text", x=[0.5], y=[0.5],
                     text=["default"], marker=dict(color="#456789"))
    bar = dict(type="bar", x=[0.5], y=[0.25], marker=dict(color="#56789a"))

    def render(**kwargs):
        data = [{**trace, **kwargs}, following, bar]
        fig = pm.Figure(dict(data=data, layout=dict(showlegend=False,
                        xaxis=dict(range=[0, 1]), yaxis=dict(range=[0, 1]))))
        before = fig.to_dict()
        svg = fig.to_image("svg")
        assert fig.to_dict() == before
        return svg

    def observe(svg):
        root = ET.fromstring(svg)
        parent = {child: node for node in root.iter() for child in node}

        def clips(node):
            found = []
            while node in parent:
                node = parent[node]
                if node.get("clip-path"):
                    found.append(node.get("clip-path"))
            return found

        nodes = [n for n in root.iter() if
                 n.tag == ns + "text" and n.text in {"申請状態ABC123", "審査", "default"}
                 or n.get("stroke") == "#123456"
                 or n.get("fill") in {"#234567", "#345678", "#456789", "#56789a"}]
        assert len(nodes) == 9
        return [(n.tag, dict(n.attrib), n.text, clips(n)) for n in nodes]

    normal = render()
    assert render(cliponaxis=True) == normal
    original, released = observe(normal), observe(render(cliponaxis=False))
    assert [n[:3] for n in original] == [n[:3] for n in released]
    assert all(row[3] == ["url(#plot-area-0)"] for row in original)
    for tag, attrs, label, clips in released:
        opt_out = attrs.get("fill") == "#234567" or label in {"申請状態ABC123", "審査"}
        assert clips == ([] if opt_out else ["url(#plot-area-0)"])


def test_scatter_text_only_opt_out_does_not_unclip_adjacent_traces():
    path = Path(__file__).resolve().parents[1] / "dragolib/static_svg.py"
    spec = importlib.util.spec_from_file_location("static_svg_text_clip", path)
    pm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pm)
    ns = "{http://www.w3.org/2000/svg}"
    data = [dict(type="scatter", mode="text", x=[i], y=[i], text=[label],
                 cliponaxis=clip) for i, (label, clip) in
            enumerate((("before", True), ("関係ABC", False), ("after", True)))]
    root = ET.fromstring(pm.Figure(dict(data=data, layout=dict(showlegend=False))).to_image("svg"))
    parent = {child: node for node in root.iter() for child in node}
    labels = [n for n in root.iter(ns + "text") if n.text in {"before", "関係ABC", "after"}]
    assert [n.text for n in labels] == ["before", "関係ABC", "after"]
    assert [parent[n].get("clip-path") for n in labels] == [
        "url(#plot-area-0)", None, "url(#plot-area-0)"]


def _static():
    path = Path(__file__).resolve().parents[1] / "dragolib/static_svg.py"
    spec = importlib.util.spec_from_file_location("static_svg_scatter_text", path)
    pm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pm)
    return pm


def test_toself_fills_each_gap_separated_ring_in_one_path():
    """🎀 plotly closes each segment of a ``toself`` trace on its own; one path, so overlaps are filled once."""
    pm = _static()
    trace = dict(type="scatter", mode="lines", fill="toself", fillcolor="rgba(214,39,40,0.25)",
                 x=[0, 1, 1, 0, None, 2, 3, 3, None], y=[0, 0, 1, 0, None, 0, 0, 1, None], line=dict(color="#ab1f20"))
    root = ET.fromstring(pm.Figure(dict(data=[trace], layout=dict(showlegend=False))).to_image("svg"))
    fills = [p.get("d") for p in root.iter("{http://www.w3.org/2000/svg}path") if p.get("stroke") == "none"]
    assert len(fills) == 1 and fills[0].count("M") == 2 and fills[0].count("Z") == 2
    single = dict(trace, x=[0, 1, 1], y=[0, 0, 1])   # one ring: the same bytes as before rings were split
    root = ET.fromstring(pm.Figure(dict(data=[single], layout=dict(showlegend=False))).to_image("svg"))
    assert [p.get("d").count("M") for p in root.iter("{http://www.w3.org/2000/svg}path") if p.get("stroke") == "none"] == [1]


def test_scatter_text_reads_textfont_halo_and_clears_a_large_marker():
    """🔤 textfont colour/size/bold and a text-shadow as a halo beneath (its colour, its reach); above a large marker as plotly."""
    pm = _static()
    ns = "{http://www.w3.org/2000/svg}"
    base = dict(type="scatter", mode="markers+text", x=[0], y=[0], text=["a"], textposition="top center")

    def texts(**kw):
        root = ET.fromstring(pm.Figure(dict(data=[{**base, **kw}], layout=dict(showlegend=False))).to_image("svg"))
        circle = next(root.iter(ns + "circle"))
        return float(circle.get("cy")), [t for t in root.iter(ns + "text") if t.text == "a"]

    cy, (plain,) = texts()   # default marker (6 px): 12 px above, as before
    assert cy - float(plain.get("y")) == 12
    cy, (big,) = texts(marker=dict(size=16))   # 16 px: radius / .8 + 1 + .6 em = 18.2
    assert round(cy - float(big.get("y")), 2) == 18.2
    halo = "1px 1px 1px #ffffff, -1px -1px 1px #ffffff"
    _, (under, over) = texts(textfont=dict(color="#1a1a1a", size=14, weight="bold", shadow=halo))
    # 🔤 as wide as twice the farthest reach: an offset's length (here √2 px) or half a blur
    assert (under.get("fill"), under.get("stroke"), under.get("stroke-width")) == ("#ffffff", "#ffffff", "2.83")
    _, (glow, _) = texts(textfont=dict(shadow="0px 0px 3px #000000, 0.75px 0px 0.5px #000000"))
    assert (glow.get("stroke"), glow.get("stroke-width")) == ("#000000", "3")
    assert (over.get("fill"), over.get("font-size"), over.get("font-weight"), over.get("stroke")) == (
        "#1a1a1a", "14", "bold", None)
    _, shadowless = texts(textfont=dict(shadow="none"))
    assert len(shadowless) == 1
