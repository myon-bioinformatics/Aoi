"""General-purpose geometry and fractal mathematics from ten "mathematical Christmas tree" structures.

Pure standard library, deterministic, and independent of any physical model. The ten structures are:

1. Pythagoras tree: recursive square branching by a right triangle of angle alpha.
2. Fibonacci phyllotaxis: golden-angle spiral seeds, planar and wrapped onto a cone.
3. Euclid nested incircles: triangle inradius r = A / s and a stack of incircles in similar slices.
4. Sierpinski triangle: recursive subdivision, Hausdorff dimension log(3) / log(2).
5. Cantor set: middle-third removal, dimension log(2) / log(3).
6. Pascal's triangle modulo 2 and modulo 3.
7. Koch snowflake: subdivision with closed-form perimeter and area, and a stack of scaled plates.
8. Voronoi partition: nearest-site assignment, convex cell clipping and seeds inside a polygon mask.
9. Hilbert curve: index d <-> (x, y) and the polyline of 4**order vertices.
10. Penrose P3 tiling: Robinson-triangle deflation joined into thick and thin rhombi.

Points are (x, y) tuples of floats. Integer arguments must be exact int values (bool is rejected);
real arguments must be finite int or float values. Invalid input raises ValueError.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

__all__ = [
    "GOLDEN_RATIO",
    "GOLDEN_ANGLE_DEGREES",
    "Square",
    "Circle",
    "Rhombus",
    "pythagoras_tree",
    "pythagoras_level_areas",
    "golden_angle",
    "phyllotaxis",
    "phyllotaxis_cone",
    "triangle_area",
    "triangle_inradius",
    "nested_incircles",
    "sierpinski_triangles",
    "sierpinski_dimension",
    "cantor_set",
    "cantor_dimension",
    "pascal_mod",
    "koch_snowflake",
    "koch_perimeter",
    "koch_area",
    "koch_dimension",
    "koch_plate_stack",
    "nearest_site",
    "voronoi_assign",
    "voronoi_cells",
    "point_in_polygon",
    "polygon_area",
    "tree_mask",
    "seeds_in_mask",
    "hilbert_index_to_xy",
    "hilbert_xy_to_index",
    "hilbert_curve",
    "robinson_triangles",
    "penrose_p3_rhombi",
]

GOLDEN_RATIO = (1.0 + math.sqrt(5.0)) / 2.0
GOLDEN_ANGLE_DEGREES = 360.0 / (GOLDEN_RATIO * GOLDEN_RATIO)

Point = tuple[float, float]


# --------------------------------------------------------------------------- validation helpers

def _real(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be finite") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def _positive(value, name: str) -> float:
    result = _real(value, name)
    if result <= 0.0:
        raise ValueError(f"{name} must be positive")
    return result


def _int(value, name: str, low: int, high: int) -> int:
    if type(value) is not int:
        raise ValueError(f"{name} must be an integer")
    if not low <= value <= high:
        raise ValueError(f"{name} must be from {low} through {high}")
    return value


def _point(value, name: str) -> Point:
    try:
        x, y = value
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be an (x, y) pair") from exc
    return (_real(x, f"{name}[0]"), _real(y, f"{name}[1]"))


def _points(values, name: str, minimum: int) -> list[Point]:
    try:
        items = list(values)
    except TypeError as exc:
        raise ValueError(f"{name} must be an iterable of points") from exc
    if len(items) < minimum:
        raise ValueError(f"{name} must contain at least {minimum} points")
    return [_point(item, f"{name}[{i}]") for i, item in enumerate(items)]


def _dist(p: Point, q: Point) -> float:
    return math.hypot(q[0] - p[0], q[1] - p[1])


def polygon_area(vertices) -> float:
    """Signed area of a polygon (positive when counter-clockwise), by the shoelace formula."""
    pts = _points(vertices, "vertices", 3)
    total = 0.0
    for i, (x1, y1) in enumerate(pts):
        x2, y2 = pts[(i + 1) % len(pts)]
        total += x1 * y2 - x2 * y1
    return total / 2.0


# --------------------------------------------------------------------------- 1. Pythagoras tree

@dataclass(frozen=True)
class Square:
    """A square of the Pythagoras tree.

    corners are ordered counter-clockwise in the square's own frame: corners[0] -> corners[1] is the
    base edge and corners[3] -> corners[2] is the top edge on which the children are built.
    """

    depth: int
    side: float
    corners: tuple[Point, Point, Point, Point]
    parent: int | None

    @property
    def area(self) -> float:
        return self.side * self.side


def _square_from_base(p: Point, q: Point) -> tuple[Point, Point, Point, Point]:
    dx, dy = q[0] - p[0], q[1] - p[1]
    # Rotate the base vector by +90 degrees: the interior lies to the left of p -> q.
    nx, ny = -dy, dx
    return (p, q, (q[0] + nx, q[1] + ny), (p[0] + nx, p[1] + ny))


def pythagoras_tree(depth: int = 6, alpha_degrees: float = 45.0, side: float = 1.0,
                    origin: Point = (0.0, 0.0)) -> list[Square]:
    """Squares of a Pythagoras tree of the given depth (0 is the trunk alone).

    On the top edge of each square a right triangle with acute angle alpha_degrees at the left top
    corner is erected; the left child has side side * cos(alpha) and the right child
    side * sin(alpha), so the child areas sum to the parent area (a**2 + b**2 = c**2).
    Squares are returned in breadth-first order. depth is limited to 0..14.
    """
    depth = _int(depth, "depth", 0, 14)
    alpha = _real(alpha_degrees, "alpha_degrees")
    if not 0.0 < alpha < 90.0:
        raise ValueError("alpha_degrees must be strictly between 0 and 90")
    side = _positive(side, "side")
    ox, oy = _point(origin, "origin")
    a = math.radians(alpha)
    cos_a, sin_a = math.cos(a), math.sin(a)
    trunk = Square(0, side, ((ox, oy), (ox + side, oy), (ox + side, oy + side), (ox, oy + side)), None)
    squares = [trunk]
    frontier = [0]
    for level in range(1, depth + 1):
        next_frontier = []
        for index in frontier:
            parent = squares[index]
            left_top, right_top = parent.corners[3], parent.corners[2]
            ex, ey = right_top[0] - left_top[0], right_top[1] - left_top[1]
            length = math.hypot(ex, ey)
            ux, uy = ex / length, ey / length
            # Direction from the left top corner to the apex, rotated by alpha from the top edge.
            dx = ux * cos_a - uy * sin_a
            dy = ux * sin_a + uy * cos_a
            leg = length * cos_a
            apex = (left_top[0] + leg * dx, left_top[1] + leg * dy)
            for corners in (_square_from_base(left_top, apex), _square_from_base(apex, right_top)):
                squares.append(Square(level, _dist(corners[0], corners[1]), corners, index))
                next_frontier.append(len(squares) - 1)
        frontier = next_frontier
    return squares


def pythagoras_level_areas(squares) -> list[float]:
    """Total square area per depth level; every level of a Pythagoras tree has the trunk's area."""
    totals: dict[int, float] = {}
    for square in squares:
        if not isinstance(square, Square):
            raise ValueError("squares must contain Square instances")
        totals[square.depth] = totals.get(square.depth, 0.0) + square.area
    if not totals:
        return []
    return [totals.get(level, 0.0) for level in range(max(totals) + 1)]


