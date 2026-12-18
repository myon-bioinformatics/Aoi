# 作用原理（ラグランジュ・数学側）の命題（事前登録）

X [@matheorems](https://x.com/matheorems) の Lagrangian / stationary action 解説から取り出した**変分法の恒等式**だけを命題として固定する。

- ここ（Aoi research）は玩具 1 自由度の $S[q]=\int L\,dt$ の数値判定だけ
- 物理ディスク／ボウルの閉形式は置かない（SSIS）
- 離散 Verlet シミュレーションは置かない（FFSS）

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| A1 | EL 軌道で一次変分 $\delta S\approx 0$ |
| A2 | 曲げた経路は二次で作用が増える |
| A3 | EL 軌道上で $T+V$ が保存 |
| A4 | 調和振動子のエネルギー準位 |
| A5 | 曲げた経路のエネルギー変動が大きい |

## 再現

```sh
python3 -S research/action-principle/action_principle_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
