# Symbolic Syntax（カタログ恒等式）の命題（事前登録）

X [@matheorems](https://x.com/matheorems/status/2133667046760349793) の The Symbolic Syntax から取り出した**カタログ恒等式**だけを命題として固定する。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| Math proposition / identity checks | **Aoi** `research/symbolic-syntax/` | This package (always-runnable stdlib) |
| Physics closed forms (L/H, λ↔k, quarks, Higgs V, Maxwell c) | [SciSeqInfSuites `symbolic_syntax_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/d07b55b637762c73a42a8e0d2be9ae64aa39449d/ssislib/symbolic_syntax_reference.py) | Pin `d07b55b6` ([PR #310](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/310)); optional `--ssis` cross-check |
| Discrete still sims | FluidFullSpeedSimulation | Not here |
| Stationary-action path variation δS | Aoi `research/action-principle/` | **Not duplicated** (variational, not L/H algebra) |
| Quaternion / Cayley–Hamilton | Aoi `research/hamilton-algebra/` | **Not duplicated** (algebra, not H=T+V) |

- ここ（Aoi research）は stdlib による恒等式判定 + 任意の SSIS 交差検証
- CODATA μ₀/ε₀ は再所有しない；光子速度は SSIS `photon_speed_mps()`（→ Maxwell vacuum）があるときだけ相対誤差を見る
- 結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| S1 | 陽子 uud 電荷 = +1 e（厳密有理数、e は素電荷） |
| S2 | 中性子 udd 電荷 = 0 e（厳密有理数） |
| S3 | $H-L=2V$ |
| S4 | $H+L=2T$ |
| S5 | $\lambda=2\pi/k$ 往復で $\lambda k-2\pi\approx 0$ |
| S6 | Higgs $V'(\pm v)\approx 0$ |
| S7 | Higgs $V''(\pm v)>0$ |
| S8 | Higgs $V''(\pm v)\approx 2\mu^2$ |
| S9 | Higgs $V''(0)<0$ |

`--ssis` で `ssislib/symbolic_syntax_reference.py` があるときだけ SX1–SX6 交差検証（光子 $c$ 相対誤差を含む）。モジュールが無ければスキップして局所命題のみ判定する。

## 再現

```sh
python3 -S research/symbolic_syntax_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `d07b55b637762c73a42a8e0d2be9ae64aa39449d`:

```sh
python3 -S research/symbolic_syntax_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（S1 と S2 の電荷に素電荷 e）。値・命題・判定の基準は変えていない。
