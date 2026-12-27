"""Axis/branch geometry without changing graph topology or source semantics."""
import unittest
from dragowing import graph_figure, graph_spine_positions, graph_lane_positions, figure_svg, _mix


class SpineLayoutTests(unittest.TestCase):
    def setUp(self):
        self.nodes = ["root1", "root2", "left", "right", "leaf", "cross", "<island>"]
        self.edges = [("root1", "left"), ("root1", "right"), ("left", "leaf"),
                      ("right", "root1"), ("leaf", "right"), ("root2", "cross"),
                      ("root1", "cross")]
        self.spine = ["root1", "root2"]

    def test_centered_circle_reuses_graph_and_preserves_explicit_relations(self):
        import math
        import xml.etree.ElementTree as ET
        from dragowing import figure_markdown, figure_fence_spec

        # An illustrative hub with 30 outer nodes, not a measured fleet graph.
        spokes = [f"r{i:02}" for i in range(30)]
        nodes = [*spokes[:10], "OLNM", *spokes[10:]]
        edges = [("OLNM", node) for node in spokes[:-1]] + [(spokes[0], spokes[1])]
        args = dict(nodes=nodes, edges=edges, center="OLNM", labels="center")
        spec = graph_figure(**args)
        line, marks = spec["data"]
        self.assertEqual(marks["ids"], nodes)
        self.assertEqual(marks["text"], ["OLNM" if n == "OLNM" else "" for n in nodes])
        points = dict(zip(nodes, zip(marks["x"], marks["y"]), strict=True))
        self.assertEqual(points["OLNM"], (0., 0.))
        self.assertEqual(len(set(points.values())), 31)
        for i, node in enumerate(spokes):
            self.assertAlmostEqual(math.hypot(*points[node]), 1.)
            self.assertAlmostEqual(points[node][0], math.cos(math.tau*i/30))
            self.assertAlmostEqual(points[node][1], math.sin(math.tau*i/30))
        self.assertEqual(line["meta"]["edges"], [list(e) for e in edges])
        self.assertEqual(self.paths(line, 2), [[points[a], points[b]] for a, b in edges])
        self.assertNotIn(spokes[-1], {v for edge in edges for v in edge})
        self.assertEqual(marks["hovertext"], nodes)
        fence = figure_markdown("graph", **args)
        self.assertEqual(figure_fence_spec("\n".join(fence.splitlines()[1:-1])), spec)
        root = ET.fromstring(figure_svg(spec))
        ns = "{http://www.w3.org/2000/svg}"
        self.assertIn("OLNM", [item.text for item in root.iter(ns + "text")])
        one = graph_figure(["hub"], [], center="hub", labels="center")["data"][-1]
        self.assertEqual((one["x"], one["y"]), ([0.], [0.]))
        for invalid in ({"center": "missing"}, {"center": True},
                        {"center": "OLNM", "dims": 3},
                        {"center": "OLNM", "positions": points},
                        {"center": "OLNM", "spine": ["OLNM"]}, {"labels": "center"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                graph_figure(nodes, edges, **invalid)

    def test_swap_correspondences_use_existing_explicit_positions_and_dashes(self):
        import xml.etree.ElementTree as ET
        from dragowing import figure_markdown, figure_fence_spec

        nodes = ["before-a", "before-b", "after-b", "after-a"]
        edges = [("before-a", "after-a"), ("before-b", "after-b")]
        positions = dict(zip(nodes, [(0, 1), (0, 0), (2, 1), (2, 0)], strict=True))
        args = dict(nodes=nodes, edges=edges, positions=positions,
                    node_labels=dict(zip(nodes, ["A", "B", "B", "A"], strict=True)),
                    node_colors=["#16a34a", "#2563eb", "#2563eb", "#16a34a"],
                    edge_colors=["#16a34a", "#2563eb"], edge_dashes=["dash", "dash"],
                    annotations=[{"x": .1, "y": .95, "text": "変更前"},
                                 {"x": .9, "y": .95, "text": "変更後"}])
        fence = figure_markdown("graph", **args)
        spec = figure_fence_spec("\n".join(fence.splitlines()[1:-1]))
        for i, trace in enumerate(spec["data"][:2]):
            self.assertEqual(trace["meta"]["edges"], [list(edges[i])])
            self.assertEqual(trace["line"]["dash"], "dash")
        root = ET.fromstring(figure_svg(spec))
        ns = "{http://www.w3.org/2000/svg}"
        self.assertTrue({"変更前", "変更後", "A", "B"} <=
                        {node.text for node in root.iter(ns + "text")})

    def test_explicit_lane_coordinates_are_reusable_without_edges(self):
        import json
        lanes = [["source:a", "source:b"], [], ["topic:a"], ["target:a"]]
        positions = graph_lane_positions(lanes, x_coordinates=[-1, 0, 1, 3])
        self.assertEqual(positions, {"source:a": (-1., .75), "source:b": (-1., .25),
                                    "topic:a": (1., .5), "target:a": (3., .5)})
        self.assertEqual(graph_lane_positions([["a"], [], ["b"]]),
                         {"a": (0., .5), "b": (2., .5)})
        edges = [("source:a", "topic:a"), ("target:a", "topic:a"),
                 ("source:a", "topic:a")]
        spec = graph_figure(list(positions), edges, positions=positions,
                            edge_colors=["#abcdef", "#abcdef", "#112233"])
        self.assertEqual(json.loads(json.dumps(spec, allow_nan=False)), spec)
        marks = next(t for t in spec["data"] if t.get("ids"))
        self.assertEqual(marks["ids"], list(positions))
        self.assertEqual(list(zip(marks["x"], marks["y"])), list(positions.values()))
        indexed = {i: tuple(e) for t in spec["data"] if t.get("mode") == "lines"
                   for i, e in zip(t["meta"]["edge_indices"], t["meta"]["edges"])}
        self.assertEqual([indexed[i] for i in range(len(edges))], edges)
        self.assertTrue(figure_svg(spec).startswith(b"<svg"))
        for lanes, xs in (([], None), ([[]], None), ([["a"], ["a"]], None),
                          ([["a"], ["b"]], [0, 0]), ([["a"]], [float("inf")]),
                          ([["a"]], [True]), ([["a"]], []), (["a"], None),
                          ([[1]], None), ([[""]], None)):
            with self.subTest(lanes=lanes, xs=xs), self.assertRaises(ValueError):
                graph_lane_positions(lanes, x_coordinates=xs)

    def test_graph_margin_is_layout_only_and_round_trips_through_the_fence(self):
        import xml.etree.ElementTree as ET
        from dragowing import figure_markdown, figure_fence_spec

        args = dict(nodes=["a", "b"], edges=[["a", "b"]], positions={"a": [0, 0], "b": [1, 1]})
        plain = graph_figure(**args)
        self.assertNotIn("margin", plain["layout"])
        margin = {"l": 32, "r": 24, "t": 64, "b": 16}
        spec = graph_figure(**args, margin=margin)
        self.assertEqual(spec["data"], plain["data"])
        self.assertEqual(spec["layout"], {**plain["layout"], "margin": margin})
        fence = figure_markdown("graph", **args, margin=margin)
        self.assertEqual(figure_fence_spec("\n".join(fence.splitlines()[1:-1])), spec)
        margin["l"] = 48
        self.assertEqual(spec["layout"]["margin"]["l"], 32)
        self.assertEqual(graph_figure(**args, margin={"l": 13})["layout"]["margin"], {"l": 13})
        self.assertEqual(graph_figure(["a"], [], dims=3, margin={"t": 24})["layout"]["margin"], {"t": 24})
        spec["layout"].update(width=320, height=512)
        root = ET.fromstring(figure_svg(spec))
        plot = root.findall("{http://www.w3.org/2000/svg}rect")[1]
        self.assertEqual(tuple(float(plot.attrib[k]) for k in ("x", "y", "width", "height")),
                         (32, 64, 264, 432))

    def test_graph_margin_rejects_invalid_declarations(self):
        for margin in ([], 8, {"left": 8}, {"l": -1}, {"r": True}, {"b": 1.5},
                       {"t": float("inf")}, {"l": 2**53}, {"l": "8"}):
            with self.subTest(margin=margin), self.assertRaises(ValueError):
                graph_figure(["a"], [], margin=margin)

    def test_graph_labels_use_declared_margins_without_unclipping_edges(self):
        import xml.etree.ElementTree as ET
        args = dict(nodes=["a", "b"], edges=[["a", "b"]],
                    node_labels={"a": "申請ABC123", "b": "根拠"}, edge_labels=["関係"])
        spec = graph_figure(**args, margin={"l": 128, "r": 48})
        edges, nodes, labels = spec["data"]
        self.assertNotIn("cliponaxis", edges)
        self.assertIs(nodes["cliponaxis"], False)
        self.assertIs(labels["cliponaxis"], False)
        ns = {"s": "http://www.w3.org/2000/svg"}
        root = ET.fromstring(figure_svg(spec))
        self.assertEqual([t.text for t in root.findall("s:text", ns)], ["申請ABC123", "根拠", "関係"])
        # 🪟 2D labelled edges (edge_outline "auto"): a 3 px line is its own contour, translucent, clipped to the plot
        strokes = [p.get("stroke") for p in root.findall("s:g[@clip-path]/s:g[@opacity]/s:path", ns)]
        self.assertEqual(strokes, ["#7794a0"])   # its hue, inside the trace's one <g opacity>
        self.assertFalse(root.findall("s:g[@clip-path]/s:text", ns))
        self.assertTrue(all("cliponaxis" not in t for t in graph_figure(**args, dims=3)["data"]))

    def test_deterministic_geometry(self):
        for dims in (2, 3):
            with self.subTest(dims=dims):
                points = graph_spine_positions(self.nodes, self.edges, self.spine, dims=dims)
                reverse = graph_spine_positions(reversed(self.nodes), reversed(self.edges),
                                                self.spine, dims=dims)
                self.assertEqual(points, reverse)
                self.assertEqual(set(points), set(self.nodes))
                self.assertEqual(len(set(points.values())), len(self.nodes))
                self.assertEqual(points["root1"][0], 0)
                self.assertEqual(points["root2"][0], 0)
                self.assertGreater(points["root1"][1], points["root2"][1])
                self.assertLess(points["<island>"][1], points["root2"][1])
                # The cross node is one hop from both roots; axis order wins.
                self.assertGreater(points["cross"][1], points["root2"][1])
                if dims == 2:
                    self.assertEqual(abs(points["leaf"][0]), 2)
                    self.assertNotEqual(points["left"][0], points["right"][0])
                else:
                    self.assertEqual(points["root1"][2], 0)
                    self.assertEqual(points["root2"][2], 0)

    def test_figure_retains_exact_edges_and_node_names(self):
        for dims in (2, 3):
            spec = graph_figure(self.nodes, iter(self.edges), dims=dims, spine=self.spine,
                                labels="spine", directed=False)
            lines, markers = spec["data"]
            points = graph_spine_positions(self.nodes, self.edges, self.spine, dims=dims)
            paths = self.paths(lines, dims)
            self.assertEqual(len(paths), len(self.edges))
            for path, (a, b) in zip(paths, self.edges):
                self.assertEqual((path[0], path[-1]), (points[a], points[b]))
                if (b, a) not in self.edges:
                    self.assertEqual(path, [points[a], points[b]])
            self.assertNotEqual(paths[1], list(reversed(paths[3])))
            self.assertEqual(markers["ids"], self.nodes)
            self.assertEqual(markers["text"], ["root1", "root2", "", "", "", "", ""])
            self.assertEqual(markers["hovertext"][-1], "&lt;island&gt;")
            directed = graph_figure(self.nodes, self.edges, dims=dims,
                                    spine=self.spine, directed=True)["data"][0]
            self.assertEqual(directed["x"].count(None), 2 * len(self.edges))
        flat = graph_figure(self.nodes, self.edges, spine=self.spine, labels="spine")
        self.assertTrue(figure_svg(flat).startswith(b"<svg"))

    def test_explicit_relation_labels_keep_ids_and_edges(self):
        import xml.etree.ElementTree as ET
        nodes = ["a", "b", "c"]
        edges = [("a", "b"), ("a", "b"), ("b", "a"), ("b", "c"), ("c", "a")]
        relations = ["requires", "notifies", "refutes", "supports", "<script>"]
        names = {"a": "同じ表示名", "b": "同じ表示名", "c": "根拠"}
        for dims in (2, 3):
            with self.subTest(dims=dims):
                plain = graph_figure(nodes, edges, dims=dims, directed=True)
                spec = graph_figure(nodes, iter(edges), dims=dims, directed=True,
                                    node_labels=names, edge_labels=relations)
                drawn = [t for t in spec["data"] if t.get("meta", {}).get("role") != "outline"]
                if dims == 3:
                    self.assertEqual(drawn[0].pop("opacity"), .45)  # 🫥 labelled edges: thick and light by default
                else:   # 🪟 2D: edge_outline "auto"; a 3 px line is no ribbon: its hue at a real alpha .45
                    self.assertEqual(len(drawn), len(spec["data"]))
                    self.assertEqual([drawn[0]["meta"].pop(k) for k in ("hue", "pale", "framed")], ["#7794a0", .45, False])
                    self.assertEqual(drawn[0].pop("opacity"), .45)
                self.assertEqual((drawn[0]["line"].pop("width"), plain["data"][0]["line"].pop("width")), (3, 2))
                self.assertEqual(plain["data"][0], drawn[0])
                self.assertEqual(drawn[1]["text"], ["同じ表示名", "同じ表示名", "根拠"])
                self.assertEqual(drawn[1]["hovertext"], ["同じ表示名 (a)", "同じ表示名 (b)", "根拠 (c)"])
                labels = drawn[2]
                self.assertEqual(labels["text"], relations[:-1] + ["&lt;script&gt;"])
                self.assertEqual(len(set(zip(*(labels[k] for k in "xyz"[:dims])))), len(edges))
                self.assertIn("b → a: refutes", labels["hovertext"])
                if dims == 2:
                    svg = ET.fromstring(figure_svg(spec))
                    text = {node.text for node in svg.iter("{http://www.w3.org/2000/svg}text")}
                    self.assertTrue(set(relations) <= text, text)
                    self.assertFalse(list(svg.iter("{http://www.w3.org/2000/svg}script")))
        for kwargs in ({"node_labels": {"a": "x"}}, {"node_labels": {**names, "c": ""}},
                       {"edge_labels": ["missing"]}, {"edge_labels": [1] * len(edges)}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                graph_figure(nodes, edges, **kwargs)

    def test_actual_onto_graph_can_be_sliced_and_drawn_without_reinterpretation(self):
        import importlib.util
        import os
        from pathlib import Path
        import xml.etree.ElementTree as ET
        value = os.environ.get("DRAGOWING_ONTO_ROOT")
        if not value:
            self.skipTest("explicit pinned ONTO test source not staged")
        root = Path(value)
        def staged_module(name):
            path = root / f"{name}.py"
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertEqual(Path(module.__file__).resolve(), path.resolve())
            return module

        kg = staged_module("knowledgegraph")
        algorithms = staged_module("graph_algorithms")
        graph = kg.build_graph(
            [{"id": "a", "name": "申込"}, {"id": "b", "name": "審査"},
             {"id": "c", "name": "差戻し"}, {"id": "d", "name": "無関係"}],
            [{"source": "a", "target": "b", "relation": "precedes"},
             {"source": "b", "target": "c", "relation": "returns"},
             {"source": "c", "target": "a", "relation": "retry"}])
        selected = kg.slice_graph(graph, "a", depth=2)
        self.assertTrue(algorithms.relation_cycles(selected["edges"]))
        nodes = [n["id"] for n in selected["nodes"]]
        edges = [(e["source"], e["target"]) for e in selected["edges"]]
        relations = [e["relation"] for e in selected["edges"]]
        names = {n["id"]: n["name"] for n in selected["nodes"]}
        spec = graph_figure(nodes, edges, node_labels=names, edge_labels=relations,
                            directed=True, spine=["a"])
        self.assertEqual(spec["data"][2]["text"], relations)
        # 🫥 labelled edges: thick and light by default (2D: the hue at a real alpha .45, edge_outline "auto")
        self.assertEqual([spec["data"][0]["meta"].pop(k) for k in ("hue", "pale", "framed")], ["#7794a0", .45, False])
        plain = graph_figure(nodes, edges, directed=True, spine=["a"])["data"][0]
        self.assertEqual(spec["data"][0].pop("opacity"), .45)
        self.assertEqual((spec["data"][0]["line"].pop("width"), plain["line"].pop("width")), (3, 2))
        self.assertEqual(spec["data"][0], plain)
        svg = ET.fromstring(figure_svg(spec))
        labels = {node.text for node in svg.iter("{http://www.w3.org/2000/svg}text")}
        self.assertTrue(set(relations) <= labels)
        self.assertNotIn("無関係", labels)

    @staticmethod
    def paths(trace, dims):
        result, path = [], []
        for point in zip(*(trace[k] for k in "xyz"[:dims])):
            if point[0] is None:
                assert all(v is None for v in point)
                result.append(path)
                path = []
            else:
                path.append(point)
        assert not path
        return result

    def test_parallel_reciprocal_and_self_loop_paths(self):
        import json
        import math
        import xml.etree.ElementTree as ET
        nodes = ["a", "b", "c", "island"]
        edges = [("a", "b"), ("a", "b"), ("b", "a"), ("a", "a"),
                 ("a", "a"), ("b", "c"), ("c", "c")]
        relations = ["requires", "notifies", "refutes", "retry", "audit", "next", "<loop>"]
        for dims in (2, 3):
            positions = {n: p[:dims] for n, p in zip(nodes,
                         [(0., 0., 0.), (4., 0., 2.), (4., 3., 1.), (8., 3., 0.)])}
            for directed in (False, True):
                with self.subTest(dims=dims, directed=directed):
                    kwargs = dict(dims=dims, positions=positions, directed=directed,
                                  edge_labels=relations, node_labels={n: n for n in nodes})
                    spec = graph_figure(nodes, iter(edges), **kwargs)
                    self.assertEqual(spec, graph_figure(nodes, edges, **kwargs))
                    self.assertEqual(json.loads(json.dumps(spec, allow_nan=False)), spec)
                    *_outline, lines, marks, labels = spec["data"]
                    self.assertEqual(lines["meta"]["edges"], [list(e) for e in edges])
                    self.assertEqual(marks["ids"], nodes)
                    self.assertEqual(list(zip(*(marks[k] for k in "xyz"[:dims]))),
                                     list(positions.values()))
                    paths = self.paths(lines, dims)
                    self.assertEqual(len(paths), len(edges) * (2 if directed else 1))
                    routes = paths[::2] if directed else paths
                    for edge_index, (path, (a, b)) in enumerate(zip(routes, edges)):
                        self.assertEqual((path[0], path[-1]), (positions[a], positions[b]))
                        self.assertTrue(all(math.isfinite(v) for p in path for v in p))
                        if a == b:
                            self.assertGreater(len(set(path)), 3)
                            label = tuple(labels[k][edge_index] for k in "xyz"[:dims])
                            # 🏷️ on its loop, or (2D, nudged off something it covered) nearest its own loop
                            self.assertTrue(label in path or dims == 2 and min(
                                range(len(routes)), key=lambda j: min(math.dist(label, q) for q in routes[j]))
                                == edge_index, (label, edge_index))
                            if label in path:   # a nudged label keeps clear of the node names by itself
                                self.assertGreater(abs(label[1] - positions[a][1]),
                                                   (max(p[1] for p in path) - min(p[1] for p in path)) / 4)
                    self.assertNotEqual(routes[0], routes[1])
                    self.assertNotEqual(routes[0], list(reversed(routes[2])))
                    self.assertNotEqual(routes[1], list(reversed(routes[2])))
                    self.assertNotEqual(routes[3], routes[4])
                    self.assertEqual(routes[5], [positions["b"], positions["c"]])
                    self.assertEqual(len(set(zip(*(labels[k] for k in "xyz"[:dims])))), len(edges))
                    self.assertEqual(labels["text"], relations[:-1] + ["&lt;loop&gt;"])
                    if directed:
                        for route, arrow in zip(routes, paths[1::2]):
                            self.assertEqual(len(arrow), 3)
                            self.assertGreater(len(set(arrow)), 2)
                            base = [(x+y)/2 for x,y in zip(arrow[0], arrow[2])]
                            delta = [x-y for x,y in zip(arrow[1], base)]
                            # Closest sampled route point: arrow must point
                            # in the direction of the local ordered tangent.
                            j = min(range(1, len(route)), key=lambda k:
                                    math.dist(route[k], arrow[1]))
                            tangent = [x-y for x,y in zip(route[j], route[j-1])]
                            self.assertGreater(sum(a*b for a,b in zip(delta,tangent)), 0)
                    if dims == 2:
                        svg = ET.fromstring(figure_svg(spec))
                        drawn = [p.get("d") for p in svg.iter("{http://www.w3.org/2000/svg}path")
                                 if p.get("stroke") == "#7794a0"]   # 🪟 the hue, under the trace's opacity
                        self.assertEqual(len(drawn), len(paths))
                        self.assertEqual([p.count(" L") for p in drawn],
                                         [len(p)-1 for p in paths])
                        self.assertEqual(len(set(drawn)), len(drawn))

    def test_explicit_colors_group_routes_without_changing_geometry_or_identity(self):
        import xml.etree.ElementTree as ET
        nodes = ["a", "b", "c"]
        edges = [("a", "b"), ("a", "b"), ("b", "a"), ("b", "b"), ("b", "c")]
        edge_colors = ["#64748b", "#16a34a", "#64748b", "#16a34a", "#16a34a"]
        node_colors = ["#64748b", "#64748b", "#16a34a"]
        for dims in (2, 3):
            for directed in (False, True):
                kwargs = dict(dims=dims, directed=directed, edge_labels=["r"] * len(edges),
                              values=[2, 3, 4], node_labels={n: n for n in nodes})
                plain = graph_figure(nodes, edges, **kwargs)
                spec = graph_figure(nodes, iter(edges), node_colors=node_colors,
                                    edge_colors=edge_colors, **kwargs)
                routes = self.paths(plain["data"][0], dims)
                n = 2 if directed else 1
                seen = []
                drawn = [t for t in spec["data"] if t.get("meta", {}).get("role") != "outline"]
                plain = [t for t in plain["data"] if t.get("meta", {}).get("role") != "outline"]
                for trace in drawn[:2]:
                    indices = trace["meta"]["edge_indices"]
                    self.assertEqual(trace["meta"]["edges"], [list(edges[i]) for i in indices])
                    self.assertEqual(self.paths(trace, dims),
                                     [path for i in indices for path in routes[n*i:n*i+n]])
                    self.assertTrue(all(edge_colors[i] == trace["meta"].get("hue", trace["line"]["color"])
                                        for i in indices))
                    seen.extend(indices)
                self.assertCountEqual(seen, range(len(edges)))
                self.assertEqual(drawn[2]["ids"], nodes)
                self.assertEqual(drawn[2]["marker"]["color"], node_colors)
                self.assertEqual(drawn[2]["customdata"], plain[1]["customdata"])
                self.assertEqual(drawn[3], plain[2])
                if dims == 2:
                    # 🪟 each colour group its hue at a real alpha (edge_outline "auto"; 3 px lines are no ribbons)
                    svg = ET.fromstring(figure_svg(spec))
                    strokes = [p.get("stroke") for p in svg.iter("{http://www.w3.org/2000/svg}path")]
                    self.assertEqual([g.get("opacity") for g in svg.iter("{http://www.w3.org/2000/svg}g")
                                      if g.get("opacity")], ["0.45"] * 2)
                    for color, count in (("#64748b", 2), ("#16a34a", 3)):
                        self.assertEqual(strokes.count(color), count * n)
                        self.assertEqual(strokes.count(_mix(color, "#000000", .8)), 0)
        for kwargs in ({"node_colors": ["#64748b"]},
                       {"edge_colors": ["#64748b"] * 4},
                       {"edge_colors": ["url(evil)"] * len(edges)},
                       {"node_colors": [None] * len(nodes)}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                graph_figure(nodes, edges, **kwargs)

    def test_same_direction_parallel_edges_without_reciprocal(self):
        for dims in (2, 3):
            positions = {"a": (0.,) * dims, "b": (2.,) * dims}
            for count in (2, 3):
                with self.subTest(dims=dims, count=count):
                    edges = [("a", "b")] * count
                    spec = graph_figure(positions, edges, dims=dims, positions=positions,
                                        edge_labels=["same relation"] * count)
                    edge = [t for t in spec["data"] if t["name"] == "辺"][0]
                    routes = self.paths(edge, dims)
                    self.assertEqual(len(routes), count)
                    self.assertEqual(len({tuple(path) for path in routes}), count)
                    self.assertTrue(all((p[0], p[-1]) == (positions["a"], positions["b"])
                                        for p in routes))
                    self.assertEqual(edge["meta"]["edges"], [["a", "b"]] * count)

    def test_single_node_loop_and_coincident_positions(self):
        for dims in (2, 3):
            for nodes, edges in ((["a"], [("a", "a")]),
                                 (["a", "b"], [("a", "b"), ("b", "a"), ("a", "a")])):
                with self.subTest(dims=dims, nodes=nodes):
                    positions = {n: (0.,) * dims for n in nodes}
                    spec = graph_figure(nodes, edges, dims=dims, positions=positions,
                                        directed=True)
                    routes = self.paths(spec["data"][0], dims)[::2]
                    self.assertEqual(len({tuple(p) for p in routes}), len(edges))
                    self.assertTrue(all(len(set(p)) > 3 for p in routes))
                    self.assertEqual(spec["data"][1]["ids"], nodes)

    def test_many_to_many_role_aliases_keep_observed_memberships(self):
        # A compact three-lane consumer fixture, not a claim about live
        # Portfolio observations. The same repo has separate display roles.
        nodes = ["source:r", "source:s", "topic:x", "topic:y",
                 "target:r", "target:t"]
        positions = dict(zip(nodes, [(-1., .75), (-1., .25), (0., .75),
                                     (0., .25), (1., .75), (1., .25)]))
        names = {node: node.split(":")[1] for node in nodes}
        edges = [("source:r", "topic:x"), ("source:r", "topic:x"),
                 ("source:r", "topic:y"), ("source:s", "topic:y"),
                 ("target:r", "topic:x"), ("target:t", "topic:x"),
                 ("target:t", "topic:y")]
        spec = graph_figure(nodes, iter(edges), positions=positions,
                            node_labels=names)
        lines, marks = spec["data"]
        routes = self.paths(lines, 2)
        self.assertEqual(lines["meta"]["edges"], [list(edge) for edge in edges])
        self.assertEqual(marks["ids"], nodes)
        self.assertEqual(marks["text"][0], marks["text"][4])
        self.assertEqual(list(zip(marks["x"], marks["y"])),
                         list(positions.values()))
        self.assertEqual([(p[0], p[-1]) for p in routes],
                         [(positions[a], positions[b]) for a, b in edges])
        self.assertNotEqual(routes[0], routes[1])
        self.assertTrue(all(a.startswith(("source:", "target:"))
                            and b.startswith("topic:") for a, b in edges))
        self.assertEqual(len(routes), len(edges))

    def test_empty_or_invalid_axes_are_rejected(self):
        for spine in ([], ["missing"], ["root1", "root1"]):
            with self.subTest(spine=spine), self.assertRaises(ValueError):
                graph_figure(self.nodes, self.edges, spine=spine)
        with self.assertRaises(ValueError):
            graph_figure(self.nodes, self.edges, labels="spine")
        # 📣 a refusal names every accepted value
        with self.assertRaisesRegex(ValueError, "all, none, spine .* center"):
            graph_figure(self.nodes, self.edges, labels="some")
        with self.assertRaisesRegex(ValueError, "auto, none, weak, medium or strong"):
            graph_figure(self.nodes, self.edges, text_halo="heavy")
        with self.assertRaises(ValueError):
            graph_figure(self.nodes, self.edges, spine=self.spine, positions={})
        with self.assertRaises(ValueError):
            graph_spine_positions(self.nodes, [("root1", "missing")], self.spine)

    def test_large_branching_input_and_no_fabricated_links(self):
        nodes = ["axis-a", "axis-b"] + [f"branch-{i:04d}" for i in range(1000)]
        edges = [("axis-a", n) for n in nodes[2:502]] + [
            ("axis-b", n) for n in nodes[502:]]
        spec = graph_figure(nodes, edges, spine=nodes[:2], labels="spine")
        self.assertEqual(spec["data"][0]["x"].count(None), len(edges))
        self.assertEqual(len(spec["data"][1]["hovertext"]), len(nodes))


if __name__ == "__main__":
    unittest.main()
