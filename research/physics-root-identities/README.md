# 物理の根の恒等式（事前登録）

SciSeqInfSuites に載った九つの物理閉形式について、**数学の恒等式**を命題として固定する。測定実験ではない。

Aoi は恒等式と stdlib `--check` の所有者。閉形式の所有者は SSIS。局所関数は同じ恒等式を stdlib 判定のために計算する。`--ssis` は兄弟の値との交差検証であり、SSIS の公開 API を Aoi の閉形式として出さない。機能ヘッド `e4b5cfb2` は引用しない。

定数（SSIS と同じ SI 値）:

- \(\varepsilon_0 = 8.8541878128\times 10^{-12}\,\mathrm{F/m}\)
- \(\mu_0 = 1.25663706212\times 10^{-6}\,\mathrm{N/A^2}\)
- \(R = 8.31446261815324\,\mathrm{J\,mol^{-1}\,K^{-1}}\)（SI 定義値 \(N_Ak_B\)。C004 の SSIS #376 固定版で照合）
- \(c = 299792458\,\mathrm{m/s}\)
- 標準重力 \(g = 9.80665\,\mathrm{m/s^2}\)（アルキメデス）

回路ではオーム、直並列、三点の KCL/KVL 残差だけを見る。KCL/KVL の線形代数、Wheatstone、オペアンプ極限、RC の ODE は [`research/kirchhoff-linear`](../kirchhoff-linear/README.md) K1–K4 のまま。ここは複製しない。

球面鏡は実正符号 \(1/f = 1/d_o + 1/d_i\)、\(m = -d_i/d_o\)。薄いレンズの試験規約では正の像距離の側が逆である。レンズのパッケージは変えない。

核結合の検査は呼び出し側の標本質量だけを使う。核種表は置かない。

ファラデーの磁束微分は [`research/faraday-induction`](../faraday-induction/README.md)、ポアソン比の印刷命題は [`research/poisson-ratio`](../poisson-ratio/README.md)。どちらも書き換えない。

