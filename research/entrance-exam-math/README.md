# 入試数学の既知解チェック

正解が分かっている入試型の問題を、既存リポジトリの API だけで解けるかを見る。手法は問わない。記述の証明や問題文の読解は対象外。

## RFP / responsibility placement

| 能力 | 所有者 | この確認での使い方 |
|---|---|---|
| 問題、既知解、`--check` | **Aoi** `research/entrance-exam-math/` | このパッケージ |
| 三角比、偏角、二倍角 | Aoi `triglib` | EM1, EM4, EM7 |
| 件数の割合 | SakAnalytics `observed_proportion` | EM3 |
| 二次の正根、二分法 | SSIS `math_primitives` | EM8, EM11, EM13, EM15 |
| 数値微分、Simpson 積分 | SSIS `calculus` | EM9, EM10, EM11, EM12, EM14 |
| 整数と分数の厳密計算 | このチェックの `int` / `Fraction` | EM2, EM3, EM6 |

数値計算の正規提供元は、現行の math-buff 契約どおり SSIS。Aoi 側に同じ微分・積分を置き直さない。物理の閉形式は使わない。

確認した SSIS は C004 の pin `1714a408b9a6a99ac7d506a360f91cb7ba33f525`。

## 再現

```sh
python3 -S research/entrance-exam-math/entrance_exam_math.py --check
python3 -S research/entrance-exam-math/entrance_exam_math.py \
  --ssis ../SciSeqInfSuites --check
```

`--check` だけなら EM1–EM7。`--ssis` があるとき EM8–EM15 も既知解と照合する。非ゼロは相対誤差。両方 0 のときだけ差 0。

## 解けたもの

| id | 既知解 | 使った経路 |
|---|---|---|
| EM1 | cos = 4/5、tan = 3/4 | `trig_to_angle` のあと `angle_to_trig` |
| EM2 | 21 と 120 | 整数の項と和 |
| EM3 | 1/6 | 36 通りの数え上げと `observed_proportion` |
| EM4 | 2 と π/3 | `hypot` と `trig_to_angle` |
| EM5 | 5 と 1 | `hypot` と内積 |
| EM6 | 1023/512 | `Fraction` の和 |
| EM7 | √3/2 と 1/2 | `nfold` |
| EM8 | 2 と 3 | `quadratic_positive_roots`。二分法でも同じ根 |
| EM9 | 2 | Simpson |
| EM10 | 12 | 中心差分 |
| EM11 | 極大 2、極小 -2 | 導関数の零点を二分法 |
| EM12 | π | `x = cos θ` に置換して Simpson。置換なしの `√(1-x^2)` は端点が特異で収束が遅い |
| EM13 | 3 | 二分法 |
| EM14 | π/4 | Simpson |
| EM15 | 1, 2, 3 | 根ごとの区間で二分法。単調の向きを区間に合わせる |

## まだ解けないもの

- 記述式の証明（無理数であること、図形の合同など）
- 問題文からの立式
- 根の区間を与えない高次方程式の全根探索
- 記号積分や因数分解の式変形そのもの

検算は、既知解との数値・厳密値の一致で行う。
