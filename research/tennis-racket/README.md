# テニスラケット定理（中間軸の不安定）の数学命題（事前登録）

X [@matharium](https://x.com/matharium/status/2134322616655626269) から取り出した**オイラー方程式の線形化と保存の微分恒等式**を、物理閉形式や離散シミュレーションの前に命題として固定する。画面に印刷された値だけを動画事実とし、キャプション専用の主張は分けて書く。

画面の印刷:

- \(I_1=0.42\), \(I_2=0.75\), \(I_3=1.15\)（単位は画面に印刷されていない。SSIS と FFSS の模型では \(\mathrm{kg\,m^2}\)）
- \(I_1\dot\omega_1=(I_2-I_3)\omega_2\omega_3\) とその巡回
- 軸 2 は不安定、軸 1 と軸 3 は安定
- \(\ddot\delta=\Omega^2(I_2-I_1)(I_3-I_2)/(I_1 I_3)\,\delta\)
- 2 turns per second、\(\lambda=6.5\,\mathrm{s}^{-1}\)
- flips every \(1.7\,\mathrm{s}\)
- \(\mathbf{L}\) fixed

キャプションにあって画面に無いもの: “Nudged 1% off axis”。\(1\%\) は動画の測定事実として登録しない。エネルギー保存はキャプションの物理主張。トルク無しオイラー方程式が \(\lvert L\rvert\) と回転エネルギーを保つことは微分恒等式として登録してよい。閉形式の所有者は SSIS のまま。

自分で導いた値: 2 回転毎秒は \(\omega=4\pi\,\mathrm{rad/s}\)。印刷慣性では

\[
\frac{(I_2-I_1)(I_3-I_2)}{I_1 I_3}=\frac{0.33\cdot 0.40}{0.42\cdot 1.15}\approx 0.273291925,
\qquad
\lambda=\omega\sqrt{\cdots}\approx 6.569\,\mathrm{s}^{-1}.
\]

画面とキャプションの \(6.5\,\mathrm{s^{-1}}\) は粗い丸め。\(1.7\,\mathrm{s}\) は線形化の \(1/\lambda\) でも \(\pi/\lambda\) でもない。

軸 1（最小）と軸 3（最大）では対応する二乗係数が負なので、摂動は増大せず振動する。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 中間軸不安定の命題・線形化・印刷値の判定 | **Aoi** `research/tennis-racket/` | このパッケージ |
| 6DOF / SO(3) 恒等式 D1–D6 | Aoi [`research/six-dof-rigid-body`](../six-dof-rigid-body/README.md) | **複製しない** |
| オイラー右辺・回転エネルギー | [SSIS `rigid_body_6dof_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/6c779478ede2e193354f17b6e0252b6fe9f60f27/ssislib/rigid_body_6dof_reference.py) @ [`6c779478`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/6c779478ede2e193354f17b6e0252b6fe9f60f27) | `euler_rigid_body_omega_dot_rhs` / `rigid_body_kinetic_energy_j`。任意の `--ssis` |
| 中間軸成長率・主軸安定 | [SSIS `tennis_racket_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/6c779478ede2e193354f17b6e0252b6fe9f60f27/ssislib/tennis_racket_reference.py) @ [`6c779478`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/6c779478ede2e193354f17b6e0252b6fe9f60f27)（[PR #317](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/317) merge） | `intermediate_axis_growth_rate` / `principal_axis_spin_stability`。既存の `euler_rigid_body_omega_dot_rhs` を呼ぶ。blob は PR head `2b32adb6` と同じ。Aoi は所有者にしない |
| 離散 still | FluidFullSpeedSimulation | ここでは触らない |

- ここ（Aoi research）は命題の事前登録と、stdlib による判定 + 任意の SSIS 交差検証
- Aoi を物理の所有者にしない。結果を見て基準を動かさない。アニメーション再生は書かない

## 命題

| id | 主張 |
|---|---|
| TR1 | 印刷慣性。軸 2 が中間で不安定、軸 1 と 3 は安定 |
| TR2 | 印刷されたオイラー方程式 |
| TR3 | 中間軸の線形化 \(\ddot\delta=((I_2-I_1)(I_3-I_2)/(I_1 I_3))\omega^2\delta\) |
| TR4 | \(\omega=4\pi\,\mathrm{rad/s}\)、\(\lambda\approx 6.569\,\mathrm{s^{-1}}\)。印刷 \(6.5\,\mathrm{s^{-1}}\) は粗い丸め |
| TR5 | 最大軸・最小軸では二乗率が負で摂動は振動する |
| TR6 | 画面印刷 flips every \(1.7\,\mathrm{s}\)。\(1\%\) は登録しない |
| TR7 | トルク無しで \(\mathrm{d}\lvert L\rvert^2/\mathrm{d}t=0\)、回転エネルギーの微分も 0 |

`--ssis` で `ssislib/rigid_body_6dof_reference.py` があるとき TRX1–TRX2（オイラー右辺と回転エネルギー）。同じ checkout に `ssislib/tennis_racket_reference.py` があるときだけ TRX3–TRX4（`intermediate_axis_growth_rate` / `principal_axis_spin_stability`）。モジュールが無ければその交差検証をスキップして局所命題のみ判定する。

## 再現

```sh
python3 -S research/tennis_racket_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `6c779478ede2e193354f17b6e0252b6fe9f60f27` (PR #317 merge; `tennis_racket_reference.py` blob unchanged from head `2b32adb6`):

```sh
python3 -S research/tennis_racket_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（ω に rad/s、λ に s⁻¹、慣性モーメントに SSIS と FFSS の模型の kg·m²）。値・命題・判定の基準は変えていない。
