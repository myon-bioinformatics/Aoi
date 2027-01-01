"""Tests for standalone triglib/mesh3d.py geometry, inspection, and GLB/STL export."""

from __future__ import annotations

import base64
import io
import json
import math
import re
import runpy
import struct
import unittest
import zipfile
from pathlib import Path

from triglib import (
    UNIT_TO_METERS,
    inspect_mesh3d,
    mesh3d_export_payload,
    mesh3d_scene_to_usdz,
    mesh3d_to_glb,
    mesh3d_to_stl_ascii,
    mesh3d_to_stl_binary,
    mesh3d_vertex_centroid,
    move_mesh3d_preserving_contour,
    parse_glb_summary,
    silhouette_edges_mesh3d,
    transform_mesh3d,
    unit_scale_to_meters,
    validate_mesh3d,
)


def _cube(side=10.0, offset=(0.0, 0.0, 0.0)):
    ox, oy, oz = offset
    return {
        "type": "mesh3d",
        "x": [ox, ox + side, ox + side, ox, ox, ox + side, ox + side, ox],
        "y": [oy, oy, oy + side, oy + side, oy, oy, oy + side, oy + side],
        "z": [oz, oz, oz, oz, oz + side, oz + side, oz + side, oz + side],
        # Outward CCW winding when viewed from outside (right-handed Z-up).
        "i": [0, 0, 4, 4, 0, 0, 1, 1, 2, 2, 3, 3],
        "j": [2, 3, 5, 6, 1, 5, 2, 6, 3, 7, 0, 4],
        "k": [1, 2, 6, 7, 5, 4, 6, 5, 7, 6, 4, 7],
    }


def _pyramid():
    return {
        "type": "mesh3d",
        "x": [0, 1, 1, 0, 0.5],
        "y": [0, 0, 1, 1, 0.5],
        "z": [0, 0, 0, 0, 1],
        "i": [0, 0, 0, 1, 2, 3],
        "j": [2, 3, 1, 2, 3, 0],
        "k": [1, 2, 4, 4, 4, 4],
    }


