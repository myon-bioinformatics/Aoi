# Kirchhoff / 回路代数の数学命題（事前登録）

[Famous Circuits](https://iamtechartist.com/famous-circuits/) の回路モチーフから取り出した**線形代数・極限・指数 ODE の恒等式**を、SPICE や物理エンジンの前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib による判定だけ
- SPICE・過渡解析エンジンは置かない（純数学の恒等式）
- 機構・電磁の閉じた式は SSIS、離散保存ランは FFSS の役割ではない

結果を見て基準を動かさない。回路図 CAD や波形ビューアは書かない。

## 命題

| id | 主張 |
|---|---|
| K1 | 微小抵抗網で KCL / KVL |
| K2 | Wheatstone 平衡 $R_1/R_2=R_3/R_4$ ⇒ ブリッジ電圧 0 V |
| K3 | 理想オペアンプ極限 $A\to\infty$ で反転増幅と仮想短絡 |
| K4 | RC ステップ $V(t)=V_\infty(1-e^{-t/\tau})$ は指数 ODE 解 |

## 再現

```sh
python3 -S research/kirchhoff_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（K2 のブリッジ電圧 0 に V）。値・命題・判定の基準は変えていない。