# --------------------------------------------------------------------------- 2. Fibonacci phyllotaxis

def golden_angle(unit: str = "degrees") -> float:
    """Golden angle 360 / phi**2 in degrees (about 137.507764) or radians."""
    if unit == "degrees":
        return GOLDEN_ANGLE_DEGREES
    if unit == "radians":
        return math.radians(GOLDEN_ANGLE_DEGREES)
    raise ValueError("unit must be 'degrees' or 'radians'")


def phyllotaxis(count: int = 270, scale: float = 1.0, angle_degrees: float | None = None) -> list[Point]:
    """Vogel spiral seeds: seed n (0-based) at radius scale * sqrt(n) and angle n * golden_angle."""
    count = _int(count, "count", 0, 1_000_000)
    scale = _positive(scale, "scale")
    angle = golden_angle() if angle_degrees is None else _real(angle_degrees, "angle_degrees")
    step = math.radians(angle)
    result = []
    for n in range(count):
        r = scale * math.sqrt(n)
        theta = n * step
        result.append((r * math.cos(theta), r * math.sin(theta)))
    return result


def phyllotaxis_cone(count: int = 270, scale: float = 1.0, slope: float = 1.0,
                     angle_degrees: float | None = None) -> list[tuple[float, float, float]]:
    """Phyllotaxis seeds lifted onto a cone z = slope * r (slope > 0), as (x, y, z)."""
    slope = _positive(slope, "slope")
    return [(x, y, slope * math.hypot(x, y)) for x, y in phyllotaxis(count, scale, angle_degrees)]


