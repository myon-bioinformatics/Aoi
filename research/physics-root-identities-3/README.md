# 物理の根の恒等式、第三群（事前登録）

SciSeqInfSuites に載った二十二の物理閉形式について、**数学の恒等式**を命題として固定する。測定実験ではない。

Aoi は恒等式と stdlib `--check` の所有者。閉形式の所有者は SSIS。局所関数は同じ恒等式を stdlib 判定のために計算する。`--ssis` は兄弟の値との交差検証であり、SSIS の公開 API を Aoi の閉形式として出さない。機能ヘッド `797b2ccc` は引用しない。

定数（SSIS と同じ SI 値）:

- \(\varepsilon_0 = 8.8541878128\times 10^{-12}\,\mathrm{F/m}\)
- \(h = 6.62607015\times 10^{-34}\,\mathrm{J\,s}\)
- \(c = 299792458\,\mathrm{m/s}\)
- \(R = 8.31446261815324\,\mathrm{J\,mol^{-1}\,K^{-1}}\)（SI 定義値 \(N_Ak_B\)。C004 の SSIS #376 固定版で照合）
- 標準重力 \(g = 9.80665\,\mathrm{m/s^2}\)（仕事・毛管）
- \(\mu_0 = 1.25663706212\times 10^{-6}\,\mathrm{N/A^2}\)
- 音の参照強度 \(I_0 = 10^{-12}\,\mathrm{W/m^2}\)

第一群のクーロン・直線/ソレノイド磁場・オームネットワーク・理想気体状態方程式・結合欠損は [`research/physics-root-identities`](../physics-root-identities/README.md) のまま。第二群は [`research/physics-root-identities-2`](../physics-root-identities-2/README.md)。回路の線形代数は [`research/kirchhoff-linear`](../kirchhoff-linear/README.md)。

第三群では理想気体はメイヤー・単原子内部エネルギー・\(\gamma=5/3\) を検査し、回路は電力の三形式、磁気静力学は円形ループ軸上磁場、核は \(E=mc^2\) だけを検査する。第一群と重なる API は `--ssis` 交差検証でも新規分だけ比較する。

閉形式の所有者は SSIS（[PR #324](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/324) merge）@ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb)。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 二十二の物理の根の恒等式と stdlib `--check` | **Aoi** `research/physics-root-identities-3/` | このパッケージ |
| 熱容量と断熱混合 | SSIS [`calorimetry_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/calorimetry_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 潜熱は第二群 |
| 定常伝導 | SSIS [`thermal_conduction_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/thermal_conduction_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 1D 拡散は別 |
| ニュートン冷却 | SSIS [`newton_cooling_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/newton_cooling_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 放射 \(T^4\) は別 |
| 抵抗率 | SSIS [`resistivity_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/resistivity_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | オーム自体は第一群 |
| 屈折・全反射 | SSIS [`refraction_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/refraction_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | フェルマは別 |
| 光子エネルギー・運動量 | SSIS [`photon_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/photon_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 光電効果は別 |
| 摩擦 | SSIS [`friction_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/friction_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 斜面モデルは別 |
| 仕事とエネルギー | SSIS [`work_energy_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/work_energy_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | フック弾性は第二群 |
| 回転動力学 | SSIS [`rotational_dynamics_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/rotational_dynamics_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 向心は第二群 |
| 等加速度・射出 | SSIS [`kinematics_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/kinematics_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 粘性抵抗は別 |
| 波の関係 | SSIS [`wave_relation_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/wave_relation_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 管・弦は別 |
| 音強度・レベル | SSIS [`sound_intensity_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/sound_intensity_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 音速は第一群 |
| ガウス対称性 | SSIS [`gauss_symmetry_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/gauss_symmetry_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 点電荷は第一群 |
| LC 共振 | SSIS [`lc_resonance_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/lc_resonance_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | RLC 減衰は別 |
| 不確定性 | SSIS [`uncertainty_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/uncertainty_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | パケット解はしない |
| 毛管 | SSIS [`capillarity_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/capillarity_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 分散関係は別 |
| 粘性せん断 | SSIS [`viscous_shear_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/viscous_shear_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | ポアズイユは別 |
| エントロピー | SSIS [`entropy_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/entropy_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | カルノーは別 |
| 理想気体熱力学（拡張） | SSIS [`ideal_gas_thermo_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/ideal_gas_thermo_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 状態方程式は第一群 |
| 回路電力（拡張） | SSIS [`circuit_law_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/circuit_law_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | KCL/KVL は第一群 |
| 円形ループ磁場（拡張） | SSIS [`magnetostatic_source_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/magnetostatic_source_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 直線/ソレノイドは第一群 |
| 静止エネルギー（拡張） | SSIS [`nuclear_binding_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/9f31a5cd85095412364dd42c1dd6de08043435bb/ssislib/nuclear_binding_reference.py) @ [`9f31a5cd`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9f31a5cd85095412364dd42c1dd6de08043435bb) | 結合欠損は第一群 |
| 第一・二群 | Aoi [`physics-root-identities`](../physics-root-identities/README.md), [`physics-root-identities-2`](../physics-root-identities-2/README.md) | **書き換えない** |
| 離散 still / アニメーション | 置かない | FFSS は触らない |

- ここ（Aoi research）は命題の事前登録と、stdlib `--check` + 任意の SSIS 交差検証
- `--ssis` で二十二の `ssislib/*_reference.py` が揃っているときだけ PR3X1–PR3X22 を判定する
- 兄弟モジュールは静的な `import ssislib.*_reference` で読む（アルファベット順）
- 第三者依存は足さない

## 命題

| id | 主張 |
|---|---|
| PR3I1 | \(Q=mc\Delta T\)、混合物平衡、熱収支の和 0 J |
| PR3I2 | \(H=\Delta T/R\)、\(R=L/(kA)\) |
| PR3I3 | ニュートン冷却の率と解、\(T(0)=T_0\) |
| PR3I4 | \(R=\rho L/A\) の往復 |
| PR3I5 | スネル、臨界屈折、全反射の境界 |
| PR3I6 | \(E=hf=hc/\lambda\)、\(p=E/c\) |
| PR3I7 | 動・静止摩擦 |
| PR3I8 | 運動・位置・仕事・仕事率、\(g=9.80665\,\mathrm{m/s^2}\) |
| PR3I9 | トルク、慣性モーメント、\(\alpha\)、\(L\)、回転 \(K\) |
| PR3I10 | 等加速度三式と射出 |
| PR3I11 | \(v=f\lambda\) |
| PR3I12 | 逆二乗と 0 dB |
| PR3I13 | 無限線・無限面の \(E\) |
| PR3I14 | \(f=\omega/(2\pi)\) |
| PR3I15 | \(\hbar\)、不確定性積 |
| PR3I16 | 毛管圧・泡・上昇符号 |
| PR3I17 | \(\tau=\eta\,du/dy\) |
| PR3I18 | 可逆 \(\Delta S\)、等温 \(\Delta S\) |
| PR3I19 | メイヤー、単原子 \(U\) |
| PR3I20 | \(P=VI=I^2R=V^2/R\) |
| PR3I21 | ループ中心磁場 |
| PR3I22 | \(E=mc^2\) |

`--ssis` で SSIS があるときだけ PR3X1–PR3X22 交差検証。

## 再現

```sh
python3 -S research/physics_root_identities_3_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `9f31a5cd85095412364dd42c1dd6de08043435bb` (PR #324 merge):

```sh
python3 -S research/physics_root_identities_3_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（定数 6 つと判定表、PR3I1 の熱収支の和 0 に J）。値・命題・判定の基準は変えていない。
