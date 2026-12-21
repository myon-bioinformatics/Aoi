# ML のための線形代数の数学命題（事前登録）

X [@pythonpr](https://x.com/pythonpr) の Linear algebra for ML 図解から取り出した**数学的恒等式**を、物理エンジンや学習ランの前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と判定。SVD と最小二乗は PythDRagoras の `svd` / `lstsq` を呼び、同じ分解を手元に持たない
- sigmoid / ReLU は再検査しない（`research/sigmoid-neuron`、`research/deep-learning-formulas`）
- ネットワーク学習の離散ランは FFSS の役割ではない

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| L1 | ベクトル・行列の次元 |
| L2 | $Ax$ |
| L3 | $AB$ の次元 |
| L4 | 転置 |
| L5 | $2\times2$ 逆行列・行列式 |
| L6 | 固有値 $Av=\lambda v$ |
| L7 | SVD 再構成 $A\approx U\Sigma V^{\mathsf T}$ |
| L8 | 最小二乗の正規方程式 |

## 再現

```sh
python3 -S research/linear-algebra-ml/linear_algebra_ml_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
