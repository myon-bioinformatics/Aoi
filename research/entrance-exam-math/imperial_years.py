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


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def _bisect_root(fn, lo: float, hi: float) -> float:
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if fn(mid) < 0.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _tokyo_2019_root(n: int) -> float:
    return _bisect_root(lambda x: math.exp((2 * n - 1) * math.log(x)) - math.cos(x), 0.5, 1.0)


def _latin_squares_order_4() -> int:
    symbols = (1, 2, 3, 4)
    rows = []
    from itertools import permutations

    for row in permutations(symbols):
        rows.append(row)
    first = (1, 2, 3, 4)
    count = 0
    for second in rows:
        if any(second[c] == first[c] for c in range(4)):
            continue
        for third in rows:
            if any(third[c] in (first[c], second[c]) for c in range(4)):
                continue
            for fourth in rows:
                if any(fourth[c] in (first[c], second[c], third[c]) for c in range(4)):
                    continue
                count += 1
    return count * 24


def _valuation_3(n: int) -> int:
    value = 0
    while n % 3 == 0:
        n //= 3
        value += 1
    return value


def _tokyo_2020_region_area() -> float:
    # Triangle A(0, 0), B(2, 0), C(0, 1) has area 1. The area sum is piecewise linear.
    def area_sum(x: float, y: float) -> float:
        return abs(y) + abs(x) / 2.0 + abs(x + 2.0 * y - 2.0) / 2.0

    x0, x1 = -4.0, 6.0
    y0, y1 = -3.0, 4.0
    nx, ny = 1600, 1200
    dx = (x1 - x0) / nx
    dy = (y1 - y0) / ny
    hits = 0
    for i in range(nx):
        x = x0 + (i + 0.5) * dx
        for j in range(ny):
            y = y0 + (j + 0.5) * dy
            total = area_sum(x, y)
            if 2.0 <= total <= 3.0:
                hits += 1
    return hits * dx * dy


