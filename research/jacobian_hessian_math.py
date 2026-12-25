#!/usr/bin/env python3
"""Judge Jacobian / Hessian identities from two matching calculus videos.

Posts A and B describe the same first- and second-derivative matrices:
Jacobian of F : R^n → R^m, Hessian of a scalar f, H_f = J_∇f for f ∈ C²,
eigenvalue classification, and Newton's method on one documented bowl.
Stdlib only. No animation. Grad/div/curl/Laplacian stay in
research/vector-derivatives. Armijo gradient descent stays in PythDRagoras
minimize_gradient; this checker implements Newton as x ← x − H_f^{-1} ∇f.
"""

from __future__ import annotations

import argparse
import math
import sys


# Video A readable Jacobian frame. det of the printed entries is 1.2516;
# the overlay prints 1.25 and a finite cell ratio 1.23.
PRINTED_J = [[1.00, -0.34], [0.74, 1.00]]
PRINTED_J_DET = 1.2516
PRINTED_J_DET_DISPLAY = 1.25
PRINTED_CELL_RATIO = 1.23

# Video A readable Hessian frame, classified saddle.
PRINTED_H = [[2.37, -1.17], [-1.17, -0.62]]
PRINTED_H_EIG_POS = 2.78
PRINTED_H_EIG_NEG = -1.03

# Video B bowl. No named surface is attributed to video A.
# f(x, y) = x^4/24 + x^2 − 2xy + (5/2) y^2
# ∇f = (x^3/6 + 2x − 2y, −2x + 5y)
# H = [[x^2/2 + 2, −2], [−2, 5]]

# Checked model start. Not a coordinate read from either video.
NEWTON_START = (2.0, 1.0)
NEWTON_ITERS = (
    (5.0 / 6.0, 1.0 / 3.0),
    (0.1246758428086973, 0.04987033712347888),
    (0.0005348607322761822, 0.0002139442929104604),
)

# Documented model map used for Jacobian / parallelogram checks.
# Not attributed to video A, which names no algebraic surface.
def model_map(x: float, y: float) -> tuple[float, float]:
    return (x + 0.10 * x * x, 0.20 * x + y)


def model_jacobian(x: float, y: float) -> list[list[float]]:
    return [[1.0 + 0.20 * x, 0.0], [0.20, 1.0]]


def model_scalar(x: float, y: float) -> float:
    return x * x * y + 0.5 * y * y + math.sin(x)


def bowl(x: float, y: float) -> float:
    return (x ** 4) / 24.0 + x * x - 2.0 * x * y + 2.5 * y * y


def bowl_grad(x: float, y: float) -> tuple[float, float]:
    return (x ** 3 / 6.0 + 2.0 * x - 2.0 * y, -2.0 * x + 5.0 * y)


def bowl_hess(x: float, y: float) -> list[list[float]]:
    return [[0.5 * x * x + 2.0, -2.0], [-2.0, 5.0]]


def det2(a: list[list[float]]) -> float:
    return a[0][0] * a[1][1] - a[0][1] * a[1][0]


def inv2(a: list[list[float]]) -> list[list[float]]:
    d = det2(a)
    if abs(d) < 1e-15:
        raise ValueError("singular")
    return [[a[1][1] / d, -a[0][1] / d], [-a[1][0] / d, a[0][0] / d]]


def mat_vec(a: list[list[float]], v: tuple[float, float]) -> tuple[float, float]:
    return (a[0][0] * v[0] + a[0][1] * v[1], a[1][0] * v[0] + a[1][1] * v[1])


def eig2_sym(a: list[list[float]]) -> tuple[float, float]:
    """Eigenvalues of a real symmetric 2×2 matrix, larger first."""
    tr = a[0][0] + a[1][1]
    det = det2(a)
    disc = max(0.0, tr * tr - 4.0 * det)
    root = math.sqrt(disc)
    return 0.5 * (tr + root), 0.5 * (tr - root)


