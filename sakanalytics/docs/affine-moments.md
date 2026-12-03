# Affine moments and variance bounds

`affine_moments(mean, variance, scale=a, offset=b)` reports the mean, population variance and population standard deviation of Y=aX+b.

$$
E[Y]=aE[X]+b,\quad \operatorname{Var}(Y)=a^2\operatorname{Var}(X)
$$

The offset cancels in Y−E[Y]. For example, variance 3 and scale 4 yield 48 regardless of offset. The sign of the scale does not make variance negative.

`population_variance_upper_bound(lo, hi)` returns (hi−lo)²/4, a population-variance upper bound (not a measured variance or sample-variance bound). It is sharp when the distribution is evenly split between both endpoints. Nonfinite inputs and inverted intervals are rejected. Floating-point results are ordinary numerical approximations, not outward-rounded interval arithmetic.