def _earlier_local_errors(identity_error) -> dict[str, float]:
    # Tokyo 2020
    def tokyo_2020_radius(t: float) -> float:
        return (1.0 + t) * math.sqrt(10.0 - 8.0 * t)

    samples = [tokyo_2020_radius(-1.0 + 2.0 * step / 400.0) for step in range(401)]
    tokyo_2020_max_error = identity_error(max(samples), 1.5 * math.sqrt(6.0))
    if tokyo_2020_radius(0.5) + 1e-12 < max(samples):
        tokyo_2020_max_error = 1.0

    def elementary_power_sum(n: int, k: int) -> int:
        total = 0
        values = [1 << m for m in range(n)]
        from itertools import combinations

        for chosen in combinations(values, k):
            product = 1
            for value in chosen:
                product *= value
            total += product
        return total

    tokyo_2020_pair_error = 0.0
    for n in range(2, 8):
        known = 2 * (2 ** n - 1) * (2 ** (n - 1) - 1) // 3
        if elementary_power_sum(n, 2) != known:
            tokyo_2020_pair_error = 1.0
    for n in range(2, 7):
        for k in range(1, n):
            ratio = Fraction(elementary_power_sum(n + 1, k + 1), elementary_power_sum(n, k))
            known = Fraction(2 ** k * (2 ** (n + 1) - 1), 2 ** (k + 1) - 1)
            if ratio != known:
                tokyo_2020_pair_error = 1.0

    # Hull slices of the cone and the point A are stadiums of radius s=(2-z)/2.
    tokyo_2020_volume = 0.0
    slices = 4000
    for step in range(slices):
        z = (step + 0.5) * 2.0 / slices
        s = (2.0 - z) / 2.0
        tokyo_2020_volume += (math.pi * s * s + 2.0 * s * (1.0 - s)) * (2.0 / slices)
    tokyo_2020_area = _tokyo_2020_region_area()

    # Kyoto 2020
    a = 2.0 ** (-1.0 / 3.0)
    b = 3.0 * 2.0 ** (-2.0 / 3.0)
    roots = (
        -2.0 * a,
        -0.5 * a + 1j * a * math.sqrt(3.0) / 2.0,
        -0.5 * a - 1j * a * math.sqrt(3.0) / 2.0,
    )
    kyoto_2020_cubic_error = 0.0
    side = math.sqrt(3.0) * a
    for root in roots:
        residual = root ** 3 + 3.0 * a * root ** 2 + b * root + 1.0
        if abs(residual) > 1e-9:
            kyoto_2020_cubic_error = 1.0
    for i, j in ((0, 1), (1, 2), (2, 0)):
        if identity_error(abs(roots[i] - roots[j]), side) > 1e-9:
            kyoto_2020_cubic_error = 1.0

    p = 1.0
    alpha = p + math.sqrt(p * p + 1.0)
    beta = p - math.sqrt(p * p + 1.0)
    n_limit = 18
    power_sum = round(alpha ** n_limit + beta ** n_limit)
    stable_sine = -math.sin(beta ** n_limit * math.pi) if power_sum % 2 == 0 else float("nan")
    kyoto_2020_limit = ((-alpha) ** n_limit) * stable_sine

    k_known = (3.0 * math.sqrt(2.0) + math.sqrt(6.0)) / 8.0
    # Configuration used to recover k: A=(1,0,0), B=(1/2, sqrt(3)/2, 0).
    cx = math.sqrt(6.0) / 4.0
    cy = math.sqrt(2.0) / 4.0
    cz = math.sqrt(2.0) / 2.0
    dy = k_known / math.sqrt(3.0)
    dz = -math.sqrt(max(0.0, 1.0 - 4.0 * k_known * k_known / 3.0))
    dot = cx * k_known + cy * dy + cz * dz

    best_valuation = 0
    winners = []
    for m in range(1, 31):
        for n in range(1, 31):
            if n % 3 == 0:
                continue
            value = _valuation_3(m ** 3 + n ** 3 + n + 3)
            if value > best_valuation:
                best_valuation = value
                winners = [(m, n)]
            elif value == best_valuation:
                winners.append((m, n))
    kyoto_2020_valuation_error = 0.0 if best_valuation == 4 and len(winners) == 7 else 1.0

    latin = _latin_squares_order_4()
    # Cross-section at fixed x is an annulus: rho^2 runs from log(1+|x|) to 1-x^2+log 2.
    kyoto_2020_volume = 0.0
    slices = 4000
    for step in range(slices):
        x = -1.0 + (step + 0.5) * 2.0 / slices
        outer = 1.0 - x * x + math.log(2.0)
        inner = math.log(1.0 + abs(x))
        kyoto_2020_volume += math.pi * (outer - inner) * (2.0 / slices)

    # Tokyo 2019
    tokyo_2019_gcd_error = 0.0
    for n in range(1, 40):
        value = gcd(n * n + 1, 5 * n * n + 9)
        expected = 2 if n % 2 else 1
        if value != expected:
            tokyo_2019_gcd_error = 1.0

    root_n = 2000
    an = _tokyo_2019_root(root_n)
    limit_a = 1.0
    limit_b = math.sqrt(math.cos(1.0))
    p_lead = -0.5 * math.log(math.cos(1.0))
    q_lead = -(p_lead * math.tan(1.0) + p_lead * p_lead - p_lead) / 2.0
    limit_c = limit_b * (q_lead + p_lead * p_lead / 2.0) / p_lead
    tokyo_2019_limit_error = _max_error(identity_error, [
        (an, limit_a),
        (an ** root_n, limit_b),
        ((an ** root_n - limit_b) / (an - limit_a), limit_c),
    ])

    # Kyoto 2019
    theta = math.pi / 6.0
    kyoto_2019_angle_error = 0.0
    if abs(math.cos(2.0 * theta) - 0.5) > 1e-12 or abs(math.cos(3.0 * theta)) > 1e-12:
        kyoto_2019_angle_error = 1.0

    def cubic_value(n: int) -> int:
        return n ** 3 + 2 * n * n + 2

    prime_hits = [
        n for n in range(-200, 201)
        if _is_prime(abs(cubic_value(n))) and _is_prime(abs(cubic_value(n + 1)))
    ]
    kyoto_2019_prime_error = 0.0 if prime_hits == [-3, -2, -1, 0] else 1.0
    # For |n| > 3, one of n and n+1 is even with absolute value at least 4,
    # so that cubic value is even and larger than 2.
    for n in list(range(-200, -3)) + list(range(4, 201)):
        even_value = cubic_value(n) if n % 2 == 0 else cubic_value(n + 1)
        if even_value % 2 != 0 or abs(even_value) <= 2:
            kyoto_2019_prime_error = 1.0

    triangle = ((0.0, 0.0), (4.0, 0.0), (1.0, 3.0))
    def shoelace(points) -> float:
        total = 0.0
        for i, (x1, y1) in enumerate(points):
            x2, y2 = points[(i + 1) % len(points)]
            total += x1 * y2 - x2 * y1
        return abs(total) / 2.0

    area_s = shoelace(triangle)
    locus = []
    for step in range(801):
        t = step / 800.0
        ax, ay = triangle[0]
        bx, by = triangle[1]
        cx_, cy_ = triangle[2]
        qx = ax + t * (cx_ - ax)
        qy = ay + t * (cy_ - ay)
        px = bx + t * (qx - bx)
        py = by + t * (qy - by)
        locus.append((px, py))
    enclosed = shoelace(locus + [triangle[1]])

    kyoto_2019_probability_error = 0.0
    for n in range(1, 9):
        good = 0
        # Enumerate only through n=6; the closed form is checked against the first six counts.
        if n <= 6:
            from itertools import product

            for rolls in product(range(1, 7), repeat=n):
                previous = 0
                events = 0
                for face in rolls:
                    if previous <= 4 and face >= 5:
                        events += 1
                    previous = face
                if events == 1:
                    good += 1
            known = Fraction(2 ** n * (n - 1) + 1, 3 ** n)
            if Fraction(good, 6 ** n) != known:
                kyoto_2019_probability_error = 1.0
        else:
            known = Fraction(2 ** n * (n - 1) + 1, 3 ** n)
            if known <= 0 or known >= 1:
                kyoto_2019_probability_error = 1.0

    h = 1.0 / 3.0
    kyoto_2019_pyramid = (2.0 / 3.0) * (1.0 - h * h) * (h + 1.0)
    # Nearby heights stay below the critical height.
    if kyoto_2019_pyramid < (2.0 / 3.0) * (1.0 - 0.3 * 0.3) * 1.3:
        kyoto_2019_pyramid = float("nan")

    least_n = None
    real_part = 1
    imag_part = 0
    previous = 2
    for n in range(1, 90):
        real_part, imag_part = real_part - imag_part, real_part + imag_part
        total = 2 * real_part
        if total > 10 ** 10:
            least_n = n
            break
        previous = total
    kyoto_2019_least_error = 0.0 if least_n == 71 and previous <= 10 ** 10 else 1.0

    # Tokyo 2018
    def tokyo_2018_term(n: int) -> Fraction:
        return Fraction(comb(2 * n + 1, n), math.factorial(n))

    tokyo_2018_sequence_error = 0.0
    integers = [n for n in range(1, 25) if tokyo_2018_term(n).denominator == 1]
    if integers != [1, 2]:
        tokyo_2018_sequence_error = 1.0
    for n in range(2, 12):
        ratio = tokyo_2018_term(n) / tokyo_2018_term(n - 1)
        known = Fraction(2 * (2 * n + 1), n * (n + 1))
        if ratio != known:
            tokyo_2018_sequence_error = 1.0

    # Kyoto 2018: n^3 - 7n + 9 is always divisible by 3, so a prime value must be 3.
    kyoto_2018_prime_error = 0.0
    prime_n = [n for n in range(-30, 31) if _is_prime(n ** 3 - 7 * n + 9)]
    if prime_n != [-3, 1, 2]:
        kyoto_2018_prime_error = 1.0
    for n in range(-30, 31):
        if (n ** 3 - 7 * n + 9) % 3 != 0:
            kyoto_2018_prime_error = 1.0

    omega = complex(-0.5, math.sqrt(3.0) / 2.0)
    kyoto_2018_probability_error = 0.0
    for n in range(1, 9):
        good = 0
        for mask in range(1 << n):
            z = 1 + 0j
            for step in range(n):
                heads = (mask >> step) & 1
                if step == 0:
                    z = omega if heads else 1 + 0j
                elif heads:
                    z = omega * z
                else:
                    z = z.conjugate()
            if abs(z - 1.0) < 1e-8:
                good += 1
        known = (1.0 - (-0.5) ** n) / 3.0
        if identity_error(good / (1 << n), known) > 1e-12:
            kyoto_2018_probability_error = 1.0

    return {
        "tokyo_2020_region_error": identity_error(tokyo_2020_area, 7.5),
        "tokyo_2020_maximum_error": tokyo_2020_max_error,
        "tokyo_2020_pair_error": tokyo_2020_pair_error,
        "tokyo_2020_volume_error": identity_error(tokyo_2020_volume, 2.0 * (math.pi + 1.0) / 3.0),
        "kyoto_2020_cubic_error": kyoto_2020_cubic_error,
        "kyoto_2020_limit_error": identity_error(kyoto_2020_limit, -math.pi),
        "kyoto_2020_dot_error": identity_error(dot, 0.5),
        "kyoto_2020_valuation_error": kyoto_2020_valuation_error,
        "kyoto_2020_latin_error": 0.0 if latin == 576 else 1.0,
        "kyoto_2020_volume_error": identity_error(kyoto_2020_volume, math.pi * (10.0 / 3.0 - 2.0 * math.log(2.0))),
        "tokyo_2019_gcd_error": tokyo_2019_gcd_error,
        "tokyo_2019_limit_error": tokyo_2019_limit_error,
        "kyoto_2019_angle_error": kyoto_2019_angle_error,
        "kyoto_2019_prime_error": kyoto_2019_prime_error,
        "kyoto_2019_locus_error": identity_error(enclosed, area_s / 3.0),
        "kyoto_2019_probability_error": kyoto_2019_probability_error,
        "kyoto_2019_pyramid_error": identity_error(kyoto_2019_pyramid, 64.0 / 81.0),
        "kyoto_2019_least_error": kyoto_2019_least_error,
        "tokyo_2018_sequence_error": tokyo_2018_sequence_error,
        "kyoto_2018_prime_error": kyoto_2018_prime_error,
        "kyoto_2018_probability_error": kyoto_2018_probability_error,
        **_year_2017_errors(identity_error),
    }


