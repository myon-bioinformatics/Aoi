"""Optional Warp JetSpace trial: Rosenbrock value/gradient/Hessian.

Not a runtime dependency. If warp-lang is absent this prints a skip line
and exits 0, so CI and stdlib-only checkouts are unaffected.
Install for the trial only, e.g. ``uv run --with warp-lang==1.20.1 python
scripts/warp_jetspace_trial.py``. See docs/experiments/warp-jetspace.md.
"""

from typing import Any
import math
import time

try:
    import warp as wp
except ImportError:
    wp = None

POINTS = [(0.5, 0.5), (1.0, 1.0), (-1.0, 1.0)]
EXPECTED_VALS = [6.5, 0.0, 4.0]
EXPECTED_GRAD = [(-51.0, 50.0), (0.0, 0.0), (-4.0, 0.0)]
EXPECTED_HESS = [
    ((102.0, -200.0), (-200.0, 200.0)),
    ((802.0, -400.0), (-400.0, 200.0)),
    ((802.0, 400.0), (400.0, 200.0)),
]


def validate_trial(vals, grad, grad2, hess) -> None:
    """Validate all reported values, including every dimension and both gradients."""

    def compare(got, want, tolerance, name):
        if isinstance(want, (list, tuple)):
            if not isinstance(got, (list, tuple)) or len(got) != len(want):
                raise AssertionError(f"{name}: unexpected shape {got!r}")
            for i, (g, w) in enumerate(zip(got, want, strict=True)):
                compare(g, w, tolerance, f"{name}[{i}]")
        elif not isinstance(got, (int, float)) or not math.isclose(
            got, want, rel_tol=0.0, abs_tol=tolerance
        ):
            raise AssertionError(f"{name}: {got!r} != {want!r}")

    compare(vals, EXPECTED_VALS, 1e-4, "values")
    compare(grad, EXPECTED_GRAD, 1e-3, "JetSpace gradient")
    compare(grad2, EXPECTED_GRAD, 1e-3, "JetSpace2 gradient")
    compare(hess, EXPECTED_HESS, 1e-2, "JetSpace2 Hessian")


def main() -> None:
    if wp is None:
        print("skip: warp-lang not installed (optional trial only)")
        return
    wp.init()
    wp.set_device("cpu")
    print("version", wp.__version__, "device", wp.get_device())
    jet = wp.JetSpace((wp.float32, wp.float32))
    jet2 = wp.JetSpace2((wp.float32, wp.float32))

    @wp.func
    def rosen(x: Any, y: Any):
        return (1.0 - x) ** 2.0 + 100.0 * (y - x * x) ** 2.0

    @wp.kernel(enable_backward=False)
    def evaluate(points: wp.array[wp.vec2], vals: wp.array[wp.float32],
                 grad: wp.array[jet.grad_type_scalar],
                 grad2: wp.array[jet2.grad_type_scalar],
                 hess: wp.array[jet2.hess_type_scalar]):
        i = wp.tid()
        x, y = jet.seed(points[i][0], points[i][1])
        f = rosen(x, y)
        vals[i] = wp.value(f)  # f.v is a codegen error; wp.value(f) is the accessor
        grad[i] = f.grad
        x2, y2 = jet2.seed(points[i][0], points[i][1])
        f2 = rosen(x2, y2)
        grad2[i] = f2.grad
        hess[i] = f2.hess

    def run(points):
        n = len(points)
        pts = wp.array(points, dtype=wp.vec2)
        vals = wp.zeros(n, dtype=wp.float32)
        grad = wp.zeros(n, dtype=jet.grad_type_scalar)
        grad2 = wp.zeros(n, dtype=jet2.grad_type_scalar)
        hess = wp.zeros(n, dtype=jet2.hess_type_scalar)
        start = time.perf_counter()
        wp.launch(evaluate, dim=n, inputs=[pts], outputs=[vals, grad, grad2, hess])
        wp.synchronize()
        return time.perf_counter() - start, vals, grad, grad2, hess

    first_s, vals, grad, grad2, hess = run(POINTS)
    print("first_s", first_s)
    print("vals", vals.numpy().tolist())
    print("grad", grad.numpy().tolist())
    print("grad2", grad2.numpy().tolist())
    print("hess", hess.numpy().tolist())
    validate_trial(vals.numpy().tolist(), grad.numpy().tolist(),
                   grad2.numpy().tolist(), hess.numpy().tolist())
    print("analytic match: ok")
    for n in (1000, 100000):
        elapsed, *_ = run([(0.5, 0.5)] * n)
        print(n, "s", elapsed)


if __name__ == "__main__":
    main()
