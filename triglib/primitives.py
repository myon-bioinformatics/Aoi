"""Bounded trigonometry and reversible wave transforms (stdlib only)."""

from __future__ import annotations

import cmath
import math

TAU = math.tau
MAX_COMPONENTS = 32
MAX_SAMPLES = 100_000
MAX_NFOLD = 64


def _finite(value, name):
    if type(value) not in (int, float):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    return result


def _tolerance(eps):
    eps = _finite(eps, "eps")
    if eps < 0.0:
        raise ValueError("eps must be a finite number >= 0")
    return eps


def normalize_2d(*, x, y, eps):
    """Unit vector of (x, y); a vector with length <= eps is degenerate and returns (0, 0), never x/0.

    The guard is ``length <= eps`` (inclusive), so ``eps=0`` still guards the exact zero vector.
    """
    x, y, eps = _finite(x, "x"), _finite(y, "y"), _tolerance(eps)
    length = math.hypot(x, y)
    if length <= eps:
        return {"x": 0.0, "y": 0.0, "length": length, "degenerate": True}
    return {"x": x / length, "y": y / length, "length": length, "degenerate": False}


def clamp(*, value, low, high):
    """Clamp a finite value into [low, high]; low > high is an error, not a swap."""
    value, low, high = _finite(value, "value"), _finite(low, "low"), _finite(high, "high")
    if low > high:
        raise ValueError("low must be <= high")
    return min(max(value, low), high)


def quantize(*, value, places):
    """Round to ``places`` decimals, half away from zero on the shortest decimal repr; -0 becomes 0.

    This is the convention for emitted CSS numbers (``--gaze-x`` etc.): decimal half-up on what the
    number prints as, so 1.005 -> 1.01 (JS ``toFixed`` rounds the binary value and gives 1.00), and never ``-0``.
    """
    value = _finite(value, "value")
    if type(places) is not int or not 0 <= places <= 12:
        raise ValueError("places must be an integer in 0..12")
    from decimal import ROUND_HALF_UP, Decimal
    rounded = float(Decimal(repr(value)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))
    return rounded + 0.0 if rounded else 0.0


def degenerate_extent(*, width, height, eps):
    """Report which sides of a box are degenerate (<= eps); negative sizes are errors, not degenerate."""
    width, height, eps = _finite(width, "width"), _finite(height, "height"), _tolerance(eps)
    if width < 0.0 or height < 0.0:
        raise ValueError("width and height must be >= 0")
    axes = [name for name, size in (("width", width), ("height", height)) if size <= eps]
    return {"width": width, "height": height, "degenerate": bool(axes), "axes": axes}


def angle_to_trig(*, theta):
    """Map a finite angle to cos/sin on the unit circle."""
    theta = _finite(theta, "theta")
    return {"theta": theta, "cos": math.cos(theta), "sin": math.sin(theta)}


def trig_to_angle(*, cos, sin):
    """Recover an angle via atan2(sin, cos); does not require unit radius."""
    cos = _finite(cos, "cos")
    sin = _finite(sin, "sin")
    if cos == 0.0 and sin == 0.0:
        raise ValueError("cos and sin cannot both be zero")
    return {"theta": math.atan2(sin, cos), "cos": cos, "sin": sin}


def angle_roundtrip(*, theta):
    """θ → (cos, sin) → atan2 round-trip; report remainder error on τ."""
    forward = angle_to_trig(theta=theta)
    back = trig_to_angle(cos=forward["cos"], sin=forward["sin"])
    error = abs(math.remainder(back["theta"] - forward["theta"], TAU))
    return {
        "theta": forward["theta"],
        "cos": forward["cos"],
        "sin": forward["sin"],
        "recovered_theta": back["theta"],
        "roundtrip_error": error,
    }


def nfold(*, theta, n):
    """Return cos(nθ), sin(nθ) via de Moivre on the unit phasor."""
    theta = _finite(theta, "theta")
    if type(n) is not int or not 0 <= n <= MAX_NFOLD:
        raise ValueError(f"n must be an integer in 0..{MAX_NFOLD}")
    z = cmath.exp(1j * n * theta)
    return {
        "theta": theta,
        "n": n,
        "cos": z.real,
        "sin": z.imag,
        "cos_ref": math.cos(n * theta),
        "sin_ref": math.sin(n * theta),
        "error": max(abs(z.real - math.cos(n * theta)), abs(z.imag - math.sin(n * theta))),
    }


def phasor_roundtrip(*, theta):
    """θ → e^{iθ} → (re, im) → atan2; complex unit-circle round-trip."""
    theta = _finite(theta, "theta")
    z = cmath.exp(1j * theta)
    recovered = math.atan2(z.imag, z.real)
    return {
        "theta": theta,
        "real": z.real,
        "imag": z.imag,
        "modulus": abs(z),
        "recovered_theta": recovered,
        "roundtrip_error": abs(math.remainder(recovered - theta, TAU)),
        "modulus_error": abs(abs(z) - 1.0),
    }


