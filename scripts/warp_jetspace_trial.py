"""Optional Warp JetSpace trial: Rosenbrock value/gradient/Hessian.

Not a runtime dependency. If warp-lang is absent this prints a skip line
and exits 0, so CI and stdlib-only checkouts are unaffected.
Install for the trial only, e.g. ``uv run --with warp-lang==1.20.1 python
scripts/warp_jetspace_trial.py``. See docs/experiments/warp-jetspace.md.
"""

from typing import Any
import time

try:
    import warp as wp
except ImportError:
    print("skip: warp-lang not installed (optional trial only)")
    raise SystemExit(0)

POINTS = [(0.5, 0.5), (1.0, 1.0), (-1.0, 1.0)]
EXPECTED_VALS = [6.5, 0.0, 4.0]
EXPECTED_GRAD = [(-51.0, 50.0), (0.0, 0.0), (-4.0, 0.0)]
EXPECTED_HESS = [
    ((102.0, -200.0), (-200.0, 200.0)),
    ((802.0, -400.0), (-400.0, 200.0)),
    ((802.0, 400.0), (400.0, 200.0)),
]


def main() -> None:
    wp.init()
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
    for got, want in zip(vals.numpy().tolist(), EXPECTED_VALS):
        assert abs(got - want) < 1e-4, (got, want)
    for got, want in zip(grad.numpy().tolist(), EXPECTED_GRAD):
        assert all(abs(g - w) < 1e-3 for g, w in zip(got, want)), (got, want)
    for got, want in zip(hess.numpy().tolist(), EXPECTED_HESS):
        assert all(abs(g - w) < 1e-2 for grow, wrow in zip(got, want)
                   for g, w in zip(grow, wrow)), (got, want)
    print("analytic match: ok")
    for n in (1000, 100000):
        elapsed, *_ = run([(0.5, 0.5)] * n)
        print(n, "s", elapsed)


if __name__ == "__main__":
    main()