# --------------------------------------------------------------------------- 3. Euclid nested incircles

@dataclass(frozen=True)
class Circle:
    center: Point
    radius: float

    @property
    def area(self) -> float:
        return math.pi * self.radius * self.radius


def _triangle(vertices, name: str = "triangle") -> tuple[Point, Point, Point]:
    pts = _points(vertices, name, 3)
    if len(pts) != 3:
        raise ValueError(f"{name} must contain exactly 3 vertices")
    longest = max(_dist(pts[0], pts[1]), _dist(pts[1], pts[2]), _dist(pts[2], pts[0]))
    if abs(polygon_area(pts)) <= 1e-12 * longest * longest:
        raise ValueError(f"{name} must be non-degenerate")
    return (pts[0], pts[1], pts[2])


def triangle_area(triangle) -> float:
    """Area of a non-degenerate triangle."""
    return abs(polygon_area(_triangle(triangle)))


def triangle_inradius(triangle) -> float:
    """Inradius r = A / s where s is the semi-perimeter."""
    a, b, c = _triangle(triangle)
    s = (_dist(a, b) + _dist(b, c) + _dist(c, a)) / 2.0
    return abs(polygon_area((a, b, c))) / s


def _incenter(tri: tuple[Point, Point, Point]) -> Point:
    a, b, c = tri
    wa, wb, wc = _dist(b, c), _dist(c, a), _dist(a, b)
    total = wa + wb + wc
    return ((wa * a[0] + wb * b[0] + wc * c[0]) / total, (wa * a[1] + wb * b[1] + wc * c[1]) / total)


def nested_incircles(triangle=((0.0, 0.0), (4.0, 0.0), (2.0, 6.0)), count: int = 5, base: int = 0) -> list[Circle]:
    """Stack of count incircles in similar triangles cut by lines parallel to one base edge.

    The first circle is the incircle of triangle. Each following circle is the incircle of the
    similar triangle between the apex opposite the base and the line, parallel to the base, through
    the previous circle's point farthest from the base. base selects the base edge: edge i joins
    vertices i and i + 1. Circles are ordered from the base towards the apex; count is 0..64.
    """
    tri = _triangle(triangle)
    count = _int(count, "count", 0, 64)
    base = _int(base, "base", 0, 2)
    p0, p1, apex = tri[base], tri[(base + 1) % 3], tri[(base + 2) % 3]
    ex, ey = p1[0] - p0[0], p1[1] - p0[1]
    base_len = math.hypot(ex, ey)
    nx, ny = -ey / base_len, ex / base_len
    if (apex[0] - p0[0]) * nx + (apex[1] - p0[1]) * ny < 0:
        nx, ny = -nx, -ny

    circles: list[Circle] = []
    current = (p0, p1, apex)
    current_height = (apex[0] - p0[0]) * nx + (apex[1] - p0[1]) * ny
    for _ in range(count):
        r = triangle_inradius(current)
        center = _incenter(current)
        circles.append(Circle(center, r))
        # The circle's point farthest from the base is 2r above the base of the current slice.
        ratio = (current_height - 2.0 * r) / current_height
        if ratio <= 0.0:
            break
        current = tuple((apex[0] + ratio * (v[0] - apex[0]), apex[1] + ratio * (v[1] - apex[1]))
                        for v in current)
        current_height *= ratio
    return circles


