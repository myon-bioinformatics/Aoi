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

全30を無条件にimportするのではなく、実行済みの数学提供元と39能力を
選択肢とする。QueRyuの既存CCCCで必要な命題マニフェストを完全復元検証し、
yourselfで環境を記録する。MAKIMONOは外部ツール呼出やNLIルーティングの
責務であり、その形式モデルは一般数学アルゴリズムの証明ではない。
OLNM/NagoyActionは取得・起動・実行順の既存経路を提供するが、
ローカルPythonの純粋数学関数を重ねて別プロセスで起動する必要はない。
新規依存、新規workflow、独自solverは追加しない。物理閉形式でも微分積分が
要るときは入試範囲に縛らず、SSIS `calculus` / `math_primitives` をそのまま載せる。
三角関数の角↔成分往復・n倍角・位相子・既知周波数の波可逆変換は Aoi
`triglib`（研究命題 `research/trig-core`）が担い、SSIS `wave.sample_wave`
の物理標本化契約は複製しない。

| 最低テンション | 能力（計39） | 提供元 |
| --- | --- | --- |
| 0 | 同一スコープ・命題・引数の既知結果のみ | 呼出なし |
| 5 | scalar.condition | PythDRagoras |
| 20 | collection.condition, logic.facts, statistics.proportion, graph.chord_witness, statistics.weighted, statistics.density, statistics.affine_moments, physics.quantity_split, trig.angle_to_trig, trig.trig_to_angle, trig.angle_roundtrip | PythDRagoras / OnTautoLogy / SakAnalytics / ONTO / FFSS / Aoi |
| 50 | logic.entailment, graph.order, graph.dominators, graph.shortest_path, graph.strong_components, graph.bipartite, ontology.property_violations, statistics.conditional, statistics.variance_bound, geometry.coordinate_error, partition.signatures, logic.mask_implication, calculus.cumulative_integral, calculus.derivative, calculus.integrate_simpson, physics.relaxation, trig.nfold, trig.phasor_roundtrip, trig.wave_roundtrip | OnTautoLogy / ONTO / TaxOntOy / SakAnalytics / PythDRagoras / SSIS / Aoi |
| 100 | graph.minimum_forest, graph.maximum_flow, matrix.approximation, physics.harmonic_state, physics.damped_oscillator, physics.elliptic_k, topology.homology, collection.cover | ONTO / PythDRagoras / SSIS / TopOntoLogy |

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
容量・呼出枠の選択は最低必要テンションの昇順を既定とする。
必要ならprepare/runに共通の `priority`（登録能力IDの配列、先頭が最優先）を指定する。
列挙された能力を先に、残りを最低必要テンション順に選び、同順位・同テンションは
入力順を保つ。未要求の能力を追加せず、テンション・入力条件・容量・呼出枠を
迂回できない。未知・重複の能力IDは拒否する。出力行と実行順は入力順のまま。
同一スコープ・引数・契約の再利用と呪文の完全復元検証は変えない。
固定要求・固定予算・優先指定なしでは低テンション時に選んだ能力を
高テンションにしても失わない。高テンション能力への明示優先指定は
この保証より優先される（高テンション能力に枠を割り当てる意図的な選択）。
呪文は従来通り選択済み契約の集合を保持し、優先順位自体は含めない。
prepare/runで同じ優先指定と予算を使うこと。

```json
{"action":"prepare","tension":100,"max_calls":1,"priority":["ontology.property_violations"],"requests":[{"id":"dag","scope":"graph/1","capability":"graph.order","arguments":{"edges":[{"source":"a","target":"b"}]}},{"id":"property","scope":"graph/1","capability":"ontology.property_violations","arguments":{"table":{"properties":{"relations":{}}},"edges":[]}}]}
```

上例では入力の後方にあるpropertyを1呼出の枠に割り当てる。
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

## 選択順改善の追試（2026-12-17）

