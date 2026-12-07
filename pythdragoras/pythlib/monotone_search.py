"""Bounded bisection of a monotone true-to-false predicate.

Extracted from FluidFullSpeedSimulation at
7e6d29a3c159257451262d025bd87475bab24ed8.
Copyright (c) 2026 myon. SPDX-License-Identifier: MIT
"""
import math


def _endpoint(value):
    if type(value) not in (int, float):
        raise ValueError("bounds must be finite real numbers")
    try:
        value = float(value)
    except OverflowError as error:
        raise ValueError("bounds must be finite real numbers") from error
    if not math.isfinite(value):
        raise ValueError("bounds must be finite real numbers")
    return value


def bisect_boundary(below, lo, hi, steps=200):
    """Return a midpoint after at most steps predicate evaluations.

    On the interval, below(x) must be a pure monotone true-to-false
    predicate. True moves lo upward, false moves hi downward. An all-true
    or all-false interval converges to its respective edge. Endpoints are
    not separately evaluated; monotonicity is a caller precondition, not
    proven by this search. A zero step budget returns the initial midpoint.
    Stop once no representable interior midpoint remains.
    """
    if not callable(below):
        raise ValueError("below must be callable")
    lo, hi = _endpoint(lo), _endpoint(hi)
    if lo > hi or type(steps) is not int or steps < 0:
        raise ValueError("ordered bounds and a nonnegative integer budget required")
    for _ in range(steps):
        mid = 0.5 * (lo + hi)
        if not lo < mid < hi:
            if mid == lo or mid == hi:
                return mid
            # Finite endpoints can yield an infinite sum. Only that rare
            # path needs the split calculation, not each ordinary step.
            mid = lo * 0.5 + hi * 0.5
            if mid == lo or mid == hi:
                return mid
        if below(mid):
            lo = mid
        else:
            hi = mid
    mid = 0.5 * (lo + hi)
    return mid if lo <= mid <= hi else lo * 0.5 + hi * 0.5