# --------------------------------------------------------------------------- 4. Sierpinski triangle

def sierpinski_dimension() -> float:
    """Hausdorff dimension of the Sierpinski triangle, log(3) / log(2)."""
    return math.log(3.0) / math.log(2.0)


def sierpinski_triangles(depth: int = 6, triangle=((-1.0, 0.0), (1.0, 0.0), (0.0, 1.7320508075688772))
                         ) -> list[tuple[Point, Point, Point]]:
    """The 3**depth small triangles of the Sierpinski triangle after depth subdivisions (0..8)."""
    depth = _int(depth, "depth", 0, 8)
    triangles = [_triangle(triangle)]
    for _ in range(depth):
        nxt = []
        for a, b, c in triangles:
            ab = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
            bc = ((b[0] + c[0]) / 2.0, (b[1] + c[1]) / 2.0)
            ca = ((c[0] + a[0]) / 2.0, (c[1] + a[1]) / 2.0)
            nxt.extend([(a, ab, ca), (ab, b, bc), (ca, bc, c)])
        triangles = nxt
    return triangles


# --------------------------------------------------------------------------- 5. Cantor set

def cantor_dimension() -> float:
    """Hausdorff dimension of the Cantor set, log(2) / log(3)."""
    return math.log(2.0) / math.log(3.0)


def cantor_set(tiers: int = 7, interval: tuple[float, float] = (0.0, 1.0)) -> list[list[tuple[float, float]]]:
    """The first tiers stages of the Cantor construction (1..32), stage 0 being [interval].

    Stage k holds 2**k closed intervals of length length(interval) / 3**k; their total length is
    length(interval) * (2/3)**k.
    """
    tiers = _int(tiers, "tiers", 1, 32)
    try:
        lo, hi = interval
    except (TypeError, ValueError) as exc:
        raise ValueError("interval must be a (low, high) pair") from exc
    lo, hi = _real(lo, "interval[0]"), _real(hi, "interval[1]")
    if not lo < hi:
        raise ValueError("interval must satisfy low < high")
    stages = [[(lo, hi)]]
    for _ in range(tiers - 1):
        nxt = []
        for a, b in stages[-1]:
            third = (b - a) / 3.0
            nxt.append((a, a + third))
            nxt.append((b - third, b))
        stages.append(nxt)
    return stages


# --------------------------------------------------------------------------- 6. Pascal's triangle mod m

def pascal_mod(n_rows: int = 12, modulus: int = 2) -> list[list[int]]:
    """The first n_rows rows (0..4096) of Pascal's triangle with entries C(n, k) mod modulus."""
    n_rows = _int(n_rows, "n_rows", 0, 4096)
    modulus = _int(modulus, "modulus", 2, 1_000_003)
    rows: list[list[int]] = []
    for n in range(n_rows):
        if n == 0:
            rows.append([1 % modulus])
            continue
        prev = rows[-1]
        row = [1 % modulus]
        row.extend((prev[k - 1] + prev[k]) % modulus for k in range(1, n))
        row.append(1 % modulus)
        rows.append(row)
    return rows


# --------------------------------------------------------------------------- 7. Koch snowflake

def koch_dimension() -> float:
    """Hausdorff dimension of the Koch curve, log(4) / log(3)."""
    return math.log(4.0) / math.log(3.0)


