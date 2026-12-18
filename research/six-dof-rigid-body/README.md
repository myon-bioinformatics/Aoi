# 剛体 6 自由度（surge/sway/heave + roll/pitch/yaw）の数学命題（事前登録）

X [@mathemetica](https://x.com/mathemetica/status/2133888977421910273) の Six Degrees of Freedom 解説から取り出した**数学的恒等式**を、物理エンジンや離散シミュレーションの前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ
- 物理の閉じた式（運動エネルギー・オイラー方程式・機体角速度写像）は [SciSeqInfSuites `rigid_body_6dof_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/02767c043a2b0417d37e4933b3cd0ebb0bdb7fd9/ssislib/rigid_body_6dof_reference.py)（main `02767c04`）
- 離散受入と静止投影（Translation / Rotation / Combined パネル）は [FluidFullSpeedSimulation `rigid_body_6dof_guide`](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/c8d85debe212467377b77cfc216ad84e2b792c0a/fluidlib/rigid_body_6dof_guide.py)（main `c8d85deb`）
- 四元数の乗法表は複製しない（`hamilton-algebra` H1–H4）

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| D1 | 姿勢は位置 3 + 向き 3 = 6 自由度 |
| D2 | 機体軸（surge, sway, heave）は右手正規直交 |
| D3 | 機体角速度 $\omega=(p,q,r)$ で $\|\omega\|^2=p^2+q^2+r^2$ |
| D4 | 機体→慣性の線速度 $v_I = R v_B$、$v_B = R^\top v_I$ |
| D5 | ZYX オイラー合成 $R=R_z(\psi)R_y(\theta)R_x(\phi)$ は $R^\top R=I$、$\det R=1$ |
| D6 | ねじれ $\xi=(v_B,\omega_B)$ は 6 成分；純並進は $\omega=0$、純回転は $v=0$ |

## 再現

```sh
python3 -S research/six-dof-rigid-body/six_dof_rigid_body_math.py --check
```

Sibling SciSeqInfSuites に `ssislib/rigid_body_6dof_reference.py` があるときだけ物理残差も見る:

```sh
python3 -S research/six-dof-rigid-body/six_dof_rigid_body_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
