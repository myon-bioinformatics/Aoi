# ベクトル微分の数学命題（事前登録）

X [@solvingforz](https://x.com/solvingforz) の Vector Derivatives 早見表から取り出した**数学的恒等式**を、物理エンジンや離散シミュレーションの前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ
- EM / Maxwell の演算子解釈は置かない（物理閉形式が要るなら SSIS）
- 関連の積分型は `research/integral-types`、測度は `research/measure-space`

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| V1 | 直交曲線座標のスケール因子表 |
| V2 | $\nabla\varphi$ が三座標系で一致 |
| V3 | $\mathrm{div}\,F=3$ が三座標系で一致 |
| V4 | $\mathrm{curl}\,G=(0,0,2)$ が一致 |
| V5 | $\Delta\psi=6$ が Cartesian / spherical で一致 |
| V6 | $\Box F=0$（平面波、$\omega=ck$）。符号規約は $\Box=(1/c^2)\partial^2/\partial t^2-\nabla^2$ に固定し、静的場で $\Box\psi=-6$、時間のみの場で $\Box t^2=2/c^2$ も判定 |

## 再現

```sh
python3 -S research/vector_derivatives_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
