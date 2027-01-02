"""Unit tests for DRAgoWing dragolib.group_figures (stdlib unittest only)."""

from __future__ import annotations

import json
import math
import unittest

from dragolib.group_figures import (
    RENDER_CURVE_SCHEMA,
    brillouin_zone_curves,
    complex_orbit_curves,
    crystal_field_level_curves,
    nattrans_prism_curves,
    polyhedron_wireframe_curves,
    quotient_coset_curves,
    render_group_svg,
    roots_of_unity_curves,
    weyl_holonomy_curves,
)


class GroupFiguresTests(unittest.TestCase):
    def test_roots_of_unity_curves_and_determinism(self) -> None:
        hex_pts = [(math.cos(math.tau * k / 6), math.sin(math.tau * k / 6)) for k in range(6)]
        b1 = roots_of_unity_curves(hex_pts, order=6)
        b2 = roots_of_unity_curves(hex_pts, order=6)
        self.assertEqual(json.dumps(b1, sort_keys=True), json.dumps(b2, sort_keys=True))
        self.assertEqual(b1["schema"], RENDER_CURVE_SCHEMA)
        by_id = {c["id"]: c for c in b1["curves"]}
        self.assertIs(by_id["unit_circle"]["closed"], True)
        self.assertIs(by_id["orbit_polygon"]["closed"], True)
        self.assertEqual(len(by_id["orbit_polygon"]["points"]), 7)

        empty = roots_of_unity_curves([])
        self.assertEqual(empty["schema"], RENDER_CURVE_SCHEMA)
        self.assertEqual(len(empty["curves"]), 1)

    def test_complex_orbit_curves_and_empty_safety(self) -> None:
        obs = [
            {"step": 0, "z": [[1.0, 0.0], [0.0, 0.5]]},
            {"step": 1, "z": [[0.0, 0.5], [0.5, 0.866]]},
            {"step": 2, "z": [[-1.0, 0.0], [0.0, -0.5]]},
        ]
        bundle = complex_orbit_curves(obs, axis_index=0)
        self.assertEqual(bundle["schema"], RENDER_CURVE_SCHEMA)
        traj = next(c for c in bundle["curves"] if c["kind"] == "trajectory")
        self.assertIs(traj["active"], True)
        self.assertEqual(len(traj["points"]), 3)

        empty = complex_orbit_curves([])
        empty_traj = next(c for c in empty["curves"] if c["kind"] == "trajectory")
        self.assertIs(empty_traj["active"], False)
        self.assertEqual(empty_traj["points"], [])

    def test_nattrans_prism_curves_and_svg_hygiene(self) -> None:
        prism = {
            "nodes": [
                {"id": "F:X", "xyz": [0.0, 0.0, 0.0]},
                {"id": "G:X", "xyz": [0.0, 0.0, 1.0]},
            ],
            "edges": [
                {"kind": "component", "from": "F:X", "to": "G:X", "label": "h"},
                {"kind": "F", "from": "F:X", "to": "F:X", "label": "g"},
                {"kind": "G", "from": "G:X", "to": "G:X", "label": "hgh-1"},
            ],
            "squares": [{"commutes": True}],
        }
        bundle = nattrans_prism_curves(prism)
        self.assertEqual(bundle["schema"], RENDER_CURVE_SCHEMA)
        self.assertEqual(bundle["meta"]["square_count"], 1)
        svg = render_group_svg(bundle, title='Natural <Transform> "η"')
        self.assertIn('role="img"', svg)
        self.assertIn('aria-label="Natural &lt;Transform&gt; &quot;η&quot;"', svg)
        self.assertIn('fill="none"', svg)
        self.assertEqual(svg.count("<polyline"), 3)
        self.assertEqual(svg.count('fill="none"'), 3)

    def test_quotient_coset_curves_and_svg_hygiene(self) -> None:
        cosets = [
            ((0, 1, 2, 3), (1, 0, 3, 2), (2, 3, 0, 1)),
            ((0, 2, 1, 3), (1, 2, 0, 3), (2, 0, 3, 1)),
        ]
        bundle = quotient_coset_curves(cosets)
        self.assertEqual(bundle["schema"], RENDER_CURVE_SCHEMA)
        self.assertEqual(bundle["meta"], {"quotient_order": 2, "subgroup_order": 3})
        by_kind = [c["kind"] for c in bundle["curves"]]
        self.assertEqual(by_kind.count("coset"), 2)
        self.assertEqual(by_kind.count("spoke"), 2)
        svg = render_group_svg(bundle, title="S4 / A4 Cosets")
        self.assertIn('role="img"', svg)
        self.assertIn('aria-label="S4 / A4 Cosets"', svg)
        self.assertEqual(svg.count("<polyline"), svg.count('fill="none"'))

    def test_weyl_holonomy_curves_and_svg_hygiene(self) -> None:
        obs = [
            {"step": 0, "gate": "init", "psi": [[0.5, 0.0], [0.5, 0.0]]},
            {"step": 1, "gate": "X^1", "psi": [[0.5, 0.0], [0.5, 0.0]]},
            {"step": 2, "gate": "Z^1", "psi": [[0.5, 0.0], [0.0, 0.5]]},
            {"step": 3, "gate": "X^-1", "psi": [[0.0, 0.5], [0.5, 0.0]]},
            {"step": 4, "gate": "Z^-1", "psi": [[0.0, 0.5], [0.0, 0.5]]},
        ]
        bundle = weyl_holonomy_curves(obs, axis_index=0)
        self.assertEqual(bundle["schema"], RENDER_CURVE_SCHEMA)
        ids = {c["id"] for c in bundle["curves"]}
        self.assertTrue(
            {"orbit_radius_ring", "holonomy_path", "holonomy_init_spoke", "holonomy_final_spoke"} <= ids
        )
        svg = render_group_svg(bundle, title="Weyl Holonomy Loop")
        self.assertIn('role="img"', svg)
        self.assertIn('aria-label="Weyl Holonomy Loop"', svg)
        self.assertEqual(svg.count("<polyline"), 4)
        self.assertEqual(svg.count('fill="none"'), 4)

        empty = weyl_holonomy_curves([])
        path = next(c for c in empty["curves"] if c["id"] == "holonomy_path")
        self.assertIs(path["active"], False)
        self.assertEqual(path["points"], [])

    def test_brillouin_zone_curves_and_svg_hygiene(self) -> None:
        for lattice, pg, vcount in (("square", "D4", 4), ("hexagonal", "D6", 6)):
            with self.subTest(lattice=lattice):
                bundle = brillouin_zone_curves(lattice)
                self.assertEqual(bundle["schema"], RENDER_CURVE_SCHEMA)
                self.assertEqual(bundle["model"], "brillouin_zone")
                self.assertEqual(
                    bundle["meta"],
                    {"lattice": lattice, "point_group": pg, "vertex_count": vcount},
                )
                svg = render_group_svg(bundle, title=f"{lattice} 1st BZ")
                self.assertIn('role="img"', svg)
                self.assertIn(f'aria-label="{lattice} 1st BZ"', svg)
                self.assertEqual(svg.count("<polyline"), 2 + vcount)
                self.assertEqual(svg.count('fill="none"'), 2 + vcount)

    def test_polyhedron_wireframe_curves_and_svg_hygiene(self) -> None:
        for solid, pg, v_n, e_n in (
            ("tetrahedron", "T", 4, 6),
            ("octahedron", "O", 6, 12),
            ("cube", "O", 8, 12),
            ("icosahedron", "I", 12, 30),
        ):
            with self.subTest(solid=solid):
                bundle = polyhedron_wireframe_curves(solid)
                self.assertEqual(bundle["schema"], RENDER_CURVE_SCHEMA)
                self.assertEqual(
                    bundle["meta"],
                    {"solid": solid, "point_group": pg, "vertex_count": v_n, "edge_count": e_n},
                )
                svg = render_group_svg(bundle, title=f"{solid} wireframe")
                self.assertIn('role="img"', svg)
                self.assertEqual(svg.count("<polyline"), e_n + 3)
                self.assertEqual(svg.count('fill="none"'), e_n + 3)

    def test_crystal_field_level_curves_and_svg_hygiene(self) -> None:
        levels = [
            {"label": "t2g", "degeneracy": 3, "energy_ev": -0.4},
            {"label": "eg", "degeneracy": 2, "energy_ev": 0.6},
        ]
        bundle = crystal_field_level_curves(levels)
        self.assertEqual(bundle["schema"], RENDER_CURVE_SCHEMA)
        self.assertEqual(bundle["meta"], {"level_count": 2, "total_degeneracy": 5})
        svg = render_group_svg(bundle, title="Oh d-orbital splitting")
        self.assertIn('role="img"', svg)
        self.assertEqual(svg.count("<polyline"), 6)
        self.assertEqual(svg.count('fill="none"'), 6)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            roots_of_unity_curves([(1.0, math.nan)])
        with self.assertRaises(ValueError):
            complex_orbit_curves([{"step": 0, "z": [[1.0, 0.0]]}], axis_index=2)
        with self.assertRaises(ValueError):
            quotient_coset_curves([])
        with self.assertRaises(ValueError):
            quotient_coset_curves([(0, 1), (2,)])
        with self.assertRaises(ValueError):
            weyl_holonomy_curves([{"gate": "init", "psi": [[1.0, 0.0]]}], axis_index=1)
        with self.assertRaises(ValueError):
            weyl_holonomy_curves([{"gate": "init", "psi": [[math.inf, 0.0]]}])
        with self.assertRaises(ValueError):
            brillouin_zone_curves("cubic")
        with self.assertRaises(ValueError):
            polyhedron_wireframe_curves("dodecahedron")
        with self.assertRaises(ValueError):
            crystal_field_level_curves([])
        with self.assertRaises(ValueError):
            crystal_field_level_curves([{"label": "t2g", "degeneracy": 0, "energy_ev": -0.4}])
        with self.assertRaises(ValueError):
            render_group_svg({"schema": "wrong/1", "curves": []})
        with self.assertRaises(ValueError):
            render_group_svg({"schema": RENDER_CURVE_SCHEMA, "curves": []}, width=10)


if __name__ == "__main__":
    unittest.main()
