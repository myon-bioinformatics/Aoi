"""Tests for pythlib.fractal_geometry_trees (ten general-purpose mathematical tree structures)."""

import math
import unittest

from pythlib import fractal_geometry_trees as fg


def _angle(p, q, r):
    v1 = (p[0] - q[0], p[1] - q[1])
    v2 = (r[0] - q[0], r[1] - q[1])
    cos = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


def _perimeter(points, closed=True):
    n = len(points)
    last = n if closed else n - 1
    return sum(fg._dist(points[i], points[(i + 1) % n]) for i in range(last))


class PythagorasTreeTests(unittest.TestCase):
    def test_counts_and_breadth_first_parents(self):
        for depth in range(0, 7):
            squares = fg.pythagoras_tree(depth)
            self.assertEqual(len(squares), 2 ** (depth + 1) - 1)
            self.assertEqual([s.depth for s in squares], sorted(s.depth for s in squares))
            self.assertIsNone(squares[0].parent)
            for i, s in enumerate(squares[1:], start=1):
                self.assertLess(s.parent, i)
                self.assertEqual(squares[s.parent].depth, s.depth - 1)

    def test_squares_are_squares(self):
        for alpha in (30.0, 45.0, 48.1, 75.0):
            for s in fg.pythagoras_tree(5, alpha):
                c = s.corners
                sides = [fg._dist(c[i], c[(i + 1) % 4]) for i in range(4)]
                for side in sides:
                    self.assertAlmostEqual(side, s.side, places=12)
                self.assertAlmostEqual(fg._dist(c[0], c[2]), fg._dist(c[1], c[3]), places=12)
                self.assertGreater(fg.polygon_area(c), 0.0)
                self.assertAlmostEqual(fg.polygon_area(c), s.area, places=12)

    def test_pythagorean_split_and_area_preservation(self):
        for alpha in (30.0, 45.0, 48.1, 60.0):
            squares = fg.pythagoras_tree(6, alpha, side=2.5)
            for i, parent in enumerate(squares):
                children = [s for s in squares if s.parent == i]
                if not children:
                    continue
                left, right = children
                self.assertAlmostEqual(left.side, parent.side * math.cos(math.radians(alpha)), places=12)
                self.assertAlmostEqual(right.side, parent.side * math.sin(math.radians(alpha)), places=12)
                self.assertAlmostEqual(left.area + right.area, parent.area, places=12)
                # Children stand on the parent's top edge and share the triangle apex.
                self.assertEqual(left.corners[0], parent.corners[3])
                self.assertEqual(right.corners[1], parent.corners[2])
                self.assertEqual(left.corners[1], right.corners[0])
            for total in fg.pythagoras_level_areas(squares):
                self.assertAlmostEqual(total, 2.5 ** 2, places=10)

    def test_symmetric_45_degree_tree(self):
        squares = fg.pythagoras_tree(1, 45.0)
        self.assertAlmostEqual(squares[1].side, math.sqrt(0.5), places=12)
        self.assertAlmostEqual(squares[2].side, math.sqrt(0.5), places=12)
        apex = squares[1].corners[1]
        self.assertAlmostEqual(apex[0], 0.5, places=12)
        self.assertAlmostEqual(apex[1], 1.5, places=12)

    def test_origin_translation(self):
        a = fg.pythagoras_tree(3, 48.1)
        b = fg.pythagoras_tree(3, 48.1, origin=(10.0, -4.0))
        for s, t in zip(a, b):
            for (x1, y1), (x2, y2) in zip(s.corners, t.corners):
                self.assertAlmostEqual(x1 + 10.0, x2, places=12)
                self.assertAlmostEqual(y1 - 4.0, y2, places=12)

    def test_invalid_inputs(self):
        for kwargs in ({"depth": -1}, {"depth": 15}, {"depth": 2.0}, {"depth": True},
                       {"alpha_degrees": 0.0}, {"alpha_degrees": 90.0}, {"alpha_degrees": math.nan},
                       {"side": 0.0}, {"side": -1}, {"side": "1"}, {"origin": (0.0,)}, {"origin": (0, math.inf)}):
            with self.assertRaises(ValueError, msg=kwargs):
                fg.pythagoras_tree(**kwargs)
        with self.assertRaises(ValueError):
            fg.pythagoras_level_areas([1])
        self.assertEqual(fg.pythagoras_level_areas([]), [])