def _sample_count(samples, turns):
    if type(samples) is not int or not 2 <= samples <= 10_000:
        raise ValueError("samples must be an integer in 2..10000")
    if type(turns) is not int or not 1 <= turns <= 32:
        raise ValueError("turns must be an integer in 1..32")
    total = samples * turns
    if total + 1 > MAX_SAMPLES:
        raise ValueError("trace exceeds evaluation limit")
    return total


def _curve_value(function, theta, name):
    if not callable(function):
        raise ValueError(f"{name} must be a function of theta")
    try:
        value = function(theta)
    except (TypeError, ValueError, ArithmeticError) as exc:
        raise ValueError(f"{name} failed at theta={theta}") from exc
    return _finite(value, name)


def periodic_trace(*, x, y, period=TAU, samples=256, turns=1, wave="y"):
    """Sample a parametric curve and unroll one coordinate as a wave.

    theta runs from 0 through ``turns * period``, inclusive. The shape is
    (x(theta), y(theta)). The wave is y, x, or the radius hypot(x, y).
    A closed curve of that period returns to its start after each turn.
    """
    period = _finite(period, "period")
    if period <= 0.0:
        raise ValueError("period must be positive")
    if wave not in ("x", "y", "radius"):
        raise ValueError("wave must be x, y, or radius")
    total = _sample_count(samples, turns)
    theta = [period * index / samples for index in range(total + 1)]
    xs = [_curve_value(x, angle, "x") for angle in theta]
    ys = [_curve_value(y, angle, "y") for angle in theta]
    radii = [math.hypot(px, py) for px, py in zip(xs, ys, strict=True)]
    wave_values = {"x": xs, "y": ys, "radius": radii}[wave]
    closure = math.hypot(xs[samples] - xs[0], ys[samples] - ys[0])
    period_error = 0.0
    for index in range(total + 1 - samples):
        period_error = max(
            period_error,
            abs(xs[index + samples] - xs[index]),
            abs(ys[index + samples] - ys[index]),
        )
    return {
        "schema": "aoi-trig-periodic-trace/1",
        "period": period,
        "samples": samples,
        "turns": turns,
        "wave": wave,
        "theta": theta,
        "x": xs,
        "y": ys,
        "radius": radii,
        "wave_values": wave_values,
        "closure_error": closure,
        "period_error": period_error,
    }


def polar_trace(*, radius, period=TAU, samples=256, turns=1, wave="y"):
    """Trace r(theta) as x = r cos(theta), y = r sin(theta), then unroll the wave."""
    def x_of(theta):
        return _curve_value(radius, theta, "radius") * math.cos(theta)

    def y_of(theta):
        return _curve_value(radius, theta, "radius") * math.sin(theta)

    return periodic_trace(x=x_of, y=y_of, period=period, samples=samples, turns=turns, wave=wave)


def _parse_components(components):
    try:
        items = list(components)
    except TypeError as exc:
        raise ValueError("components must be a list of mappings") from exc
    if not 1 <= len(items) <= MAX_COMPONENTS:
        raise ValueError(f"expected 1..{MAX_COMPONENTS} components")
    parsed = []
    for item in items:
        if (not isinstance(item, dict)
                or not {"frequency_hz", "amplitude"} <= item.keys()
                or not item.keys() <= {"frequency_hz", "amplitude", "phase_rad"}):
            raise ValueError("component requires frequency_hz, amplitude and optional phase_rad")
        frequency = _finite(item["frequency_hz"], "frequency_hz")
        amplitude = _finite(item["amplitude"], "amplitude")
        phase = _finite(item.get("phase_rad", 0.0), "phase_rad")
        if frequency < 0:
            raise ValueError("frequency_hz must be nonnegative")
        if amplitude < 0.0:
            amplitude = -amplitude
            phase = math.remainder(phase, TAU) + math.pi
        parsed.append({
            "frequency_hz": frequency,
            "amplitude": amplitude,
            "phase_rad": math.remainder(phase, TAU),
        })
    return parsed


def _synthesize(components, *, sample_rate_hz, samples, offset):
    rate = sample_rate_hz
    terms = [
        (c["frequency_hz"] / rate, c["amplitude"], c["phase_rad"])
        for c in components
    ]
    values = [
        math.fsum([
            offset,
            *(
                amp * math.sin(TAU * math.remainder(ratio * n, 1.0) + phase)
                for ratio, amp, phase in terms
            ),
        ])
        for n in range(samples)
    ]
    return values