上記履歴を上書きせず、[追試JSONL](../evidence/math-buff-priority-20261217.jsonl)に
別記した。元の28要求・同じ64呼出/16,384B、元の入力順実装
（main `de750b351299154c56418ca9a3d6b47a6252015e` のmath_buff.py、元の
実測証跡のソースSHA256と一致）を比較対象とした。
提供元は元証跡の固定SHAのファイル、同梱部品は同mainのGit blobで検証した。
完全な外部checkoutではなく、必要ファイルの実関数の統合試験である。

| テンション | 入力順 実呼出/Manifest B/呪文 B | 必要テンション順 | 明示優先順 |
| --: | --: | --: | --: |
| 0 | 0/0/0 | 0/0/0 | 0/0/0 |
| 5 | 1/533/521 | 1/533/521 | 1/533/521 |
| 20 | 9/5476/2703 | 9/5476/2703 | 9/5476/2703 |
| 50 | 22/13457/5567 | 22/13457/5567 | 22/13457/5567 |
| 100 | 27/16214/6548 | 27/16214/6569 | 27/16210/6596 |

明示優先順は `["graph.maximum_flow","ontology.property_violations"]`。
テンション100では次のとおり（全28契約の非圧縮容量は16,805B、上限を421B超過）。

| 選択順 | 容量ブロック | 50の22能力の保持 | 100での計算済/不明 |
| --- | --- | ---: | ---: |
| 入力順 | ontology.property_violations | 21/22 | 26/1 |
| 必要テンション順 | graph.maximum_flow | 22/22 | 26/1 |
| 明示優先順 | graph.minimum_forest | 22/22 | 26/1 |

圧縮には引き続きQueRyu/CCCCを使い、呪文を復元照合した。
非圧縮容量と圧縮後容量は異なる指標であり、選択順を変更しても28能力全部が
上限内に入るわけではない。新たな圧縮表現や数学ソルバーの追加はしない。
各段階の実結果と要求ハッシュは、元証跡のいずれかの段階で実行済みの
同一要求と一致した。既定順は50以下の能力を保持することを優先し、呪文の最小化や
件数の最適化を解くものではない。

元の28要求に同一スコープのontology、flow、scalarの重複3件と
別スコープscalar 1件を追加し、100で再利用を比較した。

| 選択順 | 32要求の実呼出 | 同一runの再利用 | 容量ブロック | 呪文 B |
| --- | --: | --: | --: | --: |
| 入力順 | 28 | 2 | 2 | 6548 |
| 必要テンション順 | 28 | 2 | 2 | 6569 |
| 明示優先順 | 28 | 3 | 1 | 6596 |

元の28要求は重複がなく全方式で再利用0。温実行でも実関数を呼び、
同一runの重複再利用と、別のrunでのモジュール読込済み状態を混同しない。
実LLM入力/出力トークン数、判定精度、RAM、エネルギーJは未計測（JSONL null）。
全方式でモデル呼出0。バイト数をトークン数や消費電力へ換算しない。
時間は各条件の単回観測であり性能改善の主張ではない。

再現には固定SHAの外部提供元をPYTHONPATHに準備し、Aoiルートで元実装を
`git show de750b351299154c56418ca9a3d6b47a6252015e:scripts/math_buff.py > /tmp/math_buff_input.py`
で取り出す。以下は3方式の100を同一要求で比較する最小手順である。

```sh
python -S - <<'PY'
import json, runpy
from pathlib import Path
import aoi
from scripts import math_buff
requests = json.loads(Path("docs/evidence/math-proposition-runtime-20261217.jsonl")
                      .read_text().splitlines()[0])["requests"]
old = runpy.run_path("/tmp/math_buff_input.py")
for prepare, run, priority in (
    (old["prepare"], old["run"], {}),
    (math_buff.prepare, math_buff.run, {}),
    (math_buff.prepare, math_buff.run,
     {"priority": ["graph.maximum_flow", "ontology.property_violations"]}),
):
    options = dict(tension=100, max_calls=64, max_pack_bytes=16384, **priority)
    plan = prepare(requests, portable=True, **options)
    result = run(requests, spell=plan["spell"], **options)
    print(result["cost"], [r["capability"] for r in result["rows"]
                           if r["status"] == "blocked_bytes"])
PY
```

