"""Unit tests for triglib.octagonal_dome (github.io #1118, Aoi layer)."""

import math
import unittest

from triglib import (
    double_shell_section,
    regular_polygon_geometry,
    spherical_meridian_point,
    thrust_line_section_check,
)


class RegularPolygonTests(unittest.TestCase):
    def test_octagon_exact_ratios(self) -> None:
        g = regular_polygon_geometry(sides=8, circumradius=2.0)
        self.assertAlmostEqual(g["apothem_ratio"], math.cos(math.pi / 8), places=12)
        self.assertAlmostEqual(g["side_length"], 4.0 * math.sin(math.pi / 8), places=12)
        # Octagon area from circumradius: 2*sqrt(2)*R^2.
        self.assertAlmostEqual(g["area"], 2.0 * math.sqrt(2.0) * 4.0, places=12)
        self.assertAlmostEqual(g["interior_angle_rad"], 3.0 * math.pi / 4.0, places=12)
        self.assertEqual(len(g["vertices"]), 8)
        for v in g["vertices"]:
            self.assertAlmostEqual(math.hypot(v["x"], v["y"]), 2.0, places=12)

    def test_large_n_approaches_circle(self) -> None:
        g = regular_polygon_geometry(sides=360, circumradius=1.0)
        self.assertAlmostEqual(g["area"], math.pi, delta=2e-4)
        self.assertAlmostEqual(g["apothem_ratio"], 1.0, delta=1e-4)

    def test_rotation_shifts_vertices_only(self) -> None:
        a = regular_polygon_geometry(sides=8, circumradius=1.0)
        b = regular_polygon_geometry(sides=8, circumradius=1.0, rotation_rad=math.pi / 8)
        self.assertAlmostEqual(a["area"], b["area"], places=12)
        self.assertAlmostEqual(b["vertices"][0]["x"], math.cos(math.pi / 8), places=12)


class MeridianTests(unittest.TestCase):
    def test_crown_and_equator(self) -> None:
        crown = spherical_meridian_point(radius=3.0, phi_rad=0.0)
        self.assertEqual((crown["x"], crown["y"]), (0.0, 3.0))
        self.assertEqual(crown["tangent"], {"x": 1.0, "y": 0.0})
        eq = spherical_meridian_point(radius=3.0, phi_rad=math.pi / 2)
        self.assertAlmostEqual(eq["x"], 3.0, places=12)
        self.assertAlmostEqual(eq["y"], 0.0, places=12)
        self.assertAlmostEqual(eq["curvature"], 1.0 / 3.0, places=12)

    def test_tangent_normal_orthonormal(self) -> None:
        p = spherical_meridian_point(radius=5.0, phi_rad=0.9)
        t, n = p["tangent"], p["normal"]
        self.assertAlmostEqual(t["x"] * n["x"] + t["y"] * n["y"], 0.0, places=12)
        self.assertAlmostEqual(math.hypot(t["x"], t["y"]), 1.0, places=12)
        self.assertAlmostEqual(math.hypot(p["x"], p["y"]), 5.0, places=12)


class DoubleShellTests(unittest.TestCase):
    def test_rib_and_apothem_gaps_differ_by_cosine(self) -> None:
        s = double_shell_section(sides=8, outer_circumradius=10.0, shell_thickness=0.8)
        self.assertAlmostEqual(s["rib_gap"], 0.8, places=12)
        self.assertAlmostEqual(s["apothem_gap"], 0.8 * math.cos(math.pi / 8), places=12)
        self.assertGreater(s["annulus_area"], 0.0)
        self.assertAlmostEqual(
            s["annulus_area"], s["outer"]["area"] - s["inner"]["area"], places=12
        )


class ThrustLineTests(unittest.TestCase):
    def test_regimes_and_boundaries(self) -> None:
        self.assertEqual(
            thrust_line_section_check(eccentricity=0.0, thickness=0.6)["regime"],
            "middle_third",
        )
        kern_edge = thrust_line_section_check(eccentricity=1.0, thickness=6.0)
        self.assertTrue(kern_edge["within_middle_third"])
        self.assertAlmostEqual(kern_edge["eccentricity_ratio"], 1.0 / 3.0, places=12)
        edge = thrust_line_section_check(eccentricity=-0.3, thickness=0.6)
        self.assertTrue(edge["within_section"])
        self.assertFalse(edge["within_middle_third"])
        out = thrust_line_section_check(eccentricity=0.31, thickness=0.6)
        self.assertEqual(out["regime"], "outside_section")
        self.assertLess(out["margin_to_edge"], 0.0)


class InvalidInputTests(unittest.TestCase):
    def test_invalid(self) -> None:
        for call in (
            lambda: regular_polygon_geometry(sides=2),
            lambda: regular_polygon_geometry(sides=8, circumradius=0.0),
            lambda: spherical_meridian_point(phi_rad=math.pi),
            lambda: spherical_meridian_point(phi_rad=-0.1),
            lambda: double_shell_section(outer_circumradius=1.0, shell_thickness=2.0),
            lambda: double_shell_section(
                outer_circumradius=1.0, shell_thickness=0.1, inner_circumradius=1.0
            ),
            lambda: thrust_line_section_check(eccentricity=0.0, thickness=0.0),
        ):
            with self.assertRaises(ValueError):
                call()


if __name__ == "__main__":
    unittest.main()
