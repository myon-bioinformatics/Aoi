# 秋田市立図書館の司書業務オントロジー

[研究計画 Aoi #500](https://github.com/myon-bioinformatics/Aoi/issues/500)。
秋田市の[図書館のしごと](https://www.city.akita.lg.jp/kurashi/shakai-shogai/1008469/1008569.html)
（2018-06-30更新と記載）を観測する。秋田県全域の実態・現在の貸出規程を表すものではない。


## 司書業務資料の入口（グラフ化用）

| 資料・用途 | 参照先 |
| --- | --- |
| 秋田市の原典（ページ番号1008569、2018-06-30掲載更新） | [図書館のしごと](https://www.city.akita.lg.jp/kurashi/shakai-shogai/1008469/1008569.html) |
| 業務と概念・関係の研究用対応表（TOON） | [mapping.toon](mapping.toon) |
| 原典の取得・位置付き観測 | [research/observe.py](../observe.py) |
| ONTOグラフ投影 | [research/project.py](../project.py) |
| 逆引き・命題・交換形式の検査 | [research/akita_library_ontology_evaluate.py](../akita_library_ontology_evaluate.py)、[pipeline.toml](pipeline.toml) |

グラフ設計の対象は、次のように整理できる。

- 利用者との接点：資料の貸借、調査相談、予約、登録、閲覧支援。
- 地域との接点：催し、アクセシビリティ支援、団体への貸出・配送、広報。
- 蔵書と情報の整備：資料の選定・取得・加工、書誌情報の登録、資料保存、検索用情報の維持。
- 組織運営：電算・統計、財務・施設、移動図書館、職員の役割分担。
- 長期的な目的：市民の情報探索の支援、知識の保存と継承。

これらは原典を基にした研究用の要約であり、市の公式な分類体系ではない。
TOONの既存対応表は、75件の業務箇条書きの観測位置と意味対応を保持し、
主体・役割・資源・業務・場所・制度・目的を区別する。関係の出典と設計解釈も保持する。
正規グラフの既往の実測は385ノード・921辺である。

秋田市の[著作権に関する案内](https://www.city.akita.lg.jp/about/1015996.html)に従い、
原典の文章・HTML全文はこの公開リポジトリへ転載せず、公式URLと固定取得SHAを
参照点とする。原文の取得・保管と生成グラフは下記の既存手順で扱い、
原典の掲載時点の記述と現行制度を区別する。

## Cycle 1: acquisition → observation → projection

Aoiのルートから実行する。標準ライブラリのみ。取得は明示したときのみ行い、
キャッシュはリポジトリ外に置いてもよい。取得後の解析と試験はネットワーク不要。

```sh
eval "$(python -S aoi.py)"
python -S research/observe.py --cache /tmp/akita-cache --refresh > /tmp/akita-observation.json
python -S research/observe.py --cache /tmp/akita-cache --sha256 8b048c9eb60054536d082ed0417805d1a1fbe237460b421932ea40c642387cec > /tmp/akita-replay.json
python -S -m unittest discover -s tests -p test_akita_library_observation.py -v
```

固定SHA指定の再解析には当該原本と来歴のキャッシュが必要。前回のキャッシュを保管し、
別版を無条件に上書きしない。原文はQueRyuキャッシュのバイト列が正本。
BlueProbeのtextは抽出表示文字列であり、原本の逐字復元ではない。各位置は
原本SHA・DOM node・ordinalで識別する。見出しの意味付けは研究固有の暫定解釈。
同じ文言の別文脈、未知の見出し、画面案内、非本文レコードも捨てず区分する。
指定された業務区分の見出しを欠いた場合は失敗する。サイト構造の更新は再観測する。

## 初回の実資料観測

2026-12-20T06:17:46Z、HTTP 200、41,876 B。
原本SHA-256: `8b048c9eb60054536d082ed0417805d1a1fbe237460b421932ea40c642387cec`。
ETag: `"a394-66307fc87a4d2"`。
Last-Modified: 2026-12-20 03:03:32 GMT（HTTPヘッダ。掲載上の更新日とは別）。
取得・抽出コードの提供元はAoi `85d5bf15a6b45577eeb36021971f8d3f9ef40716`
の子ツリー。QueRyu / BlueProbe のファイルblob SHAはそれぞれ
`dd1de8d789a05bc5738a583ec3a69a3191f699a7` /
`9c554a377be9687985f051e21880a79417e566d9` と照合した。

| 区分 | 観測レコード | 箇条書き |
| --- | ---: | ---: |
| 直接サービス | 10 | 8 |
| 部分的に見える | 14 | 10 |
| 間接サービス | 69 | 57 |
| 業務分担 | 4 | 0 |
| 使命・説明 | 17 | 0 |
| サイト案内 | 6 | 0 |
| 区分外 | 3 | 0 |
| 非本文（メタデータ・メディア等） | 12 | 0 |
| 合計 | 135 | 75 |

135レコード中本文123、非本文12、欠落0。75は箇条書き数であり業務概念の数ではない。
固定キャッシュからの2回のJSON出力をバイト比較し、一致した。
出力SHA-256: `e69919479ed33e10b1f59a4dd5cc1543576b68dddefdd12fa95e03df85870c0d`。
合成HTMLによる標準ライブラリの2試験成功（同名別文脈、未知、欠測、異なるURL、
破損、SHA違い、404）。実資料の文書内容の網羅性は、静的抽出範囲であり、
現在の司書業務全体の網羅性や推論の妥当性までは保証しない。
CI、別版比較、速度比較、グラフ生成／問い合わせは未検証。

## RFP / 次サイクル

- QueRyuのPoliteFetcher / Cache / filter_table、BlueProbeのcontent.observeを利用。
- Aoiが所有するのは出典固有の見出しと区分対応だけ。抽出器・キャッシュ・フィルタの再実装はしない。
- 次は同じ原本からJSONL観測、資料固有の概念対応、同名異義・異名同義の判定保留に進む。
- ONTOによるグラフ構築・可視化、QueRyuによる問い合わせ、既存NagoyActionによる実行を次段へ。
- 目録整備の障害波及、予約と相互貸借の条件、移動図書館の複数文脈等をAoiで回帰する。

## Cycle 2: SHA-scoped JSONL / lexical candidates

同一キャッシュから、QueRyu標準JSONL writerで原本SHA単位の観測をmaterializeする。
旧JSON出力もそのまま再現できるが、通常はどちらか一方を選択する。
原本はキャッシュにだけ置き、生成JSONLはGitへ保存しない。

```sh
eval "$(python -S aoi.py)"
python -S research/observe.py --cache /tmp/akita-cache --sha256 8b048c9eb60054536d082ed0417805d1a1fbe237460b421932ea40c642387cec --dataset-dir /tmp/akita-dataset
```

- 全観測を1行1レコードで保存し、原本SHA・ordinalをキーに位置を保持する。
- 業務の箇条書きでは、コロン前を明示ラベル候補、コロンなしを名前未確定の全項目候補として区別する。
  BlueProbeの既存NFKC・空白正規化を利用する。原文は抽出時の表示文字列のまま残す。
- QueRyu postで空候補を除いた語彙表を整列し、同一正規表記を重複候補として数える。
  同名異義／異名同義の判断は未実施。同一表記であっても概念の同一性、重複業務の除去を意味しない。
  未知・対象外のレコードも削除しない。
- QueRyu write_datasetで同一原本の生成範囲を再構築する。別原本SHAのファイルは残る。
  manifestのsource.sha256は原本、code_sha256は実行したアダプタ・提供元ファイル、sha256はJSONL出力を指す。
  取得時刻とmaterialize時刻は異なる。manifestは生成時刻を含むため、バイト同一性の対象はJSONL本体のみ。

### 実観測の再現（2026-12-20）

初回固定キャッシュから2つの出力先に独立生成し、JSONL本体がバイト一致。
135件の位置・原文・文脈を全保持した。旧JSON出力のSHAもCycle 1と一致した。

| 項目 | 値 |
| --- | ---: |
| 全観測 | 135 |
| 明示ラベル候補／未審査 | 59 |
| 名前未確定の全項目候補 | 16 |
| 業務ラベル対象外 | 60 |
| 同一正規表記の重複候補群 | 9 |
| その候補群に属する記録 | 28 |
| JSONL容量 | 98,303 B |

出力SHA-256: `5e1cc9ada101dc6a293c77d91a2c0a637152977752c9757807e1b24d16088b4a`。
原本SHA-256はCycle 1の値。実行したファイルのSHA-256
(adapter: `4c40c2227cb85fd4ef11e1c0fd26c6dd8d970376a83fbe8a021370e58da6be04`,
QueRyu: `bcf78eec19abc9da1c1d03bc8d61081273222a0d4ab19d4ca7bd9cc52a599dec`,
BlueProbe: `6001661a17ea5bb8be817d5f5605bd68c10912d63fdc0241dfccbe4d57bc6db5`)。
回帰はPython 3.12.16で4/4成功（追加2テスト）。
容量差は各行への来歴・候補情報追加を含み、圧縮率や処理時間の改善とはみなさない。
P1の意味対応・グラフ、P2の命題・検索、性能比較は未実施。

### 固定SHA再解析の選択規則（Cycle 2追補）

- オフラインでSHAを指定しない場合はCache.latest()の最新本文付き来歴を使う。
  最新が404なら失敗し、過去の200に自動で戻らない。
- SHA指定時はQueRyu share.queryの履歴からkey・URL・group・HTTP 200・SHAが完全一致する来歴を選ぶ。
  同じ原本SHAの来歴が複数あればmanifestの末尾側（時刻ではなく追記順）を採用し、Cache.snapshotで整合性を検証する。
  未発見・選択した来歴または原本の破損は失敗し、他の来歴へ黙って戻らない。
- `--refresh` は新しく取得したHTTP 200本文のSHAのみを検証し、過去の一致を検索しない。
  304は新規本文の取得ではないため、このモードでは失敗する。再解析はオフラインSHA指定を使う。
- P1で観測位置を意味対応に用いるときは原本HTML SHAに加えJSONL本体SHAも固定し、
  抽出位置・順序・内容が変わった場合には対応を再照合する。表記だけで概念を統合しない。

合成HTML回帰6/6成功（Python 3.12.16）。A→B、最新404・固定A、指定なし・指定あり、
同SHA複数来歴、存在しないSHA、URL不一致、来歴／本文破損、refreshでの不一致・200・304・404を検証。
初回実原本の再解析結果は引き続き135行、98,303 B、JSONL SHA-256
`5e1cc9ada101dc6a293c77d91a2c0a637152977752c9757807e1b24d16088b4a` とバイト一致。
この再実行のアダプタファイルSHA-256は `0032f83687b789b4e10fff35bde1d580bf60c1ef27b432dc974bf2aa5467d2b0`。
提供元の2ファイルは前回と一致。実サイトの再取得・別版観測とCIは本追補時点で未実施。

## Cycle 3: P1 — 出典固有対応表 → ONTO正規グラフ

📜 `mapping.toon`（[TOON](https://github.com/toon-format/toon)、Ironmate の `parse_toon` で読む）は上記原本SHAと観測JSONLのSHAの**両方**を固定する研究上の意味対応。
原本が同じでも順序・内容・抽出器出力が変わったJSONLは拒否し、再照合が必要となる。
全文を再収録せず、75件の業務箇条書きのordinal、区分見出し、概念、関連の出典ordinalを明示する。
台帳の実際の所蔵・職員個人・利用者個人を生成しない。

対応表の各節の読み方（TOON にはコメントがないので、ここに置く）:

- `contexts`: 見出しと所属は、観測のバイトそのものに結びつく。
- `activities` / `concepts`: 公開された75件の業務箇条書きの明示的な研究上の対応（解釈であり、市の新しい事実の主張ではない）。共有する概念は業務の出現そのものではなく、区分の文脈は保つ。
- `policies`: 公開時点の結びつきだけ。現行の図書館の規則ではない。
- `dependencies`: 順序は選書・発注の2組からだけ主張する。寄贈の順序の依存は出典にない。73行は業務の組み合わせで、順番ではない。
- `assignment`: 明徳館の例（`chief` の注記）は名前の挙がった注記だけで、一般の方針ではない。`unknown_chief`（注記がないもの）は「不明」であり、否定の主張ではない。
- `resources`: 資料の種類であり、実在の書誌や実際の所蔵ではない。
- `mobile_mode`: 対面か否か（interaction mode）は、公開の区分とは別の解釈。
- `relations`: 主体・対象の参照は明示したもので、ラベルの一致から推しはかっていない。業務の参照は `[観測のordinal, 概念id]`、名前のある資源・主体・目的は安定した接頭辞つきのid。
- `relations` の参考業務（`[19, "reference"]` の `hasPart`）は構成要素で、時間の順序ではない。

```sh
# ONTOの既存の固定版を用意した後。取得と回帰実行は別ステップ。
# https://github.com/myon-bioinformatics/ONTO/tree/627d6f9f179ba883467ca5f5c93d8490b7ac2804
PYTHONPATH=/path/to/ONTO python -S research/project.py \
  /tmp/akita-dataset/8b048c9eb60054536d082ed0417805d1a1fbe237460b421932ea40c642387cec.jsonl \
  --output /tmp/akita-graph.json
AOI_AKITA_ONTO_ROOT=/path/to/ONTO python -S -m unittest discover -s tests -p 'test_akita_library_*.py' -v
```

### 設計と委譲

- 概念（ActivityConcept）と文脈つき活動（Activity）を分離。15業務区分、76概念候補、
  115文脈つき活動候補。前回の草案で一まとまりだった配架・書架整理を区別した。
  これらは研究上の分類であって原典による業務数ではない。
- 可視性は原典の区分への対応。移動図書館の窓口的活動・裏方・不確定の区別は
  別途interaction_modeとして記録する設計解釈であり原典の「間接」分類を上書きしない。
- 所蔵調査は窓口、予約事務、移動図書館の三活動。寄贈受入の選書に発注を
  自動生成しない。依存と先行関係は異なる関係で、出典に根拠を持つ明示対応のみ。
  目録整備からレファレンスへの依存は出典の説明に基づく研究上の解釈。
- Agent、Role、ActivityAssignment、Location、Resource、Policy、Objectiveを分離。
  明徳館の例は18割当（チーフ明記7、明記なし11）。明記なしはnullで否定ではない。
  担当は人物情報ではなく役割への割当。著作・刊行版・個体は設計上区別した資料種別であり
  実際の著作・刊行版・個体データではない。
- 50冊・1か月・登録、2か月の配本、複写範囲、所蔵／未所蔵・絶版等の条件は
  2018年掲載の記述に限定。月は暦月、現行の発効日はnull。予約事務の条件を
  移動図書館などへ自動一般化しない。未記載を否定としない。
- 各辺は根拠種別（observed, source_interpretation, design_interpretation,
  将来のhypothesis）と原本SHA:ordinalの証拠参照を持つ。ObservationはDOM位置・
  抽出テキストSHAを含み、Sourceから原本、観測JSONLへ遡れる。取得来歴はP0の
  QueRyu manifestに保持する。未使用・UI観測はJSONLに残す（グラフには関連証拠106件）。
- グラフ構築・検証・部分抽出は ONTO の
  [knowledgegraph.build_graph / slice_graph](https://github.com/myon-bioinformatics/ONTO/blob/627d6f9f179ba883467ca5f5c93d8490b7ac2804/ontolib/knowledgegraph.py)
  と [ontology.violations / identity](https://github.com/myon-bioinformatics/ONTO/blob/627d6f9f179ba883467ca5f5c93d8490b7ac2804/ontolib/ontology.py)。
  Aoiは秋田市資料固有の対応表・関係語彙・結合回帰だけを持つ。
  グラフエンジン・依存ライブラリ・ワークフローの新設なし。
  既存CI main laneでONTOをsparse checkoutし、通常pytestの生JUnitに到達させる。
  ローカルで明示された提供元が欠落または別バイトなら失敗する。
  固定提供元未指定の通常ローカル試験では提供元依存の結合試験をskipとする。

### 実資料オフライン試験（2026-12-20）

P0の原本キャッシュを再解析し、観測JSONLを前回とバイト比較した後に2回投影。
同一出力を得て、ONTOによる型・端点違反0、三文脈の逆引き、寄贈選書への発注依存なし、
目録データ整備からレファレンスへの逆引きを実際のグラフで確認した。
原典を外部へ再取得していない。CIには原本・JSONLを公開せず、対応表の全75項目を使う
合成観測による正負回帰（元資料とは別SHA）を実行する。

| 項目 | 実測 |
|---|---:|
| グラフノード | 385 |
| グラフ辺 | 921 |
| Activity（115活動＋18分担例） | 133 |
| ActivityConcept | 76 |
| 参照Observation | 106 |
| 直列化バイト数 | 310,979 |
| Python 3.12.16 同一プロセス9回投影＋直列化・中央値 | 28.622 ms |
| 同最小／最大 | 17.529 / 32.851 ms |

時間はローカル測定のみ、取得・描画・DB実行を含まない。旧グラフとの速度比較は未測定。
原本SHA・JSONL SHAは上記P0の値。別々のSHA-256:

- 対応表: `ff4067210fa72bef5c8edd3a1518d5cf443b5030bdf03bb7f43946476bafb9f8`
- アダプタ: `eb7eebad9ce318230f0befc5cbb0714d9f7cf62b7c5c3547b5f7ff90a1bedb93`
- ONTO提供元commit: `627d6f9f179ba883467ca5f5c93d8490b7ac2804`（二ファイルのSHA-256は対応表）
- グラフ出力: `651fdc36b2b39ad7f36542bf2ba0c48547a0c5c4d2bb2d22b7f8c8a77d546dd4`

Python 3.12.16の新旧13回帰成功。CIおよびP2の命題・QueRyu query・実DB・描画は
この記録時点では未検証。グラフの妥当性は形式検証でも意味候補への独立専門家確認でも
全業務の網羅を保証するものではない。

## P2 — 結合検証・問い合わせ

固定観測を正規グラフへ再投影した結果と、問い合わせ対象のグラフの全レコード
（出典・解釈区分も含む）を照合する。欠落はこの研究用対応表に対する欠測で、
司書の業務が実際に存在しないという否定ではない。ONTOの型検査、関係別
`topological_order`、`perturb_graph`、`slice_graph` を利用する。
循環禁止を指定するのは hasPart、dependsOn、precedes の各独立射影のみである。
購入承認は「必要性検討後に発注」という記載から研究上導入した候補判定条件であり、
実際の承認手順や現行規程ではない。PythDRagorasの `compare_conditions` を使用し、
所蔵不明・購入承認不明・絶版不明を否定と同一視しない。発注と相互貸借の候補は
排他的とは仮定しない。

| 確認対象 | 固定原本からの結果 |
|---|---|
| 所蔵調査の文脈 | 窓口、予約事務、移動図書館の3件 |
| 所蔵データ整備からの逆引き | レファレンス（1件、依存関係） |
| イソップ号の接点（設計解釈） | 対面候補6、裏方候補5、未特定3 |
| 明徳館の分担例 | チーフ明示7、未記載11（否定ではない） |

出力は正規JSONを正本とする。N3語彙はこの研究ケースに限定し、トポロジーと
各ノード・辺の完全JSONレコード、辺の根拠・出典へのリンクを明示する。
QueRyu `graph_query.cypher` でグラフSHAをスコープとするパラメータ付き
read/writeを生成する（DB送信なし）。N3ステートメントとMarkdown Mermaidも
ローカルで生成する。既存環境にrdflibがある場合だけ、ONTO `read_graph` /
`statements` を使ってRDF字句往復とQueRyu `sparql_select` による所蔵調査3件の
一致を実行する。DB実行・RDFライブラリ未導入時のSPARQLは未測定と明示する。

固定版ONTOチェックアウトのルートを `ONTO_ROOT` として、Aoiルートから実行:

```sh
export PYTHONPATH="$ONTO_ROOT:$PWD/blueprobe:$PWD/queryu:$PWD/pythdragoras"
python -S aoi.py nagoyaction run research/akita-library-ontology/pipeline.toml \
  --offline -v cache=/private/cache -v out=build/akita-library-ontology \
  --receipt build/akita-library-ontology.receipts.jsonl
```

固定取得SHAの履歴選択・原本照合から始まる3工程のTOMLであり、新規WFなし。
通常は標準ライブラリだけの `-S` で動作する。
既存のRDF環境があれば同じPYTHONPATHで `python`（-Sなし）を使って
`research/akita_library_ontology_evaluate.py <観測JSONL> <graph.json> --output-dir <出力先>` を実行する。
DB接続はパイプラインの対象外。公開CIでは原本を使わず、別SHAの合成観測から
同じ対応表全項目を投影し、実際の正規提供元を呼ぶ。

### P2 ローカル証跡（2026-12-20）

Python 3.12.16の実原本オフラインパイプライン3工程は各returncode 0。
7命題シナリオ（正常、拒否、欠測、両候補、明示null）、3関係の循環負例、
欠落／逆転／dangling／孤立の合成回帰と、逆引き・交換レコードを検証。
新旧16テスト成功。正規JSON、Cypherプラン、N3は再実行でバイト一致。
評価工程（正規グラフ再投影、照合、逆引き、書き出しを含む）0.23156秒の単回実測。
取得・DB・ブラウザ描画・旧性能比較は含まない。

| 生成物 | 件数・容量 | SHA-256 |
|---|---:|---|
| 正規 graph.json | 385ノード、921辺、310,979 B | 上記P1と同一 |
| queries.json | 7,605ステートメント、2,039,177 B | `290bcc5ef462811cf234eed6290cf2a45407d8899b848ebc13780ea0046f3efa` |
| statements.nt | 1,700,448 B | `f1bb6f1b77c682a8ad811c4b4f427119e9405563835ea0a3141e1f0c345e7936` |
| impact.md | 140 B | `f1a3ab74204d13c4a277579eb7e4d62d00d2be88bd3ffb471dc89cc2e6c83f16` |

提供元コードSHA-256（Aoi同期子ツリーまたは固定ONTO版の実ファイル）:
graph_algorithms `b5c4d6cff8f56b24219b898c260ac93ee23835358b34138a42fa45e0a701453a`、
conditions `ec934f82cd3d4c0de6e28f3c81afb0235201606cb3df809e11c6389dff448a0a`、
graph_query `435e995a03058b467ceccaad44f8f20b8cb7a999b5d2833c4f0e535e824e7336`、
NagoyAction `572277c468d7f1dda3945a777822d6e73f1ee754f89e14474d16a3bc0c57e7df`。
評価器 `d0a51377814108501d2cbd4421821148ae20589bc911b36d7e39f96957f8d61d`。
実行時刻・処理時間入りの受領記録SHAは別扱いとし、出力の決定性証明に使わない。
この実行環境ではrdflibなし、DB接続なし。SPARQL・DB実行の成功は主張しない。