class PhyllotaxisTests(unittest.TestCase):
    def test_golden_angle(self):
        self.assertAlmostEqual(fg.golden_angle(), 137.50776405003785, places=10)
        self.assertAlmostEqual(fg.golden_angle("radians"), math.radians(fg.GOLDEN_ANGLE_DEGREES), places=15)
        phi = fg.GOLDEN_RATIO
        self.assertAlmostEqual(fg.GOLDEN_ANGLE_DEGREES, 360.0 * (2.0 - phi), places=10)
        with self.assertRaises(ValueError):
            fg.golden_angle("turns")

    def test_default_270_seeds(self):
        pts = fg.phyllotaxis()
        self.assertEqual(len(pts), 270)
        self.assertEqual(pts[0], (0.0, 0.0))
        for n, (x, y) in enumerate(pts):
            self.assertAlmostEqual(math.hypot(x, y), math.sqrt(n), places=12)
        x, y = pts[1]
        self.assertAlmostEqual(math.degrees(math.atan2(y, x)) % 360.0, fg.GOLDEN_ANGLE_DEGREES, places=9)
        # Angular separation between consecutive seeds is the golden angle.
        for n in range(2, 270):
            a1 = math.atan2(pts[n - 1][1], pts[n - 1][0])
            a2 = math.atan2(pts[n][1], pts[n][0])
            diff = math.degrees(a2 - a1) % 360.0
            self.assertAlmostEqual(diff, fg.GOLDEN_ANGLE_DEGREES, places=7)

    def test_scale_custom_angle_and_empty(self):
        pts = fg.phyllotaxis(5, scale=3.0, angle_degrees=90.0)
        self.assertEqual(len(pts), 5)
        self.assertAlmostEqual(pts[1][0], 0.0, places=12)
        self.assertAlmostEqual(pts[1][1], 3.0, places=12)
        self.assertAlmostEqual(pts[2][0], -3.0 * math.sqrt(2.0), places=12)
        self.assertEqual(fg.phyllotaxis(0), [])

    def test_cone(self):
        cone = fg.phyllotaxis_cone(270, slope=2.0)
        self.assertEqual(len(cone), 270)
        planar = fg.phyllotaxis(270)
        for (x, y, z), (px, py) in zip(cone, planar):
            self.assertEqual((x, y), (px, py))
            self.assertAlmostEqual(z, 2.0 * math.hypot(x, y), places=12)
            self.assertAlmostEqual(math.hypot(x, y, z), math.sqrt(5.0) * math.hypot(x, y), places=12)

    def test_invalid_inputs(self):
        for args in ((-1,), (True,), (2.5,)):
            with self.assertRaises(ValueError):
                fg.phyllotaxis(*args)
        with self.assertRaises(ValueError):
            fg.phyllotaxis(3, scale=0)
        with self.assertRaises(ValueError):
            fg.phyllotaxis(3, angle_degrees=math.inf)
        with self.assertRaises(ValueError):
            fg.phyllotaxis_cone(3, slope=-1)
        with self.assertRaises(ValueError):
            fg.phyllotaxis(1_000_001)


