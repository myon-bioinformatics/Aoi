# 物理の根の恒等式、第二群（事前登録）

SciSeqInfSuites に載った十五の物理閉形式について、**数学の恒等式**を命題として固定する。測定実験ではない。

Aoi は恒等式と stdlib `--check` の所有者。閉形式の所有者は SSIS。局所関数は同じ恒等式を stdlib 判定のために計算する。`--ssis` は兄弟の値との交差検証であり、SSIS の公開 API を Aoi の閉形式として出さない。機能ヘッド `99aef7c3` は引用しない。

定数（SSIS と同じ SI 値）:

- \(G = 6.67430\times 10^{-11}\,\mathrm{m^3\,kg^{-1}\,s^{-2}}\)
- \(\varepsilon_0 = 8.8541878128\times 10^{-12}\,\mathrm{F/m}\)
- \(h = 6.62607015\times 10^{-34}\,\mathrm{J\,s}\)
- \(R = 8.31446261815324\,\mathrm{J\,mol^{-1}\,K^{-1}}\)（SI 定義値 \(N_Ak_B\)。C004 の SSIS #376 固定版で照合）
- \(k_B = 1.380649\times 10^{-23}\,\mathrm{J/K}\)
- \(c = 299792458\,\mathrm{m/s}\)
- 標準重力 \(g = 9.80665\,\mathrm{m/s^2}\)（静水圧）

第一群のクーロン・回路・核結合などは [`research/physics-root-identities`](../physics-root-identities/README.md)（PR #517）のまま。ここは書き換えない。ポアソン比の印刷命題は [`research/poisson-ratio`](../poisson-ratio/README.md)、Bernoulli 流線は [`research/bernoulli-streamline`](../bernoulli-streamline/README.md)。回路の線形代数は [`research/kirchhoff-linear`](../kirchhoff-linear/README.md)。

レンズメーカーはデカルト符号 \(1/f = (n-1)(1/R_1 - 1/R_2)\)。両凸は \(R_1 > 0\)、\(R_2 < 0\)。薄いレンズの結像カタログは変えない。

核反応の Q 値は呼び出し側の標本質量だけを使う。反応表は置かない。質量欠損の結合エネルギーは第一群のまま。