def koch_snowflake(iterations: int = 4, side: float = 1.0) -> list[Point]:
    """Vertices of the Koch snowflake after iterations (0..7), counter-clockwise, not closed.

    Iteration 0 is an equilateral triangle with the given side; iteration n has 3 * 4**n vertices.
    """
    iterations = _int(iterations, "iterations", 0, 7)
    side = _positive(side, "side")
    h = side * math.sqrt(3.0) / 2.0
    points = [(0.0, 2.0 * h / 3.0), (-side / 2.0, -h / 3.0), (side / 2.0, -h / 3.0)]
    for _ in range(iterations):
        points = _koch_step(points)
    return points


def _koch_step(points: list[Point]) -> list[Point]:
    out: list[Point] = []
    sign = 1.0 if polygon_area(points) > 0 else -1.0  # outward bump is to the right for CCW polygons
    cos60, sin60 = 0.5, math.sqrt(3.0) / 2.0
    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        dx, dy = (q[0] - p[0]) / 3.0, (q[1] - p[1]) / 3.0
        b = (p[0] + dx, p[1] + dy)
        d = (p[0] + 2.0 * dx, p[1] + 2.0 * dy)
        # Rotate (d - b) by -60 degrees for CCW (outward to the right), +60 for CW.
        rx = dx * cos60 + sign * dy * sin60
        ry = -sign * dx * sin60 + dy * cos60
        out.extend([p, b, (b[0] + rx, b[1] + ry), d])
    return out


def koch_perimeter(iterations: int = 4, side: float = 1.0) -> float:
    """Closed-form perimeter 3 * side * (4/3)**iterations."""
    iterations = _int(iterations, "iterations", 0, 1000)
    side = _positive(side, "side")
    return 3.0 * side * (4.0 / 3.0) ** iterations


def koch_area(iterations: int = 4, side: float = 1.0) -> float:
    """Closed-form area A0 * (8/5 - 3/5 * (4/9)**iterations) with A0 = sqrt(3)/4 * side**2."""
    iterations = _int(iterations, "iterations", 0, 1000)
    side = _positive(side, "side")
    a0 = math.sqrt(3.0) / 4.0 * side * side
    return a0 * (8.0 / 5.0 - 3.0 / 5.0 * (4.0 / 9.0) ** iterations)


def koch_plate_stack(plates: int = 5, side: float = 1.0, scale: float | None = None) -> list[dict]:
    """A stack of plates (1..8) snowflakes: plate k is iteration k scaled by scale**k.

    The default scale is 3/4, which keeps every plate's perimeter equal to the first plate's.
    Each entry holds iteration, scale, vertices, perimeter and area.
    """
    plates = _int(plates, "plates", 1, 8)
    side = _positive(side, "side")
    scale = 0.75 if scale is None else _positive(scale, "scale")
    stack = []
    for k in range(plates):
        factor = scale ** k
        vertices = [(x * factor, y * factor) for x, y in koch_snowflake(k, side)]
        stack.append({
            "iteration": k,
            "scale": factor,
            "vertices": vertices,
            "perimeter": koch_perimeter(k, side) * factor,
            "area": koch_area(k, side) * factor * factor,
        })
    return stack


# --------------------------------------------------------------------------- 8. Voronoi partition

def _sites(sites) -> list[Point]:
    pts = _points(sites, "sites", 1)
    if len(set(pts)) != len(pts):
        raise ValueError("sites must be distinct")
    return pts


def nearest_site(point, sites) -> int:
    """Index of the site nearest to point; ties go to the lowest index."""
    p = _point(point, "point")
    best, best_d = 0, math.inf
    for i, s in enumerate(_sites(sites)):
        d = (p[0] - s[0]) ** 2 + (p[1] - s[1]) ** 2
        if d < best_d:
            best, best_d = i, d
    return best