def classify_sym(a: list[list[float]], *, eps: float = 1e-12) -> str:
    l1, l2 = eig2_sym(a)
    if l1 > eps and l2 > eps:
        return "bowl"
    if l1 < -eps and l2 < -eps:
        return "cap"
    if l1 * l2 < -eps:
        return "saddle"
    return "degenerate"


def shoelace(pts: list[tuple[float, float]]) -> float:
    acc = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        acc += x1 * y2 - x2 * y1
    return abs(acc) / 2.0


def fd_partial(fn, x: float, y: float, *, axis: int, h: float) -> float:
    if axis == 0:
        return (fn(x + h, y) - fn(x - h, y)) / (2.0 * h)
    return (fn(x, y + h) - fn(x, y - h)) / (2.0 * h)


def jacobian_fd(fn, x: float, y: float, h: float = 1e-6) -> list[list[float]]:
    def fx(u: float, v: float) -> float:
        return fn(u, v)[0]

    def fy(u: float, v: float) -> float:
        return fn(u, v)[1]

    return [
        [fd_partial(fx, x, y, axis=0, h=h), fd_partial(fx, x, y, axis=1, h=h)],
        [fd_partial(fy, x, y, axis=0, h=h), fd_partial(fy, x, y, axis=1, h=h)],
    ]


def hessian_fd(fn, x: float, y: float, h: float = 1e-4) -> list[list[float]]:
    fxx = (fn(x + h, y) - 2.0 * fn(x, y) + fn(x - h, y)) / (h * h)
    fyy = (fn(x, y + h) - 2.0 * fn(x, y) + fn(x, y - h)) / (h * h)
    fxy = (
        fn(x + h, y + h) - fn(x + h, y - h) - fn(x - h, y + h) + fn(x - h, y - h)
    ) / (4.0 * h * h)
    return [[fxx, fxy], [fxy, fyy]]


def jacobian_of_grad_fd(grad_fn, x: float, y: float, h: float = 1e-6) -> list[list[float]]:
    return jacobian_fd(grad_fn, x, y, h=h)


def newton_step(x: float, y: float) -> tuple[float, float]:
    g = bowl_grad(x, y)
    step = mat_vec(inv2(bowl_hess(x, y)), g)
    return (x - step[0], y - step[1])


def newton_iterates(start: tuple[float, float], n: int) -> list[tuple[float, float]]:
    x, y = start
    out = []
    for _ in range(n):
        x, y = newton_step(x, y)
        out.append((x, y))
    return out


def max_abs_mat(a: list[list[float]], b: list[list[float]]) -> float:
    return max(abs(a[i][j] - b[i][j]) for i in range(2) for j in range(2))