class NestedIncircleTests(unittest.TestCase):
    def test_inradius_formula(self):
        self.assertAlmostEqual(fg.triangle_inradius(((0, 0), (3, 0), (0, 4))), 1.0, places=12)
        eq = ((0, 0), (2, 0), (1, math.sqrt(3)))
        self.assertAlmostEqual(fg.triangle_inradius(eq), math.sqrt(3) / 3.0, places=12)
        self.assertAlmostEqual(fg.triangle_area(eq), math.sqrt(3), places=12)
        tri = ((0, 0), (4, 0), (2, 6))
        a, b, c = (fg._dist(tri[1], tri[2]), fg._dist(tri[2], tri[0]), fg._dist(tri[0], tri[1]))
        self.assertAlmostEqual(fg.triangle_inradius(tri), fg.triangle_area(tri) / ((a + b + c) / 2), places=12)

    def test_five_nested_circles_equilateral_ratio_one_third(self):
        circles = fg.nested_incircles(((0, 0), (1, 0), (0.5, math.sqrt(3) / 2)), 5)
        self.assertEqual(len(circles), 5)
        for i in range(4):
            self.assertAlmostEqual(circles[i + 1].radius / circles[i].radius, 1.0 / 3.0, places=12)
        for c in circles:
            self.assertAlmostEqual(c.center[0], 0.5, places=12)

    def test_circles_tangent_to_sides_and_stacked(self):
        tri = ((0.0, 0.0), (4.0, 0.0), (2.0, 6.0))
        circles = fg.nested_incircles(tri, 5)
        self.assertEqual(len(circles), 5)
        radii = [c.radius for c in circles]
        self.assertEqual(radii, sorted(radii, reverse=True))
        # Similar slices share the same ratio.
        ratios = [radii[i + 1] / radii[i] for i in range(4)]
        for r in ratios:
            self.assertAlmostEqual(r, ratios[0], places=10)
        # First circle touches the base y = 0.
        self.assertAlmostEqual(circles[0].center[1], circles[0].radius, places=12)
        # Each next circle's lowest point touches the previous circle's highest point.
        for prev, nxt in zip(circles, circles[1:]):
            self.assertAlmostEqual(nxt.center[1] - nxt.radius, prev.center[1] + prev.radius, places=10)
        # Each circle is tangent to the slanted sides: distance from centre to side equals radius.
        for c in circles:
            for p, q in ((tri[0], tri[2]), (tri[1], tri[2])):
                dx, dy = q[0] - p[0], q[1] - p[1]
                d = abs(dx * (p[1] - c.center[1]) - dy * (p[0] - c.center[0])) / math.hypot(dx, dy)
                self.assertAlmostEqual(d, c.radius, places=10)
        self.assertAlmostEqual(circles[0].area, math.pi * circles[0].radius ** 2, places=12)

    def test_other_bases_and_orientation(self):
        tri = ((0, 0), (3, 0), (0, 4))
        for base in range(3):
            circles = fg.nested_incircles(tri, 5, base=base)
            self.assertEqual(len(circles), 5)
            self.assertAlmostEqual(circles[0].radius, 1.0, places=12)
        clockwise = fg.nested_incircles(((0, 0), (2, 6), (4, 0)), 5, base=2)
        normal = fg.nested_incircles(((0, 0), (4, 0), (2, 6)), 5)
        for a, b in zip(clockwise, normal):
            self.assertAlmostEqual(a.radius, b.radius, places=12)
            self.assertAlmostEqual(a.center[1], b.center[1], places=12)
        self.assertEqual(fg.nested_incircles(count=0), [])

    def test_invalid_inputs(self):
        for tri in (((0, 0), (1, 0), (2, 0)), ((0, 0), (1, 1)), ((0, 0), (1, 0), (0, 1), (1, 1)), "abc"):
            with self.assertRaises(ValueError):
                fg.triangle_inradius(tri)
            with self.assertRaises(ValueError):
                fg.nested_incircles(tri)
        with self.assertRaises(ValueError):
            fg.nested_incircles(count=65)
        with self.assertRaises(ValueError):
            fg.nested_incircles(base=3)
        with self.assertRaises(ValueError):
            fg.nested_incircles(count=-1)


