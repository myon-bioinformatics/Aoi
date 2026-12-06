# Monotone predicate boundary search

`pythlib.monotone_search.bisect_boundary(below, lo, hi, steps=200)` is a
standalone standard-library mathematical primitive extracted from
[FFSS fluidlib/fluids.py](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/7e6d29a3c159257451262d025bd87475bab24ed8/fluidlib/fluids.py).
It is not a statistical estimator or a physics solver.

For a pure monotone predicate that is true below a threshold and false above
it, each update preserves a bracket for the threshold clipped to the initial
interval. In exact real arithmetic the width halves each step and the final
midpoint error is at most the initial width divided by 2^(steps+1).
Floating point rounding limits this guarantee: stop if the midpoint equals
either endpoint, and avoid overflow when forming a midpoint. No assertion of
monotonicity or a sign-changing bracket is made; the caller owns that premise.
The endpoint-saturation behavior and zero-step midpoint are intentional.

Inputs must be finite ordered real bounds, a callable, and a nonnegative
integer budget. Predicate exceptions propagate. The routine never repeats a
stagnant midpoint. A function whose output changes between invocations or is
not monotone is outside the contract. The tests compare independently known
thresholds and the original fixed-budget algorithm; this is not a machine
checked proof of floating-point behavior.

FFSS owns its domain-specific predicates. Consumer migration is required to
complete the transfer. No new workflow or runtime dependency.
