#!/usr/bin/env python3
"""Judge pre-registered deep-learning formula propositions (stdlib only).

No SSIS LIF ODE. No FFSS discrete training loop. Pure affine / activation /
loss / optimizer / metric identities from the cheat-sheet formulas.

Logistic σ identities live in research/sigmoid-neuron (S1–S4); this judge
does not re-check them.
"""

from __future__ import annotations

import argparse
import math
import sys


def relu(z: float) -> float:
    return z if z > 0.0 else 0.0


def leaky_relu(z: float, alpha: float = 0.01) -> float:
    return z if z > 0.0 else alpha * z


def tanh_prime_closed(z: float) -> float:
    t = math.tanh(z)
    return 1.0 - t * t


def central_difference(f, z: float, h: float = 1e-6) -> float:
    return (f(z + h) - f(z - h)) / (2.0 * h)


def softmax(logits: tuple[float, ...]) -> tuple[float, ...]:
    m = max(logits)
    exps = [math.exp(x - m) for x in logits]
    s = sum(exps)
    return tuple(e / s for e in exps)


def unit_row(*, samples: int = 64) -> dict[str, float]:
    n = samples
    if type(n) is not int or n < 8:
        raise SystemExit("samples must be an integer >= 8")

    # D1: affine neuron identity z = Σ w_i x_i + b (no σ; see sigmoid-neuron).
    x = (0.5, -1.0, 2.0, 0.25)
    w = (0.4, -0.3, 0.8, 1.1)
    b = -0.2
    z_parts = (w[0] * x[0], w[1] * x[1], w[2] * x[2], w[3] * x[3], b)
    z = sum(z_parts)
    affine_identity_error = abs(sum(z_parts) - z)

    # D2: ReLU / tanh / leaky ReLU point checks + tanh' = 1 − tanh².
    relu_pos_error = abs(relu(2.5) - 2.5)
    relu_neg_error = abs(relu(-1.5) - 0.0)
    relu_zero_error = abs(relu(0.0) - 0.0)
    leaky_neg_error = abs(leaky_relu(-2.0, alpha=0.01) - (-0.02))
    leaky_pos_error = abs(leaky_relu(3.0, alpha=0.01) - 3.0)
    tanh_zero_error = abs(math.tanh(0.0) - 0.0)
    tanh_deriv_error = 0.0
    for k in range(n + 1):
        zz = -3.0 + 6.0 * k / n
        closed = tanh_prime_closed(zz)
        num = central_difference(math.tanh, zz)
        tanh_deriv_error = max(tanh_deriv_error, abs(closed - num))

    # D3: MSE reduction on a tiny fixed sample.
    # ŷ = (1.0, 2.0, 3.0), y = (1.5, 2.5, 2.0) → MSE = ((-0.5)²+(−0.5)²+1²)/3 = 1.5/3 = 0.5
    y_hat = (1.0, 2.0, 3.0)
    y_true = (1.5, 2.5, 2.0)
    mse = sum((a - b_) ** 2 for a, b_ in zip(y_hat, y_true)) / len(y_hat)
    mse_value_error = abs(mse - 0.5)
    mse_expand_error = abs(
        mse - ((y_hat[0] - y_true[0]) ** 2 + (y_hat[1] - y_true[1]) ** 2 + (y_hat[2] - y_true[2]) ** 2) / 3.0
    )

    # D4: Softmax + cross-entropy algebraic sanity on a fixed sample.
    logits = (1.0, 2.0, 0.5)
    probs = softmax(logits)
    softmax_sum_error = abs(sum(probs) - 1.0)
    # Class index 1 is true → CE = −log p₁
    ce = -math.log(probs[1])
    # Softmax invariance: subtract max before exp (already in softmax); check vs naive.
    naive_exps = [math.exp(v) for v in logits]
    naive_s = sum(naive_exps)
    naive_p1 = naive_exps[1] / naive_s
    ce_naive = -math.log(naive_p1)
    ce_match_error = abs(ce - ce_naive)
    # Binary CE: ŷ=0.8, y=1 → −(y log ŷ + (1−y) log(1−ŷ)) = −log(0.8)
    y_bin, yhat_bin = 1.0, 0.8
    bce = -(y_bin * math.log(yhat_bin) + (1.0 - y_bin) * math.log(1.0 - yhat_bin))
    bce_error = abs(bce - (-math.log(0.8)))

    # D5: Backprop chain-rule residual on a tiny 1-hidden-layer toy.
    # Forward: h = tanh(w1·x + b1), ŷ = w2·h + b2 (linear output).
    # Loss L = ½(ŷ − y)². Finite-diff ∂L/∂w1 vs analytic chain rule.
    x0 = 0.7
    w1, b1 = 1.2, -0.3
    w2, b2 = -0.8, 0.1
    y_tgt = 0.25

    def forward_loss(ww1: float) -> float:
        hh = math.tanh(ww1 * x0 + b1)
        yy = w2 * hh + b2
        return 0.5 * (yy - y_tgt) ** 2

    h = math.tanh(w1 * x0 + b1)
    y_pred = w2 * h + b2
    dL_dy = y_pred - y_tgt
    dL_dh = dL_dy * w2
    dL_dz = dL_dh * (1.0 - h * h)
    dL_dw1_analytic = dL_dz * x0
    dL_dw1_numeric = central_difference(forward_loss, w1, h=1e-7)
    backprop_w1_error = abs(dL_dw1_analytic - dL_dw1_numeric)

    # Also check ∂L/∂w2 = (ŷ−y)·h
    def forward_loss_w2(ww2: float) -> float:
        hh = math.tanh(w1 * x0 + b1)
        yy = ww2 * hh + b2
        return 0.5 * (yy - y_tgt) ** 2

    dL_dw2_analytic = dL_dy * h
    dL_dw2_numeric = central_difference(forward_loss_w2, w2, h=1e-7)
    backprop_w2_error = abs(dL_dw2_analytic - dL_dw2_numeric)

    # D6: Adam bias-correction algebraic identities on fixed numbers.
    beta1, beta2 = 0.9, 0.999
    t = 3
    m_t, v_t = 0.12, 0.045
    m_hat = m_t / (1.0 - beta1**t)
    v_hat = v_t / (1.0 - beta2**t)
    adam_m_hat_error = abs(m_hat - (0.12 / (1.0 - 0.9**3)))
    adam_v_hat_error = abs(v_hat - (0.045 / (1.0 - 0.999**3)))
    # Update step: θ ← θ − α · m̂ / (√v̂ + ε)
    alpha, eps = 0.001, 1e-8
    theta = 2.0
    step = alpha * m_hat / (math.sqrt(v_hat) + eps)
    theta_new = theta - step
    adam_update_error = abs(theta_new - (theta - step))

    # D7: Confusion-matrix metrics on a fixed TP/FP/FN/TN table.
    tp, fp, fn, tn = 5, 2, 1, 8
    total = tp + fp + fn + tn
    accuracy = (tp + tn) / total
    precision = tp / (tp + fp)
    recall = tp / (tp + fn)
    f1 = 2.0 * precision * recall / (precision + recall)
    acc_error = abs(accuracy - 13.0 / 16.0)
    prec_error = abs(precision - 5.0 / 7.0)
    recall_error = abs(recall - 5.0 / 6.0)
    f1_exact = 2.0 * (5.0 / 7.0) * (5.0 / 6.0) / ((5.0 / 7.0) + (5.0 / 6.0))
    f1_error = abs(f1 - f1_exact)

    return {
        "affine_identity_error": affine_identity_error,
        "relu_pos_error": relu_pos_error,
        "relu_neg_error": relu_neg_error,
        "relu_zero_error": relu_zero_error,
        "leaky_neg_error": leaky_neg_error,
        "leaky_pos_error": leaky_pos_error,
        "tanh_zero_error": tanh_zero_error,
        "tanh_deriv_error": tanh_deriv_error,
        "mse_value_error": mse_value_error,
        "mse_expand_error": mse_expand_error,
        "softmax_sum_error": softmax_sum_error,
        "ce_match_error": ce_match_error,
        "bce_error": bce_error,
        "backprop_w1_error": backprop_w1_error,
        "backprop_w2_error": backprop_w2_error,
        "adam_m_hat_error": adam_m_hat_error,
        "adam_v_hat_error": adam_v_hat_error,
        "adam_update_error": adam_update_error,
        "acc_error": acc_error,
        "prec_error": prec_error,
        "recall_error": recall_error,
        "f1_error": f1_error,
    }


