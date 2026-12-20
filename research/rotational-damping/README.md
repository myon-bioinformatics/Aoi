# 回転減衰の数学命題（事前登録）

依頼は黄金回転についての議論から来た。測定実験ではない。

剛体ロータに線形抵抗トルクがあるときの微積分を登録する。

\[
I\frac{d\omega}{dt}=-b\omega,
\qquad
\omega(t)=\omega_0\exp\bigl(-(b/I)t\bigr),
\qquad
E(t)=\tfrac12 I\omega(t)^2=E_0\exp\bigl(-2(b/I)t\bigr).
\]

\(b=0\) なら \(\omega\) と \(E\) は一定。\(b>0\) ならどちらも減衰する。この ODE に黄金螺旋の形は現れない。自己相似は \(b=0\) を意味しない。

既存の [`research/kirchhoff-linear`](../kirchhoff-linear/README.md) K4 は RC 充電 \(V(t)=V_\infty(1-e^{-t/\tau})\) であり、このロータ方程式ではない。書き換えず、RD6 が K4 の残差判定を再利用する。[`research/calculus-topics`](../calculus-topics/README.md) の一般導関数とも別。[`research/golden-spiral`](../golden-spiral/README.md) GS4 の自己相似は抵抗係数を決めない。

閉形式の所有者は SSIS [`rigid_rotor_linear_drag_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/150f9a99b869350e08ce93e37301a242d812e8d4/ssislib/rigid_rotor_linear_drag_reference.py) @ [`150f9a99`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/150f9a99b869350e08ce93e37301a242d812e8d4)（[PR #320](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/320) merge）。Aoi は命題と stdlib `--check` の所有者のまま。`--ssis` はその閉形式との交差検証であり、Aoi の恒等式判定を置き換えない。機能ヘッド `d10db7f4` は引用しない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 線形抵抗ロータの ODE・指数解・エネルギー減衰の判定 | **Aoi** `research/rotational-damping/` | このパッケージ（stdlib 微分 `--check`） |
| RC 充電の指数 ODE | Aoi [`research/kirchhoff-linear`](../kirchhoff-linear/README.md) K4 | **複製しない**。RD6 が K4 を再利用する |
| 一般の導関数チェック | Aoi [`research/calculus-topics`](../calculus-topics/README.md) T2 | この ODE の所有者ではない |
| 黄金螺旋の自己相似 | Aoi [`research/golden-spiral`](../golden-spiral/README.md) GS4 | 抵抗 ODE ではない。RD6 が GS4 を再利用する |
| 6DOF の回転エネルギー閉形式 | SSIS `rigid_body_6dof_reference.rigid_body_kinetic_energy_j` @ `6c779478` | トルク無し 3 軸エネルギー。線形抵抗の \(\omega(t)\) ではない |
| 数値 ODE | SSIS [`calculus.solve_ode_rk4`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/150f9a99b869350e08ce93e37301a242d812e8d4/ssislib/calculus.py) @ [`150f9a99`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/150f9a99b869350e08ce93e37301a242d812e8d4) | 汎用 RK4。この閉形式の所有者ではない |
| 線形抵抗ロータの閉形式 | SSIS [`rigid_rotor_linear_drag_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/150f9a99b869350e08ce93e37301a242d812e8d4/ssislib/rigid_rotor_linear_drag_reference.py) @ [`150f9a99`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/150f9a99b869350e08ce93e37301a242d812e8d4) | 任意の `--ssis`。指数重みは `math_primitives.relaxation_weights` |

- ここ（Aoi research）は命題の事前登録と、有界な stdlib 微分による判定 + 任意の SSIS 交差検証
- `--ssis` で `ssislib/rigid_rotor_linear_drag_reference.py` があるときだけ RDX1–RDX5 を判定する。モジュールが無ければスキップして局所命題のみ判定する
- 第三者依存は足さない。結果を見て基準を動かさない。アニメーション再生は書かない

## 命題

| id | 主張 |
|---|---|
| RD1 | \(I\,d\omega/dt=-b\omega\) |
| RD2 | \(\omega(t)=\omega_0\exp(-(b/I)t)\) |
| RD3 | \(E(t)=\tfrac12 I\omega(t)^2=E_0\exp(-2(b/I)t)\) |
| RD4 | \(b=0\) なら \(\omega\) と \(E\) は一定 |
| RD5 | \(b>0\) ならどちらも減衰する |
| RD6 | 黄金螺旋の形は現れない。自己相似は \(b=0\) を意味しない |

`--ssis` で SSIS があるときだけ RDX1–RDX5 交差検証（\(\omega(t)\)、\(E(t)\)、真空極限、正抵抗の減衰、黄金比が抵抗則に無いこと）。

## 再現

```sh
python3 -S research/rotational-damping/rotational_damping_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `150f9a99b869350e08ce93e37301a242d812e8d4` (PR #320 merge):

```sh
python3 -S research/rotational-damping/rotational_damping_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
