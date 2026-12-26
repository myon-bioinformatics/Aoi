from xml.etree import ElementTree as ET

import pytest

from dragowing import contact_distance_figure, contact_report_svgs, figure_svg


def geometry(counts, width=0.1, total=None):
    return {"schema": "structure-geometry/1", "contact_count": sum(counts) if total is None else total,
            "distance_histogram": {"bin_angstrom": width, "counts": counts, "scope": "every contact within cutoff, before top"}}


def test_every_bin_is_a_bar_named_by_its_lower_edge():
    counts = [0] * 12 + [1] + [0] * 27
    figure = contact_distance_figure(geometry(counts))
    trace = figure["data"][0]
    assert trace["x"][:3] == ["0", "0.1", "0.2"] and trace["x"][-1] == "3.9" and trace["y"] == counts
    assert "text" not in trace and trace["hovertemplate"] == "%{x} Å〜 · %{y} 件<extra></extra>"
    assert figure["layout"]["xaxis"]["tickvals"] == ["0", "0.5", "1", "1.5", "2", "2.5", "3", "3.5"]
    assert figure["layout"]["yaxis"]["dtick"] == 1 and figure["layout"]["xaxis"]["title"]["text"] == "Å（0.1 Å ごとの下端）"
    assert figure_svg(figure).startswith(b"<svg")


def test_one_model_graph_too():
    graph = dict(geometry([0, 2, 1]), schema="structure-graph/1")
    assert contact_distance_figure(graph)["data"][0]["y"] == [0, 2, 1]


def test_wide_bins_and_many_contacts():
    figure = contact_distance_figure(geometry([3, 40, 7, 9], width=1))
    assert figure["layout"]["xaxis"]["tickvals"] == ["0", "1", "2", "3"] and "dtick" not in figure["layout"]["yaxis"]


@pytest.mark.parametrize("bad", [
    {"schema": "structure-graph/1"}, {"schema": "structure-geometry/1", "contact_count": 0},
    geometry([1, 2], total=4), geometry([1, -1]), geometry([1.0]), geometry([], total=0), geometry([1], width=0),
    geometry([1], width=float("nan"))])
def test_only_a_complete_ssis_histogram(bad):
    with pytest.raises(ValueError):
        contact_distance_figure(bad)


def test_contact_report_svgs_reuse_counts_and_supplied_palette():
    report = dict(geometry([0, 1]), contact_types={"geometry-contact": 1, "salt-bridge-candidate": 1})
    labels = [("geometry-contact", "all", None), ("salt-bridge-candidate", "salt", "#db6d28"),
              ("hydrogen-bond-candidate", "hydrogen", "#2da44e")]
    distance, kinds = contact_report_svgs(report, labels)
    assert distance.startswith("<svg") and "currentColor" in distance and 'class="point" data-curve="0"' in distance
    assert "all" in kinds and "salt" in kinds and "#db6d28" in kinds and "hydrogen" not in kinds
    assert report["contact_types"] == {"geometry-contact": 1, "salt-bridge-candidate": 1}
    assert len(contact_report_svgs(dict(geometry([0]), contact_types={}), labels)) == 1
    for svg, name in ((distance, "contact-distance"), (kinds, "contact-kind")):
        root = ET.fromstring(svg)
        clip_ids = [node.attrib["id"] for node in root.iter() if node.tag == "clipPath"]
        assert clip_ids == [f"{name}-plot-area-0"]
        assert {node.get("clip-path") for node in root.iter() if node.get("clip-path")} == {f"url(#{clip_ids[0]})"}
    assert contact_report_svgs(report, labels) == [distance, kinds]