class SierpinskiTests(unittest.TestCase):
    def test_dimension(self):
        self.assertAlmostEqual(fg.sierpinski_dimension(), 1.5849625007211563, places=15)

    def test_counts_and_area(self):
        tri = ((-1.0, 0.0), (1.0, 0.0), (0.0, math.sqrt(3.0)))
        total = fg.triangle_area(tri)
        for depth in range(0, 7):
            parts = fg.sierpinski_triangles(depth, tri)
            self.assertEqual(len(parts), 3 ** depth)
            self.assertAlmostEqual(sum(fg.triangle_area(p) for p in parts), total * (0.75 ** depth), places=10)
            for p in parts:
                self.assertAlmostEqual(fg.triangle_area(p), total / 4 ** depth, places=10)

    def test_depth_zero_and_original_corners_kept(self):
        tri = ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))
        self.assertEqual(fg.sierpinski_triangles(0, tri), [tri])
        parts = fg.sierpinski_triangles(3, tri)
        corners = {p for t in parts for p in t}
        for v in tri:
            self.assertIn(v, corners)
        self.assertIn((0.5, 0.5), corners)  # midpoint of the hypotenuse

    def test_invalid_inputs(self):
        for depth in (-1, 9, 1.0, True):
            with self.assertRaises(ValueError):
                fg.sierpinski_triangles(depth)
        with self.assertRaises(ValueError):
            fg.sierpinski_triangles(2, ((0, 0), (1, 1), (2, 2)))


class CantorTests(unittest.TestCase):
    def test_dimension(self):
        self.assertAlmostEqual(fg.cantor_dimension(), 0.6309297535714574, places=15)

    def test_seven_tiers(self):
        stages = fg.cantor_set()
        self.assertEqual(len(stages), 7)
        for k, stage in enumerate(stages):
            self.assertEqual(len(stage), 2 ** k)
            for a, b in stage:
                self.assertAlmostEqual(b - a, 3.0 ** -k, places=12)
            self.assertAlmostEqual(sum(b - a for a, b in stage), (2.0 / 3.0) ** k, places=12)
            self.assertEqual(stage, sorted(stage))

    def test_nesting_and_middle_third(self):
        stages = fg.cantor_set(5)
        self.assertEqual(stages[1][0], (0.0, 1.0 / 3.0))
        self.assertAlmostEqual(stages[1][1][0], 2.0 / 3.0, places=15)
        self.assertEqual(stages[1][1][1], 1.0)
        for prev, cur in zip(stages, stages[1:]):
            for a, b in cur:
                self.assertTrue(any(lo <= a and b <= hi for lo, hi in prev))

    def test_custom_interval(self):
        stages = fg.cantor_set(3, (-3.0, 6.0))
        self.assertEqual(stages[0], [(-3.0, 6.0)])
        self.assertAlmostEqual(sum(b - a for a, b in stages[2]), 9.0 * (4.0 / 9.0), places=12)
        self.assertEqual(len(fg.cantor_set(1)), 1)

    def test_invalid_inputs(self):
        for tiers in (0, 33, 2.0, True):
            with self.assertRaises(ValueError):
                fg.cantor_set(tiers)
        for interval in ((1.0, 0.0), (1.0, 1.0), (0.0,), (0.0, math.nan), None):
            with self.assertRaises(ValueError):
                fg.cantor_set(3, interval)


class PascalTests(unittest.TestCase):
    def test_mod_2_first_rows(self):
        rows = fg.pascal_mod(12, 2)
        self.assertEqual(len(rows), 12)
        self.assertEqual(rows[:5], [[1], [1, 1], [1, 0, 1], [1, 1, 1, 1], [1, 0, 0, 0, 1]])
        # Sierpinski pattern: odd exactly when k & (n - k) == 0... Lucas: C(n,k) odd iff k is subset of n bits.
        for n, row in enumerate(rows):
            self.assertEqual(len(row), n + 1)
            for k, v in enumerate(row):
                self.assertEqual(v, 1 if (k & n) == k else 0)

    def test_mod_3_matches_math_comb(self):
        for m in (2, 3, 5, 7):
            rows = fg.pascal_mod(12, m)
            for n, row in enumerate(rows):
                self.assertEqual(row, [math.comb(n, k) % m for k in range(n + 1)])
        self.assertEqual(fg.pascal_mod(4, 3), [[1], [1, 1], [1, 2, 1], [1, 0, 0, 1]])

    def test_symmetry_and_empty(self):
        for row in fg.pascal_mod(40, 3):
            self.assertEqual(row, row[::-1])
        self.assertEqual(fg.pascal_mod(0), [])

    def test_invalid_inputs(self):
        for args in ((-1, 2), (4097, 2), (12, 1), (12, 0), (2.0, 2), (12, True)):
            with self.assertRaises(ValueError):
                fg.pascal_mod(*args)


