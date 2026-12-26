# シミュレーション工房向け数式・問題生成契約 (aoi-math-quiz/1)

親 Issue: [myon-bioinformatics.github.io#801](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/issues/801)。
本契約の追跡: [Aoi#592](https://github.com/myon-bioinformatics/Aoi/issues/592)。

静的な JSON/TOON から、数値問題・境界条件・式変形を生成・検証するための
Aoi 側の入出力契約である。クイズ画面そのものは持たない。

## 責務

| 担当 | 持つもの | 持たないもの |
| --- | --- | --- |
| Aoi `scripts/math_quiz.py` | テンプレート検証、パラメータ束縛、期待値計算、許容誤差、解説の穴埋め、学習者解答の採点、PySaiyanWeBoo `study` への投影 | 画面描画、進捗、スコアUI、一般の数式処理系 |
| PythDRagoras `compare_condition` | `{col, op, value}` の三値比較。欠測は `None` | 問題文の生成、クイズUI |
| Aoi `triglib` | 宣言された `trig.angle_to_trig` などの呼び出し | 物理標本化（SSIS） |
| Ironmate `json_structure` | JSON/TOON の構文読み書き | 問題の意味検証 |
| PySaiyanWeBoo `study` | 設問・選択肢・ヒント・解説の表示と選択式の採点 | 数値許容誤差、式の同値判定、問題生成 |
| FluidFullSpeedSimulation | `model_ref.id` が指す実験・TOON の正本 | 本契約のスキーマ |

Aoi は兄弟の算法を再実装しない。任意の Python や TeX は実行しない。
`model_ref` は不透明な参照として通すだけで、FFSS をこの契約から起動しない。

## 入力

テンプレート `aoi-math-quiz-template/1`、またはその配列を持つ
`aoi-math-quiz-pack/1`。JSON と TOON は同じ意味のオブジェクトになる。

共通フィールド:

- `id`, `kind` (`numeric` / `boundary` / `symbolic`)
- `prompt`, `explanation`（`{parameter}` を束縛値で埋める）
- `parameters`: 固定 `value`、または `sample.values` / `sample.min,max,step`
- `conditions`: 生成後にすべて真でなければならない PythDRagoras 条件
- `hints`, `formula`, `example`, `bound`, `unit`
- `response`: `choice` / `numeric` / `expression`
- `model_ref`: `{repository, id}`（任意）

種別ごとの `compute`:

- numeric: `expression`、または許可した `call`（`trig.angle_to_trig` など）と `select`
- boundary: `conditions` と `ask` (`all` / `any`)。期待値は真偽
- symbolic: `left` と `right`、任意の `samples`。標本点で許容誤差内に一致すること

数値と式変形は `tolerance.abs` / `tolerance.rel` が必須。欠測や空解答は
不正解にせず `undetermined` とする。

## 出力

生成物は `aoi-math-quiz-item/1`。束縛済みパラメータ、期待値、選択肢、
解説、および現行 PySaiyanWeBoo study が受け取る質問オブジェクト `study`
を含む。

`study` のキーは現行 UI に合わせる。

- `question`, `choices`, `answer`（0始まりの選択肢番号）
- 任意: `example`, `formula`, `hint`, `explain`, `bound`

数式は Unicode / プレーンテキスト。HTML は入れない。
現行 study は選択式なので、数値・式変形でも表示用の選択肢を投影する。
許容誤差つきの数値採点と式の同値判定は Aoi の `grade` が行い、
PySaiyanWeBoo は再計算しない。自由数値入力 UI は
[PySaiyanWeBoo#674](https://github.com/myon-bioinformatics/PySaiyanWeBoo/issues/674)
の範囲であり、本契約は `response: numeric` を先に固定する。

採点結果は `aoi-math-quiz-grade/1`:
`verdict` は `correct` / `incorrect` / `undetermined`。

## 使い方

```sh
python -S scripts/math_quiz.py validate tests/fixtures/math-quiz/numeric-wave.json
python -S scripts/math_quiz.py generate tests/fixtures/math-quiz/numeric-wave.json --seed 1
python -S scripts/math_quiz.py study tests/fixtures/math-quiz/symbolic-square.json --seed 0
python -S scripts/math_quiz.py generate tests/fixtures/math-quiz/numeric-wave.json --seed 1 > /tmp/item.json
python -S scripts/math_quiz.py grade /tmp/item.json --submission 6
```

例:

- [数値: 波の速さ](../../tests/fixtures/math-quiz/numeric-wave.json)
- [境界条件: 波長の正値](../../tests/fixtures/math-quiz/boundary-wavelength.json)
- [式変形: 平方の展開](../../tests/fixtures/math-quiz/symbolic-square.json)
- [三角: 単位円の正弦](../../tests/fixtures/math-quiz/trig-sine.json)

## 未検証

- シミュレーション工房ページへの実組込み
- PySaiyanWeBoo の自由数値入力（#674 未実装）
- FFSS TOON からの `model_ref` 自動解決（[FFSS#298](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/issues/298)）
- 自然文からの問題生成、計算機代数による式の正規化