def _on_segment(p: Point, a: Point, b: Point) -> bool:
    cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    return cross == 0.0 and min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])


def point_in_polygon(point, polygon) -> bool:
    """Even-odd point-in-polygon test; points on the boundary count as inside."""
    p = _point(point, "point")
    poly = _points(polygon, "polygon", 3)
    inside = False
    for i, (x1, y1) in enumerate(poly):
        x2, y2 = poly[(i + 1) % len(poly)]
        cross = (x2 - x1) * (p[1] - y1) - (y2 - y1) * (p[0] - x1)
        if cross == 0.0 and min(x1, x2) <= p[0] <= max(x1, x2) and min(y1, y2) <= p[1] <= max(y1, y2):
            return True
        if (y1 > p[1]) != (y2 > p[1]):
            x_hit = x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1)
            if p[0] < x_hit:
                inside = not inside
    return inside


def voronoi_assign(points, sites, mask=None) -> list[int | None]:
    """Nearest-site index for each point; with mask, a polygon, points outside it get None."""
    pts = _points(points, "points", 0)
    ss = _sites(sites)
    poly = None if mask is None else _points(mask, "mask", 3)
    result: list[int | None] = []
    for p in pts:
        if poly is not None and not point_in_polygon(p, poly):
            result.append(None)
        else:
            result.append(nearest_site(p, ss))
    return result


def _clip_half_plane(poly: list[Point], a: float, b: float, c: float) -> list[Point]:
    """Keep the part of poly where a*x + b*y <= c (Sutherland-Hodgman)."""
    if not poly:
        return []
    out: list[Point] = []
    for i, cur in enumerate(poly):
        prev = poly[i - 1]
        f_cur = a * cur[0] + b * cur[1] - c
        f_prev = a * prev[0] + b * prev[1] - c
        cur_in, prev_in = f_cur <= 0.0, f_prev <= 0.0
        if cur_in != prev_in:
            t = f_prev / (f_prev - f_cur)
            out.append((prev[0] + t * (cur[0] - prev[0]), prev[1] + t * (cur[1] - prev[1])))
        if cur_in:
            out.append(cur)
    return out


def _is_convex(poly: list[Point]) -> bool:
    n = len(poly)
    sign = 0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        x3, y3 = poly[(i + 2) % n]
        cross = (x2 - x1) * (y3 - y2) - (y2 - y1) * (x3 - x2)
        if cross != 0.0:
            s = 1 if cross > 0 else -1
            if sign == 0:
                sign = s
            elif s != sign:
                return False
    return sign != 0


def voronoi_cells(sites, bounds) -> list[list[Point]]:
    """Voronoi cells of sites clipped to a convex bounds polygon, one counter-clockwise cell per site.

    Cell i is bounds clipped by the half-planes of points at least as close to site i as to every
    other site.
    """
    ss = _sites(sites)
    box = _points(bounds, "bounds", 3)
    if abs(polygon_area(box)) == 0.0 or not _is_convex(box):
        raise ValueError("bounds must be a convex polygon with non-zero area")
    if polygon_area(box) < 0:
        box.reverse()
    cells = []
    for i, (xi, yi) in enumerate(ss):
        cell = list(box)
        for j, (xj, yj) in enumerate(ss):
            if i == j:
                continue
            # |x - pi|**2 <= |x - pj|**2  <=>  2 (pj - pi) . x <= |pj|**2 - |pi|**2
            a, b = 2.0 * (xj - xi), 2.0 * (yj - yi)
            c = xj * xj + yj * yj - xi * xi - yi * yi
            cell = _clip_half_plane(cell, a, b, c)
        cells.append(cell)
    return cells


def tree_mask() -> list[Point]:
    """Outline of a stylised Christmas tree (three tiers and a trunk), counter-clockwise."""
    right = [(0.10, 0.00), (0.10, -0.15), (0.55, -0.15), (0.30, 0.15), (0.42, 0.15),
             (0.22, 0.45), (0.32, 0.45), (0.0, 1.0)]
    left = [(-x, y) for x, y in reversed(right[:-1])]
    return right + left


