# Hamilton 代数（数学側のみ）の命題（事前登録）

X [@mathemetica](https://x.com/mathemetica) の Hamilton 解説から取り出した**代数側**だけを命題として固定する。

- ここ（Aoi research）は四元数とケーリー・ハミルトンの stdlib 判定だけ
- ハミルトン力学 / Hamilton–Jacobi / 光学の特性関数は置かない（SSIS）
- 離散力学シミュレーションは置かない（FFSS）

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| H1 | $i^{2}=j^{2}=k^{2}=ijk=-1$ |
| H2 | 共役・ノルムの乗法性 |
| H3 | 回転の共役作用 |
| H4 | ケーリー・ハミルトン $p(A)=0$ |

## 再現

```sh
python3 -S research/hamilton-algebra/hamilton_algebra_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
