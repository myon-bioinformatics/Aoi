"""Unit tests for triglib.steiner_curvature (stdlib only)."""

from __future__ import annotations

import math
import unittest

from triglib import (
    convex_body_measures,
    gauss_bonnet_total_curvature,
    polyhedron_gauss_bonnet,
    polyhedron_total_mean_curvature,
    steiner_2d,
    steiner_3d,
    surface_curvature,
    volume_derivative_by_parameter,
)


class SurfaceCurvatureTests(unittest.TestCase):
    def test_canonical_surface_types(self) -> None:
        sphere = surface_curvature(r1=2.0, r2=2.0)
        self.assertEqual(sphere["classification"], "elliptic")
        self.assertAlmostEqual(sphere["mean_curvature"], 0.5, places=12)
        self.assertAlmostEqual(sphere["twice_mean_curvature"], 1.0, places=12)
        self.assertAlmostEqual(sphere["gaussian_curvature"], 0.25, places=12)
        self.assertFalse(sphere["is_minimal"])

        cyl = surface_curvature(r1=4.0, r2=math.inf)
        self.assertEqual(cyl["classification"], "parabolic")
        self.assertEqual(cyl["kappa_2"], 0.0)
        self.assertAlmostEqual(cyl["mean_curvature"], 0.125, places=12)
        self.assertEqual(cyl["gaussian_curvature"], 0.0)
        self.assertFalse(cyl["is_minimal"])

        plane = surface_curvature(r1=math.inf, r2=-math.inf)
        self.assertEqual(plane["classification"], "planar")
        self.assertEqual(plane["mean_curvature"], 0.0)
        self.assertEqual(plane["gaussian_curvature"], 0.0)
        self.assertTrue(plane["is_minimal"])

        catenoid = surface_curvature(r1=3.0, r2=-3.0)
        self.assertEqual(catenoid["classification"], "hyperbolic")
        self.assertEqual(catenoid["mean_curvature"], 0.0)
        self.assertAlmostEqual(catenoid["gaussian_curvature"], -1.0 / 9.0, places=12)
        self.assertTrue(catenoid["is_minimal"])

    def test_curvature_and_radius_equivalence(self) -> None:
        by_k = surface_curvature(k1=0.25, k2=-0.5)
        by_r = surface_curvature(r1=4.0, r2=-2.0)
        self.assertEqual(by_k, by_r)

    def test_invalid_inputs_rejected(self) -> None:
        for kwargs in (
            {},
            {"k1": 1.0},
            {"r2": 1.0},
            {"k1": 1.0, "k2": 1.0, "r1": 1.0, "r2": 1.0},
            {"r1": 0.0, "r2": 1.0},
            {"r1": math.nan, "r2": 1.0},
            {"k1": math.inf, "k2": 0.0},
            {"k1": True, "k2": 0.0},
            {"r1": False, "r2": 1.0},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                surface_curvature(**kwargs)


class GaussBonnetTests(unittest.TestCase):
    def test_closed_orientable_surfaces(self) -> None:
        sphere = gauss_bonnet_total_curvature(genus=0)
        self.assertEqual(sphere["euler_characteristic"], 2)
        self.assertEqual(sphere["genus"], 0)
        self.assertAlmostEqual(sphere["total_gaussian_curvature"], 4.0 * math.pi, places=12)
        self.assertAlmostEqual(sphere["steiner_third_derivative"], 8.0 * math.pi, places=12)

        torus = gauss_bonnet_total_curvature(genus=1)
        self.assertEqual(torus["euler_characteristic"], 0)
        self.assertEqual(torus["total_gaussian_curvature"], 0.0)
        self.assertEqual(torus["steiner_third_derivative"], 0.0)

        double_torus = gauss_bonnet_total_curvature(euler_characteristic=-2)
        self.assertEqual(double_torus["genus"], 2)
        self.assertAlmostEqual(double_torus["total_gaussian_curvature"], -4.0 * math.pi, places=12)

        projective = gauss_bonnet_total_curvature(euler_characteristic=1)
        self.assertIsNone(projective["genus"])
        self.assertAlmostEqual(projective["total_gaussian_curvature"], 2.0 * math.pi, places=12)

    def test_polyhedron_angular_defects(self) -> None:
        cube = polyhedron_gauss_bonnet([1.5 * math.pi] * 8)
        self.assertEqual(cube["vertex_count"], 8)
        self.assertAlmostEqual(cube["total_angular_defect"], 4.0 * math.pi, places=12)
        self.assertEqual(cube["nearest_euler_characteristic"], 2)
        self.assertTrue(cube["is_convex_vertices"])

        tetra = polyhedron_gauss_bonnet([math.pi] * 4)
        self.assertAlmostEqual(tetra["total_angular_defect"], 4.0 * math.pi, places=12)
        self.assertEqual(tetra["nearest_euler_characteristic"], 2)
        self.assertTrue(tetra["is_convex_vertices"])

    def test_invalid_inputs_rejected(self) -> None:
        for kwargs in (
            {},
            {"genus": 0, "euler_characteristic": 2},
            {"genus": -1},
            {"genus": True},
            {"euler_characteristic": 2.0},
            {"euler_characteristic": False},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                gauss_bonnet_total_curvature(**kwargs)

        for bad in ([], [0.0], [-1.0], [math.nan], [True], "123"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                polyhedron_gauss_bonnet(bad)  # type: ignore[arg-type]


class PolyhedronAndConvexBodyTests(unittest.TestCase):
    def test_cube_and_tetrahedron_match_dihedral_edges(self) -> None:
        a = 2.5
        cube_edges = polyhedron_total_mean_curvature([(a, 0.5 * math.pi)] * 12)
        cube_body = convex_body_measures("cube", side=a)
        self.assertAlmostEqual(cube_edges["total_mean_curvature"], 3.0 * math.pi * a, places=12)
        self.assertAlmostEqual(cube_edges["area_first_variation"], 6.0 * math.pi * a, places=12)
        self.assertAlmostEqual(cube_edges["total_mean_curvature"], cube_body["total_mean_curvature"], places=12)
        self.assertAlmostEqual(cube_edges["mean_width"], 1.5 * a, places=12)

        dihedral = math.acos(-1.0 / 3.0)
        tetra_edges = polyhedron_total_mean_curvature(
            [{"length": a, "exterior_dihedral_rad": dihedral}] * 6
        )
        tetra_body = convex_body_measures("regular_tetrahedron", side=a)
        self.assertAlmostEqual(tetra_edges["total_mean_curvature"], tetra_body["total_mean_curvature"], places=12)

    def test_box_cylinder_and_capsule_limits(self) -> None:
        box = convex_body_measures("box", a=2.0, b=3.0, c=4.0)
        self.assertAlmostEqual(box["volume"], 24.0, places=12)
        self.assertAlmostEqual(box["surface_area"], 52.0, places=12)
        self.assertAlmostEqual(box["total_mean_curvature"], 9.0 * math.pi, places=12)

        cube_as_box = convex_body_measures("box", a=2.0, b=2.0, c=2.0)
        cube = convex_body_measures("cube", side=2.0)
        self.assertAlmostEqual(cube_as_box["total_mean_curvature"], cube["total_mean_curvature"], places=12)

        capsule_zero = convex_body_measures("capsule", radius=3.0, height=0.0)
        sphere = convex_body_measures("sphere", radius=3.0)
        for key in ("volume", "surface_area", "total_mean_curvature", "mean_width"):
            self.assertAlmostEqual(capsule_zero[key], sphere[key], places=12)

        # Capsule of radius r, height h equals segment (0, 0, pi*h) offset by r.
        seg_offset = steiner_3d(volume=0.0, surface_area=0.0, total_mean_curvature=math.pi * 5.0, offset=2.0)
        capsule = convex_body_measures("capsule", radius=2.0, height=5.0)
        self.assertAlmostEqual(seg_offset["volume"], capsule["volume"], places=12)
        self.assertAlmostEqual(seg_offset["surface_area"], capsule["surface_area"], places=12)
        self.assertAlmostEqual(seg_offset["total_mean_curvature"], capsule["total_mean_curvature"], places=12)

        # Cylinder flat-disk limit h -> 0 gives M = pi^2 * r (half-perimeter of disk * pi/2 * 2).
        cyl = convex_body_measures("cylinder", radius=2.0, height=1e-12)
        self.assertAlmostEqual(cyl["total_mean_curvature"], math.pi**2 * 2.0, places=9)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            polyhedron_total_mean_curvature([])
        with self.assertRaises(ValueError):
            polyhedron_total_mean_curvature([(1.0, math.pi + 0.01)])
        with self.assertRaises(ValueError):
            polyhedron_total_mean_curvature([{"length": 1.0}])
        with self.assertRaises(ValueError):
            convex_body_measures("pyramid", side=1.0)
        with self.assertRaises(ValueError):
            convex_body_measures("sphere", radius=0.0)
        with self.assertRaises(ValueError):
            convex_body_measures("cube", side=1.0, extra=2.0)
        with self.assertRaises(ValueError):
            convex_body_measures("cylinder", radius=1.0, height=0.0)


class SteinerTests(unittest.TestCase):
    def test_sphere_parallel_offset_and_caller_earth_rope_example(self) -> None:
        r, rho = 3.0, 0.7
        s0 = convex_body_measures("sphere", radius=r)
        s1 = convex_body_measures("sphere", radius=r + rho)
        out = steiner_3d(
            volume=s0["volume"],
            surface_area=s0["surface_area"],
            total_mean_curvature=s0["total_mean_curvature"],
            offset=rho,
        )
        self.assertAlmostEqual(out["volume"], s1["volume"], places=11)
        self.assertAlmostEqual(out["surface_area"], s1["surface_area"], places=11)
        self.assertAlmostEqual(out["total_mean_curvature"], s1["total_mean_curvature"], places=11)
        d = out["derivatives_at_zero"]
        self.assertAlmostEqual(d["d0_volume"], (4.0 / 3.0) * math.pi * r**3, places=12)
        self.assertAlmostEqual(d["d1_surface_area"], 4.0 * math.pi * r**2, places=12)
        self.assertAlmostEqual(d["d2_twice_mean_curvature"], 8.0 * math.pi * r, places=12)
        self.assertAlmostEqual(d["d3_twice_gauss_bonnet"], 8.0 * math.pi, places=12)

        # Caller-supplied Earth-scale rope/blanket check (no constant baked into triglib).
        earth_r = 6_371_000.0
        rope = steiner_2d(area=math.pi * earth_r**2, perimeter=2.0 * math.pi * earth_r, offset=1.0)
        self.assertAlmostEqual(rope["delta_perimeter"], 2.0 * math.pi, places=12)
        blanket = steiner_3d(
            volume=(4.0 / 3.0) * math.pi * earth_r**3,
            surface_area=4.0 * math.pi * earth_r**2,
            total_mean_curvature=4.0 * math.pi * earth_r,
            offset=1.0,
        )
        self.assertAlmostEqual(blanket["delta_surface_area"], 8.0 * math.pi * earth_r + 4.0 * math.pi, places=6)

    def test_semigroup_composition_and_hadwiger_reconstruction(self) -> None:
        rho1, rho2 = 0.4, 0.9
        bodies = (
            convex_body_measures("sphere", radius=1.5),
            convex_body_measures("cube", side=2.0),
            convex_body_measures("box", a=1.0, b=2.5, c=3.0),
            convex_body_measures("cylinder", radius=1.2, height=4.0),
            convex_body_measures("capsule", radius=0.8, height=3.0),
            convex_body_measures("regular_tetrahedron", side=2.2),
        )
        for body in bodies:
            with self.subTest(kind=body["kind"]):
                step1 = steiner_3d(
                    volume=body["volume"],
                    surface_area=body["surface_area"],
                    total_mean_curvature=body["total_mean_curvature"],
                    offset=rho1,
                )
                step2 = steiner_3d(
                    volume=step1["volume"],
                    surface_area=step1["surface_area"],
                    total_mean_curvature=step1["total_mean_curvature"],
                    offset=rho2,
                )
                direct = steiner_3d(
                    volume=body["volume"],
                    surface_area=body["surface_area"],
                    total_mean_curvature=body["total_mean_curvature"],
                    offset=rho1 + rho2,
                )
                self.assertAlmostEqual(step2["volume"], direct["volume"], places=10)
                self.assertAlmostEqual(step2["surface_area"], direct["surface_area"], places=10)
                self.assertAlmostEqual(step2["total_mean_curvature"], direct["total_mean_curvature"], places=10)
                # Hadwiger intrinsic volume reconstruction: V(rho) = sum_j omega_{3-j} V_j rho^{3-j}
                iv = direct["intrinsic_volumes"]
                rho = rho1 + rho2
                reconstructed = (
                    (4.0 / 3.0) * math.pi * iv["V0"] * rho**3
                    + math.pi * iv["V1"] * rho**2
                    + 2.0 * iv["V2"] * rho
                    + iv["V3"]
                )
                self.assertAlmostEqual(reconstructed, direct["volume"], places=10)

        # 2D semigroup check
        s1 = steiner_2d(area=6.0, perimeter=10.0, offset=rho1)
        s2 = steiner_2d(area=s1["area"], perimeter=s1["perimeter"], offset=rho2)
        sd = steiner_2d(area=6.0, perimeter=10.0, offset=rho1 + rho2)
        self.assertAlmostEqual(s2["area"], sd["area"], places=12)
        self.assertAlmostEqual(s2["perimeter"], sd["perimeter"], places=12)

    def test_finite_differences_match_derivatives(self) -> None:
        cube = convex_body_measures("cube", side=2.0)
        h = 1e-3

        def vol(rho: float) -> float:
            return steiner_3d(
                volume=cube["volume"],
                surface_area=cube["surface_area"],
                total_mean_curvature=cube["total_mean_curvature"],
                offset=rho,
            )["volume"]

        rho = 0.5
        d1 = (vol(rho + h) - vol(rho - h)) / (2.0 * h)
        d2 = (vol(rho + h) - 2.0 * vol(rho) + vol(rho - h)) / h**2
        d3 = (vol(rho + 2.0 * h) - 2.0 * vol(rho + h) + 2.0 * vol(rho - h) - vol(rho - 2.0 * h)) / (2.0 * h**3)
        at = steiner_3d(
            volume=cube["volume"],
            surface_area=cube["surface_area"],
            total_mean_curvature=cube["total_mean_curvature"],
            offset=rho,
        )
        self.assertAlmostEqual(d1, at["surface_area"], places=5)
        self.assertAlmostEqual(d2, 2.0 * at["total_mean_curvature"], places=4)
        self.assertAlmostEqual(d3, 8.0 * math.pi, places=2)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            steiner_2d(area=-1.0, perimeter=4.0, offset=0.0)
        with self.assertRaises(ValueError):
            steiner_2d(area=1.0, perimeter=4.0, offset=-0.1)
        with self.assertRaises(ValueError):
            steiner_3d(volume=1.0, surface_area=6.0, total_mean_curvature=-1.0, offset=0.0)
        with self.assertRaises(ValueError):
            steiner_3d(volume=1.0, surface_area=6.0, total_mean_curvature=1.0, offset=-0.5)


class VolumeDerivativeByParameterTests(unittest.TestCase):
    def test_cube_side_vs_inradius_and_sphere_diameter(self) -> None:
        a = 4.0
        cube = convex_body_measures("cube", side=a)
        by_side = volume_derivative_by_parameter(surface_area=cube["surface_area"], normal_offset_rate=0.5)
        self.assertAlmostEqual(by_side["volume_derivative"], 3.0 * a**2, places=12)
        self.assertFalse(by_side["matches_surface_area"])

        by_inradius = volume_derivative_by_parameter(surface_area=cube["surface_area"], normal_offset_rate=1.0)
        self.assertAlmostEqual(by_inradius["volume_derivative"], 6.0 * a**2, places=12)
        self.assertTrue(by_inradius["matches_surface_area"])

        sphere = convex_body_measures("sphere", radius=3.0)
        by_diameter = volume_derivative_by_parameter(surface_area=sphere["surface_area"], normal_offset_rate=0.5)
        self.assertAlmostEqual(by_diameter["volume_derivative"], 0.5 * sphere["surface_area"], places=12)
        self.assertFalse(by_diameter["matches_surface_area"])

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            volume_derivative_by_parameter(surface_area=-1.0, normal_offset_rate=1.0)
        with self.assertRaises(ValueError):
            volume_derivative_by_parameter(surface_area=1.0, normal_offset_rate=math.nan)
        with self.assertRaises(ValueError):
            volume_derivative_by_parameter(surface_area=1.0, normal_offset_rate=True)


if __name__ == "__main__":
    unittest.main()