回帰: 固定提供元を含むmath-buff 19/19、同梱提供元のみ15成功/4条件付きskip、
workshop-buff 4/4。全段階の包含関係、逆入力、呼出/容量上限、明示優先、
重複/別スコープ、呪文の選択差分による拒否、実関数値の照合を追加した。

## 明示的な構造化要求の直接回答

`answer(request, presentation, tension=...)` またはJSONLの `action: "answer"`
を使用する。単一要求の可搬呪文を既存prepare/runで発行・照合し、同じ呼出で
得た正規関数の結果だけを指定した表示に変換する。別経路で取得したreceiptや
caller-reported observationは受理しない。モデルの推測を計算結果として扱わない。

```json
{"action":"answer","tension":5,"presentation":"boolean","request":{"id":"a","scope":"run/1","capability":"scalar.condition","arguments":{"facts":{"x":3},"condition":{"col":"x","op":">","value":7}}}}
```

戻り値はroute、answer（上例では文字列 "FALSE"）、row、cost、spell_verified。
対応する表示契約は boolean / tri_state（scalar.condition）、rate
（statistics.proportion）、integer（statistics.variance_bound）、
minimum_cover_size（collection.coverの完全・厳密解）のみ。
0やfalseも有効な値であり、UNKNOWNは明示的なtri_stateの場合の欠測のみ。
テンション不足ならroute=fallback、answer=null、実関数・モデル呼出0。
入力不足・不正、未取得、予算不足、非厳密解、表示契約不一致はエラーとし、
成功扱いや推測による代替はしない。呼出元がfallback時のモデル利用を決定する。

既存GGUF結合試験のcombined_directはこの同じAPIを利用する。
自由文から能力・引数・表示契約を選ぶ精度、モデルの学習効果は未検証。

## OLNMのhelp観測から命題を組み立てる試行（2026-12-17）

OLNMは提供元を起動するだけ。Aoiの `scripts.help_propositions.compile_help`
（JSONL `action: "compile_help"`）で、正常終了した既知のargparse形式の
help観測に対して必要な長いoption名の集合包含命題を生成する。
PythDRagorasの `collection.condition / contains_all` に委譲し、
新しい論理エンジンや任意のコマンド実行を追加しない。
呼出元が明示した用途・必要option、argv、期待するusage、出力、終了コード、
完全取得フラグ、観測スコープを入力とする。usage、option宣言行（短い
aliasの長いoptionを含む）を確認し、説明文の単なる言及は含めない。
未知形式、取得失敗・切断、空の必要集合は拒否する。生成したrequestは
既存prepare/runにそのまま渡せる。helpのハッシュとargv/usageをscopeに
結び付ける。これはcaller-reported captureであり、取得の真正性を
認証しない（scope_verified=false）。Falseは「取得helpに宣言なし」であり、
機能そのものの非対応や無効性を証明しない。実行権限・引数値・副作用・
数学的妥当性・説明文の意味はhelpだけから推論しない。

### 実例：OLNMのCI部分再試行