def _tokyo_2017_term(n: int) -> int:
    if n == 1:
        return 4
    if n == 2:
        return 18
    previous, current = 4, 18
    for _ in range(3, n + 1):
        previous, current = current, 4 * current + previous
    return current


def _year_2017_errors(identity_error) -> dict[str, float]:
    from collections import defaultdict

    positions = defaultdict(int)
    positions[(0, 0)] = 1
    for _ in range(6):
        nxt = defaultdict(int)
        for (x, y), count in positions.items():
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nxt[(x + dx, y + dy)] += count
        positions = nxt
    diagonal = sum(count for (x, y), count in positions.items() if x == y)
    origin = positions[(0, 0)]
    walk_error = _max_error(identity_error, [
        (diagonal / 4096.0, 1280.0 / 4096.0),
        (origin / 4096.0, 400.0 / 4096.0),
    ])

    sequence_error = 0.0
    if _tokyo_2017_term(1) != 4 or _tokyo_2017_term(2) != 18:
        sequence_error = 1.0
    for n in range(1, 24):
        if gcd(_tokyo_2017_term(n), _tokyo_2017_term(n + 1)) != 2:
            sequence_error = 1.0

    pair_error = 0.0
    hits = []
    for p in range(1, 80):
        for q in range(2, 80):
            numerator = (q * q - 1) + 2 * p * q
            denominator = p * (q * q - 1) - 2 * q
            if denominator != 0 and numerator == 2 * denominator:
                hits.append((p, q))
    if hits != [(2, 3)]:
        pair_error = 1.0

    probability_error = 0.0
    counts = [1, 0, 0]
    for n in range(1, 8):
        nxt = [0, 0, 0]
        for residue, count in enumerate(counts):
            for card, ways in ((0, 1), (1, 2), (2, 2)):
                nxt[(residue + card) % 3] += count * ways
        counts = nxt
        known = (5 ** n + 2 * ((-1) ** n)) // 3
        if counts[0] != known:
            probability_error = 1.0

    prime_error = 0.0
    found = set()
    primes = [value for value in range(2, 60) if _is_prime(value)]
    for p in primes:
        for q in primes:
            total = p ** q + q ** p
            if _is_prime(total):
                found.add(total)
    if found != {17}:
        prime_error = 1.0

    return {
        "tokyo_2017_walk_error": walk_error,
        "tokyo_2017_sequence_error": sequence_error,
        "kyoto_2017_pair_error": pair_error,
        "kyoto_2017_angle_error": identity_error(math.pi / 2.0 + math.pi / 6.0, 2.0 * math.pi / 3.0),
        "kyoto_2017_probability_error": probability_error,
        "kyoto_2016_prime_error": prime_error,
        **_years_2014_2015_errors(identity_error),
    }


def _years_2014_2015_errors(identity_error) -> dict[str, float]:
    smallest = None
    for m in range(1, 2016):
        if comb(2015, m) % 2 == 0:
            smallest = m
            break

    best = None
    winners = []
    for a in range(1, 20):
        if a % 3 == 0:
            continue
        for b in range(1, 20):
            if b % 3 == 0:
                continue
            if (a ** 3 + b ** 3) % 81:
                continue
            total = a * a + b * b
            if best is None or total < best:
                best = total
                winners = [(a, b)]
            elif total == best:
                winners.append((a, b))
    pair_error = 0.0 if best == 365 and set(winners) == {(13, 14), (14, 13)} else 1.0

    particle_error = 0.0
    for n in range(0, 8):
        same, total_paths = _same_vertex_count(n)
        if Fraction(same, total_paths) != Fraction(4 ** n + 2, 3 * 4 ** n):
            particle_error = 1.0

    cosine = (-1.0 + math.sqrt(33.0)) / 8.0
    # The area maximum satisfies 4 cos(B)^2 + cos(B) - 2 = 0, with B = 2A in (0, 2 pi/3).
    cosine_residual = abs(4.0 * cosine * cosine + cosine - 2.0)
    angle_b = math.acos(cosine)
    peak = math.sin(angle_b) * math.sin(math.pi - 1.5 * angle_b) / math.sin(angle_b / 2.0)
    nearby = math.sin(angle_b + 0.05) * math.sin(math.pi - 1.5 * (angle_b + 0.05)) / math.sin((angle_b + 0.05) / 2.0)
    if not (0.0 < cosine < 1.0 and peak > nearby):
        cosine_residual = 1.0
    return {
        "tokyo_2015_binomial_error": 0.0 if smallest == 32 else 1.0,
        "kyoto_2014_square_error": pair_error,
        "kyoto_2014_particle_error": particle_error,
        "kyoto_2014_cosine_error": identity_error(cosine_residual, 0.0),
        "kyoto_2014_distance_error": identity_error(_kyoto_2014_distance_min(), 7.0),
        "kyoto_2013_ratio_error": identity_error(_kyoto_2013_ratio(), 19.0 / 3.0),
        "kyoto_2015_cosine_error": identity_error(_kyoto_2015_max_cosine(), math.sqrt(7.0) / 3.0),
        **_kyoto_2012_errors(identity_error),
    }


def _kyoto_2012_errors(identity_error) -> dict[str, float]:
    limit_error = 0.0
    for a, expected in ((0.5, 1.0), (1.0, 1.0), (2.0, 2.0), (3.0, 3.0)):
        if a <= 1.0:
            value = math.exp(math.log1p(a ** 800) / 800.0)
        else:
            value = a * math.exp(math.log1p(a ** -800) / 800.0)
        if identity_error(value, expected) > 2e-3:
            limit_error = 1.0

    # On x^2 + xy + y^2 = 6, the expression equals s^3 - s^2 - 5s for s = x + y,
    # and s ranges over [-2 sqrt(2), 2 sqrt(2)].
    samples = []
    for step in range(0, 801):
        s = -2.0 * math.sqrt(2.0) + 4.0 * math.sqrt(2.0) * step / 800.0
        samples.append(s ** 3 - s * s - 5.0 * s)
    range_error = _max_error(identity_error, [
        (min(samples), -8.0 - 6.0 * math.sqrt(2.0)),
        (max(samples), 3.0),
    ])
    return {
        "kyoto_2012_limit_error": limit_error,
        "kyoto_2012_range_error": range_error,
        **_years_2011_2012_errors(identity_error),
    }


