# 数学バイキルト /2 — 命題・条件・証跡と関数の結合

## 方針・責務 (RFP)

Aoi は数学的命題の実行契約とテンション・容量・呼出予算の選択を担当する。
一般数学の関数、アルゴリズム、証明は正規提供元のものを利用し、再実装しない。
[30リポジトリの責務表](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/7ab796d8a2ac203b708ded39978c19c13c355508/docs/fleet-records.md)
の全行についてmain SHAとroot formalディレクトリを調査し、発見したLeanソース13個
（12リポジトリ）の命題宣言を読んだ。
[JSONL監査](../evidence/math-proposition-fleet-20261217.jsonl)に選択・非選択理由と
命題ソースのblob SHAを保存した。formal以外のディレクトリまでの全ファイル
探索や全Lean証明の再実行ではない。

全30を無条件にimportするのではなく、実行済みの8数学提供元、28能力を
選択肢とする。QueRyuの既存CCCCで必要な命題マニフェストを完全復元検証し、
yourselfで環境を記録する。MAKIMONOは外部ツール呼出やNLIルーティングの
責務であり、その形式モデルは一般数学アルゴリズムの証明ではない。
OLNM/NagoyActionは取得・起動・実行順の既存経路を提供するが、
ローカルPythonの純粋数学関数を重ねて別プロセスで起動する必要はない。
新規依存、新規workflow、独自solverは追加しない。

| 最低テンション | 能力（計28） | 提供元 |
| --- | --- | --- |
| 0 | 同一スコープ・命題・引数の既知結果のみ | 呼出なし |
| 5 | scalar.condition | PythDRagoras |
| 20 | collection.condition, logic.facts, statistics.proportion, graph.chord_witness, statistics.weighted, statistics.density, statistics.affine_moments, physics.quantity_split | PythDRagoras / OnTautoLogy / SakAnalytics / ONTO / FFSS |
| 50 | logic.entailment, graph.order, graph.dominators, graph.shortest_path, graph.strong_components, graph.bipartite, ontology.property_violations, statistics.conditional, statistics.variance_bound, geometry.coordinate_error, partition.signatures, logic.mask_implication, calculus.cumulative_integral | OnTautoLogy / ONTO / TaxOntOy / SakAnalytics / PythDRagoras / SSIS |
| 100 | graph.minimum_forest, graph.maximum_flow, matrix.approximation, physics.harmonic_state, topology.homology, collection.cover | ONTO / PythDRagoras / SSIS / TopOntoLogy |

## 一つの能力に含める命題

catalogは型付き入力キー、提供元、関数、最低テンション、前提、命題、返却値の
読み方（witness）、証明の状態、該当する場合は固定SHAのLean定理参照を返す。
準備・実行では実際に選択された契約だけをcanonical JSONに入れる。
グラフそのもの・観測値・任意のソースコードは可搬呪文に含めない。
Aoiは定理証明器ではなく、契約と既存APIのdispatchを担う。
証明状態は contract_only (未形式検証の数学・API契約) と
formal_model_reference (提供元の形式モデルへの参照) の二つであり、
どちらもこの実行でPythonの全入力に対する正しさを証明したことを意味しない。

- ONTO の topological_order: 有限有向グラフのDAG/順序/閉路。
- Dijkstra: 非負の辺重みを前提に距離と前駆を保持、到達不能はNone。
- 強連結成分、二部グラフ、最小全域森、最大流: それぞれ指定された
  有限グラフ射影に対する結果。最大流の提供APIは値とカット分割を返すが
  個々のフロー証明書は返さない。
- ONTO の edge_transitivity_witness と TopOntoLogy の
  chord_witness_refutes: 異なる両端点の2辺経路に弦がない場合の反例。
  通常の推移性とは異なり、自己ループを要求しない。混合述語を自動選択しない。
- PythDRagoras の RuleSoundness と FinitePartition: 抽象ビット命題・行領域分割。
  ビット添字は4095以下、署名幅は12以下に制限する。
- OnTautoLogy TruthTableSoundness: 整合性を含む有限Boolean含意。反例と矛盾を区別。
- FFSS fixedq.take: 整数Q48量の分割。Conservation の transfer_conserves は
  同じ量の減算・加算の恒等式（初期移動先0の特殊例）の形式モデルであり、
  固定小数点乗算やPython実装そのものの証明ではない。
- SakAnalytics: 条件付き観測・重み付き割合・密度・アフィン変換と母分散上界。
  未観測、ゼロ分母、未知露出をゼロに置換しない。
- SSIS: 観測済みサンプルの台形積分、調和状態。任意式やコードは受け付けない。

ONTO GraphProjectionのLeanはRDF射影の同値性・端点保持を対象とする。
DAG・最短経路・最大流を証明したものではないのでそれらには結び付けない。
xprobe、CCCC、TalkCompress、markdown、BTK、Aoi、MAKIMONOの形式モデルも
参照調査したが、今回の数学APIに対応付けられないものは監査のみとした。

