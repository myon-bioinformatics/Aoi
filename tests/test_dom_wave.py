"""Unit tests for probelib.dom_wave."""

from __future__ import annotations

import unittest

from probelib.dom_wave import dom_depth_wave


class DomWaveTests(unittest.TestCase):
    def test_dom_depth_wave_captures_offscreen_and_collapsed_nodes(self) -> None:
        base_html = "<html><body><main><button>A</button></main></body></html>"
        expanded_html = (
            "<html><body><main><button>A</button>"
            "<details><summary>More</summary><ul><li>1</li><li>2</li></ul></details>"
            "</main></body></html>"
        )
        w0 = dom_depth_wave(base_html, max_depth=8)
        w1 = dom_depth_wave(expanded_html, max_depth=8)
        self.assertGreater(int(w1["total_elements"]), int(w0["total_elements"]))
        self.assertGreater(int(w1["observed_max_depth"]), int(w0["observed_max_depth"]))
        self.assertEqual(len(list(w1["normalized"])), 8)
        self.assertAlmostEqual(sum(list(w1["normalized"])), 1.0, places=6)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            dom_depth_wave(123)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            dom_depth_wave("<div></div>", max_depth=0)
        with self.assertRaises(ValueError):
            dom_depth_wave("<div></div>", max_depth=True)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