class Mesh3DTests(unittest.TestCase):
    def test_standalone_module_loads_without_triglib_package(self):
        path = Path(__file__).resolve().parents[1] / "triglib" / "mesh3d.py"
        ns = runpy.run_path(str(path))
        cube = _cube(10.0)
        info = ns["inspect_mesh3d"](cube, "mm")
        self.assertTrue(info["printable_watertight"])
        glb = ns["mesh3d_to_glb"](cube, "cube", "mm", "z", True)
        summary = ns["parse_glb_summary"](glb)
        self.assertEqual((summary["vertex_count"], summary["triangle_count"]), (8, 12))

    def test_validate_mesh3d_accepts_valid_and_rejects_bad_inputs(self):
        cube = _cube(10.0)
        norm = validate_mesh3d(cube)
        self.assertEqual(norm["type"], "mesh3d")
        self.assertTrue(all(type(v) is float for v in norm["x"]))
        self.assertTrue(all(type(v) is int for v in norm["i"]))

        bad_cases = [
            "not-a-dict",
            {**cube, "extra": 1},
            {k: v for k, v in cube.items() if k != "k"},
            {**cube, "type": "scatter3d"},
            {**cube, "x": [0.0, 1.0]},
            {**cube, "x": [0.0, 1.0, math.nan, 0.0, 0.0, 1.0, 1.0, 0.0]},
            {**cube, "x": [0.0, 1.0, math.inf, 0.0, 0.0, 1.0, 1.0, 0.0]},
            {**cube, "x": [True, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0]},
            {**cube, "i": [], "j": [], "k": []},
            {**cube, "i": [99] + cube["i"][1:]},
            {**cube, "i": [True] + cube["i"][1:]},
            {**cube, "k": cube["i"]},
            {**cube, "j": cube["j"][:-1]},
        ]
        for bad in bad_cases:
            with self.subTest(bad=str(bad)[:60]), self.assertRaises(ValueError):
                validate_mesh3d(bad)

        with self.assertRaises(ValueError):
            validate_mesh3d(cube, max_vertices=4)
        with self.assertRaises(ValueError):
            validate_mesh3d(cube, max_triangles=4)

    def test_unit_scale_to_meters(self):
        self.assertEqual(UNIT_TO_METERS["mm"], 0.001)
        self.assertEqual(unit_scale_to_meters("mm"), 0.001)
        self.assertEqual(unit_scale_to_meters("cm"), 0.01)
        self.assertEqual(unit_scale_to_meters("m"), 1.0)
        self.assertEqual(unit_scale_to_meters("in"), 0.0254)
        for bad in ("km", "", None, 10):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                unit_scale_to_meters(bad)

    def test_transform_mesh3d_frame_roundtrip_and_volume_invariance(self):
        cube = _cube(10.0, offset=(1.0, -2.0, 5.0))
        y_up = transform_mesh3d(cube, up_axis="z", target_up_axis="y")
        back = transform_mesh3d(y_up, up_axis="y", target_up_axis="z")
        for axis in ("x", "y", "z"):
            for a, b in zip(cube[axis], back[axis]):
                self.assertAlmostEqual(a, b, places=12)

        orig_vol = inspect_mesh3d(cube, "mm")["signed_volume"]
        rot = transform_mesh3d(cube, rotate_xyz_deg=(23.0, -41.0, 17.0), up_axis="z", target_up_axis="y")
        rot_vol = inspect_mesh3d(rot, "mm")["signed_volume"]
        self.assertAlmostEqual(orig_vol, rot_vol, places=9)

        # (x, y, z) -> (x, z, -y): grounded along Y shifts min Y to 0 before translate
        grounded = transform_mesh3d(
            cube,
            scale=(2.0, 1.0, 3.0),
            translate=(1.0, 2.5, -3.0),
            up_axis="z",
            target_up_axis="y",
            ground_to_floor=True,
        )
        self.assertAlmostEqual(min(grounded["y"]), 2.5, places=12)
        self.assertAlmostEqual(max(grounded["y"]), 32.5, places=12)
        self.assertAlmostEqual(min(grounded["x"]), 3.0, places=12)

        for bad in (
            {"scale": 0.0},
            {"scale": (1.0, -1.0, 1.0)},
            {"up_axis": "x"},
            {"target_up_axis": "x"},
            {"ground_to_floor": 1},
            {"translate": (1.0, 2.0)},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                transform_mesh3d(cube, **bad)

    def test_inspect_mesh3d_cube_inverted_open_non_manifold_and_degenerate(self):
        cube = _cube(10.0)
        info = inspect_mesh3d(cube, "mm")
        self.assertEqual(info["vertex_count"], 8)
        self.assertEqual(info["triangle_count"], 12)
        self.assertEqual(info["unused_vertex_count"], 0)
        self.assertEqual(info["bounds"]["min"], [0.0, 0.0, 0.0])
        self.assertEqual(info["bounds"]["max"], [10.0, 10.0, 10.0])
        self.assertEqual(info["bounds"]["size"], [10.0, 10.0, 10.0])
        self.assertEqual(info["size_m"], [0.01, 0.01, 0.01])
        self.assertAlmostEqual(info["surface_area"], 600.0, places=12)
        self.assertAlmostEqual(info["surface_area_m2"], 0.0006, places=12)
        self.assertAlmostEqual(info["signed_volume"], 1000.0, places=12)
        self.assertAlmostEqual(info["volume"], 1000.0, places=12)
        self.assertAlmostEqual(info["volume_cm3"], 1.0, places=12)
        self.assertEqual(info["boundary_edge_count"], 0)
        self.assertEqual(info["non_manifold_edge_count"], 0)
        self.assertEqual(info["degenerate_triangle_count"], 0)
        self.assertTrue(info["is_closed"])
        self.assertTrue(info["outward_oriented"])
        self.assertTrue(info["printable_watertight"])
        self.assertTrue(info["ar_ready"])

        # Same 10-unit cube interpreted as cm -> 1000 cm^3.
        info_cm = inspect_mesh3d(cube, "cm")
        self.assertEqual(info_cm["size_m"], [0.1, 0.1, 0.1])
        self.assertAlmostEqual(info_cm["volume_cm3"], 1000.0, places=9)

        # Inverted winding: closed, negative signed volume, not printable.
        inverted = {**cube, "j": cube["k"], "k": cube["j"]}
        inv_info = inspect_mesh3d(inverted, "mm")
        self.assertTrue(inv_info["is_closed"])
        self.assertAlmostEqual(inv_info["signed_volume"], -1000.0, places=12)
        self.assertFalse(inv_info["outward_oriented"])
        self.assertFalse(inv_info["printable_watertight"])

        # Single open triangle.
        tri = {"type": "mesh3d", "x": [0, 1, 0], "y": [0, 0, 1], "z": [0, 0, 0], "i": [0], "j": [1], "k": [2]}
        tri_info = inspect_mesh3d(tri, "mm")
        self.assertFalse(tri_info["is_closed"])
        self.assertEqual(tri_info["boundary_edge_count"], 3)
        self.assertFalse(tri_info["printable_watertight"])
        self.assertTrue(tri_info["ar_ready"])

        # Non-manifold: duplicate directed face.
        dup = {
            **cube,
            "i": cube["i"] + [cube["i"][0]],
            "j": cube["j"] + [cube["j"][0]],
            "k": cube["k"] + [cube["k"][0]],
        }
        dup_info = inspect_mesh3d(dup, "mm")
        self.assertGreater(dup_info["non_manifold_edge_count"], 0)
        self.assertFalse(dup_info["is_closed"])

        # Degenerate collinear triangle.
        collinear = {"type": "mesh3d", "x": [0, 1, 2], "y": [0, 0, 0], "z": [0, 0, 0], "i": [0], "j": [1], "k": [2]}
        col_info = inspect_mesh3d(collinear, "mm")
        self.assertEqual(col_info["degenerate_triangle_count"], 1)
        self.assertFalse(col_info["printable_watertight"])
        self.assertFalse(col_info["ar_ready"])

        # Ensure output is strictly JSON-serializable.
        json.dumps(info, allow_nan=False)

    def test_stl_ascii_and_binary(self):
        cube = _cube(2.0, offset=(0.0, 0.0, 5.0))
        ascii_stl = mesh3d_to_stl_ascii(cube, name="test part!", unit="cm", target_unit="mm", ground_to_floor=True)
        self.assertTrue(ascii_stl.startswith("solid test_part\n"))
        self.assertTrue(ascii_stl.endswith("endsolid test_part\n"))
        self.assertEqual(ascii_stl.count("facet normal "), 12)
        self.assertIn("vertex 0 0 0", ascii_stl)
        self.assertIn("vertex 20 20 20", ascii_stl)

        bin_stl = mesh3d_to_stl_binary(cube, header="solid trap header", unit="cm", target_unit="mm", ground_to_floor=True)
        self.assertEqual(len(bin_stl), 84 + 50 * 12)
        self.assertFalse(bin_stl[:5].lower().startswith(b"solid"))
        count = struct.unpack_from("<I", bin_stl, 80)[0]
        self.assertEqual(count, 12)
        zs = []
        for idx in range(count):
            vals = struct.unpack_from("<12fH", bin_stl, 84 + idx * 50)
            nx, ny, nz = vals[0:3]
            self.assertAlmostEqual(math.sqrt(nx * nx + ny * ny + nz * nz), 1.0, places=5)
            zs.extend((vals[5], vals[8], vals[11]))
        self.assertAlmostEqual(min(zs), 0.0, places=5)
        self.assertAlmostEqual(max(zs), 20.0, places=5)

    def test_glb_export_and_parse_summary(self):
        cube = _cube(10.0, offset=(1.0, 2.0, 5.0))
        glb = mesh3d_to_glb(cube, name="AR Cube", unit="mm", up_axis="z", ground_to_floor=True)
        self.assertEqual(glb[:4], b"glTF")
        self.assertEqual(len(glb) % 4, 0)
        summary = parse_glb_summary(glb)
        self.assertEqual(summary["version"], 2)
        self.assertEqual(summary["vertex_count"], 8)
        self.assertEqual(summary["triangle_count"], 12)
        self.assertTrue(summary["has_normals"])
        self.assertTrue(summary["double_sided"])
        # Z-up (1..11, 2..12, 5..15) mm -> Y-up grounded (0.001..0.011, 0..0.01, -0.012..-0.002) m
        for actual, expected in zip(summary["bounds_min"], (0.001, 0.0, -0.012)):
            self.assertAlmostEqual(actual, expected, places=6)
        for actual, expected in zip(summary["bounds_max"], (0.011, 0.01, -0.002)):
            self.assertAlmostEqual(actual, expected, places=6)

        with self.assertRaises(ValueError):
            mesh3d_to_glb(cube, color_rgba=(1.2, 0.0, 0.0, 1.0))
        with self.assertRaises(ValueError):
            parse_glb_summary(b"bad!")
        with self.assertRaises(ValueError):
            parse_glb_summary(glb[:-4])

    def test_mesh3d_export_payload_positional_and_base64_roundtrip(self):
        pyr = _pyramid()
        glb_payload = mesh3d_export_payload(pyr, "glb", "mm", True, "my pyramid")
        self.assertEqual(glb_payload["format"], "glb")
        self.assertEqual(glb_payload["filename"], "my_pyramid.glb")
        self.assertEqual(glb_payload["type"], "model/gltf-binary")
        glb_raw = base64.b64decode(glb_payload["base64"])
        self.assertEqual(len(glb_raw), glb_payload["bytes"])
        self.assertEqual(parse_glb_summary(glb_raw)["triangle_count"], 6)
        self.assertTrue(glb_payload["inspection"]["printable_watertight"])

        stl_payload = mesh3d_export_payload(pyr, "stl", "mm", True)
        stl_raw = base64.b64decode(stl_payload["base64"])
        self.assertEqual(stl_payload["type"], "model/stl")
        self.assertEqual(len(stl_raw), 84 + 50 * 6)

        ascii_payload = mesh3d_export_payload(pyr, "stl-ascii", "mm", True)
        self.assertTrue(base64.b64decode(ascii_payload["base64"]).startswith(b"solid mesh3d\n"))

        with self.assertRaises(ValueError):
            mesh3d_export_payload(pyr, "obj")

    def test_usdz_package_layout_and_scene(self):
        parts = [{"mesh": _cube(10.0)}, {"mesh": _pyramid() | {"x": [40, 41, 41, 40, 40.5]}, "color_rgba": [1, 0, 0, 1]}]
        for name in ("mesh3d", "a", "a_rather_longer_name_for_the_same_workspace"):
            raw = mesh3d_scene_to_usdz(parts, unit="cm", name=name)
            self.assertEqual(raw, mesh3d_scene_to_usdz(parts, unit="cm", name=name))
            with zipfile.ZipFile(io.BytesIO(raw)) as package:
                self.assertIsNone(package.testzip())
                (entry,) = package.infolist()
                layer = package.read(entry).decode("ascii")
            self.assertEqual((entry.filename, entry.compress_type), (f"{name}.usda", zipfile.ZIP_STORED))
            self.assertEqual(raw.index(b"#usda 1.0") % 64, 0)  # the specification's one layout rule
        self.assertIn("metersPerUnit = 1", layer)
        self.assertIn('upAxis = "Y"', layer)
        self.assertEqual(layer.count('def Mesh "'), 2)
        self.assertIn("inputs:diffuseColor = (1, 0, 0)", layer)

        def extents(text):
            return [[float(v) for v in re.findall(r"-?[\d.]+(?:e-?\d+)?", found)] for found in re.findall(r"extent = \[(.*)\]", text)]

        cube, pyramid = extents(layer)
        for got, want in zip(cube + pyramid, [-0.205, 0, -0.05, -0.105, 0.1, 0.05] + [0.195, 0, 0.04, 0.205, 0.01, 0.05]):
            self.assertAlmostEqual(got, want, places=7)  # 10 cm and 1 cm tall, 40 cm apart, standing on the floor, centred

        fitted = zipfile.ZipFile(io.BytesIO(mesh3d_scene_to_usdz(parts, unit="mm", fit_m=0.4))).read("mesh3d.usda").decode()
        boxes = extents(fitted)
        self.assertAlmostEqual(max(box[3] for box in boxes) - min(box[0] for box in boxes), 0.4, places=7)
        normals = re.search(r"normals = \[(.*)\]", zipfile.ZipFile(io.BytesIO(
            mesh3d_scene_to_usdz([{"mesh": _cube(0.01)}], unit="mm"))).read("mesh3d.usda").decode())[1]
        self.assertEqual(len(set(re.findall(r"\([^)]*\)", normals))), 6)  # a tiny cube keeps its six flat faces

        for bad in ([], [{}], _cube(), [{"mesh": _cube(), "color_rgba": [2, 0, 0, 1]}]):
            with self.assertRaises(ValueError):
                mesh3d_scene_to_usdz(bad)
        for fit in (0, -1, float("nan")):
            with self.assertRaises(ValueError):
                mesh3d_scene_to_usdz(parts, fit_m=fit)

        one = mesh3d_export_payload(_cube(), "usdz")
        many = json.loads(json.dumps(mesh3d_export_payload(parts, "usdz", "cm", True, "room", 0.5)))
        self.assertEqual((one["type"], one["filename"], many["filename"]), ("model/vnd.usdz+zip", "mesh3d.usdz", "room.usdz"))
        self.assertEqual(many["inspection"]["triangle_count"], 18)
        self.assertEqual(len(base64.b64decode(many["base64"])), many["bytes"])

    def test_usdz_fits_referenced_vertices_and_preserves_float32_geometry(self):
        def layer(mesh, fit=None, ground=True):
            raw = mesh3d_scene_to_usdz([{"mesh": mesh}], unit="m", fit_m=fit,
                                      ground_to_floor=ground, name="../unsafe\\sample")
            with zipfile.ZipFile(io.BytesIO(raw)) as package:
                self.assertIsNone(package.testzip())
                (entry,) = package.infolist()
                self.assertEqual(entry.compress_type, zipfile.ZIP_STORED)
                self.assertNotIn("/", entry.filename)
                self.assertNotIn("\\", entry.filename)
                self.assertEqual(raw.index(b"#usda 1.0") % 64, 0)
                return package.read(entry).decode("ascii")

        def points(text):
            tuples = re.findall(r"\(([^()]*)\)", re.search(r"points = \[(.*)\]", text)[1])
            return [tuple(struct.unpack("<f", struct.pack("<f", float(v)))[0]
                          for v in row.split(", ")) for row in tuples]

        tri = {"type": "mesh3d", "x": [0, 1, 0], "y": [0, 0, 1], "z": [0, 0, 0],
               "i": [0], "j": [1], "k": [2]}
        orphan = tri | {"x": [0, 1, 0, 100], "y": [0, 0, 1, 0], "z": [0, 0, 0, -100]}
        self.assertEqual(layer(orphan, 1), layer(tri, 1))
        elevated = tri | {"z": [2, 2, 2, -100], "x": orphan["x"], "y": orphan["y"]}
        self.assertEqual({p[1] for p in points(layer(elevated, 1))}, {0.0})
        self.assertEqual({p[1] for p in points(layer(elevated, 1, False))}, {2.0})

        small = tri | {"x": [0, 1e-10, 0], "y": [0, 0, 1e-10]}
        tiny = points(layer(small))
        self.assertEqual(len(set(tiny)), 3)
        self.assertAlmostEqual((max(p[0] for p in tiny) - min(p[0] for p in tiny))/1e-10, 1, places=6)
        self.assertEqual(points(layer(tri, 1e-10)), tiny)
        for fit in (1e40, 1e-46):
            with self.subTest(fit=fit), self.assertRaisesRegex(ValueError, "finite float32 range"):
                layer(tri, fit)
        # Every source vertex is distinct, but the two far-right vertices
        # of this face become identical in the encoded point3f representation.
        collapsed = tri | {"x": [0, 1, 1 + 1e-10], "y": [0, 1, 1]}
        with self.assertRaisesRegex(ValueError, "degenerate after float32 conversion"):
            layer(collapsed)

    def test_silhouette_edges_cube_axis_and_diagonal_views(self):
        cube = _cube(10.0)
        top = silhouette_edges_mesh3d(cube, (0, 0, 1))
        self.assertEqual(top["edges"], [(4, 5), (4, 7), (5, 6), (6, 7)])
        self.assertEqual(top["boundary_edges"], [])
        self.assertAlmostEqual(top["perimeter"], 40.0)
        self.assertEqual(
            (top["front_face_count"], top["back_face_count"], top["edge_on_face_count"]),
            (2, 2, 8),
        )
        bottom = silhouette_edges_mesh3d(cube, (0, 0, -2.0))
        self.assertEqual(bottom["edges"], [(0, 1), (0, 3), (1, 2), (2, 3)])
        diagonal = silhouette_edges_mesh3d(cube, (1, 1, 1))
        self.assertEqual(len(diagonal["edges"]), 6)
        self.assertAlmostEqual(diagonal["perimeter"], 60.0)
        pyramid = silhouette_edges_mesh3d(_pyramid(), (0, 0, 1))
        self.assertEqual(pyramid["edges"], [(0, 1), (0, 3), (1, 2), (2, 3)])
        self.assertAlmostEqual(pyramid["perimeter"], 4.0)

    def test_silhouette_edges_open_sheet_boundary(self):
        sheet = {
            "type": "mesh3d",
            "x": [0, 1, 1, 0],
            "y": [0, 0, 1, 1],
            "z": [0, 0, 0, 0],
            "i": [0, 0],
            "j": [1, 2],
            "k": [2, 3],
        }
        result = silhouette_edges_mesh3d(sheet, (0, 0, 1))
        self.assertEqual(result["edges"], [(0, 1), (0, 3), (1, 2), (2, 3)])
        self.assertEqual(result["boundary_edges"], result["edges"])
        self.assertAlmostEqual(result["perimeter"], 4.0)

    def test_move_mesh3d_preserving_contour_invariants(self):
        cube = _cube(10.0)
        self.assertEqual(mesh3d_vertex_centroid(cube), (5.0, 5.0, 5.0))
        result = move_mesh3d_preserving_contour(cube, (3, -2, 5), (1, 2, 3))
        self.assertTrue(result["contour_preserved"])
        self.assertEqual(result["contour_edges_before"], result["contour_edges_after"])
        self.assertAlmostEqual(result["perimeter_before"], result["perimeter_after"])
        self.assertEqual(result["vertex_centroid_after"], (8.0, 3.0, 10.0))
        self.assertLessEqual(result["max_relative_offset_error"], 1e-12)
        self.assertLessEqual(result["max_edge_length_error"], 1e-12)
        self.assertEqual(result["mesh"]["i"], cube["i"])
        # Zero move is the identity and still proves preservation.
        identity = move_mesh3d_preserving_contour(cube, (0, 0, 0), (0, 0, 1))
        self.assertTrue(identity["contour_preserved"])
        self.assertEqual(identity["mesh"]["x"], [float(v) for v in cube["x"]])

    def test_contour_move_rejects_bad_inputs_and_stays_standalone(self):
        cube = _cube(10.0)
        for bad_view in [(0, 0, 0), (0, 0), (0, 0, math.nan), (0, 0, True)]:
            with self.assertRaises(ValueError):
                silhouette_edges_mesh3d(cube, bad_view)
        with self.assertRaises(ValueError):
            silhouette_edges_mesh3d(cube, (0, 0, 1), epsilon=1.0)
        with self.assertRaises(ValueError):
            move_mesh3d_preserving_contour(cube, (1, 0, math.inf), (0, 0, 1))
        with self.assertRaises(ValueError):
            move_mesh3d_preserving_contour(cube, (1, 0, 0), (0, 0, 1), tolerance=-1)
        path = Path(__file__).resolve().parents[1] / "triglib" / "mesh3d.py"
        ns = runpy.run_path(str(path))
        moved = ns["move_mesh3d_preserving_contour"](cube, (1, 1, 1), (0, 0, 1))
        self.assertTrue(moved["contour_preserved"])

if __name__ == "__main__":
    unittest.main()
