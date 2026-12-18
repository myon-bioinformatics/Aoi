# 濃度四公式の数学命題（事前登録）

X [@DiogosDiarly90](https://x.com/DiogosDiarly90) の四濃度公式まとめから取り出した**代数的恒等式**を、化学表や物性ルックアップの前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib による判定だけ
- 化学表・実験定数は置かない（純数学の定義と保存）
- 反応速度の物理閉形式や離散シミュレーションは SSIS / FFSS の役割ではない

結果を見て基準を動かさない。物質名付きの換算表は書かない。

## 命題

| id | 主張 |
|---|---|
| C1 | $M = n_{\mathrm{solute}} / V_{\mathrm{solution}}$（L） |
| C2 | $m = n_{\mathrm{solute}} / m_{\mathrm{solvent}}$（kg） |
| C3 | $x_A = n_A / (n_A + n_B)$ |
| C4 | 質量パーセント $= 100\, m_{\mathrm{solute}} / m_{\mathrm{solution}}$ |
| C5 | $x_A+x_B=1$、質量保存 |
| C6 | 一定密度 $\rho$ のもと $M$ と mass% の代数往復 |

## 再現

```sh
python3 -S research/concentration-formulas/concentration_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
