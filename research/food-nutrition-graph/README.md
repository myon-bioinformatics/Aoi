# 食品栄養ナレッジグラフ

食材・調理後の食品・そう菜などの公表成分値を集め、指定した食品に
カロリー・たんぱく質・脂質・炭水化物が近い食品を探す。
食品番号、原表記、出典の版を保持し、比較から得た関係を区別する。
Python 3.12 以降の標準ライブラリだけで動く。インストールや API キーは不要。

食品データと比較条件は Aoi が持ち、グラフは
[ONTO の `knowledgegraph.graph_mermaid()`](https://github.com/myon-bioinformatics/ONTO/blob/main/knowledgegraph.py)
が扱う `nodes` / `edges` 形式で出力する。
グラフ操作や独自の表示基盤は追加しない。Neo4j 用の Cypher も書き出せる。

## すぐ使う

Aoi のルートから実行する。保存済みの `snapshot.json.gz` を使うため、通常の検索はオフラインで完結する。

```sh
# 正式名を部分一致で検索。空白区切りの語は AND 条件。
python -S research/food-nutrition-graph/nutrition_graph.py search 'むね 皮なし 焼き'
python -S research/food-nutrition-graph/nutrition_graph.py search 'ハンバーグ'

# 11288 = 若どり・むね・皮なし・焼き。食品番号の先頭ゼロを保つ。
python -S research/food-nutrition-graph/nutrition_graph.py similar 11288

# 鶏むね肉150gと同じカロリーになる量にそろえて比較。
python -S research/food-nutrition-graph/nutrition_graph.py similar 11288 --mode 100kcal --grams 150

# 調理済み流通食品類（18群）に候補を絞る。
python -S research/food-nutrition-graph/nutrition_graph.py similar 18050 --group 18

# P の重みを3倍にする。順序は E / P / F / C。
python -S research/food-nutrition-graph/nutrition_graph.py similar 11288 --weights 1 3 1 1

# 数値表示がない微量値を含む食品も比較対象から外す。
python -S research/food-nutrition-graph/nutrition_graph.py similar 11288 --trace exclude
```

出力は JSON。各候補に `distance`、`rank`、比較する量 `amount_g`、その量の栄養値
`nutrients`、対象との差 `delta`、近似・推定を示す `flags` が入る。
`excluded_count` は必須値が欠ける候補、`filtered_count` は食品群条件で除いた候補の件数。
距離が小さいほど、指定した計算条件で近い。上位候補が遠い場合もあるため、距離も確認する。

[実データでの出力例](examples.json) に、鶏むね肉、ご飯、合いびきハンバーグの3ケースを保存した。
合いびきハンバーグを18群内で比較すると、チキンハンバーグ、ミートボール、とりから揚げの順になる。
鶏むね肉では、PFCとカロリーが近いしらす干しが上位になる一方、食塩相当量は大きく異なる。
こうした違いを `delta` に残し、全成分が同じ食品だとは扱わない。

### 成分表示のある食事や商品を入力する

成分表にない食事も、重量と栄養値が分かれば比較できる。
次の数値は操作説明用の仮入力であり、特定の商品や料理の実測値ではない。

```sh
python -S research/food-nutrition-graph/nutrition_graph.py target \
  --name '入力した食事' --grams 400 \
  --energy 600 --protein 25 --fat 20 --carbs 80 --mode 100kcal
```

`--energy/--protein/--fat/--carbs` は食事全体の値、`--grams` はその全体の可食重量。
内部で100g当たりに換算する。結果の候補重量は、この食事全体と同じカロリーとなる量。
ユーザー入力の値を公式成分値として登録することはない。

## 比較の定義

| モード | 比較する値 | 出力する候補の量 |
| --- | --- | --- |
| `100g`（既定） | 可食部100g当たりの E/P/F/C | 対象と同じ重量 |
| `100kcal` | 100kcal当たりの P/F/C | 対象の指定量と同じカロリーになる重量 |

E は公表された `ENERC_KCAL`、P は `PROT-`、F は `FAT-`、C は `CHOCDF-`。
アミノ酸組成によるたんぱく質、TAG当量、利用可能炭水化物とは別の項目である。
公式 kcal を `4P + 9F + 4C` で置き換えない。
[八訂のエネルギー算出方法](https://fooddb.mext.go.jp/nutman/nutman_02.html)は、
食物繊維、有機酸、アルコールなども扱い、食品ごとに用いる組成項目が異なる。

距離は固定尺度による重み付き RMS。

```text
d(a,b) = sqrt(sum(w[j] * ((a[j] - b[j]) / scale[j])**2) / sum(w[j]))
```

既定の尺度は `(100 kcal, 10 g, 10 g, 25 g)`、重みは `(1, 1, 1, 1)`。
これは単位と数値の大きさをそろえる実装上の初期値であり、食事摂取目標ではない。
`--weights` と `--scales` で変更でき、方式名と設定を結果に残す。
100kcalモードでは成分値を `100 / E` 倍し、固定された E は距離から除く。
E が0以下の食品は同カロリー比較に使えない。

距離自体は対称だが、上位 k 件の関係は有向である。
Aの上位候補にBがあっても、Bの上位候補にAがあるとは限らない。
類似関係は推移的でもない。

## 原表記と調理状態

| 原表記 | 保存する値 | 比較時の扱い |
| --- | --- | --- |
| 数値 | 数値、`numeric` | そのまま使用 |
| `(数値)` | 数値、`estimated` | 使用し、原典の推定値であることを表示 |
| `Tr` / `(Tr)` | `null`、`trace` / `estimated_trace` | P/F/Cに限り0.03gを比較用の代表値に使用。`--trace exclude`で除外可能 |
| `-`、空欄など | `null`、欠測状態と原表記 | 必須値なら候補から除外 |

P/F/Cの `Tr` は0.01g以上0.05g未満の微量表示。
0.03gはこの実装が比較のために選ぶ代表値であり、原典の分析値ではない。
原データの値を変更しない。数値の0も、厳密に成分が存在しないことを保証しない。
記号の定義は[文科省のヘルプ](https://fooddb.mext.go.jp/help.html)に従う。

生・ゆで・焼き・皮あり/なしなどは正式食品名と食品番号に保持する。
名称から別の食品と同一視したり、料理の原材料比を推測して作ったりしない。
18群は「調理済み流通食品類」だが、最終加熱前の冷凍品等も含む。
他群にも調理後の食品があるため、群番号は「そのまま食べられる」の判定に使わない。

近さは指定した栄養値についてのもの。食物繊維と食塩は差分も返すが、既定の距離には含めない。
アレルゲン、好み、調理の必要性、価格、実際のレシピはこのデータからは判定しない。

## グラフを作る

```sh
# 2,538食品の公表値、食品群、出典を全てグラフ化。
python -S research/food-nutrition-graph/nutrition_graph.py graph --output /tmp/food-graph.json

# 1食品とその上位5候補に絞った、実際に比較をたどれるグラフ。
python -S research/food-nutrition-graph/nutrition_graph.py graph \
  --code 11288 --top 5 --neighborhood --output /tmp/chicken-graph.json

# Neo4j用。同じカロリーで近い関係を含める。
python -S research/food-nutrition-graph/nutrition_graph.py graph \
  --code 11288 --mode 100kcal --neighborhood --format cypher \
  --output /tmp/chicken-graph.cypher
```

`--code` は繰り返し指定できる。全食品の全組合せを毎回計算せず、必要な起点の近傍だけを求める。
`--neighborhood` を省けば、全食品の成分事実に指定した起点の類似辺を加える。

```mermaid
flowchart TD
  F["食品：食品番号・正式名"] -->|HAS_PROFILE| P["成分プロフィール：可食部100g・版"]
  F -->|IN_GROUP| G["食品群"]
  P -->|"HAS_NUTRIENT：値・単位・原表記"| N["成分項目"]
  P -->|FROM_SOURCE| S["公式データ：URL・SHA256"]
  P -->|"SIMILAR_TO：距離・順位・条件"| Q["候補の成分プロフィール"]
  Q -->|HAS_NUTRIENT| N
  Q -->|FROM_SOURCE| S
```

`SIMILAR_TO` は計算で追加した辺。方式・比較基準・尺度・重み・微量値の扱い・元データのSHAを保持する。
成分値は `HAS_NUTRIENT` の属性にあり、別版のプロフィールは別ノードになる。
廃棄率 `REFUSE` は購入重量に対する割合であり、栄養素とは区別した `FoodMeasure` として扱う。

ONTOを利用する場合は、生成したJSONを既存の `knowledgegraph.graph_mermaid()` に渡せる。
Neo4j用出力は通常の制約・`UNWIND`・`MERGE` を使い、APOC/GDSを要求しない。
生成されたCypherを接続済みのNeo4jで実行する。DBの作成・認証・公開は本コマンドの対象外。

Neo4jでは、例えば次のように食品と候補を結んで表示できる。
複数の出典版・重みを取り込んだ場合は、`source_sha256` と `method_hash` でも絞る。

```cypher
MATCH path = (f:Food {code: '11288'})-[:HAS_PROFILE]->(p:NutrientProfile)
             -[r:SIMILAR_TO]->(q:NutrientProfile)<-[:HAS_PROFILE]-(candidate:Food)
WHERE r.mode = '100g'
RETURN path ORDER BY r.rank LIMIT 5;
```

## データ源と再取得

**出典：日本食品標準成分表（八訂）増補2023年から引用。**
文部科学省、令和8年3月27日付正誤表対応の配布Excelを使用。
整形・比較・グラフ化は本プロジェクトによる。

- [配布ページ](https://www.mext.go.jp/a_menu/syokuhinseibun/mext_00001.html)
- [使用した本表Excel](https://www.mext.go.jp/content/20260327-mxt_kagsei-mext-000029402_02.xlsx)
- [利用条件・出典表記](https://www.mext.go.jp/a_menu/syokuhinseibun/index.htm)
- [食品群、調理条件等の公式説明](https://www.mext.go.jp/content/20260327-mxt_kagsei-mext-000029402_0001.pdf)

保存したスナップショットは2,538食品、54項目。54には廃棄率とkJ/kcalの両項目を含む。
ビタミン・ミネラル等も削らず保持するが、現在の類似検索の基本軸はE/P/F/Cの4項目。
食品番号は5桁の文字列として扱い、Excelの全体表だけを読むため各群シートとの二重収集はない。
ふりがな用のExcel要素は食品名に混ぜない。

`source.json` に取得元・原本SHA256・スナップショットSHA256を記録する。
原本Excelと展開した巨大なグラフはGitに重複保存しない。

```sh
cd research/food-nutrition-graph
# 初回のみ取得。次回以降はSHAが一致するキャッシュを使用。
python -S import_mext.py --download --source .cache/mext-20260327.xlsx --output /tmp/foods.json
# 別途作ったJSONを指定しても同じ検索ができる。
python -S nutrition_graph.py --data /tmp/foods.json similar 11288
```

取り込みは既知の原本SHAと形式を照合する。違う版を黙って同じ版として取り込まない。
公式データが更新されたら、版・SHA・例外表記を確認して取り込み処理とスナップショットを更新する。

## 検証

リポジトリの通常のpytest収集対象 `tests/` に回帰テストを置く。

```sh
python -m pytest tests/test_food_nutrition_graph.py \
  tests/test_food_nutrition_import.py tests/test_food_nutrition_export.py
```

欠測と微量、同カロリー換算、重み、同名別食品、同順位、食品名のふりがな混入、
原典値の保存、出典の版、グラフ端点、Cypherの引用符を確認する。
通常のテストはネットワークを使わない。Neo4jサーバーでの実行結果は別の検証範囲。