[OLNM #115](https://github.com/myon-bioinformatics/OneLaunchNumerousModules/pull/115)
のPR head `2c49bfbc9d3f2b079cec341049ac5c8af36df0ef` と、同PRのCIが固定した
NagoyAction `1a0ea07820890a2c0d22f549ca3b4cb39760bde4` の実ファイルを取得し、
Git blob SHAを照合した（完全checkoutではない）。offline dialでOLNMから
以下のhelpを実行し、終了0・stdoutを保存した。

```sh
olnm nagoyaction show --help
olnm nagoyaction run --help
```

過去の実ワークフローの用途を明示した必要option集合は
`--retry-ledger`, `--diagnose-with`, `--json`。
実行成功をhelpから推論するのではなく、まず以下の命題を生成・計算した。

| 命題（観測したhelpの宣言内） | show | run |
| --- | --- | --- |
| 必要option3件がすべて存在する | true | true |
| `--only` が存在する | false | true |

テンション0/5は実関数呼出0、20/50/100では各コマンド2命題の実関数呼出2、
呪文は既存prepare/runで発行・復元照合。モデル呼出0。
自由文から必要optionを選ぶ精度・説明文の意味解釈・実行可能性の判定は未検証。

別スコープの過去の [OLNM CI run 50042086448](https://github.com/myon-bioinformatics/OneLaunchNumerousModules/actions/runs/50042086448)
から、JUnit ZIPのSHA256を確認し、成功した
`test_real_erroroadrunner_retry_via_olnm_with_warm_tool_cache` の
`OLNM_FIRST_RESPONSE_EVIDENCE` を取得した。そこから数値事実を
`scalar.condition` の命題へ変換した。

| 過去の実処理の観測 | 結果 |
| --- | ---: |
| 宣言ステップ → 解決後リトライ実行ステップ | 4 → 3 |
| 未解決時の終了コード → 解決後の終了コード | 7 → 0 |
| 展開履歴 → 圧縮履歴 | 14,467 → 8,377 bytes |
| 永続JSONL / 追加JSON | 1 / 0 |

6個の数値命題はテンション5以上で全件true。テンション0は呼出0。
これは保存済みの実CI記録に対する再計算で、今回そのワークフロー自体を
再実行したのではない。help観測のscopeと過去実行のscopeを混同しない。
モデル呼出0、実LLMトークン数・モデルによる選択精度・Jは未計測。

[JSONL証跡](../evidence/olnm-help-propositions-20261217.jsonl) に
観測、生成した要求、各テンションの結果、提供元・成果物ハッシュを保存した。
Aoiの通常回帰は同梱NagoyActionの実help取得、誤ったusage、説明文のみの言及、
不成功・不完全観測、空集合、JSONL入口、過去証跡の別スコープ再計算を確認する。
新規依存・workflow・OLNMの実行経路変更なし。

### 自然文から命題候補を選ぶ実GGUFの比較

従来の250観測（4条件＋直接経路、5テンション）は変更しない。同じ
固定GGUF・既存MAKIMONOのchat transport/usage scoreと同じCI実行中に、
別の `help_selection` を `math-buff-factorial.json` 内へ追加する。
固定されたOLNMの2つのhelp観測を再コンパイルし、実データのハッシュと
生成済みrequestの一致を確認してから使う。

| 条件 | モデルへ渡す情報 |
| --- | --- |
| no_help | ゴールと共通の出力契約のみ |
| raw_help | no_helpにshow/runの観測済みhelp全文を追加 |
| declared_help | no_helpに既存compile_helpが抽出した長いoption名の集合を追加 |

同じJSON Schema（既存MAKIMONOのreal GGUFで使用している
response_format方式）で `command` と `options` を生成する。候補は
show/run/noneの3種に限定し、option名はschemaで列挙しない。noneは
空optionでの棄権。モデルが出力したoptionをそのまま捕捉・検査し、
期待ラベルで修復しない。値やシェルコマンドを組み立てず、実行もしない。
処理内容は部分再試行のプレビュー、実再試行、単一ステップ選択、
日本語のオフライン実行依頼、観測helpにないSVG出力の5ケース。
2反復、3条件で30回だけ実際にモデルを呼ぶ。各候補を再推論せず5段階
（150検査の観測）で同じmath_buffに渡す。

評価の厳密一致は独立した固定ゴールラベルとの「コマンド＋順序を無視した
option集合」の一致であり、JSONの空白やoption順に依存しない。
option宣言の集合包含がtrueでも、ゴールに不要なoptionを選んだことや、
必要optionの不足・意味の誤解による誤選択はあり得る。
`declared_but_wrong_goal` を独立して集計し、helpに載ることを
実行権限・意味的正しさの証拠と見なさない。テンション0/5では数学
関数呼出0・blocked_tension、20/50/100では有効候補の正規関数を
各1回実行して呪文を照合する。棄権・不正shape・出力長制限・不正JSON
は呼出なし。実コマンド実行数は常に0。古い実処理の証跡と選択結果の
スコープは別。

モデル入力/出力トークン実数、選択の厳密一致・コマンド単独一致、
出力失敗分類、集合照合結果とテンション別呼出、推定Jを記録する。
推定Jは各条件のprompt準備・モデル往復・parse/compile・5段階の
math検査時間を既存NagoyActionで換算し、共有help読み込みは別記する。
実測電力ではない。宣言だけの条件は説明文を落とした射影であり、
完全復元可能な圧縮と混同しない。固定help・限定候補・固定ゴールの
実験であって、未知ツールの探索、自然言語全般の自動実行、
実行引数値や副作用の妥当性は未検証。


### 双方向のoption改善（help-selection/2）

上記の旧版v1の観測は変更しない。固定NagoyAction
[`1a0ea078`](https://github.com/myon-bioinformatics/NagoyAction/blob/1a0ea07820890a2c0d22f549ca3b4cb39760bde4/nagoyaction.py)
のソースblob `70730541800d9c5f8e1fe0b92341f06e4e826525` の
`_retry_projection` を再確認した。旧版のexecute_retryの正解ラベルは
**runtime制約に反していた**：runのretryはtextモード専用で、
`--json` や `--format json` を併用できない。
v2は当該ゴールをnoneに訂正し、正常なtext retryを別ケースとして追加する。
古いv1の精度値とv2の精度値は同一母集団として比較しない。

提供元の[NagoyAction #202](https://github.com/myon-bioinformatics/NagoyAction/pull/202)
は実行時とhelpのretry排他条件を同一宣言から生成し、show/runの意味と
診断コマンドの依存条件をhelpで明記する。旧版の固定helpを上書きせず、
今回の試験ではその旧版に対するソースレビュー済みの制約だけを追加データとして扱う。
新しいhelpのOLNM取得・vendor追従は別観測であり、ここでは未実施。

既存の3条件に、名前/説明付きの提示と自由名/短いID選択を直交させた
3条件を追加する。説明付きは実helpからoption構文・折り返された説明文を
抽出し、固定ソースのretry preflightを併記する。短いIDはすべての
観測option名の和集合から決定的に生成し、JSON Schemaのenumにする。
正解集合で選択範囲を絞らない。IDを元の名前に復号して採点し、
未知・重複IDを修復しない。6ケース×6条件×2反復 = 72推論、
同じ候補で5テンション = 360観測（旧250観測は別途維持）。

| 提示 | 自由な長いoption名 | 既知の短いID |
| --- | --- | --- |
| 名前のみ | declared_help | declared_ids |
| 説明・レビュー済み制約 | semantic_help | semantic_ids |

全条件に共通の検証として、宣言集合への包含に加え、必要なときだけ
`contains_all`（診断はretryを必要とする）と `disjoint`（runのretryの
排他条件）を既存math_buff/PythDRagorasで検査する。既知の名前でも
contradictionになり得る。値がない `--format` はrunのretryとの併用を
needs_valueとする。残る制約・引数値・実行可能性・権限は未証明である。
低テンションの呼出はゼロ、20以上の呼出数は必要命題の数に依存する。

別の `structured_cover` は自由文からの推論ではない。明示された要求6件と
レビュー済みの小さなoption能力集合から、依存条件を要求に加え、retryが必須の
runでは排他候補を除外して、正規提供元の `collection.cover` で完全・厳密な
最小個数の被覆だけを採用する。JSON出力の `--format json` と `--json`
は代替候補だが、専用スイッチの要求は後者のみを満たす。100でのみ被覆を計算し、
不完全被覆は選択結果nullとする。0/5/20/50は関数呼出0。全件モデル0、
トークン0、実コマンド実行0。最小性の範囲は明示的にレビューした候補集合であり、
任意CLIの自由文解釈や実行安全性を保証しない。別途の実測GGUF結果および
電力実測値をここから推定しない。