def _recover_least_squares(values, components, *, sample_rate_hz, offset_known):
    """Recover α,β for A sin(ωt+φ)=α sin ωt + β cos ωt via normal equations.

    Columns: [1?] + for each component (sin ωt, cos ωt). Exact for the
    synthesis model when the design matrix is full rank.
    """
    n = len(values)
    cols = []
    if offset_known is None:
        cols.append([1.0] * n)
    for c in components:
        omega_dt = TAU * c["frequency_hz"] / sample_rate_hz
        cols.append([math.sin(omega_dt * k) for k in range(n)])
        cols.append([math.cos(omega_dt * k) for k in range(n)])
    width = len(cols)
    # Gram matrix G = X^T X and rhs = X^T y (dense; N≤1e5, width≤65).
    gram = [[0.0] * width for _ in range(width)]
    rhs = [0.0] * width
    for i in range(width):
        rhs[i] = math.fsum(cols[i][k] * values[k] for k in range(n))
        for j in range(i, width):
            gram[i][j] = math.fsum(cols[i][k] * cols[j][k] for k in range(n))
            gram[j][i] = gram[i][j]
    coeffs = _solve_symmetric(gram, rhs)
    index = 0
    offset = 0.0
    if offset_known is None:
        offset = coeffs[0]
        index = 1
    else:
        offset = offset_known
    recovered = []
    for c in components:
        alpha = coeffs[index]
        beta = coeffs[index + 1]
        index += 2
        amplitude = math.hypot(alpha, beta)
        phase = math.atan2(beta, alpha)
        recovered.append({
            "frequency_hz": c["frequency_hz"],
            "amplitude": amplitude,
            "phase_rad": math.remainder(phase, TAU),
        })
    return offset, recovered


def _solve_symmetric(matrix, rhs):
    """Gaussian elimination with partial pivot on a dense copy."""
    n = len(rhs)
    a = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-15:
            raise ValueError("wave design matrix is rank-deficient for these components")
        a[col], a[pivot] = a[pivot], a[col]
        scale = a[col][col]
        for j in range(col, n + 1):
            a[col][j] /= scale
        for row in range(n):
            if row == col:
                continue
            factor = a[row][col]
            for j in range(col, n + 1):
                a[row][j] -= factor * a[col][j]
    return [a[i][n] for i in range(n)]


def wave_roundtrip(*, components, sample_rate_hz, samples, offset=0.0, max_error=None):
    """Synthesize a sinusoidal sum, recover components, report round-trip errors.

    Inverse uses least squares on the known-frequency sin/cos basis (not a
    blind spectrum). Frequencies must be positive, distinct, and below Nyquist. Use offset
    for DC. Signed amplitudes are compared in their nonnegative-amplitude
    form, with negative amplitudes shifting phase by pi.
    """
    rate = _finite(sample_rate_hz, "sample_rate_hz")
    offset = _finite(offset, "offset")
    if type(samples) is not int or not 1 <= samples <= MAX_SAMPLES:
        raise ValueError(f"samples must be an integer in 1..{MAX_SAMPLES}")
    if rate <= 0:
        raise ValueError("sample_rate_hz must be positive")
    parsed = _parse_components(components)
    frequencies = [c["frequency_hz"] for c in parsed]
    if 0.0 in frequencies:
        raise ValueError("zero-frequency components are not identifiable; use offset for DC")
    if len(set(frequencies)) != len(frequencies):
        raise ValueError("wave components must have distinct frequencies for unique recovery")
    if samples < 1 + 2 * len(parsed):
        raise ValueError("too few samples for unique recovery of offset and wave components")
    for frequency in frequencies:
        if frequency / rate >= 0.5:
            raise ValueError("frequency must be strictly below Nyquist")
    if samples * len(parsed) > 1_000_000:
        raise ValueError("wave exceeds evaluation limit")
    if max_error is not None:
        max_error = _finite(max_error, "max_error")
        if max_error < 0:
            raise ValueError("max_error must be nonnegative")

    values = _synthesize(parsed, sample_rate_hz=rate, samples=samples, offset=offset)
    recovered_offset, recovered = _recover_least_squares(
        values, parsed, sample_rate_hz=rate, offset_known=None,
    )
    resynthesized = _synthesize(
        recovered, sample_rate_hz=rate, samples=samples, offset=recovered_offset,
    )
    amp_err = 0.0
    phase_err = 0.0
    for left, right in zip(parsed, recovered, strict=True):
        amp_err = max(amp_err, abs(left["amplitude"] - right["amplitude"]))
        # Phase is undefined at near-zero amplitude.
        if max(abs(left["amplitude"]), abs(right["amplitude"])) > 1e-12:
            phase_err = max(
                phase_err,
                abs(math.remainder(left["phase_rad"] - right["phase_rad"], TAU)),
            )
    sample_err = max(abs(a - b) for a, b in zip(values, resynthesized, strict=True))
    offset_err = abs(offset - recovered_offset)
    peak = max(amp_err, phase_err, sample_err, offset_err)
    result = {
        "schema": "aoi-trig-wave-roundtrip/1",
        "sample_rate_hz": rate,
        "sample_count": samples,
        "offset": offset,
        "recovered_offset": recovered_offset,
        "components": parsed,
        "recovered": recovered,
        "max_amplitude_error": amp_err,
        "max_phase_error": phase_err,
        "max_sample_error": sample_err,
        "offset_error": offset_err,
        "roundtrip_error": peak,
    }
    if max_error is not None:
        result["accepted"] = peak <= max_error
    return result