閉形式の所有者は SSIS（[PR #322](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/322) merge）@ [`b8241f24`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/b8241f247752176a37dcbc6bebfc441a284a1845)。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 九つの物理の根の恒等式と stdlib `--check` | **Aoi** `research/physics-root-identities/` | このパッケージ |
| クーロン点電荷の閉形式 | SSIS [`coulomb_point_charge_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/b8241f247752176a37dcbc6bebfc441a284a1845/ssislib/coulomb_point_charge_reference.py) @ [`b8241f24`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/b8241f247752176a37dcbc6bebfc441a284a1845) | 任意の `--ssis` |
| 直線電流・長いソレノイドの閉形式 | SSIS [`magnetostatic_source_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/b8241f247752176a37dcbc6bebfc441a284a1845/ssislib/magnetostatic_source_reference.py) @ [`b8241f24`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/b8241f247752176a37dcbc6bebfc441a284a1845) | ソレノイド \(L\) はファラデー側 |
| オーム・直並列・KCL/KVL 残差 | SSIS [`circuit_law_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/b8241f247752176a37dcbc6bebfc441a284a1845/ssislib/circuit_law_reference.py) @ [`b8241f24`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/b8241f247752176a37dcbc6bebfc441a284a1845) | 回路網ソルバではない |
| KCL/KVL 線形代数・Wheatstone・オペアンプ・RC ODE | Aoi [`research/kirchhoff-linear`](../kirchhoff-linear/README.md) K1–K4 | **複製しない** |
| 理想気体・第一法則・等温・断熱 | SSIS [`ideal_gas_thermo_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/b8241f247752176a37dcbc6bebfc441a284a1845/ssislib/ideal_gas_thermo_reference.py) @ [`b8241f24`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/b8241f247752176a37dcbc6bebfc441a284a1845) | \(W\) は系がする仕事 |
| 音速の二つの表示 | SSIS [`sound_speed_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/b8241f247752176a37dcbc6bebfc441a284a1845/ssislib/sound_speed_reference.py) @ [`b8241f24`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/b8241f247752176a37dcbc6bebfc441a284a1845) | 音管は入力の音速を使う |
| 浮力と浮体 | SSIS [`archimedes_buoyancy_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/b8241f247752176a37dcbc6bebfc441a284a1845/ssislib/archimedes_buoyancy_reference.py) @ [`b8241f24`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/b8241f247752176a37dcbc6bebfc441a284a1845) | Stokes 沈降は別 |
| ヤング率 | SSIS [`young_modulus_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/b8241f247752176a37dcbc6bebfc441a284a1845/ssislib/young_modulus_reference.py) @ [`b8241f24`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/b8241f247752176a37dcbc6bebfc441a284a1845) | ひずみは Poisson 側の定義を再利用しうる |
| ポアソン比の印刷命題 | Aoi [`research/poisson-ratio`](../poisson-ratio/README.md) | **書き換えない** |
| 球面鏡（実正符号） | SSIS [`spherical_mirror_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/b8241f247752176a37dcbc6bebfc441a284a1845/ssislib/spherical_mirror_reference.py) @ [`b8241f24`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/b8241f247752176a37dcbc6bebfc441a284a1845) | 薄いレンズ規約は変えない |
| 核の質量欠損と結合エネルギー | SSIS [`nuclear_binding_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/b8241f247752176a37dcbc6bebfc441a284a1845/ssislib/nuclear_binding_reference.py) @ [`b8241f24`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/b8241f247752176a37dcbc6bebfc441a284a1845) | 核種表なし |
| ファラデー誘導の微分恒等式 | Aoi [`research/faraday-induction`](../faraday-induction/README.md) | **書き換えない** |
| 離散 still / アニメーション | 置かない | FFSS は触らない。再生は書かない |

- ここ（Aoi research）は命題の事前登録と、stdlib `--check` + 任意の SSIS 交差検証
- `--ssis` で九つの `ssislib/*_reference.py` が揃っているときだけ PRIX1–PRIX9 を判定する。どれかが無ければ `skip/partial SSIS` と出し、局所命題だけ判定する
- 第三者依存は足さない。結果を見て基準を動かさない。アニメーション再生は書かない

## 命題

| id | 主張 |
|---|---|
| PRI1 | \(F = k q_1 q_2 / r^2\)、\(k = 1/(4\pi\varepsilon_0)\)。異符号は引力。\(E = V/r\) |
| PRI2 | 直線電流 \(B = \mu_0 I /(2\pi r)\)。長いソレノイド \(B = \mu_0 n I\) |
| PRI3 | オームとその逆。直列は和。並列は \(1/R = \sum 1/R_i\)。三点 KCL/KVL 残差 0 A / 0 V。線形代数は kirchhoff-linear |
| PRI4 | \(PV = nRT\)。\(\Delta U = Q - W\)。等温 \(\Delta U = 0\)、\(Q = W = nRT\ln(V_2/V_1)\)。断熱 \(Q = 0\)、\(TV^{\gamma-1}\) 一定、\(W = -\Delta U\) |
| PRI5 | \(\sqrt{\gamma RT/M} = \sqrt{\gamma P/\rho}\)（\(\rho = PM/(RT)\)） |
| PRI6 | \(F_b = \rho V g\)。浮体の沈み込み率 \(\rho_\text{object}/\rho_\text{fluid}\)。その体積で重量 = 浮力 |
| PRI7 | \(\sigma = F/A\)、\(\varepsilon = \Delta L/L_0\)、\(E = \sigma/\varepsilon\)、\(\Delta L = FL/(AE)\) |
| PRI8 | 実正符号 \(1/f = 1/d_o + 1/d_i\)、\(m = -d_i/d_o\)。薄いレンズは正の像距離の側が逆 |
| PRI9 | \(\Delta m = Z m_p + N m_n - M\)、\(E = \Delta m c^2\)、核子あたり \(E/A\)。標本質量のみ |

`--ssis` で SSIS があるときだけ PRIX1–PRIX9 交差検証。

## 再現

```sh
python3 -S research/physics_root_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `b8241f247752176a37dcbc6bebfc441a284a1845` (PR #322 merge):

```sh
python3 -S research/physics_root_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（定数 5 つ、PRI3 の残差 0 に A と V）。値・命題・判定の基準は変えていない。