## 入力・再利用

Aoiルートで `python -S -m scripts.math_buff` を実行する。
通常は同梱の提供元だけ使い、外部提供元の信頼できる既存checkoutを
PYTHONPATHへ追加する。ネットワーク自動取得なし。

```json
{"action":"catalog","tension":50}
{"action":"run","tension":50,"requests":[{"id":"dag","scope":"graph/snapshot/1","capability":"graph.order","arguments":{"edges":[{"source":"a","target":"b"}]}}]}
{"action":"run","tension":50,"requests":[{"id":"distance","scope":"graph/snapshot/1","capability":"graph.shortest_path","arguments":{"graph":{"nodes":["a","b","c"],"edges":[["a","r","b"]]},"start":"a","weights":[["a","r","b",3]]}}]}
```

JSON graph adapterはONTOの既存Graph.add/link/validateで構築し、
重み・容量の配列をtuple-key mapにするだけ。グラフ算法は正規APIに委譲。
typed graphは重複ノードを拒否し、Graphの既存契約通り同じ辺tripleは
deduplicateする。dangling edge、重みの重複を拒否する。
同じグラフの別述語や別重み、異なるスコープ、契約変更は別要求である。

/2では各要求に canonical JSON の scope, capability, arguments, contract
を結び付けた request_sha256 を返す。同一スコープ・同一ハッシュの
caller-reported observation (source, scope, value, request_sha256)だけ、
引数を持つ要求へ再利用する。引数なしの既知事実はcaller-reported値として
保持する。input mismatch、scope mismatch、unknownを区別する。
ハッシュは内容の対応を確認するだけで、sourceの真正性や推移依存を
認証するものではない。callerが観測の適用条件を確認する。外部ソース・
環境変更後の古い実行結果を使うときは適切にscopeを変える。
同一run内重複は一度だけ実関数を呼ぶ。
graph.chord_witness の None は「この入力で反例なし」、graph.bipartite の
None は「分割なし」の計算結果であり、ハッシュが一致する場合は再利用可能。
不明のNoneや適用条件を満たさないことから真偽を捏造しない。

max_callsの既定値8（上限64）、非圧縮マニフェストの既定4096B（上限16384B）は
従来のまま。古い/1呪文は/2の期待マニフェストと一致しないので拒否する。
空のプランはCCCCもモデルも呼ばない。dispatch_attemptsは呼出準備数、
actual_callsは正規対象関数の実呼出試行数（関数例外も含む）を記録し、
アダプターで拒否された入力を実関数の呼出と数えない。
constructorと対象モジュールのファイルSHAを記録するが、推移依存全部の署名
ではない。実行時間・RAMのサンドボックスを意味しない。

## 実測（2026-12-17）

同一の28要求を最大64呼出・16384Bで各段階に投入。
冷/温は別Pythonプロセスの1回目・その同一プロセスの2回目のrun内部時間。
単回観測のため統計的な性能差ではない。結果・環境・入力・ソースハッシュは
[JSONL実測証跡](../evidence/math-proposition-runtime-20261217.jsonl)に記録した。

| テンション | 対象関数実呼出 | 計算済 | 不明 | tension/byteで未実行 | Manifest B | 呪文 B | 冷 ms | 温 ms |
| --: | --: | --: | --: | --: | --: | --: | --: | --: |
| 0 | 0 | 0 | 0 | 28 | 0 | 0 | 1.196 | 1.063 |
| 5 | 1 | 1 | 0 | 27 | 533 | 521 | 112.468 | 3.374 |
| 20 | 9 | 8 | 1 | 19 | 5476 | 2703 | 135.141 | 4.800 |
| 50 | 22 | 21 | 1 | 6 | 13457 | 5567 | 155.974 | 9.239 |
| 100 | 27 | 26 | 1 | 1 | 16214 | 6548 | 150.046 | 9.463 |

全能力を一度に要求した100では最後のontology.property_violationsが容量
上限でブロックされた。50で同能力が計算済みであり、各段階累積では28全部を
実呼出した。上限のためであって未実装ではない。指定した関数だけを選ぶ通常の
利用では余分な能力を添付しない。全段階のモデル呼出数は0。実LLM入力token、
自由文判定精度、RAM、推定/実測Jは未計測。容量減少を消費電力低下と断定しない。

外部提供元を含むローカル14件の回帰試験成功。
通常CIは同梱関数と負例を試験し、外部checkoutの存在を必須にしない。
FFSSについては固定SHAのfixedq.pyを取得しGit blob SHAまで一致させた
単一ファイル経路でテストした（全FFSS checkoutやNetwork.stepの再実行ではない）。

```sh
python -S -m unittest discover -s tests -p 'test_math_buff.py'
# 信頼済み外部提供元のルートをPYTHONPATHへ追加した場合のみ
AOI_MATH_BUFF_EXTERNAL=1 python -S -m unittest discover -s tests -p 'test_math_buff.py'
```