class KochTests(unittest.TestCase):
    def test_dimension(self):
        self.assertAlmostEqual(fg.koch_dimension(), 1.2618595071429148, places=15)

    def test_vertex_counts_perimeter_area(self):
        for n in range(0, 6):
            pts = fg.koch_snowflake(n)
            self.assertEqual(len(pts), 3 * 4 ** n)
            self.assertAlmostEqual(_perimeter(pts), fg.koch_perimeter(n), places=9)
            self.assertAlmostEqual(fg.polygon_area(pts), fg.koch_area(n), places=9)
            self.assertGreater(fg.polygon_area(pts), 0.0)

    def test_closed_forms(self):
        a0 = math.sqrt(3) / 4
        self.assertAlmostEqual(fg.koch_area(0), a0, places=15)
        self.assertAlmostEqual(fg.koch_perimeter(0), 3.0, places=15)
        self.assertAlmostEqual(fg.koch_area(1), a0 * 4 / 3, places=15)
        self.assertAlmostEqual(fg.koch_area(200), a0 * 8 / 5, places=12)
        self.assertAlmostEqual(fg.koch_perimeter(2, side=3.0), 9.0 * (16 / 9), places=12)

    def test_iteration_zero_triangle_and_scaling(self):
        pts = fg.koch_snowflake(0, side=2.0)
        for i in range(3):
            self.assertAlmostEqual(fg._dist(pts[i], pts[(i + 1) % 3]), 2.0, places=12)
        big = fg.koch_snowflake(3, side=2.0)
        small = fg.koch_snowflake(3)
        for (x1, y1), (x2, y2) in zip(big, small):
            self.assertAlmostEqual(x1, 2 * x2, places=12)
            self.assertAlmostEqual(y1, 2 * y2, places=12)

    def test_five_plate_stack(self):
        stack = fg.koch_plate_stack()
        self.assertEqual(len(stack), 5)
        for k, plate in enumerate(stack):
            self.assertEqual(plate["iteration"], k)
            self.assertAlmostEqual(plate["scale"], 0.75 ** k, places=15)
            self.assertEqual(len(plate["vertices"]), 3 * 4 ** k)
            self.assertAlmostEqual(plate["perimeter"], 3.0, places=9)
            self.assertAlmostEqual(_perimeter(plate["vertices"]), plate["perimeter"], places=9)
            self.assertAlmostEqual(fg.polygon_area(plate["vertices"]), plate["area"], places=9)
        custom = fg.koch_plate_stack(3, scale=1.0)
        self.assertAlmostEqual(custom[2]["perimeter"], fg.koch_perimeter(2), places=12)

    def test_invalid_inputs(self):
        for n in (-1, 8, 1.5, True):
            with self.assertRaises(ValueError):
                fg.koch_snowflake(n)
        with self.assertRaises(ValueError):
            fg.koch_snowflake(1, side=0)
        with self.assertRaises(ValueError):
            fg.koch_area(-1)
        with self.assertRaises(ValueError):
            fg.koch_perimeter(1, side=math.nan)
        for plates in (0, 9):
            with self.assertRaises(ValueError):
                fg.koch_plate_stack(plates)
        with self.assertRaises(ValueError):
            fg.koch_plate_stack(scale=-1)


