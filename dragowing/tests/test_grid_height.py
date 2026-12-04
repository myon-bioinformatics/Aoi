"""Project the same matrix in 3D without a second rendering engine."""
import copy
import json
import unittest

from dragowing import figure_fence_html, figure_fence_spec, figure_markdown, grid_height_figure


class GridHeightTests(unittest.TestCase):
    def test_coordinates_order_and_edges(self):
        rows = [[0, -2, 1], [3, 0, 0.5]]
        before = copy.deepcopy(rows)
        spec = grid_height_figure(rows, connect=True)
        line, markers = spec["data"]
        self.assertEqual(markers["ids"], ["0:0", "0:1", "0:2", "1:0", "1:1", "1:2"])
        self.assertEqual(markers["x"], [0, 1, 2, 0, 1, 2])
        self.assertEqual(markers["y"], [0, 0, 0, 1, 1, 1])
        self.assertEqual(markers["z"], [0, -2, 1, 3, 0, 0.5])
        self.assertEqual(markers["customdata"], markers["z"])
        self.assertEqual(line["meta"]["edges"], [
            ["0:0", "0:1"], ["0:1", "0:2"], ["0:0", "1:0"],
            ["1:0", "1:1"], ["0:1", "1:1"], ["1:1", "1:2"], ["0:2", "1:2"]])
        self.assertEqual(rows, before)
        self.assertEqual(grid_height_figure(rows)["data"][0]["meta"]["edges"], [])
        self.assertEqual(spec["layout"]["scene"]["yaxis"]["autorange"], "reversed")
        json.dumps(spec, allow_nan=False)

    def test_existing_fence_and_3d_host(self):
        args = {"matrix": [[0, 1], [2, 3]], "connect": True}
        body = "\n".join(figure_markdown("grid-height", **args).splitlines()[1:-1])
        self.assertEqual(figure_fence_spec(body), grid_height_figure(**args))
        with self.assertRaisesRegex(ValueError, "3D"):
            figure_fence_html(body)

    def test_invalid_values_and_shape(self):
        for matrix in ([], [[]], [[1], [2, 3]], [[True]], [[None]], [[float("inf")]],
                       [[2**53]], [[0]*65], [[-1e308, 1e308]]):
            with self.subTest(matrix=str(matrix)), self.assertRaises(ValueError):
                grid_height_figure(matrix)
        with self.assertRaises(ValueError):
            grid_height_figure([[0]], connect=1)


if __name__ == "__main__":
    unittest.main()
