# 行列を四つに分ける（事前登録）

Matheorems の「Four ways to split a matrix」から取り出した恒等式。測定実験ではない。

| id | 主張 |
|---|---|
| MF1 | 部分ピボット付き LU は `P A = L U` |
| MF2 | QR は `A = Q R`。最小二乗の残差は列に直交する |
| MF3 | SVD は単位円を特異値の楕円へ写し、ランク 1 の誤差は捨てた特異値 |
| MF4 | 対称正定値なら `A = L L^T` |

分解は PythDRagoras の `lu` / `qr` / `cholesky` / `svd` を呼ぶ。この周期は恒等式の判定だけを置き、同じ分解を手元に持たない。アニメーションは書かない。

```sh
python3 -S research/matrix-factorizations/matrix_factorizations_math.py --check
```
