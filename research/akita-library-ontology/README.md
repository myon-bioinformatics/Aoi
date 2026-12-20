# 秋田市立図書館の司書業務オントロジー

[研究計画 Aoi #500](https://github.com/myon-bioinformatics/Aoi/issues/500)。
秋田市の[図書館のしごと](https://www.city.akita.lg.jp/kurashi/shakai-shogai/1008469/1008569.html)
（2018-06-30更新と記載）を観測する。秋田県全域の実態・現在の貸出規程を表すものではない。

## Cycle 1: acquisition → observation → projection

Aoiのルートから実行する。標準ライブラリのみ。取得は明示したときのみ行い、
キャッシュはリポジトリ外に置いてもよい。取得後の解析と試験はネットワーク不要。

```sh
eval "$(python -S aoi.py)"
python -S research/akita-library-ontology/observe.py --cache /tmp/akita-cache --refresh > /tmp/akita-observation.json
python -S research/akita-library-ontology/observe.py --cache /tmp/akita-cache --sha256 8b048c9eb60054536d082ed0417805d1a1fbe237460b421932ea40c642387cec > /tmp/akita-replay.json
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
python -S research/akita-library-ontology/observe.py --cache /tmp/akita-cache --sha256 8b048c9eb60054536d082ed0417805d1a1fbe237460b421932ea40c642387cec --dataset-dir /tmp/akita-dataset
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