class VoronoiTests(unittest.TestCase):
    BOX = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]

    def test_nearest_site_and_ties(self):
        sites = [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)]
        self.assertEqual(fg.nearest_site((0.9, 0.1), sites), 1)
        self.assertEqual(fg.nearest_site((0.1, 0.8), sites), 2)
        self.assertEqual(fg.nearest_site((0.5, 0.0), sites), 0)
        with self.assertRaises(ValueError):
            fg.nearest_site((0, 0), [])
        with self.assertRaises(ValueError):
            fg.nearest_site((0, 0), [(1, 1), (1, 1)])

    def test_two_site_cells_split_box_evenly(self):
        cells = fg.voronoi_cells([(0.25, 0.5), (0.75, 0.5)], self.BOX)
        self.assertEqual(len(cells), 2)
        for cell in cells:
            self.assertAlmostEqual(fg.polygon_area(cell), 0.5, places=12)

    def test_cells_partition_bounds(self):
        sites = fg.seeds_in_mask(40, self.BOX)
        cells = fg.voronoi_cells(sites, self.BOX)
        self.assertEqual(len(cells), 40)
        self.assertAlmostEqual(sum(fg.polygon_area(c) for c in cells), 1.0, places=9)
        for i, cell in enumerate(cells):
            self.assertGreater(fg.polygon_area(cell), 0.0)
            for v in cell:
                d_i = fg._dist(v, sites[i])
                self.assertLessEqual(d_i, min(fg._dist(v, s) for s in sites) + 1e-9)

    def test_clockwise_bounds_are_normalised(self):
        cells = fg.voronoi_cells([(0.25, 0.5), (0.75, 0.5)], list(reversed(self.BOX)))
        for cell in cells:
            self.assertAlmostEqual(fg.polygon_area(cell), 0.5, places=12)

    def test_single_site_cell_is_bounds(self):
        cells = fg.voronoi_cells([(0.3, 0.3)], self.BOX)
        self.assertAlmostEqual(fg.polygon_area(cells[0]), 1.0, places=12)

    def test_tree_mask_112_cells(self):
        mask = fg.tree_mask()
        self.assertGreater(fg.polygon_area(mask), 0.0)
        seeds = fg.seeds_in_mask()
        self.assertEqual(len(seeds), 112)
        self.assertEqual(len(set(seeds)), 112)
        self.assertEqual(seeds, fg.seeds_in_mask(112))
        for s in seeds:
            self.assertTrue(fg.point_in_polygon(s, mask))
        xs = [p[0] for p in mask]
        ys = [p[1] for p in mask]
        bounds = [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
        cells = fg.voronoi_cells(seeds, bounds)
        self.assertEqual(len(cells), 112)
        box_area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        self.assertAlmostEqual(sum(fg.polygon_area(c) for c in cells), box_area, places=9)
        # Grid assignment inside the mask covers only seeds and marks outside points as None.
        grid = [(min(xs) + (max(xs) - min(xs)) * i / 30, min(ys) + (max(ys) - min(ys)) * j / 30)
                for i in range(31) for j in range(31)]
        labels = fg.voronoi_assign(grid, seeds, mask)
        self.assertEqual(len(labels), len(grid))
        for p, label in zip(grid, labels):
            if fg.point_in_polygon(p, mask):
                self.assertEqual(label, fg.nearest_site(p, seeds))
            else:
                self.assertIsNone(label)
        self.assertIn(None, labels)
        self.assertGreater(len({l for l in labels if l is not None}), 50)

    def test_point_in_polygon(self):
        square = self.BOX
        self.assertTrue(fg.point_in_polygon((0.5, 0.5), square))
        self.assertFalse(fg.point_in_polygon((1.5, 0.5), square))
        self.assertTrue(fg.point_in_polygon((0.0, 0.5), square))
        self.assertTrue(fg.point_in_polygon((1.0, 1.0), square))
        self.assertFalse(fg.point_in_polygon((0.0, -0.3), fg.tree_mask()))
        self.assertTrue(fg.point_in_polygon((0.0, 0.5), fg.tree_mask()))

    def test_assign_without_mask(self):
        self.assertEqual(fg.voronoi_assign([(0, 0), (5, 5)], [(0, 0), (4, 4)]), [0, 1])
        self.assertEqual(fg.voronoi_assign([], [(0, 0)]), [])

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            fg.voronoi_cells([(0.5, 0.5)], fg.tree_mask())  # non-convex bounds
        with self.assertRaises(ValueError):
            fg.voronoi_cells([(0.5, 0.5)], [(0, 0), (1, 1), (2, 2)])
        with self.assertRaises(ValueError):
            fg.voronoi_cells([], self.BOX)
        with self.assertRaises(ValueError):
            fg.seeds_in_mask(0)
        with self.assertRaises(ValueError):
            fg.seeds_in_mask(3, [(0, 0), (1, 1), (2, 2)])
        with self.assertRaises(ValueError):
            fg.point_in_polygon((0, 0), [(0, 0), (1, 1)])
        with self.assertRaises(ValueError):
            fg.polygon_area([(0, 0), (1, 0)])
        with self.assertRaises(ValueError):
            fg.voronoi_assign([(0, 0, 0)], [(0, 0)])


class HilbertTests(unittest.TestCase):
    def test_order_one(self):
        self.assertEqual([fg.hilbert_index_to_xy(1, d) for d in range(4)], [(0, 0), (0, 1), (1, 1), (1, 0)])

    def test_round_trip_bijection_and_adjacency(self):
        for order in range(1, 6):
            n = 1 << order
            seen = set()
            prev = None
            for d in range(n * n):
                x, y = fg.hilbert_index_to_xy(order, d)
                self.assertTrue(0 <= x < n and 0 <= y < n)
                self.assertEqual(fg.hilbert_xy_to_index(order, x, y), d)
                seen.add((x, y))
                if prev is not None:
                    self.assertEqual(abs(x - prev[0]) + abs(y - prev[1]), 1)
                prev = (x, y)
            self.assertEqual(len(seen), n * n)

    def test_order_five_curve(self):
        curve = fg.hilbert_curve()
        self.assertEqual(len(curve), 1024)
        for x, y in curve:
            self.assertTrue(0.0 < x < 1.0 and 0.0 < y < 1.0)
        grid = fg.hilbert_curve(5, normalize=False)
        self.assertEqual(grid[0], (0.0, 0.0))
        self.assertEqual(grid[-1], (31.0, 0.0))
        for (gx, gy), (x, y) in zip(grid, curve):
            self.assertAlmostEqual(x, (gx + 0.5) / 32, places=15)
            self.assertAlmostEqual(y, (gy + 0.5) / 32, places=15)
        steps = {round(fg._dist(a, b), 12) for a, b in zip(curve, curve[1:])}
        self.assertEqual(steps, {round(1 / 32, 12)})

    def test_invalid_inputs(self):
        for args in ((0, 0), (17, 0), (2, 16), (2, -1), (2, True)):
            with self.assertRaises(ValueError):
                fg.hilbert_index_to_xy(*args)
        for args in ((2, 4, 0), (2, 0, -1), (2, 0.5, 0)):
            with self.assertRaises(ValueError):
                fg.hilbert_xy_to_index(*args)
        with self.assertRaises(ValueError):
            fg.hilbert_curve(5, normalize=1)


class PenroseTests(unittest.TestCase):
    def test_golden_ratio(self):
        phi = fg.GOLDEN_RATIO
        self.assertAlmostEqual(phi, 1.618033988749895, places=15)
        self.assertAlmostEqual(phi * phi, phi + 1.0, places=14)

    def test_initial_thick_rhombus(self):
        rhombi = fg.penrose_p3_rhombi(0)
        self.assertEqual(len(rhombi), 1)
        self.assertEqual(rhombi[0].kind, "thick")
        tris = fg.robinson_triangles(0)
        self.assertEqual(len(tris), 2)
        self.assertEqual(sum(abs(fg.polygon_area(t[1])) for t in tris), abs(fg.polygon_area(rhombi[0].vertices)))

    def test_deflation_counts_follow_substitution(self):
        # Triangles: BL -> 2 BL + BS, BS -> BL + BS, starting from 2 BL.
        bl, bs = 2, 0
        for g in range(0, 7):
            tris = fg.robinson_triangles(g)
            self.assertEqual(sum(k == "BL" for k, _ in tris), bl)
            self.assertEqual(sum(k == "BS" for k, _ in tris), bs)
            bl, bs = 2 * bl + bs, bl + bs

    def test_robinson_triangle_shapes(self):
        for g in range(0, 5):
            for kind, (a, b, c) in fg.robinson_triangles(g):
                legs = sorted([fg._dist(a, b), fg._dist(b, c)])
                base = fg._dist(a, c)
                self.assertAlmostEqual(legs[0], legs[1], places=9)
                if kind == "BL":
                    self.assertAlmostEqual(base / legs[0], fg.GOLDEN_RATIO, places=9)
                    self.assertAlmostEqual(_angle(a, b, c), 108.0, places=7)
                else:
                    self.assertAlmostEqual(base / legs[0], fg.GOLDEN_RATIO - 1.0, places=9)
                    self.assertAlmostEqual(_angle(a, b, c), 36.0, places=7)

    def test_deflation_preserves_area(self):
        area0 = sum(abs(fg.polygon_area(t[1])) for t in fg.robinson_triangles(0))
        for g in range(1, 6):
            self.assertAlmostEqual(sum(abs(fg.polygon_area(t[1])) for t in fg.robinson_triangles(g)), area0, places=9)

    def test_rhombi_geometry_and_ratio(self):
        for g in range(0, 6):
            rhombi = fg.penrose_p3_rhombi(g)
            keys = set()
            for rh in rhombi:
                v = rh.vertices
                self.assertGreater(fg.polygon_area(v), 0.0)
                sides = [fg._dist(v[i], v[(i + 1) % 4]) for i in range(4)]
                for s in sides:
                    self.assertAlmostEqual(s, sides[0], places=9)
                angles = sorted(round(_angle(v[i - 1], v[i], v[(i + 1) % 4]), 6) for i in range(4))
                expected = [72.0, 72.0, 108.0, 108.0] if rh.kind == "thick" else [36.0, 36.0, 144.0, 144.0]
                for a, e in zip(angles, expected):
                    self.assertAlmostEqual(a, e, places=6)
                keys.add(tuple(sorted((round(x, 9), round(y, 9)) for x, y in v)))
            self.assertEqual(len(keys), len(rhombi))
        thick = sum(r.kind == "thick" for r in fg.penrose_p3_rhombi(6))
        thin = sum(r.kind == "thin" for r in fg.penrose_p3_rhombi(6))
        self.assertAlmostEqual(thick / thin, fg.GOLDEN_RATIO, delta=0.05)

    def test_side_scaling(self):
        a = fg.penrose_p3_rhombi(3)
        b = fg.penrose_p3_rhombi(3, side=2.0)
        self.assertEqual(len(a), len(b))
        area_a = sum(fg.polygon_area(r.vertices) for r in a)
        area_b = sum(fg.polygon_area(r.vertices) for r in b)
        self.assertAlmostEqual(area_b, 4.0 * area_a, places=9)

    def test_invalid_inputs(self):
        for g in (-1, 8, 2.0, True):
            with self.assertRaises(ValueError):
                fg.robinson_triangles(g)
            with self.assertRaises(ValueError):
                fg.penrose_p3_rhombi(g)
        with self.assertRaises(ValueError):
            fg.penrose_p3_rhombi(2, side=0)


class ModuleTests(unittest.TestCase):
    def test_exports_are_defined(self):
        for name in fg.__all__:
            self.assertTrue(hasattr(fg, name), name)

    def test_stdlib_only_imports(self):
        import ast
        import sys
        from pathlib import Path
        source = Path(fg.__file__).read_text(encoding="utf-8")
        modules = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module.split(".")[0])
        self.assertLessEqual(modules, set(sys.stdlib_module_names) | {"__future__"})

    def test_huge_integer_rejected_cleanly(self):
        with self.assertRaises(ValueError):
            fg.koch_area(1, side=10 ** 400)


if __name__ == "__main__":
    unittest.main()
