"""Axis/branch geometry without changing graph topology or source semantics."""
import unittest
from dragowing import graph_figure, graph_spine_positions, figure_svg


class SpineLayoutTests(unittest.TestCase):
    def setUp(self):
        self.nodes = ["root1", "root2", "left", "right", "leaf", "cross", "<island>"]
        self.edges = [("root1", "left"), ("root1", "right"), ("left", "leaf"),
                      ("right", "root1"), ("leaf", "right"), ("root2", "cross"),
                      ("root1", "cross")]
        self.spine = ["root1", "root2"]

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
            for k, axis in enumerate("xyz"[:dims]):
                expected = [v for a, b in self.edges for v in (points[a][k], points[b][k], None)]
                self.assertEqual(lines[axis], expected)
            self.assertEqual(markers["text"], ["root1", "root2", "", "", "", "", ""])
            self.assertEqual(markers["hovertext"][-1], "&lt;island&gt;")
            directed = graph_figure(self.nodes, self.edges, dims=dims,
                                    spine=self.spine, directed=True)["data"][0]
            self.assertEqual(directed["x"].count(None), 2 * len(self.edges))
        flat = graph_figure(self.nodes, self.edges, spine=self.spine, labels="spine")
        self.assertTrue(figure_svg(flat).startswith(b"<svg"))

    def test_empty_or_invalid_axes_are_rejected(self):
        for spine in ([], ["missing"], ["root1", "root1"]):
            with self.subTest(spine=spine), self.assertRaises(ValueError):
                graph_figure(self.nodes, self.edges, spine=spine)
        with self.assertRaises(ValueError):
            graph_figure(self.nodes, self.edges, labels="spine")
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
