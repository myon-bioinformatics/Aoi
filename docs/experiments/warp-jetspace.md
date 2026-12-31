# Warp 1.20 JetSpace small trial (2026-12-31)

Environment: warp-lang 1.20.1, Python 3.12, CPU device (no CUDA driver in the trial VM).
Function: Rosenbrock f(x,y)=(1-x)^2+100(y-x^2)^2, one ordinary `@wp.func` with `Any` parameters.
Reproduce (optional, not a dependency): `uv run --with warp-lang==1.20.1 python scripts/warp_jetspace_trial.py`.
Without warp-lang the script prints a skip line and exits 0. The trial explicitly selects CPU even on a CUDA-capable host; it verifies all array dimensions and counts plus both gradients and the Hessian before reporting an analytic match.
The follow-up checks the validation contract without Warp; the installed Warp execution/timings below belong to the original trial.

Measured:
- Points (0.5,0.5), (1,1), (-1,1): values [6.5, 0, 4]
- JetSpace gradient: [-51,50], [0,0], [-4,0] — matches analytic.
- JetSpace2 gradient: same. Hessian: [[102,-200],[-200,200]], [[802,-400],[-400,200]], [[802,400],[400,200]] — matches analytic.
- First launch incl. CPU compile: 11.39 s. Warm: 1,000 points 0.00021 s, 100,000 points 0.0101 s (value+grad+grad2+hess in one kernel).
- Note: value accessor is `wp.value(f)`; `f.v` is a codegen error.

Judgement:
- Worthwhile as an optional Aoi evaluation lane for local Jacobian/Hessian of small dense functions (spring/constraint energies, implicit projection), not as a runtime dependency: experimental API (no formal deprecation cycle), ~479 MB venv class footprint previously measured, compile latency ~11 s cold.
- Keep Aoi core stdlib/numpy; if adopted, isolate behind optional extra + skip-if-absent test, pin warp-lang==1.20.1, re-check on 1.21 (cache-key issue NVIDIA/warp#2648).
- Unverified: GPU execution, Windows/macOS, quaternion/mat jets, directional width-1, solver reuse.

Sources: https://github.com/NVIDIA/warp/releases , https://nvidia.github.io/warp/v1.20/api_reference/_generated/warp.JetSpace.html
