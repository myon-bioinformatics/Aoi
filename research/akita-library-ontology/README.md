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

本体が変わった場合、固定SHA指定の再解析は失敗する。前回のキャッシュを保管し、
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
