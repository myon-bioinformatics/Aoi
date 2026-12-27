# 既知解の数学チェック

正解が分かっている問題を、既存リポジトリの API で解けるかを見る。問題の出典が入試でも、解法は学校範囲に閉じない。極限、微分、積分、微分方程式、線形代数、留数、ガンマ関数は、既知解に届くならそのまま使う。

旧帝大の確認は、東大と京大の理系数学について 2003 から 2026 までの既知解まで届く小問。2003 から 2007 年は、値が一つに決まる小問だけを先に入れた。証明で使う含意と必要十分は、同じ入口の `-if` と `-iff` で見る。両辺が等しければ OK とする。帰納法は `--induct` で、最初の場合と次への含意を見る。仮定から矛盾を出す確認は `--contra` で、その仮定を満たす整数の組が範囲内に無いことを見る。√2 や ∛2 が有理数だとすると、互いに素な整数の組が残らない、という確認に使う。問題文は写さず、要約と既知解だけを 📜 [`imperial.toon`](imperial.toon)（TOON の `problem[N]:` の一覧）に置く。既知解は手元で計算し直したもので、後の年度は行を足していく。図示や証明だけで値が一つに決まらない小問は、この表に入れていない。2018 から 2022 年の公式 PDF は大学サイトの掲載期間を過ぎているので、Internet Archive に残る当時の公式ページを出典にする。京大 2020 年の理系数学は、その保存 PDF を直接読んだ。公式 PDF が保存から取れなかった年度は、同じ問題文を載せた公開の問題集と照合してから既知解を置き直した。2003 から 2010 年について、問題文が取れたか、既知解を置いたか、まだ見ていないかは [`coverage.md`](coverage.md) に分ける。

京大 2024 年第1問は、面を頂点、辺を共有する面どうしを辺とするグラフの真の塗り分けの個数として数える。汎用の個数は ONTO の `proper_coloring_count`。`--onto` があるとき、その個数が 96 であることを要求する。向かい合う面の場合分けと \(4^6\) の列挙は照合に使う。既存の `greedy_coloring` は塗り分けを一つ返すだけで、個数は返さない。

📜 `imperial.toon` の問題は、同じ表のまま知識グラフにもなる。どの列が大学・年・出典かは、先頭の `graph:` に1回だけ書いてある。ONTO で `python onto.py build imperial.toon --format turtle` と打つと Turtle になる。

## RFP / responsibility placement

| 能力 | 所有者 | この確認での使い方 |
|---|---|---|
| 問題、既知解、`--check` | **Aoi** `research/entrance-exam-math/` | このパッケージ |
| 三角比、偏角、二倍角 | Aoi `triglib` | EM1, EM4, EM7 |
| 件数の割合 | SakAnalytics `observed_proportion` | EM3 |
| 連立の最小二乗 | PythDRagoras `lstsq` | EM18 |
| 円周上の複素積分 | Aoi `research/residue-theorem` の `contour_integral` | EM19 |
| 二次の正根、二分法 | SSIS `math_primitives` | EM8, EM11, EM13, EM15 |
| 数値微分、二階微分、Simpson 積分、RK4 | SSIS `calculus` | EM9–EM12, EM14, EM20 |
| 整数、分数、極限、ガンマ | このチェックと stdlib `math` | EM2, EM3, EM6, EM16, EM17 |

数値微積分の現行提供元は SSIS。Aoi 側に同じ微分・積分・RK4 を置き直さない。物理の閉形式は使わない。

確認した SSIS は C004 の pin `1714a408b9a6a99ac7d506a360f91cb7ba33f525`。

## 再現

```sh
python3 -S research/entrance_exam_math.py --check
python3 -S research/entrance_exam_math.py \
  -iff 'n % 2 == 0' '(n * n) % 2 == 0' --for n=-12..12
python3 -S research/entrance_exam_math.py \
  -if 'n >= 1' '(n * (n + 1)) % 2 == 0' --for n=1..40
python3 -S research/entrance_exam_math.py \
  --induct n --from 0 --to 40 \
  --claim 'n * n + (2 * n + 1) == (n + 1) * (n + 1)'
python3 -S research/entrance_exam_math.py \
  --contra 'q >= 1 and gcd(abs(p), q) == 1 and p * p == 2 * q * q' \
  --for p=-60..60 --for q=1..60
python3 -S research/entrance_exam_math.py \
  --ssis ../SciSeqInfSuites --check
```

`--check` だけなら EM1–EM7、EM16–EM19、それに東大・京大の厳密計算分。2022、2025、2026 の整数・分数・有限探索もここに入る。`--ssis` があるとき、残りの数値積分と極限も既知解と照合する。非ゼロは相対誤差。両方 0 のときだけ差 0。留数は複素差の絶対値。

## 解けたもの

| id | 既知解 | 使った経路 |
|---|---|---|
| EM1 | cos = 4/5、tan = 3/4 | `trig_to_angle` のあと `angle_to_trig` |
| EM2 | 21 と 120 | 整数の項と和 |
| EM3 | 1/6 | 36 通りの数え上げと `observed_proportion` |
| EM4 | 2 と π/3 rad | `hypot` と `trig_to_angle` |
| EM5 | 5 と 1 | `hypot` と内積 |
| EM6 | 1023/512 | `Fraction` の和 |
| EM7 | √3/2 と 1/2 | `nfold` |
| EM8 | 2 と 3 | `quadratic_positive_roots`。二分法でも同じ根 |
| EM9 | 2 | Simpson。原始関数 −cos でも同じ |
| EM10 | 一階 12、二階 12 | 中心差分。二階微分の既定刻みに合わせ、この命題だけ相対誤差 1e-7 |
| EM11 | 極大 2、極小 -2 | 導関数の零点。二階微分の符号で極大・極小を確認 |
| EM12 | π | `x = cos θ` に置換して Simpson |
| EM13 | 3 | 二分法 |
| EM14 | π/4 | Simpson |
| EM15 | 1, 2, 3 | 根ごとの区間で二分法 |
| EM16 | 1 | `sin x / x` |
| EM17 | √π と 24 | `math.gamma` |
| EM18 | (2, 1) | `lstsq` |
| EM19 | 1 | 単位円上の留数積分 |
| EM20 | e | `y' = y` を RK4 |

## このチェックがまだ見ていないもの

- 問題文からの立式
- 根の区間を与えない高次方程式の全根探索
- 記号の式変形そのもの

検算は、既知解との数値・厳密値の一致で行う。
