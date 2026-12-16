"""Static brain / neuron-style hull layout for concept graphs (no animation)."""
import json
import math
import unittest

from dragowing import (
    figure_fence_spec,
    figure_fence_text,
    figure_markdown,
    figure_svg,
    graph_brain_positions,
    graph_brain_shell,
    graph_figure,
)


class GraphBrainLayoutTests(unittest.TestCase):
    def test_brain_positions_are_deterministic_two_lobe_and_fence_friendly(self):
        nodes = [f"c{i}" for i in range(12)]
        edges = [("c0", "c1"), ("c1", "c2"), ("c3", "c4")]
        left = graph_brain_positions(nodes, dims=3)
        right = graph_brain_positions(nodes, dims=3)
        self.assertEqual(left, right)
        self.assertEqual(list(left), nodes)
        xs = [left[n][0] for n in nodes]
        self.assertTrue(any(x < 0 for x in xs) and any(x > 0 for x in xs))
        self.assertTrue(min(abs(x) for x in xs) >= .28)
        for point in left.values():
            self.assertEqual(len(point), 3)
            self.assertTrue(all(math.isfinite(c) for c in point))

        args = dict(nodes=nodes, edges=edges, dims=3, layout="brain", shell=48, labels="none")
        spec = graph_figure(**args)
        shell, lines, marks = spec["data"]
        self.assertEqual(shell["name"], "殻")
        self.assertEqual(len(shell["x"]), 48)
        self.assertNotIn("ids", shell)
        self.assertEqual(marks["ids"], nodes)
        self.assertEqual(lines["meta"]["edges"], [list(e) for e in edges])
        self.assertEqual(spec["layout"]["meta"]["layout"], "brain")
        self.assertEqual(spec["layout"]["meta"]["shell"], 48)
        self.assertEqual(marks["type"], "scatter3d")
        json.dumps(spec, allow_nan=False)

        fence = figure_markdown("graph", **args)
        body = "\n".join(fence.splitlines()[1:-1])
        self.assertEqual(figure_fence_spec(body), spec)
        text = figure_fence_text(body)
        self.assertIn("配置: 脳シルエット（静止）", text)
        self.assertIn("殻: 48 点（表示のみ）", text)

    def test_2d_brain_embeds_as_svg_and_shell_stays_non_topological(self):
        nodes = ["plan", "guard", "memory", "render"]
        edges = [("plan", "guard"), ("guard", "memory"), ("memory", "render")]
        shell = graph_brain_shell(count=32, dims=2)
        self.assertEqual(len(shell), 32)
        self.assertEqual(len(shell[0]), 2)
        spec = graph_figure(nodes, edges, dims=2, layout="brain", shell=shell,
                            node_labels={n: n.upper() for n in nodes})
        self.assertEqual(spec["data"][0]["name"], "殻")
        self.assertEqual(spec["data"][-1]["ids"], nodes)
        self.assertTrue(figure_svg(spec).startswith(b"<svg"))
        # Explicit shell coordinates round-trip through the fence without
        # becoming nodes or edges.
        args = dict(nodes=nodes, edges=edges, dims=2, layout="brain",
                    shell=[list(p) for p in shell])
        body = "\n".join(figure_markdown("graph", **args).splitlines()[1:-1])
        again = figure_fence_spec(body)
        self.assertEqual(again["layout"]["meta"]["shell"], 32)
        self.assertEqual(again["data"][-1]["ids"], nodes)
        self.assertEqual(len(again["data"][0]["x"]), 32)

    def test_brain_layout_rejects_conflicts_and_invalid_shell(self):
        nodes = ["a", "b"]
        edges = [("a", "b")]
        for bad in (
            {"layout": "sphere"},
            {"layout": "brain", "center": "a"},
            {"layout": "brain", "spine": ["a"]},
            {"layout": "brain", "positions": {"a": (0, 0), "b": (1, 0)}},
            {"shell": 0},
            {"shell": 2049},
            {"shell": True},
            {"shell": []},
            {"shell": [[0, 1, 2]]},
            {"dims": 3, "shell": [[0, 1]]},
            {"dims": 3, "shell": [[0, 1, float("nan")]]},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                graph_figure(nodes, edges, **({"dims": 2} | bad))
        with self.assertRaises(ValueError):
            graph_brain_positions([], dims=3)
        with self.assertRaises(ValueError):
            graph_brain_shell(count=0, dims=3)


if __name__ == "__main__":
    unittest.main()