def _radical_inverse(n: int, base: int) -> float:
    result, f = 0.0, 1.0 / base
    while n > 0:
        result += f * (n % base)
        n //= base
        f /= base
    return result


def seeds_in_mask(count: int = 112, mask=None) -> list[Point]:
    """count (1..100000) deterministic Halton (bases 2 and 3) seeds strictly inside mask.

    The default mask is tree_mask(). Raises ValueError if the mask cannot hold the seeds within a
    bounded number of candidates.
    """
    count = _int(count, "count", 1, 100_000)
    poly = tree_mask() if mask is None else _points(mask, "mask", 3)
    if abs(polygon_area(poly)) == 0.0:
        raise ValueError("mask must have non-zero area")
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    seeds: list[Point] = []
    seen: set[Point] = set()
    limit = 200 * count + 1000
    for n in range(1, limit + 1):
        p = (x0 + (x1 - x0) * _radical_inverse(n, 2), y0 + (y1 - y0) * _radical_inverse(n, 3))
        if p in seen or not point_in_polygon(p, poly):
            continue
        if any(_on_segment(p, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))):
            continue
        seen.add(p)
        seeds.append(p)
        if len(seeds) == count:
            return seeds
    raise ValueError("mask is too small to hold count seeds")


# --------------------------------------------------------------------------- 9. Hilbert curve

def _hilbert_rotate(n: int, x: int, y: int, rx: int, ry: int) -> tuple[int, int]:
    if ry == 0:
        if rx == 1:
            x = n - 1 - x
            y = n - 1 - y
        x, y = y, x
    return x, y