閉形式の所有者は SSIS（[PR #323](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/323) merge）@ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb)。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 十五の物理の根の恒等式と stdlib `--check` | **Aoi** `research/physics-root-identities-2/` | このパッケージ |
| ニュートン重力 | SSIS [`newton_gravitation_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/newton_gravitation_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | 任意の `--ssis` |
| フックの法則 | SSIS [`hooke_law_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/hooke_law_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | 単振動の \(\omega\) は別 |
| 静水圧 | SSIS [`hydrostatic_pressure_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/hydrostatic_pressure_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | 等温大気は別 |
| 平行板コンデンサ | SSIS [`parallel_plate_capacitor_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/parallel_plate_capacitor_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | 部分挿入誘電体は別 |
| ローレンツ力 | SSIS [`lorentz_force_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/lorentz_force_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | 軌道積分はしない |
| 半減期と残存量 | SSIS [`radioactive_half_life_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/radioactive_half_life_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | Bateman 連鎖は別 |
| ド・ブロイ波長 | SSIS [`de_broglie_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/de_broglie_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | Davisson–Germer は別 |
| 連続の式 | SSIS [`continuity_flow_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/continuity_flow_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | Bernoulli 流線は書き換えない |
| 向心加速度と向心力 | SSIS [`centripetal_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/centripetal_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | バンク角の試験は別 |
| 熱膨張 | SSIS [`thermal_expansion_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/thermal_expansion_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | 等方は \(\beta = 3\alpha\) |
| 潜熱 | SSIS [`latent_heat_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/latent_heat_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | 物質表なし |
| 気体分子運動論 | SSIS [`kinetic_theory_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/kinetic_theory_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | \(N_A = R/k_B\) |
| せん断・体積弾性率 | SSIS [`elastic_moduli_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/elastic_moduli_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | ヤング \(E=\sigma/\varepsilon\) は第一群側 |
| ポアソン比の印刷命題 | Aoi [`research/poisson-ratio`](../poisson-ratio/README.md) | **書き換えない** |
| レンズメーカー（デカルト） | SSIS [`lensmaker_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/lensmaker_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | 薄いレンズ結像は変えない |
| 核反応の Q 値 | SSIS [`nuclear_reaction_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/e67d59a194fcfe9d6caf212abe391be3472d16eb/ssislib/nuclear_reaction_reference.py) @ [`e67d59a1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/e67d59a194fcfe9d6caf212abe391be3472d16eb) | 反応表なし |
| 第一群の九恒等式 | Aoi [`research/physics-root-identities`](../physics-root-identities/README.md) | **書き換えない** |
| 離散 still / アニメーション | 置かない | FFSS は触らない。再生は書かない |

- ここ（Aoi research）は命題の事前登録と、stdlib `--check` + 任意の SSIS 交差検証
- `--ssis` で十五の `ssislib/*_reference.py` が揃っているときだけ PR2X1–PR2X15 を判定する。どれかが無ければ `skip/partial SSIS` と出し、局所命題だけ判定する
- 兄弟モジュールは静的な `import ssislib.*_reference` で読む。動的 import は使わない
- 第三者依存は足さない。結果を見て基準を動かさない。アニメーション再生は書かない

## 命題

| id | 主張 |
|---|---|
| PR2I1 | \(F = G m_1 m_2 / r^2\)、\(g = G M / r^2\)、\(\Phi = -G M / r\)。\(G = 6.67430\times 10^{-11}\,\mathrm{m^3\,kg^{-1}\,s^{-2}}\) |
| PR2I2 | \(F = -k x\)、\(U = \tfrac12 k x^2\) |
| PR2I3 | \(p = p_0 + \rho g h\) |
| PR2I4 | \(C = \kappa \varepsilon_0 A / d\)、\(Q = C V\)、\(U = \tfrac12 C V^2 = Q^2/(2C)\)。直列・並列。\(\varepsilon_0 = 8.8541878128\times 10^{-12}\,\mathrm{F/m}\) |
| PR2I5 | \(F = q(E + v \times B)\)。磁気力は速度に垂直 |
| PR2I6 | \(T_{1/2} = \ln 2 / \lambda\)、\(N(t) = N_0 e^{-\lambda t} = N_0 (1/2)^{t/T_{1/2}}\)、\(A = \lambda N\) |
| PR2I7 | \(\lambda = h/p\)、非相対論 \(\lambda = h/\sqrt{2 m K}\)。\(h = 6.62607015\times 10^{-34}\,\mathrm{J\,s}\) |
| PR2I8 | \(A_1 v_1 = A_2 v_2\) |
| PR2I9 | \(a = v^2/r = \omega^2 r\)、\(F = m v^2/r\) |
| PR2I10 | \(\Delta L = \alpha L_0 \Delta T\)。等方 \(\beta = 3\alpha\) |
| PR2I11 | \(Q = m L\) |
| PR2I12 | \(v_{\mathrm{rms}} = \sqrt{3 R T / M}\)、\((3/2) k_B T\)、\((3/2) R T\)、\(N_A = R/k_B\) |
| PR2I13 | \(G = \tau/\gamma\)、\(K = -\Delta P/(\Delta V/V)\)。任意の等方 \(E = 2G(1+\nu)\)、\(E = 3K(1-2\nu)\) |
| PR2I14 | デカルト \(1/f = (n-1)(1/R_1 - 1/R_2)\)。両凸 \(R_1 > 0\)、\(R_2 < 0\) |
| PR2I15 | \(Q = (m_{\mathrm{initial}} - m_{\mathrm{final}}) c^2\)。\(c = 299792458\,\mathrm{m/s}\) |

`--ssis` で SSIS があるときだけ PR2X1–PR2X15 交差検証。

## 再現

```sh
python3 -S research/physics_root_identities_2_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `e67d59a194fcfe9d6caf212abe391be3472d16eb` (PR #323 merge):

```sh
python3 -S research/physics_root_identities_2_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（定数 7 つと判定表）。値・命題・判定の基準は変えていない。
