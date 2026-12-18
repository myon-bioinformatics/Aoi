#!/usr/bin/env python3
"""Judge neural-architecture formula identities (stdlib only).

Architecture *formulas* only — no training loops, no posters.
σ / ReLU / Adam live in research/sigmoid-neuron and
research/deep-learning-formulas; this judge does not re-check them.
"""

from __future__ import annotations

import argparse
import math
import sys


def softmax_rows(matrix: list[list[float]]) -> list[list[float]]:
    """Row-wise softmax with max-subtraction for stability."""
    out: list[list[float]] = []
    for row in matrix:
        m = max(row)
        exps = [math.exp(v - m) for v in row]
        s = sum(exps)
        out.append([e / s for e in exps])
    return out


def mat_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    n, k = len(a), len(a[0])
    m = len(b[0])
    if len(b) != k:
        raise ValueError("incompatible shapes")
    out = [[0.0] * m for _ in range(n)]
    for i in range(n):
        for j in range(m):
            s = 0.0
            for t in range(k):
                s += a[i][t] * b[t][j]
            out[i][j] = s
    return out


def transpose(a: list[list[float]]) -> list[list[float]]:
    return [[a[i][j] for i in range(len(a))] for j in range(len(a[0]))]


def unit_row() -> dict[str, float]:
    # N1: MLP stacked affine z = Wx + b (two layers; no σ).
    x = [0.5, -1.0, 2.0]
    w1 = [[0.4, -0.3, 0.8], [1.1, 0.2, -0.5]]
    b1 = [-0.2, 0.1]
    h = [
        sum(w1[i][j] * x[j] for j in range(3)) + b1[i]
        for i in range(2)
    ]
    w2 = [[0.7, -0.4]]
    b2 = [0.05]
    z = [sum(w2[0][j] * h[j] for j in range(2)) + b2[0]]
    # Recompute layer-by-layer identity
    h_re = [
        w1[0][0] * x[0] + w1[0][1] * x[1] + w1[0][2] * x[2] + b1[0],
        w1[1][0] * x[0] + w1[1][1] * x[1] + w1[1][2] * x[2] + b1[1],
    ]
    z_re = w2[0][0] * h_re[0] + w2[0][1] * h_re[1] + b2[0]
    mlp_affine_error = max(abs(h[0] - h_re[0]), abs(h[1] - h_re[1]), abs(z[0] - z_re))

    # N2: discrete 1D convolution toy: y[i] = Σ_k k[k] · x[i+k] (valid).
    signal = [1.0, 2.0, 3.0, 4.0, 5.0]
    kernel = [0.5, 0.0, -0.5]  # centered difference-like
    # valid indices i where i+k in range for k in {-1,0,1} → i=1,2,3
    conv = []
    for i in range(1, 4):
        s = kernel[0] * signal[i - 1] + kernel[1] * signal[i] + kernel[2] * signal[i + 1]
        conv.append(s)
    # Exact: i=1 → 0.5*1 + 0*(-2? wait) + (-0.5)*3 = 0.5 - 1.5 = -1.0
    # i=2 → 0.5*2 + 0 - 0.5*4 = 1 - 2 = -1.0
    # i=3 → 0.5*3 + 0 - 0.5*5 = 1.5 - 2.5 = -1.0
    conv_exact = [-1.0, -1.0, -1.0]
    cnn_conv_error = max(abs(a - b) for a, b in zip(conv, conv_exact))

    # N3: LSTM cell/gate update identities (forget/input/output + cell).
    # Fixed numbers; σ and tanh point values from math (not re-proving σ').
    def sig(z: float) -> float:
        if z >= 0.0:
            ez = math.exp(-z)
            return 1.0 / (1.0 + ez)
        ez = math.exp(z)
        return ez / (1.0 + ez)

    f_t = sig(0.5)  # forget
    i_t = sig(-0.2)  # input
    o_t = sig(0.1)  # output
    g_t = math.tanh(0.3)  # candidate
    c_prev = 0.8
    c_t = f_t * c_prev + i_t * g_t
    h_t = o_t * math.tanh(c_t)
    # Algebraic recompute
    c_re = f_t * c_prev + i_t * g_t
    h_re = o_t * math.tanh(c_re)
    lstm_cell_error = abs(c_t - c_re)
    lstm_hidden_error = abs(h_t - h_re)
    # Gate ranges: σ ∈ (0,1), tanh ∈ (-1,1)
    lstm_gate_range_error = 0.0
    for g in (f_t, i_t, o_t):
        if not (0.0 < g < 1.0):
            lstm_gate_range_error = max(lstm_gate_range_error, 1.0)
    if not (-1.0 < g_t < 1.0):
        lstm_gate_range_error = max(lstm_gate_range_error, 1.0)

    # N4: Transformer attention softmax(QKᵀ/√d) rows sum to 1.
    d = 4
    q = [[1.0, 0.0, 0.5, -0.5], [0.0, 1.0, -0.5, 0.5]]
    k = [[0.5, 0.5, 0.0, 1.0], [1.0, -1.0, 0.5, 0.0], [0.0, 0.0, 1.0, 1.0]]
    # scores = Q Kᵀ / √d  → shape (2, 3)
    kt = transpose(k)
    scores = mat_mul(q, kt)
    scale = math.sqrt(d)
    scores = [[v / scale for v in row] for row in scores]
    attn = softmax_rows(scores)
    attn_row_sum_error = max(abs(sum(row) - 1.0) for row in attn)
    attn_nonneg_error = 0.0
    for row in attn:
        for v in row:
            if v < -1e-15:
                attn_nonneg_error = max(attn_nonneg_error, abs(v))

    # N5: Autoencoder reconstruction MSE on fixed toy.
    # Encode x → z = W_e x (linear), decode x̂ = W_d z; MSE on fixed sample.
    x_ae = [1.0, 2.0, 3.0]
    w_e = [[0.5, 0.0, -0.5], [0.0, 1.0, 0.0]]  # 2×3
    z_ae = [sum(w_e[i][j] * x_ae[j] for j in range(3)) for i in range(2)]
    # z = [0.5-1.5, 2] = [-1, 2]
    w_d = [[1.0, 0.5], [0.0, 1.0], [-1.0, 0.0]]  # 3×2
    x_hat = [sum(w_d[i][j] * z_ae[j] for j in range(2)) for i in range(3)]
    # x̂ = [-1+1, 2, 1] = [0, 2, 1]
    mse = sum((x_hat[i] - x_ae[i]) ** 2 for i in range(3)) / 3.0
    # (0-1)²+(2-2)²+(1-3)² = 1+0+4 = 5; /3 = 5/3
    ae_mse_error = abs(mse - 5.0 / 3.0)
    ae_latent_error = max(abs(z_ae[0] - (-1.0)), abs(z_ae[1] - 2.0))

    # N6: GAN value toy V = log D(x) + log(1−D(G(z))) with fixed numbers.
    d_real = 0.9
    d_fake = 0.2
    v = math.log(d_real) + math.log(1.0 - d_fake)
    v_exact = math.log(0.9) + math.log(0.8)
    gan_value_error = abs(v - v_exact)

    # N7: Diffusion fixed β schedule — ᾱ_t = Π_{s=1}^t α_s with α_s = 1−β_s.
    betas = (0.1, 0.2, 0.3)
    alphas = tuple(1.0 - b for b in betas)
    alpha_bar = 1.0
    bars = []
    for a in alphas:
        alpha_bar *= a
        bars.append(alpha_bar)
    # Product identity: ᾱ_3 = α1 α2 α3
    prod = alphas[0] * alphas[1] * alphas[2]
    diffusion_abar_error = abs(bars[-1] - prod)
    # Monotone nonincreasing when β∈(0,1): ᾱ_t decreasing
    diffusion_mono_error = 0.0
    for i in range(1, len(bars)):
        if bars[i] > bars[i - 1] + 1e-15:
            diffusion_mono_error = max(diffusion_mono_error, bars[i] - bars[i - 1])
    # Exact: 0.9, 0.9*0.8=0.72, 0.72*0.7=0.504
    diffusion_value_error = max(
        abs(bars[0] - 0.9),
        abs(bars[1] - 0.72),
        abs(bars[2] - 0.504),
    )

    # N8: GNN mean-pool aggregation identity.
    # h_v' = mean_{u∈N(v)} h_u  (fixed neighborhood)
    neigh = [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]]
    pooled = [
        sum(neigh[i][j] for i in range(3)) / 3.0
        for j in range(2)
    ]
    # Exact: [(1+3+5)/3, (2+4+6)/3] = [3, 4]
    gnn_mean_error = max(abs(pooled[0] - 3.0), abs(pooled[1] - 4.0))
    # Sum-then-divide equals componentwise mean
    gnn_sum_div_error = max(
        abs(pooled[0] - (1.0 + 3.0 + 5.0) / 3.0),
        abs(pooled[1] - (2.0 + 4.0 + 6.0) / 3.0),
    )

    return {
        "mlp_affine_error": mlp_affine_error,
        "cnn_conv_error": cnn_conv_error,
        "lstm_cell_error": lstm_cell_error,
        "lstm_hidden_error": lstm_hidden_error,
        "lstm_gate_range_error": lstm_gate_range_error,
        "attn_row_sum_error": attn_row_sum_error,
        "attn_nonneg_error": attn_nonneg_error,
        "ae_mse_error": ae_mse_error,
        "ae_latent_error": ae_latent_error,
        "gan_value_error": gan_value_error,
        "diffusion_abar_error": diffusion_abar_error,
        "diffusion_mono_error": diffusion_mono_error,
        "diffusion_value_error": diffusion_value_error,
        "gnn_mean_error": gnn_mean_error,
        "gnn_sum_div_error": gnn_sum_div_error,
    }


CHECKS = (
    ("N1", "mlp_affine_error", 1e-12),
    ("N2", "cnn_conv_error", 1e-12),
    ("N3a", "lstm_cell_error", 1e-12),
    ("N3b", "lstm_hidden_error", 1e-12),
    ("N3c", "lstm_gate_range_error", 1e-12),
    ("N4a", "attn_row_sum_error", 1e-12),
    ("N4b", "attn_nonneg_error", 1e-12),
    ("N5a", "ae_mse_error", 1e-12),
    ("N5b", "ae_latent_error", 1e-12),
    ("N6", "gan_value_error", 1e-12),
    ("N7a", "diffusion_abar_error", 1e-12),
    ("N7b", "diffusion_mono_error", 1e-12),
    ("N7c", "diffusion_value_error", 1e-12),
    ("N8a", "gnn_mean_error", 1e-12),
    ("N8b", "gnn_sum_div_error", 1e-12),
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