def hilbert_index_to_xy(order: int, d: int) -> tuple[int, int]:
    """Grid coordinates of distance d along the Hilbert curve of order (1..16) on a 2**order grid."""
    order = _int(order, "order", 1, 16)
    n = 1 << order
    d = _int(d, "d", 0, n * n - 1)
    x = y = 0
    t = d
    s = 1
    while s < n:
        rx = 1 & (t // 2)
        ry = 1 & (t ^ rx)
        x, y = _hilbert_rotate(s, x, y, rx, ry)
        x += s * rx
        y += s * ry
        t //= 4
        s *= 2
    return x, y


def hilbert_xy_to_index(order: int, x: int, y: int) -> int:
    """Distance along the Hilbert curve of order (1..16) of grid point (x, y)."""
    order = _int(order, "order", 1, 16)
    n = 1 << order
    x = _int(x, "x", 0, n - 1)
    y = _int(y, "y", 0, n - 1)
    d = 0
    s = n // 2
    while s > 0:
        rx = 1 if (x & s) else 0
        ry = 1 if (y & s) else 0
        d += s * s * ((3 * rx) ^ ry)
        x, y = _hilbert_rotate(s, x, y, rx, ry)
        s //= 2
    return d


def hilbert_curve(order: int = 5, normalize: bool = True) -> list[Point]:
    """The 4**order vertices of the Hilbert curve in path order.

    With normalize the vertices are cell centres (x + 1/2) / 2**order inside the unit square;
    otherwise they are integer grid coordinates as floats.
    """
    order = _int(order, "order", 1, 16)
    if type(normalize) is not bool:
        raise ValueError("normalize must be a bool")
    n = 1 << order
    pts = [hilbert_index_to_xy(order, d) for d in range(n * n)]
    if not normalize:
        return [(float(x), float(y)) for x, y in pts]
    return [((x + 0.5) / n, (y + 0.5) / n) for x, y in pts]


# --------------------------------------------------------------------------- 10. Penrose P3 tiling

@dataclass(frozen=True)
class Rhombus:
    """A P3 rhombus: kind is "thick" (72/108 degrees) or "thin" (36/144 degrees)."""

    kind: str
    vertices: tuple[Point, Point, Point, Point]


_PSI = GOLDEN_RATIO - 1.0  # 1 / phi
_PSI2 = 1.0 - _PSI  # 1 / phi**2


@dataclass(frozen=True)
class _Robinson:
    kind: str  # "BL" obtuse half of a thick rhombus, "BS" acute half of a thin rhombus
    a: Point
    b: Point  # apex
    c: Point


def _deflate(tri: _Robinson) -> list[_Robinson]:
    A, B, C = tri.a, tri.b, tri.c
    if tri.kind == "BL":
        # D and E divide AB and AC in the golden ratio, the longer part next to A.
        D = (_PSI2 * A[0] + _PSI * B[0], _PSI2 * A[1] + _PSI * B[1])
        E = (_PSI2 * A[0] + _PSI * C[0], _PSI2 * A[1] + _PSI * C[1])
        return [_Robinson("BL", E, D, A), _Robinson("BS", D, E, B), _Robinson("BL", C, E, B)]
    # D divides BA in the golden ratio, the longer part next to B.
    D = (_PSI * A[0] + _PSI2 * B[0], _PSI * A[1] + _PSI2 * B[1])
    return [_Robinson("BS", D, C, A), _Robinson("BL", C, D, B)]


def _thick_rhombus_halves(side: float) -> list[_Robinson]:
    """A thick rhombus split along its long diagonal into two obtuse Robinson triangles."""
    half_diagonal = side * GOLDEN_RATIO / 2.0
    half_short = math.sqrt(side * side - half_diagonal * half_diagonal)
    left, right = (-half_diagonal, 0.0), (half_diagonal, 0.0)
    return [_Robinson("BL", left, (0.0, half_short), right),
            _Robinson("BL", left, (0.0, -half_short), right)]


def robinson_triangles(generations: int = 4, side: float = 1.0) -> list[tuple[str, tuple[Point, Point, Point]]]:
    """Robinson triangles of a thick rhombus after generations (0..7) deflations.

    Each item is (kind, (A, B, C)) with B the apex; "BL" is the obtuse half of a thick rhombus and
    "BS" the acute half of a thin rhombus.
    """
    generations = _int(generations, "generations", 0, 7)
    side = _positive(side, "side")
    tris = _thick_rhombus_halves(side)
    for _ in range(generations):
        tris = [child for tri in tris for child in _deflate(tri)]
    return [(t.kind, (t.a, t.b, t.c)) for t in tris]


def penrose_p3_rhombi(generations: int = 4, side: float = 1.0) -> list[Rhombus]:
    """Thick and thin rhombi from generations (0..7) of Robinson-triangle deflation of a thick rhombus.

    Each triangle is joined with its mirror image across its base A-C; the fourth vertex is
    A + C - B. Triangles that are mirror halves of the same rhombus yield one rhombus. Half-rhombi on
    the boundary of the deflated patch are completed by their mirror image, so the patch can extend
    past the starting rhombus. Vertices are counter-clockwise, starting at the lowest (then leftmost)
    vertex; rhombi are ordered by that vertex.
    """
    unique: dict[tuple, Rhombus] = {}
    for kind, (a, b, c) in robinson_triangles(generations, side):
        d = (a[0] + c[0] - b[0], a[1] + c[1] - b[1])
        verts = [a, b, c, d]
        if polygon_area(verts) < 0:
            verts.reverse()
        start = min(range(4), key=lambda i: (round(verts[i][1], 9), round(verts[i][0], 9)))
        verts = verts[start:] + verts[:start]
        key = tuple(sorted((round(x, 9), round(y, 9)) for x, y in verts))
        unique.setdefault(key, Rhombus("thick" if kind == "BL" else "thin", tuple(verts)))
    return sorted(unique.values(), key=lambda r: (round(r.vertices[0][1], 9), round(r.vertices[0][0], 9), r.kind))