CHECKS = (
    ("D1", "affine_identity_error", 1e-12),
    ("D2a", "relu_pos_error", 1e-12),
    ("D2b", "relu_neg_error", 1e-12),
    ("D2c", "relu_zero_error", 1e-12),
    ("D2d", "leaky_neg_error", 1e-12),
    ("D2e", "leaky_pos_error", 1e-12),
    ("D2f", "tanh_zero_error", 1e-12),
    ("D2g", "tanh_deriv_error", 1e-8),
    ("D3a", "mse_value_error", 1e-12),
    ("D3b", "mse_expand_error", 1e-12),
    ("D4a", "softmax_sum_error", 1e-12),
    ("D4b", "ce_match_error", 1e-12),
    ("D4c", "bce_error", 1e-12),
    ("D5a", "backprop_w1_error", 1e-6),
    ("D5b", "backprop_w2_error", 1e-6),
    ("D6a", "adam_m_hat_error", 1e-12),
    ("D6b", "adam_v_hat_error", 1e-12),
    ("D6c", "adam_update_error", 1e-12),
    ("D7a", "acc_error", 1e-12),
    ("D7b", "prec_error", 1e-12),
    ("D7c", "recall_error", 1e-12),
    ("D7d", "f1_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--samples", type=int, default=64)
    args = parser.parse_args(argv)
    row = unit_row(samples=args.samples)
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