def unit_row() -> dict[str, float]:
    # JH1: Jacobian of the documented model map vs first partials / FD.
    px, py = 0.5, -0.25
    j_exact = model_jacobian(px, py)
    j_fd = jacobian_fd(model_map, px, py)
    jacobian_error = max_abs_mat(j_exact, j_fd)
    # Analytic partials of F=(x+0.1 x^2, 0.2 x + y)
    jacobian_error = max(
        jacobian_error,
        abs(j_exact[0][0] - (1.0 + 0.20 * px)),
        abs(j_exact[0][1] - 0.0),
        abs(j_exact[1][0] - 0.20),
        abs(j_exact[1][1] - 1.0),
    )

    # JH2: linear cell → parallelogram; |det J| is the area scale.
    # Nonlinear model: small cell ratio → |det J|; a finite cell need not match.
    j_lin = PRINTED_J
    unit_square = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    image = [mat_vec(j_lin, p) for p in unit_square]
    linear_ratio = shoelace(image) / 1.0
    linear_area_error = abs(linear_ratio - abs(det2(j_lin)))

    def cell_ratio(h: float) -> float:
        corners = [
            (px, py),
            (px + h, py),
            (px + h, py + h),
            (px, py + h),
        ]
        return shoelace([model_map(x, y) for x, y in corners]) / (h * h)

    local_det = abs(det2(model_jacobian(px, py)))
    small_ratio_error = abs(cell_ratio(1e-5) - local_det)
    mid_ratio_error = abs(cell_ratio(1e-3) - local_det)
    finite_ratio_gap = abs(cell_ratio(0.40) - local_det)
    # Small cell tracks det J; the gap shrinks with the cell; a finite
    # drawn-size cell is allowed to differ from the point determinant.
    area_scale_error = max(linear_area_error, small_ratio_error)
    if not (finite_ratio_gap > mid_ratio_error > small_ratio_error):
        area_scale_error = max(area_scale_error, 1.0)
    if finite_ratio_gap < 1e-3:
        area_scale_error = max(area_scale_error, 1.0)

    # JH3: printed J numbers. Do not require A'/A = det J.
    printed_det = det2(PRINTED_J)
    printed_det_error = abs(printed_det - PRINTED_J_DET)
    display_round_error = abs(round(printed_det, 2) - PRINTED_J_DET_DISPLAY)
    cell_vs_det = abs(PRINTED_CELL_RATIO - printed_det)
    printed_j_error = max(printed_det_error, display_round_error)
    # Close (same order, gap < 0.05) but not identical (gap > 0.01).
    if not (0.01 < cell_vs_det < 0.05):
        printed_j_error = max(printed_j_error, 1.0)

    # JH4: Hessian of a documented scalar vs second partials / FD.
    qx, qy = 0.30, 0.70
    # f = x^2 y + y^2 / 2 + sin x
    # H = [[2y − sin x, 2x], [2x, 1]]
    h_exact = [
        [2.0 * qy - math.sin(qx), 2.0 * qx],
        [2.0 * qx, 1.0],
    ]
    hessian_error = max(
        max_abs_mat(h_exact, hessian_fd(model_scalar, qx, qy)),
        max_abs_mat(h_exact, hessian_fd(model_scalar, qx, qy, h=5e-5)),
    )

    # JH5: eigenvalue classification on three model quadratics.
    bowl_q = [[2.0, 0.0], [0.0, 3.0]]
    cap_q = [[-2.0, 0.0], [0.0, -4.0]]
    saddle_q = [[1.0, 0.0], [0.0, -1.0]]
    class_error = 0.0
    if classify_sym(bowl_q) != "bowl":
        class_error = 1.0
    if classify_sym(cap_q) != "cap":
        class_error = 1.0
    if classify_sym(saddle_q) != "saddle":
        class_error = 1.0
    for mat, signs in (
        (bowl_q, (1, 1)),
        (cap_q, (-1, -1)),
        (saddle_q, (1, -1)),
    ):
        l1, l2 = eig2_sym(mat)
        if math.copysign(1.0, l1) != signs[0] or math.copysign(1.0, l2) != signs[1]:
            # l1 is the larger eigenvalue; for saddle (1,-1) that matches.
            class_error = 1.0

    # JH6: H_f = J_∇f on the documented scalar and on the bowl.
    def model_grad(x: float, y: float) -> tuple[float, float]:
        return (2.0 * x * y + math.cos(x), x * x + y)

    j_grad_model = jacobian_of_grad_fd(model_grad, qx, qy)
    j_grad_bowl = jacobian_of_grad_fd(bowl_grad, 1.2, -0.4)
    hess_eq_error = max(
        max_abs_mat(h_exact, j_grad_model),
        max_abs_mat(bowl_hess(1.2, -0.4), j_grad_bowl),
        max_abs_mat(bowl_hess(1.2, -0.4), hessian_fd(bowl, 1.2, -0.4)),
    )

    # JH7: printed H eigenvalues ≈ −1.03 and 2.78; mixed signs ⇒ saddle.
    l_hi, l_lo = eig2_sym(PRINTED_H)
    printed_h_error = max(
        abs(l_hi - PRINTED_H_EIG_POS),
        abs(l_lo - PRINTED_H_EIG_NEG),
    )
    if classify_sym(PRINTED_H) != "saddle":
        printed_h_error = max(printed_h_error, 1.0)

    # JH8: bowl gradient formula, uphill, perpendicular to contours.
    bx, by = 1.1, -0.6
    g = bowl_grad(bx, by)
    g_fd = (
        fd_partial(bowl, bx, by, axis=0, h=1e-6),
        fd_partial(bowl, bx, by, axis=1, h=1e-6),
    )
    gnorm = math.hypot(g[0], g[1])
    uphill = (g[0] / gnorm, g[1] / gnorm)
    # Directional derivative along ∇f / ||∇f|| equals ||∇f|| > 0.
    d_up = (
        bowl(bx + 1e-6 * uphill[0], by + 1e-6 * uphill[1])
        - bowl(bx - 1e-6 * uphill[0], by - 1e-6 * uphill[1])
    ) / (2e-6)
    tangent = (-uphill[1], uphill[0])
    # Contour remainder is O(h^2); the linear term ∇f · t vanishes.
    h_c = 1e-4
    contour_lin = abs(
        bowl(bx + h_c * tangent[0], by + h_c * tangent[1]) - bowl(bx, by)
    )
    grad_error = max(
        abs(g[0] - g_fd[0]),
        abs(g[1] - g_fd[1]),
        abs(d_up - gnorm),
        abs(g[0] * tangent[0] + g[1] * tangent[1]),
    )
    if not (gnorm > 0.0 and d_up > 0.0 and contour_lin < 1e-6):
        grad_error = max(grad_error, 1.0)

    # JH9: only critical point (0, 0); H there is PD ⇒ minimum.
    # From ∂f/∂y = 0: y = (2/5) x. Then ∂f/∂x = x^3/6 + (6/5) x = x (x^2/6 + 6/5).
    # x^2/6 + 6/5 > 0, so the only real root is x = 0, hence y = 0.
    samples = [
        (0.0, 0.0),
        (1.0, 0.0),
        (0.0, 1.0),
        (-1.5, 0.4),
        (0.8, 0.32),
        (2.0, 1.0),
        (-0.3, -0.7),
    ]
    crit_error = math.hypot(*bowl_grad(0.0, 0.0))
    for sx in (-2.0, -0.5, -0.1, 0.1, 0.5, 1.5, 2.0):
        sy = 0.4 * sx
        gx, gy = bowl_grad(sx, sy)
        reduced = sx * (sx * sx / 6.0 + 6.0 / 5.0)
        crit_error = max(crit_error, abs(gy), abs(gx - reduced))
        if abs(gx) < 1e-12:
            crit_error = max(crit_error, 1.0)
    for sx, sy in samples:
        if sx == 0.0 and sy == 0.0:
            continue
        if math.hypot(*bowl_grad(sx, sy)) < 1e-12:
            crit_error = max(crit_error, 1.0)
    h0 = bowl_hess(0.0, 0.0)
    h0_exact = [[2.0, -2.0], [-2.0, 5.0]]
    crit_error = max(crit_error, max_abs_mat(h0, h0_exact))
    if classify_sym(h0) != "bowl" or det2(h0) <= 0.0 or h0[0][0] <= 0.0:
        crit_error = max(crit_error, 1.0)
    # Nearby bowl values sit above f(0,0)=0.
    if not all(bowl(sx, sy) > 0.0 for sx, sy in samples if (sx, sy) != (0.0, 0.0)):
        crit_error = max(crit_error, 1.0)

    # JH10: H_xy stays −2, H_yy stays 5, H_xx = x^2/2 + 2.
    # Printed 2.06 and 4.00 match that formula at |x|=√0.12 and |x|=2.
    hess_form_error = 0.0
    for sx in (-2.0, -math.sqrt(0.12), 0.0, math.sqrt(0.12), 1.7, 2.0):
        h = bowl_hess(sx, 0.25)
        hess_form_error = max(
            hess_form_error,
            abs(h[0][1] + 2.0),
            abs(h[1][0] + 2.0),
            abs(h[1][1] - 5.0),
            abs(h[0][0] - (0.5 * sx * sx + 2.0)),
        )
    hess_form_error = max(
        hess_form_error,
        abs(bowl_hess(math.sqrt(0.12), 0.0)[0][0] - 2.06),
        abs(bowl_hess(2.0, 0.0)[0][0] - 4.00),
    )

    # JH11: Hessian maps a small circle to an ellipse (||H^{-1} y|| = r).
    h_ell = bowl_hess(0.4, -0.2)
    radius = 1e-3
    hi = inv2(h_ell)
    ellipse_error = 0.0
    for k in range(48):
        t = 2.0 * math.pi * k / 48.0
        p = (radius * math.cos(t), radius * math.sin(t))
        image_p = mat_vec(h_ell, p)
        back = mat_vec(hi, image_p)
        ellipse_error = max(ellipse_error, abs(math.hypot(*back) - radius))
    # Axes lengths of the image ellipse are r |λ|.
    # Image of the circle under invertible H is the ellipse ||H^{-1} y|| = r.

    # JH12: on x = 0 the x^4 term vanishes and one Newton step reaches 0.
    newton_axis_error = 0.0
    for y0 in (-2.0, -0.4, 0.7, 1.3, 2.0):
        x1, y1 = newton_step(0.0, y0)
        newton_axis_error = max(newton_axis_error, abs(x1), abs(y1))
        # Restricted function f(0, y) = (5/2) y^2.
        newton_axis_error = max(newton_axis_error, abs(bowl(0.0, y0) - 2.5 * y0 * y0))

    # JH13: model start (2, 1). Three Newton steps land near 0, not on 0.
    # Caption “3 steps” is checked here; it is not a video coordinate reading.
    iters = newton_iterates(NEWTON_START, 3)
    newton_model_error = 0.0
    for got, expected in zip(iters, NEWTON_ITERS):
        newton_model_error = max(
            newton_model_error,
            abs(got[0] - expected[0]),
            abs(got[1] - expected[1]),
        )
    r3 = math.hypot(*iters[2])
    if not (1e-6 < r3 < 1e-2):
        newton_model_error = max(newton_model_error, 1.0)
    # Exact landing after three steps is not registered as truth.
    if r3 == 0.0:
        newton_model_error = max(newton_model_error, 1.0)

    return {
        "jacobian_error": jacobian_error,
        "area_scale_error": area_scale_error,
        "printed_j_error": printed_j_error,
        "hessian_error": hessian_error,
        "class_error": class_error,
        "hess_eq_error": hess_eq_error,
        "printed_h_error": printed_h_error,
        "grad_error": grad_error,
        "crit_error": crit_error,
        "hess_form_error": hess_form_error,
        "ellipse_error": ellipse_error,
        "newton_axis_error": newton_axis_error,
        "newton_model_error": newton_model_error,
    }


CHECKS = (
    ("JH1", "jacobian_error", 1e-8),
    ("JH2", "area_scale_error", 2e-6),
    ("JH3", "printed_j_error", 1e-12),
    ("JH4", "hessian_error", 1e-6),
    ("JH5", "class_error", 1e-12),
    ("JH6", "hess_eq_error", 1e-6),
    ("JH7", "printed_h_error", 1e-2),
    ("JH8", "grad_error", 1e-6),
    ("JH9", "crit_error", 1e-12),
    ("JH10", "hess_form_error", 1e-12),
    ("JH11", "ellipse_error", 1e-4),
    ("JH12", "newton_axis_error", 1e-12),
    ("JH13", "newton_model_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, col, limit in CHECKS:
        value = row[col]
        ok = value < limit
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {col}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