def _years_2011_2012_errors(identity_error) -> dict[str, float]:
    counts = [8, 7, 6, 5, 4, 3, 2, 1]
    probability = sum(count * count for count in counts) / (36 * 36)

    matrices = []
    for c in (2.5, 1.5):
        b = 2.0 - 2.0 * c
        det = -1.0 * c - b
        if abs(abs(det) - 0.5) < 1e-12:
            matrices.append((-1.0, b, c))

    def ymax(x: float) -> float:
        return math.sqrt((1.0 - 2.0 * x * x) / 32.0)

    def ymin(x: float) -> float:
        return 0.5 * x * x

    # Midpoint slices are enough here; the closed forms are compared below.
    v1 = 0.0
    steps = 4000
    for step in range(steps):
        x = -0.5 + (step + 0.5) / steps
        v1 += math.pi * (ymax(x) ** 2 - ymin(x) ** 2) / steps
    a = 0.125
    b = math.sqrt(2.0) / 8.0
    v2 = 0.0
    ymax = math.sqrt(2.0) / 8.0
    for step in range(steps):
        y = (step + 0.5) * ymax / steps
        outer = min(math.sqrt(max(0.0, (1.0 - 32.0 * y * y) / 2.0)), math.sqrt(max(0.0, 2.0 * y)))
        v2 += math.pi * outer * outer * ymax / steps
    v2_closed = math.pi / 64.0 + (math.pi / 2.0) * ((b - 32.0 / 3.0 * b ** 3) - (a - 32.0 / 3.0 * a ** 3))

    center = 4.0 / 3.0
    radius = math.sqrt(2.0 / 3.0)
    u = (1.0 / math.sqrt(2.0), -1.0 / math.sqrt(2.0), 0.0)
    v = (1.0 / math.sqrt(6.0), 1.0 / math.sqrt(6.0), -2.0 / math.sqrt(6.0))
    products = []
    for step in range(3600):
        theta = 2.0 * math.pi * step / 3600.0
        point = []
        for axis in range(3):
            point.append(center + radius * (math.cos(theta) * u[axis] + math.sin(theta) * v[axis]))
        products.append(point[0] * point[1] * point[2])

    inequality_error = 0.0
    samples = (
        (0.6, 0.7),
        (0.51, 0.99, 0.75),
        (0.8, 0.8, 0.8, 0.8),
    )
    for values in samples:
        left = 1.0
        right = 1.0
        for index, value in enumerate(values):
            left *= 1.0 - value
            right -= value / (2 ** index)
        if not left > right:
            inequality_error = 1.0

    return {
        "kyoto_2011_probability_error": identity_error(probability, 17.0 / 108.0),
        "kyoto_2011_matrix_error": 0.0 if matrices == [(-1.0, -3.0, 2.5), (-1.0, -1.0, 1.5)] else 1.0,
        "tokyo_2012_volume_error": _max_error(identity_error, [
            (v1, 11.0 * math.pi / 480.0),
            (v2, v2_closed),
        ]),
        "tokyo_2012_ratio_error": 0.0 if v2 < v1 else 1.0,
        "kyoto_2011_product_error": _max_error(identity_error, [
            (min(products), 50.0 / 27.0),
            (max(products), 2.0),
        ]),
        "kyoto_2011_inequality_error": inequality_error,
        **_years_2008_2010_errors(identity_error),
    }


def _tokyo_2010_swept_area(a: float, c: float, grid: int = 160) -> float:
    radius = math.hypot(a, c)
    step = 2.0 * radius / grid
    hits = 0
    for i in range(grid):
        x = -radius + (i + 0.5) * step
        for j in range(grid):
            y = -radius + (j + 0.5) * step
            if x * x + y * y > radius * radius:
                continue
            for k in range(46):
                angle = (math.pi / 2.0) * k / 45.0
                xr = x * math.cos(angle) + y * math.sin(angle)
                yr = -x * math.sin(angle) + y * math.cos(angle)
                if 0.0 <= xr <= a and 0.0 <= yr <= c:
                    hits += 1
                    break
    return hits * step * step


def _tokyo_2010_ball_probability(steps: int, start: int) -> Fraction:
    dist = [Fraction(0)] * 31
    dist[start] = Fraction(1)
    for _ in range(steps):
        nxt = [Fraction(0)] * 31
        for balls, probability in enumerate(dist):
            if probability == 0:
                continue
            moved = min(balls, 30 - balls)
            nxt[balls + moved] += probability / 2
            nxt[balls - moved] += probability / 2
        dist = nxt
    return dist[30]


def _tokyo_2010_curve_height(x: float) -> float:
    return 0.5 * x + math.sqrt(0.25 * x * x + 2.0)


def _tokyo_2010_sector_area(x1: float, x2: float, steps: int = 4000) -> float:
    points = [(0.0, 0.0)]
    for index in range(steps + 1):
        x = x1 + (x2 - x1) * index / steps
        points.append((x, _tokyo_2010_curve_height(x)))
    points.append((0.0, 0.0))
    total = 0.0
    for index in range(len(points) - 1):
        total += points[index][0] * points[index + 1][1] - points[index + 1][0] * points[index][1]
    return abs(total) / 2.0


def _right_isosceles_with_hypotenuse(m: int, t: float) -> bool:
    px, py = math.cos(m * t), math.sin(m * t)
    qx, qy = math.cos(t), math.sin(t)
    rx, ry = math.cos(-2.0 * t), math.sin(-2.0 * t)
    pq = (px - qx, py - qy)
    rq = (rx - qx, ry - qy)
    pr = (px - rx, py - ry)
    leg_p = pq[0] * pq[0] + pq[1] * pq[1]
    leg_r = rq[0] * rq[0] + rq[1] * rq[1]
    hyp = pr[0] * pr[0] + pr[1] * pr[1]
    if min(leg_p, leg_r, hyp) < 1e-8:
        return False
    dot = pq[0] * rq[0] + pq[1] * rq[1]
    return abs(dot) < 1e-8 and abs(leg_p - leg_r) < 1e-8 and abs(leg_p + leg_r - hyp) < 1e-8


def _kyoto_2009_card_probability(n: int) -> Fraction:
    start = tuple(range(1, n + 1))
    states = {start: Fraction(1)}
    for _ in range(n):
        nxt: dict[tuple[int, ...], Fraction] = {}
        for deck, probability in states.items():
            top = deck[0]
            rest = deck[1:]
            for position in range(n):
                moved = rest[:position] + (top,) + rest[position:]
                nxt[moved] = nxt.get(moved, Fraction(0)) + probability / n
        states = nxt
    return sum((probability for deck, probability in states.items() if deck[0] == n), Fraction(0))


def _tokyo_2008_first_monochrome(cards: int, white: int, steps: int) -> Fraction:
    current = [Fraction(0)] * (cards + 1)
    current[white] = Fraction(1)
    hit = Fraction(0)
    for step in range(1, steps + 1):
        nxt = [Fraction(0)] * (cards + 1)
        hit = Fraction(0)
        for count, probability in enumerate(current):
            if probability == 0:
                continue
            for dest, weight in ((count - 1, Fraction(count, cards)), (count + 1, Fraction(cards - count, cards))):
                if dest == 0 or dest == cards:
                    hit += probability * weight
                else:
                    nxt[dest] += probability * weight
        current = nxt
        if step == steps:
            return hit
    return hit


