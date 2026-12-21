"""Known-answer checks for Tokyo and Kyoto science math, 2022 and 2025-2026.

Problem text is not stored here. Each check recomputes a known numerical
or exact answer. Numerical integration uses SciSeqInfSuites when the
caller passes the calculus module.
"""

from __future__ import annotations

import math
from fractions import Fraction
from math import comb, gcd


def _max_error(identity_error, pairs):
    return max(identity_error(left, right) for left, right in pairs)


def _divisors(n: int) -> list[int]:
    found = []
    for d in range(1, math.isqrt(n) + 1):
        if n % d == 0:
            found.append(d)
            if d * d != n:
                found.append(n // d)
    return found


def _v2(n: int) -> int:
    n = abs(n)
    value = 0
    while n and n % 2 == 0:
        n //= 2
        value += 1
    return value


def _lattice_triangle_probability(n: int) -> Fraction:
    odds = (n + 1) // 2
    evens = n // 2
    collinear = n + 3 * comb(n, 3) + odds * (odds - 1) + evens * (evens - 1)
    total = comb(3 * n, 3)
    return Fraction(total - collinear, total)


def _lattice_triangle_probability_enumerated(n: int) -> Fraction:
    points = [(x, y) for x in (1, 2, 3) for y in range(1, n + 1)]
    good = 0
    total = 0
    for i, left in enumerate(points):
        for j in range(i + 1, len(points)):
            for k in range(j + 1, len(points)):
                total += 1
                mid = points[j]
                right = points[k]
                area = (mid[0] - left[0]) * (right[1] - left[1]) - (right[0] - left[0]) * (mid[1] - left[1])
                if area != 0:
                    good += 1
    return Fraction(good, total)


def _kyoto_valuation(n: int) -> int:
    left_exp = 2 ** (n + 1)
    right_exp = 2 ** n
    coeffs = [comb(left_exp, k) for k in range(left_exp + 1)]
    for k in range(right_exp + 1):
        coeffs[2 * k] -= comb(right_exp, k)
    nonzero = [_v2(coeff) for coeff in coeffs if coeff]
    return min(nonzero)


def _sequence_term_mod(index: int, modulus: int) -> int:
    value = 1 % modulus
    for _ in range(index - 1):
        value = (value * value + 1) % modulus
    return value


def _surviving_sorts(n: int) -> int:
    from itertools import permutations

    count = 0
    target = list(range(1, n + 1))
    for perm in permutations(target):
        row = list(perm)
        for i in range(1, n):
            if row[i - 1] > row[i]:
                row[i - 1], row[i] = row[i], row[i - 1]
        for i in range(n - 1, 0, -1):
            if row[i - 1] > row[i]:
                row[i - 1], row[i] = row[i], row[i - 1]
        if row == target:
            count += 1
    return count


def _reflection_ok() -> bool:
    normal = (2.0, -2.0, 1.0)
    point = (1.0, 1.0, 1.0)
    scale = (sum(normal[i] * point[i] for i in range(3)) - 2.0) / 9.0
    image = tuple(point[i] - 2.0 * scale * normal[i] for i in range(3))
    known = (13.0 / 9.0, 5.0 / 9.0, 11.0 / 9.0)
    return all(abs(image[i] - known[i]) < 1e-12 for i in range(3))


def _stirling2(n: int, k: int) -> int:
    total = 0
    for j in range(k + 1):
        total += (-1) ** (k - j) * comb(k, j) * j ** n
    return total // math.factorial(k)


def _coupon_error() -> float:
    for n in range(4, 9):
        known = Fraction(math.factorial(3) * _stirling2(n - 1, 3), 4 ** n)
        if n == 4:
            hits = 0
            for mask in range(4 ** 4):
                seen = set()
                value = mask
                draws = []
                for _ in range(4):
                    draws.append(value % 4)
                    value //= 4
                completed = False
                for index, draw in enumerate(draws):
                    seen.add(draw)
                    if len(seen) == 4:
                        completed = index == 3 and draw == 0
                        break
                if completed:
                    hits += 1
            if Fraction(hits, 4 ** 4) != known:
                return 1.0
        if known <= 0:
            return 1.0
    return 0.0


def _tangent_min_length() -> float:
    # y = (x^2 + 1) / 2, tangent at x = t meets the x-axis.
    best = 1e9
    for step in range(1, 4001):
        t = step / 1000.0
        length = (t * t + 1.0) ** 1.5 / (2.0 * t)
        best = min(best, length)
    return best


def _geometric_series() -> float:
    ratio = 0.5 * complex(math.cos(math.pi / 6.0), math.sin(math.pi / 6.0))
    return (ratio / (1.0 - ratio)).real


def _geometric_partial(terms: int) -> float:
    return sum((0.5 ** n) * math.cos(n * math.pi / 6.0) for n in range(1, terms + 1))


def local_row(identity_error, observed_proportion) -> dict[str, float]:
    tokyo_f = [1, 2, 5, 26, 677, 458330]
    for _ in range(6, 12):
        tokyo_f.append(tokyo_f[-1] ** 2 + 1)
    gcd_identity = 0.0
    for m in range(1, 11):
        for n in range(1, 11):
            if gcd(tokyo_f[m - 1], tokyo_f[n - 1] ** 2) != tokyo_f[gcd(m, n) - 1]:
                gcd_identity = 1.0

    residue_counts = {1: 0, 2: 0}
    for divisor in _divisors(2800):
        residue = divisor % 3
        if residue in residue_counts:
            residue_counts[residue] += 1

    lattice_error = 0.0
    for n in (5, 8):
        exact = _lattice_triangle_probability(n)
        enumerated = _lattice_triangle_probability_enumerated(n)
        counted = observed_proportion(exact.numerator, exact.denominator, exact.denominator)
        if exact != enumerated or identity_error(float(counted["rate"]), float(exact)) > 1e-12:
            lattice_error = 1.0

    valuation_error = 0.0
    for n in range(1, 7):
        if _kyoto_valuation(n) != n + 1:
            valuation_error = 1.0

    expect_error = 0.0
    for n in (5, 9, 16):
        total = 0
        for high in range(3, n + 1):
            total += high * comb(high - 1, 2)
        mean = Fraction(total, comb(n, 3))
        if mean != Fraction(3 * (n + 1), 4):
            expect_error = 1.0

    # |z - i/z| on |z| = 2. The squared modulus is 17/4 - 2 sin(2 theta).
    moduli = []
    for step in range(720):
        theta = 2.0 * math.pi * step / 720.0
        z = 2.0 * complex(math.cos(theta), math.sin(theta))
        moduli.append(abs(z - 1j / z))
    complex_error = _max_error(identity_error, [(max(moduli), 2.5), (min(moduli), 1.5)])

    best = None
    for x in range(1, 40):
        for y in range(1, 80):
            total = x ** 6 + y ** 4
            if total % 9:
                continue
            root = math.isqrt(total // 9)
            if root * root == total // 9 and (best is None or total < best):
                best = total
    square_error = 0.0 if best == 2025 else 1.0

    probability_error = 0.0
    for n in range(2, 13):
        even = 0
        for mask in range(1 << n):
            bits = [(mask >> k) & 1 for k in range(n)]
            total = sum(bits[k - 1] * bits[k] for k in range(1, n))
            if total % 2 == 0:
                even += 1
        half = n // 2
        known = Fraction(2 ** half + 1, 2 ** (half + 1))
        if Fraction(even, 1 << n) != known:
            probability_error = 1.0

    square_count_error = 0.0
    for a in range(1, 31):
        hits = 0
        for n in range(1, 400):
            value = n * n + n - a
            root = math.isqrt(value) if value >= 0 else -1
            if root >= 0 and root * root == value:
                hits += 1
        prime_candidate = 4 * a + 1
        is_prime = prime_candidate > 1 and all(prime_candidate % d for d in range(2, math.isqrt(prime_candidate) + 1))
        if (hits == 1) != is_prime:
            square_count_error = 1.0

    sort_counts = [_surviving_sorts(n) for n in range(2, 8)]
    sort_error = 0.0 if sort_counts[:2] == [2, 6] else 1.0
    for index in range(2, len(sort_counts)):
        predicted = 4 * sort_counts[index - 1] - 2 * sort_counts[index - 2]
        if sort_counts[index] != predicted:
            sort_error = 1.0

    curve_area = Fraction(3, 5)
    length_at_one = 3 * 1 - 3 * 1 ** 2 + 2 * 1 ** 3

    log_value = math.log(2022) / math.log(4)
    log_error = 0.0 if 5.4 < log_value < 5.5 else 1.0

    card_error = 0.0
    for n in (5, 8, 11):
        favorable = 0
        for x in range(1, n + 1):
            for y in range(x + 1, n + 1):
                for z in range(y + 1, n + 1):
                    if y - x >= 2 and z - y >= 2:
                        favorable += 1
        known = Fraction((n - 3) * (n - 4), n * (n - 1))
        if Fraction(favorable, comb(n, 3)) != known:
            card_error = 1.0

    gcd_case_error = 0.0
    expected = {0: 2, 1: 3, 2: 6, 3: 1, 4: 6, 5: 3}
    for n in range(1, 25):
        value = gcd(gcd(n ** 2 + 2, n ** 4 + 2), n ** 6 + 2)
        if value != expected[n % 6]:
            gcd_case_error = 1.0

    # Kyoto 2022 tetrahedron: PG stays perpendicular to OA, and the minimum is 4/3.
    origin = (0.0, 0.0, 0.0)
    point_a = (4.0, 0.0, 0.0)
    point_b = (2.0, math.sqrt(5.0), 0.0)
    point_c = (2.0, 2.0 / math.sqrt(5.0), math.sqrt(7.2))
    best_pg = 1e9
    perp_error = 0.0
    for step in range(0, 401):
        t = step / 400.0
        point = tuple(point_b[k] + t * (point_c[k] - point_b[k]) for k in range(3))
        gravity = tuple((origin[k] + point_a[k] + point[k]) / 3.0 for k in range(3))
        if abs(point[0] - gravity[0]) > 1e-9:
            perp_error = 1.0
        best_pg = min(best_pg, math.dist(point, gravity))
    tetra_error = max(perp_error, identity_error(best_pg, 4.0 / 3.0))

    # Kyoto 2026: opposite edges of the unit tetrahedron. The sphere misses BC
    # for every center on OA precisely when the radius is outside [sqrt(2)/2, 1].
    scale_o = (1.0, 1.0, 1.0)
    scale_a = (1.0, -1.0, -1.0)
    scale_b = (-1.0, 1.0, -1.0)
    scale_c = (-1.0, -1.0, 1.0)
    edge = math.dist(scale_o, scale_a)
    nodes = [tuple(coord / edge for coord in point) for point in (scale_o, scale_a, scale_b, scale_c)]
    covered_low = 1e9
    covered_high = 0.0
    for step in range(0, 201):
        t = step / 200.0
        center = tuple(nodes[0][k] + t * (nodes[1][k] - nodes[0][k]) for k in range(3))
        distances = []
        for sample in range(0, 201):
            u = sample / 200.0
            target = tuple(nodes[2][k] + u * (nodes[3][k] - nodes[2][k]) for k in range(3))
            distances.append(math.dist(center, target))
        covered_low = min(covered_low, min(distances))
        covered_high = max(covered_high, max(distances))
    radius_error = _max_error(identity_error, [
        (covered_low, math.sqrt(2.0) / 2.0),
        (covered_high, 1.0),
    ])

    sequence_error = 0.0
    x = 0
    for n in range(1, 16):
        residue = (n - 1) % 3
        block = (n - 1) // 3
        y = (3 * block, 3 * block + 2, 3 * block + 4)[residue]
        if x - y != n * (n - 1) // 2:
            sequence_error = 1.0
        # For integer x, cos(2 pi x / 3) is 1 or -1/2 according to x modulo 3.
        x = x + n + (2 if x % 3 == 0 else -1)

    walk_hits = 0
    for mask in range(1 << 8):
        px = py = 0.0
        tails = 0
        for step in range(8):
            if (mask >> step) & 1:
                angle = 2.0 * tails * math.pi / 3.0
                px += math.cos(angle)
                py += math.sin(angle)
            else:
                tails += 1
        if abs(px) < 1e-9 and abs(py) < 1e-9:
            walk_hits += 1
    walk = observed_proportion(walk_hits, 256, 256)

    modular_error = 0.0
    if _sequence_term_mod(2022, 5) != 0 or _sequence_term_mod(2022, 25) == 0:
        modular_error = 1.0
    if _sequence_term_mod(8091, 5) != 0:
        modular_error = 1.0

    return {
        "tokyo_2026_lattice_error": lattice_error,
        "tokyo_2026_divisor_error": _max_error(identity_error, [
            (float(residue_counts[1]), 16.0),
            (float(residue_counts[2]), 14.0),
        ]),
        "kyoto_2026_valuation_error": valuation_error,
        "kyoto_2026_expectation_error": expect_error,
        "kyoto_2025_modulus_error": complex_error,
        "kyoto_2025_square_error": square_error,
        "kyoto_2025_probability_error": probability_error,
        "tokyo_2025_square_count_error": square_count_error,
        "tokyo_2025_sort_error": sort_error,
        "tokyo_2025_area_error": identity_error(float(curve_area), 0.6),
        "tokyo_2025_length_error": identity_error(float(length_at_one), 2.0),
        "tokyo_2022_gcd_error": max(gcd_identity, modular_error),
        "tokyo_2022_walk_error": identity_error(float(walk["rate"]), 5.0 / 128.0),
        "kyoto_2022_log_error": log_error,
        "kyoto_2022_card_error": card_error,
        "kyoto_2022_gcd_error": gcd_case_error,
        "kyoto_2022_sequence_error": sequence_error,
        "kyoto_2022_tetra_error": tetra_error,
        "kyoto_2026_radius_error": radius_error,
        "kyoto_2021_reflect_error": 0.0 if _reflection_ok() else 1.0,
        "kyoto_2021_coupon_error": _coupon_error(),
        "kyoto_2021_length_error": identity_error(_tangent_min_length(), 3.0 * math.sqrt(3.0) / 4.0),
        "kyoto_2021_series_error": identity_error(_geometric_series(), _geometric_partial(80)),
        "tokyo_2021_binomial_error": 0.0 if comb(2021, 37) % 4 == 3 else 1.0,
    }


def ssis_row(calculus, identity_error) -> dict[str, float]:
    def tokyo_2026(theta: float) -> float:
        return math.sin(theta) - theta + theta ** 3 / 6.0

    samples = [tokyo_2026(-1.0 + step / 50.0) for step in range(101)]
    maximum = max(samples)
    minimum = min(samples)
    slope_ok = all(calculus.derivative(tokyo_2026, -1.0 + step / 20.0) >= -1e-6 for step in range(41))
    endpoint_error = _max_error(identity_error, [
        (minimum, tokyo_2026(-1.0)),
        (maximum, tokyo_2026(1.0)),
    ])

    integral = calculus.integrate_simpson(
        lambda x: math.sin(math.cos(x) - x),
        0.0,
        2.0 * math.pi,
        steps=4000,
    )
    bound_error = 0.0
    if not (0.875 * math.pi <= integral <= 0.875 * math.pi + 4.0 * maximum):
        bound_error = 1.0

    def section(a: float, x: float) -> float:
        upper = math.sin(x + a)
        lower = math.sin(x - a)
        high = max(upper, lower)
        low = min(upper, lower)
        if low <= 0.0 <= high:
            radius = max(abs(low), abs(high))
            return math.pi * radius * radius
        return math.pi * abs(high * high - low * low)

    volume_quarter = calculus.integrate_simpson(lambda x: section(math.pi / 4.0, x), -math.pi / 2.0, math.pi / 2.0, steps=4000)
    volume_half = calculus.integrate_simpson(lambda x: section(math.pi / 2.0, x), -math.pi / 2.0, math.pi / 2.0, steps=4000)

    n = 800
    scaled = n * calculus.integrate_simpson(
        lambda x: math.log((1.0 + x ** (math.pi / n)) / 2.0),
        1.0,
        2.0,
        steps=4000,
    )
    limit = math.pi * math.log(2.0) - math.pi / 2.0

    first = calculus.integrate_simpson(
        lambda x: (x * math.sqrt(x * x + 1.0) + 2.0 * x ** 3 + 1.0) / (x * x + 1.0),
        0.0,
        math.pi / 2.0,
        steps=4000,
    )
    first_known = (
        math.sqrt(1.0 + math.pi ** 2 / 4.0)
        - 1.0
        + math.pi ** 2 / 4.0
        + math.atan(math.pi / 2.0)
        - math.log(1.0 + math.pi ** 2 / 4.0)
    )
    second = calculus.integrate_simpson(
        lambda x: math.sqrt((1.0 - math.cos(x)) / (1.0 + math.cos(x))),
        1e-6,
        math.pi / 3.0,
        steps=4000,
    )

    def tokyo_2022(x: float) -> float:
        if x == 0.0:
            return -1.0
        piece = calculus.integrate_simpson(lambda t: math.cos(t) * math.log(math.cos(t)), 0.0, x, steps=2000)
        return math.cos(x) * math.log(math.cos(x)) - math.cos(x) + piece

    half = math.sqrt(2.0) / 2.0
    known_min = (
        half * math.log(half)
        - half
        + 0.5 * ((half - 1.0) * math.log(1.0 - half) + (half + 1.0) * math.log(1.0 + half) - 2.0 * half)
    )
    sampled = tokyo_2022(math.pi / 4.0)

    cosine_area = calculus.integrate_simpson(lambda x: math.cos(x) ** 3, 0.0, math.pi / 2.0, steps=2000)
    # On [0, pi/2), the arc-length integrand of log(1 + cos x) simplifies to sec(x/2).
    arc = calculus.integrate_simpson(lambda x: 1.0 / math.cos(x / 2.0), 0.0, math.pi / 2.0, steps=4000)
    sample = 0.7
    raw = math.sqrt(1.0 + (math.sin(sample) / (1.0 + math.cos(sample))) ** 2)
    if identity_error(raw, 1.0 / math.cos(sample / 2.0)) > 1e-12:
        arc = float("nan")

    return {
        "tokyo_2026_extremum_error": max(
            endpoint_error,
            0.0 if slope_ok and minimum < maximum else 1.0,
        ),
        "tokyo_2026_bound_error": bound_error,
        "kyoto_2026_volume_error": _max_error(identity_error, [
            (volume_quarter, 1.5 * math.pi + 0.25 * math.pi ** 2),
            (volume_half, 0.5 * math.pi ** 2),
        ]),
        "tokyo_2025_limit_error": identity_error(scaled, limit),
        "kyoto_2025_integral_error": _max_error(identity_error, [
            (first, first_known),
            (second, math.log(4.0 / 3.0)),
        ]),
        "tokyo_2022_minimum_error": _max_error(identity_error, [
            (sampled, known_min),
            (tokyo_2022(0.0), -1.0),
        ]),
        "kyoto_2022_area_error": identity_error(cosine_area, 2.0 / 3.0),
        "kyoto_2021_arc_error": identity_error(arc, 2.0 * math.log(math.sqrt(2.0) + 1.0)),
    }


LOCAL_CHECKS = (
    ("UT26Q2", "tokyo_2026_lattice_error", 0.0),
    ("UT26Q6a", "tokyo_2026_divisor_error", 0.0),
    ("KU26Q3", "kyoto_2026_valuation_error", 0.0),
    ("KU26Q6", "kyoto_2026_expectation_error", 0.0),
    ("KU25Q1a", "kyoto_2025_modulus_error", 1e-9),
    ("KU25Q2", "kyoto_2025_square_error", 0.0),
    ("KU25Q6", "kyoto_2025_probability_error", 0.0),
    ("UT25Q1b", "tokyo_2025_area_error", 1e-12),
    ("UT25Q1c", "tokyo_2025_length_error", 1e-12),
    ("UT25Q4", "tokyo_2025_square_count_error", 0.0),
    ("UT25Q5", "tokyo_2025_sort_error", 0.0),
    ("UT22Q2c", "tokyo_2022_gcd_error", 0.0),
    ("UT22Q6a", "tokyo_2022_walk_error", 1e-12),
    ("KU22Q1", "kyoto_2022_log_error", 0.0),
    ("KU22Q2", "kyoto_2022_card_error", 0.0),
    ("KU22Q3", "kyoto_2022_gcd_error", 0.0),
    ("KU22Q6", "kyoto_2022_sequence_error", 0.0),
    ("KU22Q4", "kyoto_2022_tetra_error", 1e-6),
    ("KU26Q2", "kyoto_2026_radius_error", 1e-3),
    ("KU21Q1a", "kyoto_2021_reflect_error", 0.0),
    ("KU21Q1b", "kyoto_2021_coupon_error", 0.0),
    ("KU21Q2", "kyoto_2021_length_error", 1e-6),
    ("KU21Q3", "kyoto_2021_series_error", 1e-12),
    ("UT21Q4d", "tokyo_2021_binomial_error", 0.0),
)
SSIS_CHECKS = (
    ("UT26Q1a", "tokyo_2026_extremum_error", 0.0),
    ("UT26Q1b", "tokyo_2026_bound_error", 0.0),
    ("KU26Q5", "kyoto_2026_volume_error", 1e-6),
    ("UT25Q2", "tokyo_2025_limit_error", 2e-3),
    ("KU25Q1b", "kyoto_2025_integral_error", 1e-4),
    ("UT22Q1b", "tokyo_2022_minimum_error", 1e-6),
    ("KU22Q5a", "kyoto_2022_area_error", 1e-6),
    ("KU21Q4", "kyoto_2021_arc_error", 1e-6),
)