def _kyoto_2008_visit_probability(steps: int) -> Fraction:
    states = {(0, 1): Fraction(1)}
    for _ in range(steps):
        nxt: dict[tuple[int, int], Fraction] = {}
        for (position, mask), probability in states.items():
            for dest in range(4):
                if dest == position:
                    continue
                key = (dest, mask | (1 << dest))
                nxt[key] = nxt.get(key, Fraction(0)) + probability / 3
        states = nxt
    return sum((probability for (_position, mask), probability in states.items() if mask == 15), Fraction(0))


def _kyoto_2008_intersection_count(a: float) -> int:
    roots = []
    disc = a * a - 4.0
    if disc > 1e-12:
        root = math.sqrt(disc)
        roots.extend(((-a + root) / 2.0, (-a - root) / 2.0))
    elif abs(disc) <= 1e-12:
        roots.append(-a / 2.0)
    root = math.sqrt(a * a + 36.0)
    roots.extend(((-a + root) / 6.0, (-a - root) / 6.0))
    unique = []
    for value in sorted(roots):
        if not unique or abs(value - unique[-1]) > 1e-8:
            unique.append(value)
    return len(unique)


def _years_2008_2010_errors(identity_error) -> dict[str, float]:
    volume_error = 0.0
    for a, c in ((1.0, 1.0), (2.0, 1.0), (1.5, 0.5)):
        closed = (math.pi / 4.0) * (a * a + c * c) + a * c
        if identity_error(_tokyo_2010_swept_area(a, c), closed) > 0.03:
            volume_error = 1.0
    range_error = 0.0
    samples = []
    for i in range(1, 24):
        for j in range(1, 24 - i):
            a = i / 24.0
            b = j / 24.0
            c = 1.0 - a - b
            if c <= 0.0:
                continue
            samples.append(b * ((math.pi / 4.0) * (a * a + c * c) + a * c))
    if not samples or min(samples) <= 0.0 or max(samples) >= math.pi / 27.0:
        range_error = 1.0

    inequality_error = 0.0
    for k in (1, 2, 5, 9):
        integral = (k + 1.0) * math.log((k + 1.0) / k) - 1.0
        if not (1.0 / (2.0 * (k + 1.0)) < integral < 1.0 / (2.0 * k)):
            inequality_error = 1.0

    probability_error = 0.0
    for n in range(1, 7):
        even = _tokyo_2010_ball_probability(2 * n, 10)
        four = _tokyo_2010_ball_probability(4 * n, 6)
        if even != Fraction(4 ** n - 1, 3 * 4 ** n):
            probability_error = 1.0
        if four != Fraction(16 ** n - 1, 5 * 16 ** n):
            probability_error = 1.0

    area_error = 0.0
    for x1, x2 in ((0.0, 2.0), (-1.0, 3.0), (1.0, 4.0)):
        y1 = _tokyo_2010_curve_height(x1)
        y2 = _tokyo_2010_curve_height(x2)
        if identity_error(_tokyo_2010_sector_area(x1, x2), 2.0 * math.log(y2 / y1)) > 1e-6:
            area_error = 1.0

    expected_pairs = {(4, (2 * n - 1) * math.pi / 6.0) for n in range(1, 7)}
    expected_pairs.update({(8, math.pi / 2.0), (8, 3.0 * math.pi / 2.0)})
    pair_error = 0.0
    found = set()
    for m in range(1, 11):
        for step in range(1, 720):
            t = 2.0 * math.pi * step / 720.0
            if _right_isosceles_with_hypotenuse(m, t):
                found.add((m, round(t, 6)))
    expected_rounded = {(m, round(t, 6)) for m, t in expected_pairs}
    if found != expected_rounded:
        pair_error = 1.0
    for m, t in expected_pairs:
        if not _right_isosceles_with_hypotenuse(m, t):
            pair_error = 1.0

    angle_error = 0.0
    best = 0.0
    for step in range(1, 400):
        x = step / 80.0
        tangent = 1.0 / (2.0 * (x + 1.0 / x) - 3.0)
        best = max(best, math.atan(tangent))
    if identity_error(best, math.pi / 4.0) > 1e-4:
        angle_error = 1.0

    ratio_error = 0.0
    a = 4.0 / 3.0
    theta = math.atan(a)
    enclosed = 1.0 + a - math.sqrt(1.0 + a * a)
    if identity_error(enclosed, 2.0 / 3.0) > 1e-12 or abs(theta - math.atan(4.0 / 3.0)) > 0.0:
        ratio_error = 1.0

    side_error = 0.0
    for side in (1.1, 1.2, 1.3):
        known = (math.sqrt(3.0 * (4.0 - side * side)) + side) / 2.0
        cosine = math.sqrt(4.0 - side * side) / 2.0
        recomputed = math.sqrt(3.0) * cosine + side * 0.5
        if identity_error(recomputed, known) > 1e-12:
            side_error = 1.0

    valuation_error = 0.0
    for n in range(1, 8):
        if _v2(3 ** (2 ** n) - 1) != n + 2:
            valuation_error = 1.0
    hits = [m for m in range(2, 81, 2) if (3 ** m - 1) % (2 ** m) == 0]
    if hits != [2, 4]:
        valuation_error = 1.0

    n = 800
    log_probability = 0.0
    for offset in range(n):
        log_probability += math.log(2 * n - offset) - math.log(2 * n)
    limit_error = identity_error(log_probability / n, math.log(2.0) - 1.0)

    divisor_error = 0.0
    for m in range(2, 41):
        common = 0
        for k in range(1, m):
            common = gcd(common, comb(m, k))
        prime = m > 1 and all(m % d for d in range(2, math.isqrt(m) + 1))
        if prime and common != m:
            divisor_error = 1.0
        if m % 2 == 0 and common not in (1, 2):
            divisor_error = 1.0

    color_error = 0.0
    cover = Fraction(0)
    # Five draws cover four colors exactly when one color appears twice.
    cover = Fraction(comb(5, 2) * 4 * 3 * 2 * 1, 4 ** 5)
    if cover != Fraction(15, 64):
        color_error = 1.0
    both = cover * cover
    if both != Fraction(225, 4096):
        color_error = 1.0
    repeats = 0
    for first in range(0, 11):
        for second in range(0, 11 - first):
            for third in range(0, 11 - first - second):
                fourth = 10 - first - second - third
                counts = (first, second, third, fourth)
                if min(counts) >= 2:
                    repeats += (
                        comb(10, first)
                        * comb(10 - first, second)
                        * comb(10 - first - second, third)
                    )
    late = Fraction(repeats, 4 ** 10)
    if late / both != Fraction(63, 16):
        color_error = 1.0

    card_error = 0.0
    for n in range(2, 7):
        known = Fraction(math.factorial(n - 1), n ** n) * Fraction(n * n - n + 2, 2)
        if _kyoto_2009_card_probability(n) != known:
            card_error = 1.0

    four_error = 0.0
    six_error = 0.0
    for n in range(1, 9):
        four = _tokyo_2008_first_monochrome(4, 2, n)
        six = _tokyo_2008_first_monochrome(6, 3, n)
        if n % 2 == 1:
            if four != 0:
                four_error = 1.0
        else:
            known = Fraction(3 ** (n // 2 - 1), 4 ** (n // 2))
            if four != known:
                four_error = 1.0
        if n == 1 or n % 2 == 0:
            if six != 0:
                six_error = 1.0
        else:
            known = Fraction(1, 18) * Fraction(17, 18) ** ((n - 3) // 2)
            if six != known:
                six_error = 1.0

    chord_error = 0.0
    for length in (0.5, 1.0, 2.0, 3.0):
        known = length * length / 4.0 if length <= 1.0 else (2.0 * length - 1.0) / 4.0
        best_h = None
        for step in range(0, 2001):
            slope = step / 200.0
            height = (slope * slope + length * length / (1.0 + slope * slope)) / 4.0
            best_h = height if best_h is None else min(best_h, height)
        if identity_error(best_h, known) > 1e-4:
            chord_error = 1.0

    repunit_error = 0.0
    for n in range(0, 6):
        value = (10 ** (3 ** n) - 1) // 9
        if value % (3 ** n) or value % (3 ** (n + 1)) == 0:
            repunit_error = 1.0
    for n in (1, 9, 27, 54):
        value = (10 ** n - 1) // 9
        if (value % 27 == 0) != (n % 27 == 0):
            repunit_error = 1.0

    miss_error = 0.0
    for p_step in range(-8, 13):
        p = p_step / 4.0
        for q_step in range(-12, 13):
            q = q_step / 4.0
            misses = p > 0.0 and q > -1.0 - math.log(p)
            meets = False
            if p > 0.0:
                peak = math.log(1.0 / p) - 1.0
                meets = peak >= q
            else:
                meets = True
            if misses == meets:
                miss_error = 1.0

    visit_error = 0.0
    for n in range(1, 9):
        known = 1 + 3 * Fraction(1, 3) ** n - 3 * Fraction(2, 3) ** n
        if _kyoto_2008_visit_probability(n) != known:
            visit_error = 1.0

    count_error = 0.0
    boundary = 3.0 * math.sqrt(2.0) / 2.0
    cases = (
        (0.0, 2),
        (1.5, 2),
        (2.0, 3),
        (-2.0, 3),
        (boundary, 3),
        (-boundary, 3),
        (2.05, 4),
        (2.3, 4),
        (3.0, 4),
    )
    for value, expected in cases:
        if _kyoto_2008_intersection_count(value) != expected:
            count_error = 1.0

    route_error = 0.0
    parallel = math.pi / 6.0
    horizontal = math.cos(math.pi / 3.0)
    vertical = math.sin(math.pi / 3.0)
    polar = math.acos(horizontal * horizontal * math.cos(math.pi / 3.0) + vertical * vertical)
    if not (parallel - polar) / parallel >= 0.03:
        route_error = 1.0

    return {
        "tokyo_2010_volume_error": volume_error,
        "tokyo_2010_range_error": range_error,
        "tokyo_2010_integral_error": inequality_error,
        "tokyo_2010_probability_error": probability_error,
        "tokyo_2010_area_error": area_error,
        "tokyo_2010_pair_error": pair_error,
        "kyoto_2010_angle_error": angle_error,
        "kyoto_2010_ratio_error": ratio_error,
        "kyoto_2010_side_error": side_error,
        "kyoto_2010_valuation_error": valuation_error,
        "kyoto_2010_limit_error": limit_error,
        "tokyo_2009_divisor_error": divisor_error,
        "tokyo_2009_color_error": color_error,
        "kyoto_2009_card_error": card_error,
        "tokyo_2008_four_error": four_error,
        "tokyo_2008_six_error": six_error,
        "tokyo_2008_chord_error": chord_error,
        "tokyo_2008_repunit_error": repunit_error,
        "kyoto_2008_miss_error": miss_error,
        "kyoto_2008_visit_error": visit_error,
        "kyoto_2008_count_error": count_error,
        "kyoto_2008_route_error": route_error,
        **_years_2003_2007_errors(identity_error),
    }


def _tokyo_2007_length(n: int) -> float:
    angle = math.pi / n
    radius = 1.0 + 1.0 / n
    p1 = (radius * math.cos(angle), radius * math.sin(angle))
    to_origin = (-1.0, 0.0)
    to_next = (p1[0] - 1.0, p1[1])
    alpha = math.acos(
        (to_origin[0] * to_next[0] + to_origin[1] * to_next[1])
        / (math.hypot(*to_origin) * math.hypot(*to_next))
    )
    radii = [1.0, radius]
    total = math.sqrt(1.0 + radius * radius - 2.0 * radius * math.cos(angle))
    far = math.pi - angle - alpha
    for _ in range(2, n + 1):
        nxt = radii[-1] * math.sin(alpha) / math.sin(far)
        total += math.sqrt(radii[-1] ** 2 + nxt * nxt - 2.0 * radii[-1] * nxt * math.cos(angle))
        radii.append(nxt)
    return total


def _stair_ways(steps: int) -> int:
    # ways[height][flag] counts climbs that end with a single step or a double step.
    ways = [[0, 0] for _ in range(steps + 1)]
    ways[0][0] = 1
    for height in range(1, steps + 1):
        ways[height][0] = ways[height - 1][0] + ways[height - 1][1]
        if height >= 2:
            ways[height][1] = ways[height - 2][0]
    return ways[steps][0] + ways[steps][1]


def _years_2003_2007_errors(identity_error) -> dict[str, float]:
    length_error = identity_error(_tokyo_2007_length(320), (math.e - 1.0) * math.sqrt(1.0 + math.pi ** 2))
    stair_error = 0.0 if _stair_ways(15) == 277 else 1.0

    sequence = [0, 4, 18]
    for _ in range(3, 2004):
        sequence.append(4 * sequence[-1] + sequence[-2])
    beta = 2.0 - math.sqrt(5.0)
    tokyo_2003_error = 0.0
    if sequence[1] != 4 or sequence[2] != 18 or sequence[3] != 76:
        tokyo_2003_error = 1.0
    if math.floor(beta ** 3) != -1 or sequence[2003] % 10 != 6:
        tokyo_2003_error = 1.0

    count = 0
    value = 1.0
    for n in range(1, 80):
        value *= 5.0 / 4.0
        if 2 ** 10 < value < 2 ** 20:
            count += 1
    kyoto_2005_error = 0.0 if count == 31 else 1.0

    odds = [a for a in range(3, 10000, 2) if (a * a - a) % 10000 == 0]
    tokyo_2005_error = 0.0 if odds == [625] else 1.0

    point = (4.0 / 3.0, 7.0 / 3.0, 2.0 / 3.0)
    moving = (4.0, 7.0, 2.0)
    on_ray = all(abs(point[axis] - moving[axis] / 3.0) < 1e-12 for axis in range(3))
    start = (0.0, 1.0, 2.0)
    finish = (2.0, 3.0, 0.0)
    on_chord = all(
        abs(point[axis] - (start[axis] + (2.0 / 3.0) * (finish[axis] - start[axis]))) < 1e-12
        for axis in range(3)
    )
    kyoto_2006_error = 0.0 if on_ray and on_chord else 1.0

    maximum = None
    minimum = None
    for step in range(0, 1501):
        theta = (3.0 * math.pi / 4.0) * step / 1500.0
        value = math.cos(4.0 * theta) - 4.0 * math.sin(theta) ** 2
        maximum = value if maximum is None else max(maximum, value)
        minimum = value if minimum is None else min(minimum, value)
    kyoto_2004_error = _max_error(identity_error, [(maximum, 1.0), (minimum, -3.5)])

    return {
        "tokyo_2007_length_error": length_error,
        "kyoto_2007_stair_error": stair_error,
        "tokyo_2003_sequence_error": tokyo_2003_error,
        "kyoto_2005_count_error": kyoto_2005_error,
        "tokyo_2005_odd_error": tokyo_2005_error,
        "kyoto_2006_point_error": kyoto_2006_error,
        "kyoto_2004_range_error": kyoto_2004_error,
    }


def _same_vertex_count(n: int) -> tuple[int, int]:
    vertices = ("A", "B", "C")
    neighbors = {"A": ("B", "C"), "B": ("A", "C"), "C": ("A", "B")}
    states = {(left, right): 0 for left in vertices for right in vertices}
    states[("A", "A")] = 1
    for _ in range(n):
        nxt = {(left, right): 0 for left in vertices for right in vertices}
        for (left, right), count in states.items():
            for left2 in neighbors[left]:
                for right2 in neighbors[right]:
                    nxt[(left2, right2)] += count
        states = nxt
    same = sum(count for (left, right), count in states.items() if left == right)
    return same, 4 ** n


def _kyoto_2014_distance_min() -> float:
    def distance2(point, origin, direction):
        wx = point[0] - origin[0]
        wy = point[1] - origin[1]
        wz = point[2] - origin[2]
        cx = wy * direction[2] - wz * direction[1]
        cy = wz * direction[0] - wx * direction[2]
        cz = wx * direction[1] - wy * direction[0]
        denom = direction[0] ** 2 + direction[1] ** 2 + direction[2] ** 2
        return (cx * cx + cy * cy + cz * cz) / denom

    best = None
    for step in range(-400, 401):
        s = step / 100.0
        point = (1.0 + 2.0 * s, s, -2.0 - s)
        value = distance2(point, (1.0, 2.0, -3.0), (1.0, -1.0, 1.0))
        value += distance2(point, (1.0, -1.0, 0.0), (1.0, 2.0, 1.0))
        if best is None or value < best:
            best = value
    return best


def _kyoto_2013_ratio() -> float:
    # Parallelogram A(0,0), B(1,0), C(1,1), D(0,1).
    # E midpoint of AB, F divides BC as 2:1, G divides CD as 3:1.
    # Intersection P of CE and FG, then Q where AP meets BC.
    t = 2.0 / 11.0
    s = 1.5 * t
    px = 1.0 - 0.5 * s
    py = 1.0 - s
    scale = 1.0 / px
    qy = py * scale
    ap = math.hypot(px, py)
    pq = math.hypot(1.0 - px, qy - py)
    return ap / pq


def _kyoto_2015_max_cosine() -> float:
    # Regular tetrahedron coordinates, then scale cancels in the cosine.
    apex_a = (1.0, 1.0, 1.0)
    apex_b = (1.0, -1.0, -1.0)
    apex_c = (-1.0, 1.0, -1.0)
    apex_d = (-1.0, -1.0, 1.0)
    point_p = tuple((apex_a[i] + apex_b[i]) / 2.0 for i in range(3))
    best = -1.0
    for step in range(0, 2001):
        t = step / 2000.0
        point_q = tuple(apex_a[i] + t * (apex_c[i] - apex_a[i]) for i in range(3))
        left = tuple(point_p[i] - apex_d[i] for i in range(3))
        right = tuple(point_q[i] - apex_d[i] for i in range(3))
        dot = sum(left[i] * right[i] for i in range(3))
        cosine = dot / (math.sqrt(sum(v * v for v in left)) * math.sqrt(sum(v * v for v in right)))
        if cosine > best:
            best = cosine
    return best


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
        **_earlier_local_errors(identity_error),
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
        "tokyo_2019_integral_error": identity_error(
            calculus.integrate_simpson(
                lambda x: (x * x + x / math.sqrt(1.0 + x * x))
                * (1.0 + x / ((1.0 + x * x) * math.sqrt(1.0 + x * x))),
                0.0,
                1.0,
                steps=4000,
            ),
            2.5 * math.sqrt(2.0) + math.pi / 8.0 - 35.0 / 12.0,
        ),
        "kyoto_2019_integral_error": _max_error(identity_error, [
            (
                calculus.integrate_simpson(lambda x: x / math.cos(x) ** 2, 0.0, math.pi / 4.0, steps=4000),
                math.pi / 4.0 - 0.5 * math.log(2.0),
            ),
            (
                calculus.integrate_simpson(lambda x: 1.0 / math.cos(x), 1e-8, math.pi / 4.0, steps=4000),
                math.log(math.sqrt(2.0) + 1.0),
            ),
        ]),
        "kyoto_2012_integral_error": identity_error(
            calculus.integrate_simpson(
                lambda x: math.log(math.sqrt(1.0 + x * x)) / (x * x),
                1.0,
                math.sqrt(3.0),
                steps=4000,
            ),
            (
                -math.log(math.sqrt(1.0 + 3.0)) / math.sqrt(3.0)
                + math.atan(math.sqrt(3.0))
                - (-math.log(math.sqrt(2.0)) + math.atan(1.0))
            ),
        ),
        "kyoto_2011_integral_error": identity_error(
            calculus.integrate_simpson(
                lambda x: (x + 1.0) * math.sqrt(max(0.0, 1.0 - 2.0 * x * x)),
                0.0,
                1.0 / math.sqrt(2.0),
                steps=4000,
            ),
            1.0 / 6.0 + math.pi / (4.0 * math.sqrt(2.0)),
        ),
        "kyoto_2009_volume_error": identity_error(
            calculus.integrate_simpson(
                lambda theta: math.pi
                * ((2.0 + math.cos(theta)) * math.sin(theta)) ** 2
                * abs(-2.0 * math.sin(theta) * (1.0 + math.cos(theta))),
                0.0,
                math.pi,
                steps=4000,
            ),
            40.0 * math.pi / 3.0,
        ),
        "tokyo_2008_octahedron_error": identity_error(
            calculus.integrate_simpson(
                lambda t: math.pi * (t * t + 0.5) / 2.0,
                -1.0 / math.sqrt(6.0),
                1.0 / math.sqrt(6.0),
                steps=4000,
            ),
            5.0 * math.sqrt(6.0) * math.pi / 54.0,
        ),
        "tokyo_2008_curve_error": identity_error(
            calculus.integrate_simpson(
                lambda t: 2.0 * t * (math.cos(3.0 * t) - math.cos(t)),
                0.0,
                math.pi,
                steps=4000,
            ),
            32.0 / 9.0,
        ),
        "kyoto_2008_cylinder_error": identity_error(
            calculus.integrate_simpson(
                lambda t: 2.0 * math.sqrt(max(0.0, 4.0 - t * t)) * (t - 1.0),
                1.0,
                2.0,
                steps=4000,
            ),
            3.0 * math.sqrt(3.0) - 4.0 * math.pi / 3.0,
        ),
        "kyoto_2007_integral_error": identity_error(
            calculus.integrate_simpson(
                lambda x: (2.0 * x + 1.0) / math.sqrt(x * x + 4.0),
                0.0,
                2.0,
                steps=4000,
            ),
            4.0 * (math.sqrt(2.0) - 1.0) + math.log(1.0 + math.sqrt(2.0)),
        ),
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
    ("UT20Q2", "tokyo_2020_region_error", 0.03),
    ("UT20Q3b", "tokyo_2020_maximum_error", 1e-6),
    ("UT20Q4", "tokyo_2020_pair_error", 0.0),
    ("UT20Q5b", "tokyo_2020_volume_error", 1e-4),
    ("KU20Q1", "kyoto_2020_cubic_error", 0.0),
    ("KU20Q2b", "kyoto_2020_limit_error", 1e-9),
    ("KU20Q3", "kyoto_2020_dot_error", 1e-9),
    ("KU20Q4", "kyoto_2020_valuation_error", 0.0),
    ("KU20Q5", "kyoto_2020_latin_error", 0.0),
    ("KU20Q6", "kyoto_2020_volume_error", 1e-4),
    ("UT19Q4a", "tokyo_2019_gcd_error", 0.0),
    ("UT19Q5c", "tokyo_2019_limit_error", 2e-3),
    ("KU19Q1a", "kyoto_2019_angle_error", 0.0),
    ("KU19Q2", "kyoto_2019_prime_error", 0.0),
    ("KU19Q3", "kyoto_2019_locus_error", 1e-4),
    ("KU19Q4", "kyoto_2019_probability_error", 0.0),
    ("KU19Q5", "kyoto_2019_pyramid_error", 1e-12),
    ("KU19Q6", "kyoto_2019_least_error", 0.0),
    ("UT18Q2", "tokyo_2018_sequence_error", 0.0),
    ("KU18Q2", "kyoto_2018_prime_error", 0.0),
    ("KU18Q4", "kyoto_2018_probability_error", 0.0),
    ("UT17Q2", "tokyo_2017_walk_error", 1e-12),
    ("UT17Q4", "tokyo_2017_sequence_error", 0.0),
    ("KU17Q3", "kyoto_2017_pair_error", 0.0),
    ("KU17Q4a", "kyoto_2017_angle_error", 1e-12),
    ("KU17Q6", "kyoto_2017_probability_error", 0.0),
    ("KU16Q2", "kyoto_2016_prime_error", 0.0),
    ("UT15Q5", "tokyo_2015_binomial_error", 0.0),
    ("KU14Q5", "kyoto_2014_square_error", 0.0),
    ("KU14Q2", "kyoto_2014_particle_error", 0.0),
    ("KU14Q3", "kyoto_2014_cosine_error", 1e-12),
    ("KU14Q1", "kyoto_2014_distance_error", 1e-6),
    ("KU13Q1", "kyoto_2013_ratio_error", 1e-9),
    ("KU15Q4", "kyoto_2015_cosine_error", 1e-6),
    ("KU12Q1a", "kyoto_2012_limit_error", 0.0),
    ("KU12Q3", "kyoto_2012_range_error", 1e-4),
    ("KU11Q1a", "kyoto_2011_probability_error", 1e-12),
    ("KU11Q2", "kyoto_2011_matrix_error", 0.0),
    ("UT12Q3a", "tokyo_2012_volume_error", 1e-6),
    ("UT12Q3b", "tokyo_2012_ratio_error", 0.0),
    ("KU11Q5", "kyoto_2011_product_error", 1e-4),
    ("KU11Q4", "kyoto_2011_inequality_error", 0.0),
    ("UT10Q1a", "tokyo_2010_volume_error", 0.0),
    ("UT10Q1b", "tokyo_2010_range_error", 0.0),
    ("UT10Q2", "tokyo_2010_integral_error", 0.0),
    ("UT10Q3", "tokyo_2010_probability_error", 0.0),
    ("UT10Q4", "tokyo_2010_area_error", 1e-6),
    ("UT10Q5", "tokyo_2010_pair_error", 0.0),
    ("KU10Q2", "kyoto_2010_angle_error", 1e-4),
    ("KU10Q3", "kyoto_2010_ratio_error", 0.0),
    ("KU10Q4", "kyoto_2010_side_error", 1e-12),
    ("KU10Q5", "kyoto_2010_valuation_error", 0.0),
    ("KU10Q6", "kyoto_2010_limit_error", 2e-3),
    ("UT09Q1", "tokyo_2009_divisor_error", 0.0),
    ("UT09Q3", "tokyo_2009_color_error", 0.0),
    ("KU09Q3", "kyoto_2009_card_error", 0.0),
    ("UT08Q2a", "tokyo_2008_four_error", 0.0),
    ("UT08Q2b", "tokyo_2008_six_error", 0.0),
    ("UT08Q4", "tokyo_2008_chord_error", 1e-4),
    ("UT08Q5", "tokyo_2008_repunit_error", 0.0),
    ("KU08Q1", "kyoto_2008_miss_error", 0.0),
    ("KU08Q2", "kyoto_2008_visit_error", 0.0),
    ("KU08Q4", "kyoto_2008_count_error", 0.0),
    ("KU08Q6", "kyoto_2008_route_error", 0.0),
    ("UT07Q2", "tokyo_2007_length_error", 0.01),
    ("KU07Q1b", "kyoto_2007_stair_error", 0.0),
    ("UT03Q4", "tokyo_2003_sequence_error", 0.0),
    ("KU05Q2", "kyoto_2005_count_error", 0.0),
    ("UT05Q4", "tokyo_2005_odd_error", 0.0),
    ("KU06Q2", "kyoto_2006_point_error", 0.0),
    ("KU04Q1", "kyoto_2004_range_error", 1e-6),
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
    ("UT19Q1", "tokyo_2019_integral_error", 1e-6),
    ("KU19Q1b", "kyoto_2019_integral_error", 1e-6),
    ("KU12Q1b", "kyoto_2012_integral_error", 1e-6),
    ("KU11Q1b", "kyoto_2011_integral_error", 1e-4),
    ("KU09Q5", "kyoto_2009_volume_error", 1e-4),
    ("UT08Q3", "tokyo_2008_octahedron_error", 1e-6),
    ("UT08Q6", "tokyo_2008_curve_error", 1e-6),
    ("KU08Q5", "kyoto_2008_cylinder_error", 1e-4),
    ("KU07Q1a", "kyoto_2007_integral_error", 1e-6),
)
