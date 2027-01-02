# 東京都公式様式の文字層・座標・可逆保存ベンチマーク

2026-12-29 JST に東京都の空欄公式様式10件を取得して観測した。原PDF・フォント・ページ画像・文字列全文・モデルはこのリポジトリに配布しない。出典は各行の公式URL。帳票の提出適否や法的効力の確認ではない。

- 文字層は10/10に存在した。抽出文字6,551（抽出器が挿入した空白も含む）、484 spans。漢字2,772、ひらがな1,100、カタカナ112、英字3、数字97、U+FFFD 0。原字形・意味の正しさを保証しない。
- rawdict のコードポイント、font、size、direction、wmode、origin、bbox、ページサイズを保持した。Ironmate TOON往復とTalkCompress JSON packet往復を全10件で照合した。原本と抽出した構造の可逆性は異なる。
- 原本総734,852 B。CaChereCyCle の measure_binary_cache に原本と独立SHA256の受領記録を渡し、圧縮・復元を照合した。原本＋受領記録736,029→691,771 B。文字座標JSON＋受領記録1,039,076→157,267 B。TalkCompress packet経由996,525→159,116 B。この標本では直接CCZが小さい。TOONは1,269,860 B（原稿表現であり常に小さいわけではない）。
- OCRは [kana-power-context](https://github.com/tsuyoshi-otake/kana-power-context) の固定版単字WASMと英数字処理をCPUで実行した。文字層の個別bboxを4倍で切り出し、灰度128未満を前景とした。各分類の先頭最大20種類（コードポイント単位）を対象にし、正解ラベルは別保持。英数字のみ比較時NFKC。単字の位置・分類を文字層から与えたoracle試験であり、全文OCR・手書き・未見データの精度ではない。数字はnumberモード、英字はcodeモード。数字の上位5は公開readLatinの1結果のみで比較。英字の上位5は公開候補が単一部品の場合だけ追加。
- CPU観測: モデル初期化575ms、プロセスRSS 103,788,544 B（終了時、ピークではない）。合計69種中64件が先頭候補一致。誤りは漢字1、ひらがな1、カタカナ2、英字1。学習、GPU、推論サーバーなし。

## 再現手順
公式URLから取得したPDFをsha256sumで行のハッシュと照合する。異なる版は別の観測記録とする。PyMuPDF 1.26.6のpage.get_text("rawdict")でblock type=0のみを列挙し、行・span・charの順序を保持し、辞書中の文字と座標を連結/複製せず記録する。JSONはUTF-8、ensure_ascii=False、separators=(',', ':'), allow_nan=False。Ironmate dump_toon/parse_toonとTalkCompress RulePeerCodec.json_packet.pack_json/unpack_jsonを呼び、元と完全一致を検査する。Aoi固定版queryu/vendor/cacherecycle.pyのmeasure_binary_cacheを3経路に適用する。OCRは上記固定版web/models.js openSingle、web/vision.js loadVision/rank、web/image.js normalize、ocr/latin.js readLatin/latinAlternativesをローカル読込みで使用する。追加の依存は通常CIには導入しない。

## 配布境界

東京都福祉局・保健医療局のサイトポリシーはトップページ以外へのリンクに事前許諾を求める。許諾を確認していないため、入口は[東京都福祉局公式トップ](https://www.fukushi.metro.tokyo.lg.jp/)及び[東京都保健医療局公式トップ](https://www.hokeniryo.metro.tokyo.lg.jp/)に限り、各資料のページ名・URLは非リンクの参照識別子として保持する。TOON内のURLは原本照合用であり、公開サイトからの直接ダウンロード導線ではない。
Portfolioでは原本文字を印刷層の情報とし、値入力欄は空のままplaceholderで参照する。OCRは候補のみで、確定前には入力値・印刷済文字を変更しない。共有する資産は出典・ハッシュ・検証範囲、および自作の小さい多文字種・座標回帰fixtureに限定する。実原本を参照する精度検査と合成fixtureの回帰検査は区別する。固定版の検証資産をBTKで再利用できる形式にする。

## 観測値
```toon
schema: tokyo-pdf-benchmark-v1
observed_at: "2026-12-29T21:11:00+09:00"
pdf_extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
talkcompress_sha: d6edc2da1cc4f9db76a272ff461926b015522fac
aoi_sha: ac86cc150798567f252b335968c45733516a6c32
ocr_sha: 68e701e70dee8042fdd3ac5bb34bc07bdd3331f5
forms[10]{id,url,sha256,pdf_bytes,pages,characters,spans,replacement_characters,text_sha256,json_bytes,toon_bytes,packet_bytes}:
  kaiji-governor,"https://www.soumu.metro.tokyo.lg.jp/documents/d/soumu/0677_kaijiseikyuusyo_tijibukyoku",3c373ef09a46c38a506c52e549ca5d4f69fb2bb483f9ba7eec043c243097b40e,29143,1,338,29,0,937807c0b7e2c3bab004f52c6a5aeaf1d1b54885251bb0f9062b72ba0c488fd5,55078,67250,52878
  kaiji-other,"https://www.soumu.metro.tokyo.lg.jp/documents/d/soumu/0679_kaijiseikyuusyo_tijibukyokuigai",e0f3736690682ef57ba6117e0cdac3dc33f3cafa6ba9193f0d8fcd2847dcebff,28937,1,329,29,0,c0879d74cab1573827a14561af48b447fb58f063945a9e17cd05dea185bff8fe,53787,65671,51623
  kaiji-education,"https://www.kyoiku.metro.tokyo.lg.jp/documents/d/kyoiku/kaijiseikyu-1",a26e9c2e412c0c7552b9c302efea4d9b3d71f1d81ed2681ea17065e239674163,102100,1,390,79,0,db4739e39d0594216b8754c8868301a7a397bb3df09a319c5553e3588238d63c,73164,89589,68700
  privacy-request,"https://www.kyoiku.metro.tokyo.lg.jp/documents/d/kyoiku/01_request_personal_information-2",c46e0a3b3555e0ce035d3486cba86a193663024b58db3060602f8f623ea14e22,87596,1,955,58,0,fa81441d0bd62895f591d60ed488fbdcc515725120f4733ba705596621f916d4,146080,179397,140296
  privacy-attorney,"https://www.kyoiku.metro.tokyo.lg.jp/documents/d/kyoiku/02_attorney_request-1",b7d1fa193a742a4e95f88e6d351af99950e97b847f0b3f2d1b809a57e6dd2598,80389,1,664,39,0,e93da0fd7cefefdc20aa45dd074f81060eb4ba186b38ab6b2d898741c8704dc7,103623,126610,99734
  privacy-revision,"https://www.kyoiku.metro.tokyo.lg.jp/documents/d/kyoiku/03_revised_request-2",f2b47d449d21decd2bd9eb8377dd124cfe2f5900fa5a17cb478d99f283aa7739,80323,1,943,60,0,dbb0c32936a5f5fc277f5e37f38a2b548ba09ff978df6bea6cf17acee6476d07,147246,180320,141422
  privacy-revision-attorney,"https://www.kyoiku.metro.tokyo.lg.jp/documents/d/kyoiku/04_attorney_revised_request-1",43513fd98f50549f4eeca6174f520ecffc765aa8e13cfe4133913b345c78abe3,72919,1,571,34,0,d58b1c5c5cf3a684bf3b3151128dd00320f993b17503f68d055adf0153203a4f,88528,108350,85205
  privacy-suspension,"https://www.kyoiku.metro.tokyo.lg.jp/documents/d/kyoiku/05_suspension_request-2",6d1fada1a1bde98e8d14ee2919923903f8d8dc0245e09ac62d77a29215593a13,83621,1,1015,60,0,59a0d5dc14904dde584d4c6208e751f19f34425b8636359e5b24614cb014abf2,157107,192440,150995
  privacy-suspension-attorney,"https://www.kyoiku.metro.tokyo.lg.jp/documents/d/kyoiku/06_attorney_suspension_request-1",bfb57b7080539b071a6a1f0e1a65f64170257095490a2c2fccb3a291d3e76f8f,71988,1,559,34,0,0abda3258e5308fd9bfbd0a6d240c16af46d9db9efcfcf070b51d3e2e8e4ac0c,86787,106234,83512
  career-certificate,"https://www.kyoiku.metro.tokyo.lg.jp/documents/d/kyoiku/rirekishoumei",e265edea490d6590a183011f5242d803120c946c999ea33aeef4a6643e4746c6,97836,1,787,62,0,dab517db3f36fddd1581248be64badf6db64848dbcb576958af6902766d8c8ed,126499,153999,120983
scripts[5]{script,count,supported,top1,top5,milliseconds}:
  kanji,20,20,19,20,1769
  hiragana,20,20,19,20,1559
  katakana,13,13,11,13,1094
  digit,14,14,14,14,18
  latin,2,2,1,1,1
compression[3]{kind,logical_bytes,unique_files,ccz_bytes,receipt_bytes,total_bytes}:
  original_pdf_cache,736029,10,690594,1177,691771
  text_json_cache,1039076,10,156090,1177,157267
  text_packet_cache,996525,10,157939,1177,159116
```

## 追加観測：建設局・道路占用（2026-12-29 22:15巡回）

[東京都建設局の公式様式一覧](https://www.kensetsu.metro.tokyo.lg.jp/jimusho/ichiken/doro-kasen-kanri/senyo)から、申請・変更届・委任関係6件（7頁）を取得。各PDFの署名・実SHA256を照合し、文字層の2,887文字・324 spans・128描画項目を抽出した（U+FFFD 0、画像0）。元の座標・文字・描画辞書を含むIronmate TOON 659,385 Bから標準zlib level 9で68,761 Bへ圧縮し、全6件の構造およびTOONバイトを完全復元した。描画辞書は枠線だけではなく、前景再現やOCRの正解率は未測定。この6件は日次検証の別の資料群に用いる。

[建設局サイトポリシー](https://www.kensetsu.metro.tokyo.lg.jp/policy)で包括的な複製・再配布許諾は確認できないため、ここでは出典・ハッシュ・計測値のみ登録する。原PDF・抽出全文・座標・フォントは配布しない。提出可能な様式の再現とはしない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-29T22:19:00+09:00"
extractor: PyMuPDF 1.26.6
source_index: "https://www.kensetsu.metro.tokyo.lg.jp/jimusho/ichiken/doro-kasen-kanri/senyo"
reuse_policy: "https://www.kensetsu.metro.tokyo.lg.jp/policy"
forms[6]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  road-000051007,道路占用権利譲渡許可申請書,"https://www.kensetsu.metro.tokyo.lg.jp/documents/d/kensetsu/000051007",bcec06b941b39416401049de7063c3143ebdb6063a9c661837b26a12e007c114,66232,1,538,61,0,0,0,110554,12751,true,reference-only; no full text or geometry distributed
  road-000051009,道路占用 名義変更・住所変更・廃止届,"https://www.kensetsu.metro.tokyo.lg.jp/documents/d/kensetsu/000051009",8ffefc61ef5402b54df26fcc7bd1dfa95d6eb245065ee16afc368bc50efcdc0b,62598,1,333,34,28,0,0,83198,10702,true,reference-only; no full text or geometry distributed
  road-000051011,道路占用料減免申請書,"https://www.kensetsu.metro.tokyo.lg.jp/documents/d/kensetsu/000051011",a27e0c63b5f94fb14e2e4978862952e89060a403b0f178a8ece91e1986e10b69,48050,1,403,84,100,0,0,145277,9796,true,reference-only; no full text or geometry distributed
  road-000051013,委任状（申請時）,"https://www.kensetsu.metro.tokyo.lg.jp/documents/d/kensetsu/000051013",0471f28c0b60bb9387d4e65a998b6e3a6d9138d9e070d507df594cc1bc4bef25,60630,1,409,37,0,0,0,81253,8880,true,reference-only; no full text or geometry distributed
  road-000051015,委任状（継続手続を含む）,"https://www.kensetsu.metro.tokyo.lg.jp/documents/d/kensetsu/000051015",9d7ee3f140d8acd5be7767966a1d814d1eea1f19247f2439610c8da73ad668ca,67628,1,435,39,0,0,0,86197,9635,true,reference-only; no full text or geometry distributed
  road-000051016,委任状・誓約書（沿道掘削協議用）,"https://www.kensetsu.metro.tokyo.lg.jp/documents/d/kensetsu/000051016",4e473b02ac6287a1ee155b341d2de562978b71b3ad53904c60011b22f107707d,92570,2,769,69,0,0,0,152906,16997,true,reference-only; no full text or geometry distributed
```

## 追加観測：東京都労働委員会（2026-12-29 23:15巡回）

東京都労働委員会の[労働争議の調整](https://www.toroui.metro.tokyo.lg.jp/teishutsuchousei)・[不当労働行為の審査](https://www.toroui.metro.tokyo.lg.jp/teishutsufutou)の参考様式から空欄の申請・取下・申立・答弁・代理人・補佐人6件（8頁）を観測した。従来16件とのSHA256重複なし。文字層2,491文字、346 spans、描画辞書430項目、U+FFFD 0。あっせん申請書では画像ブロック1,274件を検出した。画像自体は保存しないため、枠線・全文字の再現精度を意味しない。画像ブロックは表示単位数で、固有画像数や欠落文字数ではない。

文字層のrawdict type=0、ページ境界、描画辞書をJSON互換値に正規化し、固定版Ironmateのdump_toon/parse_toonを使用。TOON 1,031,407 B→zlib level 9で70,171 B。6/6構造とTOONバイトが完全復元。PDF原本448,784 B；圧縮率は抽出した構造の値であり原本圧縮率ではない。OCRの精度と表示再現は未測定。原PDF・画像・フォント・全文字座標・個人の記入値を公開しない。

[東京都労働委員会サイトポリシー](https://www.toroui.metro.tokyo.lg.jp/sitepolicy)は一般的な複製・改変・配布に事前許可を求め、リンクは原則自由としている。包括的な再配布許諾を確認できないため、この観測は参照リンク・ハッシュ・計測値だけ公開し、実資料の編集・印刷可能なテンプレート化は行わない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-29T23:21:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.toroui.metro.tokyo.lg.jp/teishutsu"
reuse_policy: "https://www.toroui.metro.tokyo.lg.jp/sitepolicy"
forms[6]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "labor-assen-shinsei","あっせん申請書","https://www.toroui.metro.tokyo.lg.jp/documents/d/toroui/assen-shinsei","47a460f63c3f9b5f9916b086f306993206b53c7e08b613c32d0652018cd27df1",129462,2,1082,149,108,1274,0,393668,25391,true,"reference-only; no full text or geometry distributed"
  "labor-assen-torisage","あっせん申請取下書","https://www.toroui.metro.tokyo.lg.jp/documents/d/toroui/assen-torisage","a2afbd49fa8917dfd853275a86ca5e3744f7e3f9bb01f127a3e78f89001f44d7",46317,1,105,34,0,0,0,46538,3189,true,"reference-only; no full text or geometry distributed"
  "labor-futou-moushitate","不当労働行為救済申立書","https://www.toroui.metro.tokyo.lg.jp/documents/d/toroui/futou-moushitate","0f5aebd42c314f543d50a0c0d69f5dbf4847aedb6adcf112adaa007e928fd77b",70534,2,468,41,0,0,0,138417,11485,true,"reference-only; no full text or geometry distributed"
  "labor-futou-touben","答弁書","https://www.toroui.metro.tokyo.lg.jp/documents/d/toroui/futou-touben","862341c228fcc77873a93b905e27704955f64b4812efd5c863d70ef1f7b2f24a",93094,1,232,30,0,0,0,78147,5621,true,"reference-only; no full text or geometry distributed"
  "labor-futou-dairi","代理人申請書","https://www.toroui.metro.tokyo.lg.jp/documents/d/toroui/futou-dairi","ea14e3b1deddc37a39cac4006677f7f4d170b6bef5f898c1ba1da5c5efd1f3b2",58310,1,334,47,154,0,0,191547,12945,true,"reference-only; no full text or geometry distributed"
  "labor-futou-hosa","補佐人申請書","https://www.toroui.metro.tokyo.lg.jp/documents/d/toroui/futou-hosa","2345f51e02a6c25881c6529393a6035d03b0d6255792721e68a423be3ff10260",51067,1,270,45,168,0,0,183090,11540,true,"reference-only; no full text or geometry distributed"
```

## 追加観測：東京都水道局（2026-12-30 00:15巡回）

[公式の指定給水装置工事事業者申請書類一覧](https://www.waterworks.metro.tokyo.lg.jp/jigyosha/koji/yoshiki/shitei)から記入例を除いた新規・更新・変更・廃休止・技術者届出・再交付・修繕対応登録関係の9 PDF（32頁）を観測した。既存22件と今回の9件のSHA256に重複なし。文字層13,658文字（改行等を除くrawdict文字）、2,726 spans、描画辞書2,901項目、U+FFFD 0。修繕対応登録内容変更の画像ブロック228件は抽出構造から除外した。文字層のrawdict type=0・ページ境界・描画辞書を正規化し、Ironmate TOON 6,503,103 B→zlib level 9で465,003 B。9/9の構造とTOONバイトの完全復元を確認した。原PDFは1,390,467 B。圧縮率は抽出構造の値であり、元PDFや画面の完全再現、OCR精度を意味しない。

[東京都水道局サイトポリシー](https://www.waterworks.metro.tokyo.lg.jp/policy)で包括的な再配布許諾は確認できないため、出典・ハッシュ・計測値のみの参照登録とする。原PDF・画像・フォント・抽出全文・座標は公開しない。提出用テンプレート化はしない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T00:20:32+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.waterworks.metro.tokyo.lg.jp/jigyosha/koji/yoshiki/shitei"
reuse_policy: "https://www.waterworks.metro.tokyo.lg.jp/policy"
forms[9]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "water-shinki-02","指定新規申請様式","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106023022033-shinki-02","a600a3aa6c13388bbe0f01f2fc1c9d801d499ba5f3a56bf4175a68d91880d7e1",161201,6,1670,367,390,0,0,825060,61606,true,"reference-only; no full text or geometry distributed"
  "water-koushin-02","指定更新申請等様式","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106023022033-koushin-02","18720bc28eae17842974fb4f639a6ca4042ec674976ba8135138979097ac7a1f",557433,10,4983,725,887,0,0,2096699,155933,true,"reference-only; no full text or geometry distributed"
  "water-sonota-02","指定事項の変更","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106023022033-sonota-02","31ad223f0acf42b86658c5b50800fbbc5c3dd223139c4434ded8254dcbf7829a",152171,4,1244,428,238,0,0,709303,50222,true,"reference-only; no full text or geometry distributed"
  "water-sonota-03","指定の廃止・休止・再開","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106023022033-sonota-03","4ff3ebfe568f6f374d30c9f72955ecc4f4ee48fbd952937d138832ad233e2b3b",120018,2,731,253,189,0,0,424002,28752,true,"reference-only; no full text or geometry distributed"
  "water-sonota-04","主任技術者の選任・解任","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106023022033-sonota-04","dc64592508ee7232530ae1d3d761cabe38a170946d290f508b8837d34f91340e",111958,2,790,219,158,0,0,404405,30355,true,"reference-only; no full text or geometry distributed"
  "water-sonota-05","事業者証の再交付","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106023022033-sonota-05","37187ae0850f1f7d8abd19562b2fd0a2d7ffebc608356a36ea9f811d45bd864d",125390,2,1028,229,209,0,0,499339,38901,true,"reference-only; no full text or geometry distributed"
  "water-sonota-06","修繕対応登録","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106023022033-sonota-06","190e2a31d1e8995561c0f090f41efcde19e537c7d8b8b27127d17e1a38f0ec3f",75957,4,2276,344,622,0,0,1101700,71224,true,"reference-only; no full text or geometry distributed"
  "water-sonota-07","修繕対応登録内容変更","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106023022033-sonota-07","80e7ab971622293fda3ec6f4a0374f25493ebb164606f68ed4530b5905358359",58623,1,683,108,187,228,0,334308,20559,true,"reference-only; no full text or geometry distributed"
  "water-sonota-08","修繕対応登録辞退","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106023022033-sonota-08","ae949be69710d5d0f17a557b1779ab78bd9c91a53571aa38fdb3c3e7f3931ba5",27716,1,253,53,21,0,0,108287,7451,true,"reference-only; no full text or geometry distributed"
```

## 追加観測：東京都保健医療局（2026-12-30 01:15巡回）

栄養士・調理師免許の新規・訂正書換え・再交付の記入例を除いた公式申請様式6件（6頁）。公式ページ1（参照識別子: `https://www.hokeniryo.metro.tokyo.lg.jp/kenkou/kenko_zukuri/ei_syo/menkyo/eiyou_shin`）・公式ページ2（参照識別子: `https://www.hokeniryo.metro.tokyo.lg.jp/kenkou/kenko_zukuri/ei_syo/menkyo/a040203020240902231424372`）・公式ページ3（参照識別子: `https://www.hokeniryo.metro.tokyo.lg.jp/anzen/shikaku/csh_menkyo/chori_seika/shinsei/chori/menkyo`）・公式ページ4（参照識別子: `https://www.hokeniryo.metro.tokyo.lg.jp/anzen/shikaku/csh_menkyo/chori_seika/shinsei/chori/meibo`）・公式ページ5（参照識別子: `https://www.hokeniryo.metro.tokyo.lg.jp/anzen/shikaku/csh_menkyo/chori_seika/shinsei/chori/saikofu`）。既存31件と新規6件の原本SHA256に重複なし。文字層4,935文字（rawdict文字）、387 spans、描画辞書503項目、画像ブロック0、U+FFFD 0。2026年10月改定版として掲載された様式を選択した。

ページ境界、rawdict type=0、描画辞書の正規化から固定版Ironmate TOON 1,783,951 B→zlib level 9で143,755 B。6/6構造・TOONバイト完全復元、元PDF合計578,145 B。OCRや画面の一致率、元PDFの圧縮率とは区別する。

東京都保健医療局サイトポリシー（参照識別子: `https://www.hokeniryo.metro.tokyo.lg.jp/policy`）に一般的な再配布の許可は確認できないため、参照リンク・原本ハッシュ・計測値のみ公開。原PDF・フォント・文字座標の全量・入力値を配布しない。提出用の編集テンプレートには追加しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T01:17:52+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.hokeniryo.metro.tokyo.lg.jp/kenkou/kenko_zukuri/ei_syo/menkyo/eiyou_shin"
reuse_policy: "https://www.hokeniryo.metro.tokyo.lg.jp/policy"
forms[6]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "health-202610-nutritionist-new-pdf-1","栄養士免許申請書","https://www.hokeniryo.metro.tokyo.lg.jp/documents/d/hokeniryo/202610-nutritionist-new-pdf-1","27d71b78fb44977f18988a8df39c3f3558779d6749c3a3fd1421811a7770fd75",83708,1,941,52,99,0,0,313404,22940,true,"reference-only; no full text or geometry distributed"
  "health-202610-nutritionist-reissue-pdf-1","栄養士免許証再交付申請書","https://www.hokeniryo.metro.tokyo.lg.jp/documents/d/hokeniryo/202610-nutritionist-reissue-pdf-1","cbb711c05c628c6146a4b2328351f5d217035c5eb5a7e0c8cc42bd5a62a7e04d",56475,1,492,44,99,0,0,201446,15014,true,"reference-only; no full text or geometry distributed"
  "health-202610-nutritionist-rewriting-pdf-1","栄養士名簿訂正・免許証書換交付申請書","https://www.hokeniryo.metro.tokyo.lg.jp/documents/d/hokeniryo/202610-nutritionist-rewriting-pdf-1","f0f35fea65e5f36984d17b4a5e8f3ea5e74eff3d5ff9c17aed546530fca79d38",73813,1,672,55,186,0,0,299109,19785,true,"reference-only; no full text or geometry distributed"
  "health-01r81001chourimenkyo","調理師免許申請書","https://www.hokeniryo.metro.tokyo.lg.jp/documents/d/hokeniryo/01r81001chourimenkyo","a95dbd26eb59c0643e4ea582a521018e3b775fa8ac7a0a8454d346b7d858f67d",156913,1,1089,78,55,0,0,405463,34697,true,"reference-only; no full text or geometry distributed"
  "health-02r81001chouriteisei","調理師名簿訂正・免許証書換え交付申請書","https://www.hokeniryo.metro.tokyo.lg.jp/documents/d/hokeniryo/02r81001chouriteisei","c1ddb2ae1c8d4152a6d28f4a3f00de20166041bd955465e0cf891867a80d888b",109506,1,1021,88,38,0,0,327917,30252,true,"reference-only; no full text or geometry distributed"
  "health-03r81001chourisaikoufu","調理師免許証再交付申請書","https://www.hokeniryo.metro.tokyo.lg.jp/documents/d/hokeniryo/03r81001chourisaikoufu","eb273870d48daa2d687cfe3b65b4f461b2cd0a6c660382c96ac2f6820ce0b4df",97730,1,720,70,26,0,0,236612,21067,true,"reference-only; no full text or geometry distributed"
```

## 追加観測：東京都主税局（2026-12-30 02:15巡回）

納税・固定資産証明、委任状、使者差向書、送付先変更届の公式PDF8件（13頁）。[公式ページ1](https://www.tax.metro.tokyo.lg.jp/scene/certification/tax_payment/shinsei)・[公式ページ2](https://www.tax.metro.tokyo.lg.jp/application/yuusou)・[公式ページ3](https://www.tax.metro.tokyo.lg.jp/application/kakusyuyoshiki/shomei)。既存37件と新規8件の原本SHA256に重複なし。13頁には郵送申請のチェックリストと文字層のない頁も含むため、13種類の申請様式とは数えない。文字層10,489文字（rawdict文字）、1,303 spans、描画辞書825項目、U+FFFD 0。郵送用の画像ブロック19件を抽出構造から除外。

ページ境界、rawdict type=0、描画辞書の正規化から固定版Ironmate TOON 3,804,188 B→zlib level 9で305,632 B。8/8構造とTOONバイト完全復元。原PDF合計1,727,518 B。圧縮率は抽出構造の値で、OCR精度・描画一致・元PDFの完全再現ではない。

[東京都主税局サイトポリシー](https://www.tax.metro.tokyo.lg.jp/policy)に包括的な再配布許諾を確認できないため参照リンク・原本SHA256・計測値のみを公開。元PDF、フォント、全文座標、入力値は配布せず、提出用の編集テンプレートにはしない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T02:13:08+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.tax.metro.tokyo.lg.jp/scene/certification/tax_payment/shinsei"
reuse_policy: "https://www.tax.metro.tokyo.lg.jp/policy"
forms[8]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "tax-02-a","納税（課税）証明申請書（窓口）","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/02-a","628839cfb1f3143005d57720cd2f927f2b61148fc1fbc289fc692fea8aa10684",200685,2,1262,177,72,0,0,454362,35471,true,"reference-only; no full text or geometry distributed"
  "tax-01_02-a-2_01_0105","納税証明申請書（郵送センター）","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/01_02-a-2_01_0105","9173f31e12e01701176a448a208d0b21e2a0bcc2b9989df592b8b146f11131bc",403667,2,2286,245,116,19,0,776201,66172,true,"reference-only; no full text or geometry distributed"
  "tax-70","滞納処分を受けたことのないことの証明申請書","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/70","21430acc355773a9d802c90a231f37f88e71ea61fced9219fdc200d6d7ce32f0",107375,1,682,52,249,0,0,326521,21972,true,"reference-only; no full text or geometry distributed"
  "tax-01-e","固定資産（証明・閲覧）申請書","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/01-e","7eb05d9b5defb39da2485c70d74534dfcbd0e35647b131995c2d6c231528a2e9",330288,1,2462,505,248,0,0,1055764,80303,true,"reference-only; no full text or geometry distributed"
  "tax-02-b1","納税証明関係委任状","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/02-b1","f7a0a5ba34c68d95b25f4f70fe2c41a804c30574108c7e5a1d4275d46c32fad1",89188,1,578,45,80,0,0,207046,17538,true,"reference-only; no full text or geometry distributed"
  "tax-01-d2","固定資産関係委任状","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/01-d2","7fd122462e9d0b13db91afdd2a1427579f677946a52e61a7773b7b75220c20f7",108337,4,2374,213,29,0,0,721290,61078,true,"reference-only; no full text or geometry distributed"
  "tax-01-d3-b","使者差向書","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/01-d3-b","8f46f0983d6372b1c408537b9e75773366bba9042a94a6e2b215a657885c6d24",394250,1,457,25,2,0,0,127276,10306,true,"reference-only; no full text or geometry distributed"
  "tax-08-a","固定資産税・都市計画税納税通知書送付先変更届","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/08-a","01c414143361058a273d835bf1cb13d95d79ec9c1b9024c1341cafadb8128898",93728,1,388,41,29,0,0,135728,12792,true,"reference-only; no full text or geometry distributed"
```

## 追加観測：東京都環境局・自然公園事業（2026-12-30 03:15巡回）

[東京都環境局公式サイト・自然公園事業の手続き](https://www.kankyo1.metro.tokyo.lg.jp/naturepark/tetuduki/koenjigyo.html)に掲載された執行・変更・承継申請、変更・休止・失効届、施設利用者数報告の未記入PDF8件（15頁）。国立・国定公園事業の様式として掲載されており、都知事権限の申請書だけを数えたものではない。既存45件と新規8件の原本SHA256・URLに重複なし。文字層9,904文字（rawdict文字）、836 spans、描画辞書618項目、画像ブロック0、U+FFFD 0。PDFフォームウィジェット0。頁数は様式数ではない。

ページ境界、rawdict type=0、描画辞書の正規化から固定版Ironmate TOON 3,224,311 B→zlib level 9で248,540 B。8/8構造とTOONバイト完全復元。原PDF合計621,064 B。圧縮率は抽出構造の値で、OCR精度・描画一致・元PDFの完全再現ではない。

[東京都環境局公式サイト・サイトポリシー](https://www.kankyo1.metro.tokyo.lg.jp/about/aboutweb/policy.html)では包括的な再配布許諾を確認できないため参照リンク・原本SHA256・計測値のみ公開。元PDF、フォント、全文座標、入力値を配布せず、提出用の編集テンプレートにはしない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T03:16:38+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.kankyo1.metro.tokyo.lg.jp/naturepark/tetuduki/koenjigyo.html"
reuse_policy: "https://www.kankyo1.metro.tokyo.lg.jp/about/aboutweb/policy.html"
forms[8]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "naturepark-01","国立公園事業執行同意（認可）申請書","https://www.kankyo1.metro.tokyo.lg.jp/naturepark/tetuduki/koenjigyo.files/01.pdf","c769e21bb8730499ccb3d2bdca06b7d189f4865bc5ab6392cad972fa05ac12cd",95966,2,2128,110,50,0,0,597506,46235,true,"reference-only; no full text or geometry distributed"
  "naturepark-02","国立公園事業の内容の変更の同意（認可）申請書","https://www.kankyo1.metro.tokyo.lg.jp/naturepark/tetuduki/koenjigyo.files/02.pdf","ffacd436929f8539f1b89660e97781f19d78216d11946926168119b1055a65b2",121521,2,1413,127,161,0,0,506245,40582,true,"reference-only; no full text or geometry distributed"
  "naturepark-03","国立公園事業の内容の軽微な変更届","https://www.kankyo1.metro.tokyo.lg.jp/naturepark/tetuduki/koenjigyo.files/03.pdf","a0ed40ae4b88583ec82cd1ba2745070e273bdf6bb0f0340c3e638d18333a5130",67903,2,1124,143,82,0,0,405294,30807,true,"reference-only; no full text or geometry distributed"
  "naturepark-04","事業施設利用者数報告書","https://www.kankyo1.metro.tokyo.lg.jp/naturepark/tetuduki/koenjigyo.files/04.pdf","f857f04ecf8e7ae8e4da680ea76e52a4b067a356cc1b213e1db83d24d83b6b30",64697,3,1246,201,199,0,0,536345,36932,true,"reference-only; no full text or geometry distributed"
  "naturepark-06","法人の合併（分割）による国立公園事業の承継同意（承認）申請書","https://www.kankyo1.metro.tokyo.lg.jp/naturepark/tetuduki/koenjigyo.files/06.pdf","2afa8ade9c2b8f44bff51c51819d7c618b841a76906139b23235d1c11febc321",69699,2,1138,69,32,0,0,330986,26844,true,"reference-only; no full text or geometry distributed"
  "naturepark-07","相続による国立公園事業の承継申請書","https://www.kankyo1.metro.tokyo.lg.jp/naturepark/tetuduki/koenjigyo.files/07.pdf","f394148b5ca00a9862dd22f6e7daae8bcdc68b029ad462b687fdffa9eb81ef35",65725,1,1012,68,28,0,0,296650,22648,true,"reference-only; no full text or geometry distributed"
  "naturepark-08","国立公園事業の休止（廃止）届","https://www.kankyo1.metro.tokyo.lg.jp/naturepark/tetuduki/koenjigyo.files/08.pdf","771b4b0f8fdd76bf28d424ca8bdb6a305aaa729b8d8c00d711362acc63f9c9ad",70448,2,1041,67,37,0,0,312231,25322,true,"reference-only; no full text or geometry distributed"
  "naturepark-10","国立公園事業の執行同意（認可）失効届","https://www.kankyo1.metro.tokyo.lg.jp/naturepark/tetuduki/koenjigyo.files/10.pdf","de0f214938c37bb0f417ae1aec8605bb52bb930735dff171d66582353c1e7528",65105,1,802,51,29,0,0,239054,19170,true,"reference-only; no full text or geometry distributed"
```

## 追加観測：東京都港湾局・建設局の都立公園関連様式（2026-12-30 04:15巡回）

[海上公園内の占用](https://www.kouwan.metro.tokyo.lg.jp/application/download/i)、[お台場海浜公園水域の船舶乗入れ](https://www.kouwan.metro.tokyo.lg.jp/application/download/kaijoukuen_shisetsu_setti_download)、[東部公園緑地事務所・都立公園の申請](https://www.kensetsu.metro.tokyo.lg.jp/jimusho/toubuk/yousiki)から、未記入の申請・同意・紛失届・試行版誓約書のPDF7件（9頁）を取得した。既存53件と原本SHA256・URLの重複なし。Word形式の3件と取得不可の2件、記入例は除外した。

文字層6,238文字（rawdict文字）、523 spans、描画辞書4項目。画像ブロック1,743個は海上公園の旧様式2件に集中し、枠線を含む可能性があるため、文字・ベクトルだけで全様式を再描画できたとは扱わない。重複画像の種類数ではない。U+FFFDとPDFフォームウィジェットはいずれも0。

原本合計2,684,484 B、抽出構造TOON 1,782,088 B→zlib level 9で171,005 B。7/7構造とTOONバイト完全復元。OCR精度・画像を含む原PDF再現・提出可否の検証ではない。

[港湾局サイトポリシー](https://www.kouwan.metro.tokyo.lg.jp/policy)と[建設局サイトポリシー](https://www.kensetsu.metro.tokyo.lg.jp/policy)では個別様式の包括的な再配布許諾を確認できないため、出典・原本SHA256・実測値のみ公開。元PDF、フォント、全文座標、画像、入力値を配布しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T04:21:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.kouwan.metro.tokyo.lg.jp/application/download/i"
reuse_policy: "https://www.kouwan.metro.tokyo.lg.jp/policy"
forms[7]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "publicpark-i071","海上公園占用許可申請書","https://www.kouwan.metro.tokyo.lg.jp/business/download/i/pdf/i071.pdf","4952731eb27151433830b00dd64e5bf9c2a80615037bcf25823586ce910399ec",774441,1,361,72,0,911,0,121440,9622,true,"reference-only; no full text or geometry distributed"
  "publicpark-i081","海上公園占用許可の変更申請書","https://www.kouwan.metro.tokyo.lg.jp/business/download/i/pdf/i081.pdf","1705f722f3cc5ceb19203473051af24d87b4157279ba856ef059192eb4c01619",720070,1,242,59,0,832,0,78653,5844,true,"reference-only; no full text or geometry distributed"
  "publicpark-5733_kaijoukouen_sisetsu_setti_shinseisyo-1_2610","お台場海浜公園水域の船舶乗入れ申請書","https://www.kouwan.metro.tokyo.lg.jp/documents/d/kouwan/5733_kaijoukouen_sisetsu_setti_shinseisyo-1_2610","1dd13d48c7b6d6146c3d59a7b7927ed2b2db6bf628684dc90db454a736e30c70",272817,1,443,50,1,0,0,139126,12890,true,"reference-only; no full text or geometry distributed"
  "publicpark-5728_kaijoukouen_sisetsu_setti_douisyo-1_2610","お台場海浜公園水域の船舶乗入れ同意書","https://www.kouwan.metro.tokyo.lg.jp/documents/d/kouwan/5728_kaijoukouen_sisetsu_setti_douisyo-1_2610","f60789258d0b8eda6fd96aee7e5cb909a7c09da510ce64e1851bd8731a554b4f",412049,1,809,35,2,0,0,217795,21032,true,"reference-only; no full text or geometry distributed"
  "publicpark-5729_kaijoukouen_sisetsu_setti_hatahunshitsu_2610","水域立入証紛失届","https://www.kouwan.metro.tokyo.lg.jp/documents/d/kouwan/5729_kaijoukouen_sisetsu_setti_hatahunshitsu_2610","ba8cad5752c4c841fe2889136a9faf73af8f47bb12a76fe8fe317fd42fcbcd99",265690,1,339,46,1,0,0,112767,9309,true,"reference-only; no full text or geometry distributed"
  "publicpark-000070328-pdf","代々木公園イベント広場・ケヤキ並木誓約書（試行版）","https://www.kensetsu.metro.tokyo.lg.jp/documents/d/kensetsu/000070328-pdf","f6d8ac60034b7307bd60b9c3014fee5098c2b82964f542e0f71f3399dc5f89d0",116721,2,1865,120,0,0,0,514834,51846,true,"reference-only; no full text or geometry distributed"
  "publicpark-000070329-pdf","代々木公園野外ステージ使用誓約書（試行版）","https://www.kensetsu.metro.tokyo.lg.jp/documents/d/kensetsu/000070329-pdf","475ed53d9f0197a12cb2b1655cd63b179620d2fa1365138df4bec5d135096aff",122696,2,2179,141,0,0,0,597473,60462,true,"reference-only; no full text or geometry distributed"
```

## 追加観測：東京都会計管理局・水道局の支払金口座登録（2026-12-30 05:15巡回）

[東京都会計管理局・東京都から支払を受ける皆様へ](https://www.kaikeikanri.metro.tokyo.lg.jp/noufu-uketori/keiyaku) と [東京都水道局・支払金振込口座の登録について](https://www.waterworks.metro.tokyo.lg.jp/jigyosha/keyaku/koza/) に掲載された口座登録・変更・廃止・振替、工事・物品・その他用の未記入PDF7件（7頁）。記入例、押印例、実際の口座情報・入力値は対象外。既存60件と原本SHA256・URLの重複なし。会計管理局の新規・変更・廃止は題名が近いが配布元の異なる原本として区別。

文字層5,078文字（rawdict文字）、766 spans、描画辞書514項目、画像ブロック0、U+FFFD 0、PDFフォームウィジェット0。原本合計1,029,849 B、ページ境界・rawdict type=0・描画辞書の正規化による固定版Ironmate TOON 5,040,613 B→zlib level 9で356,115 B、7/7構造とTOONバイト完全復元。圧縮率は抽出構造の値で、OCR精度、表示再現率、原PDFの完全復元や提出可否を意味しない。

[会計管理局サイトポリシー](https://www.kaikeikanri.metro.tokyo.lg.jp/policy) と [水道局サイトポリシー](https://www.waterworks.metro.tokyo.lg.jp/policy) では個別様式の包括的な再配布許諾を確認できないため参照登録とする。元PDF、全文・座標、フォント、画像、入力値は公開せず、公式提出用の編集テンプレートにはしない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T05:17:15+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.kaikeikanri.metro.tokyo.lg.jp/noufu-uketori/keiyaku"
reuse_policy: "https://www.kaikeikanri.metro.tokyo.lg.jp/policy"
forms[7]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "payment-1-1","支払金口座情報登録依頼書（新規）","https://www.kaikeikanri.metro.tokyo.lg.jp/documents/d/kaikeikanri/1-1","8c87a92d703b718b412f9f653222f6ca96e1599b4471e3f73d0bc03fb7f1bf04",189487,1,955,103,35,0,0,1348953,92370,true,"reference-only; no full text or geometry distributed"
  "payment-1-3","支払金口座振替依頼書（新規1口座用）","https://www.kaikeikanri.metro.tokyo.lg.jp/documents/d/kaikeikanri/1-3","3be46af2d712e2b007cc624d61b854b7798a20e68e1b8bb5551e113e5206bf17",93626,1,460,47,8,0,0,157002,14982,true,"reference-only; no full text or geometry distributed"
  "payment-1-5","支払金口座情報登録依頼書（変更）","https://www.kaikeikanri.metro.tokyo.lg.jp/documents/d/kaikeikanri/1-5","7a7fa313fb245393bbd0fbb56b2f140b45ce76b9c5dd6923b9e524683036d3fc",185553,1,954,104,33,0,0,1308103,88857,true,"reference-only; no full text or geometry distributed"
  "payment-1-7","支払金口座情報登録依頼書（廃止）","https://www.kaikeikanri.metro.tokyo.lg.jp/documents/d/kaikeikanri/1-7","d2bba7656af11dc57c7a7797ee97308f6e894114c940cd5b931cc6037278aa1d",185539,1,954,104,33,0,0,1308164,88899,true,"reference-only; no full text or geometry distributed"
  "payment-106022008-01","水道局支払金振込口座登録申請書（工事用）","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106022008-01","e294e9babec7522eccdcb1f5092cc0318e50717f5408a013b3890d1692d3cf88",126651,1,631,156,174,0,0,351234,26374,true,"reference-only; no full text or geometry distributed"
  "payment-106022008-03","水道局支払金振込口座登録申請書（物品用）","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106022008-03","88f53cf415e8dbe6079d6385f51938596fe3fdf513b3b8ab65165dbd28cf3158",125908,1,572,129,116,0,0,287885,22687,true,"reference-only; no full text or geometry distributed"
  "payment-106022008-other-pdf","水道局支払金振込口座登録申請書（その他用）","https://www.waterworks.metro.tokyo.lg.jp/documents/d/waterworks/106022008-other-pdf","bc109ecd30d32fd4c6b5b567064a132eee84acaa44e68ba95f73818ba3193366",123085,1,552,123,115,0,0,279272,21946,true,"reference-only; no full text or geometry distributed"
```

## 追加観測：東京都住宅政策本部・宅地建物取引業の申請様式（2026-12-30 06:15巡回）

[東京都住宅政策本部・宅地建物取引業免許申請の手引](https://www.juutakuseisaku.metro.tokyo.lg.jp/application/491menkyo00) と [業務を行う場所の届出](https://www.juutakuseisaku.metro.tokyo.lg.jp/application/820-04-0sinseiyousiki) の未記入PDF4件（添付書類を含む33頁）。既存67件と原本SHA256・URL重複なし。免許証書換え交付申請書と別配布の届出書はリンク先取得不能（HTTP 404）のため集計外。記入例・顔写真等の実入力、提出代行は対象外。

文字層18,800文字（rawdict文字）、8,102 spans、描画辞書22,513項目、画像ブロック202、U+FFFD 0、PDFフォームウィジェット0。原本合計1,548,556 B、ページ境界・rawdict type=0・描画辞書を固定版Ironmate TOONで正規化し、21,615,080 B→zlib level 9で1,041,084 B、4/4構造とTOONバイト完全復元。圧縮率は抽出構造のみ、OCR精度・表示再現率・原PDFの完全復元・提出可否を意味しない。

[東京都住宅政策本部サイトポリシー](https://www.juutakuseisaku.metro.tokyo.lg.jp/policy) は再配布を包括的に許諾していないため参照登録とする。元PDF、全文・座標、フォント、画像、入力値は公開せず、公式提出用の編集テンプレートにはしない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T06:18:11+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.juutakuseisaku.metro.tokyo.lg.jp/application/491menkyo00"
reuse_policy: "https://www.juutakuseisaku.metro.tokyo.lg.jp/policy"
forms[4]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "housing-license-01","宅地建物取引業免許申請書（様式第1号）","https://www.juutakuseisaku.metro.tokyo.lg.jp/documents/d/juutakuseisaku/takken_youshiki_01a_2025-1-","ad47eb7c918e81055ae8807fcbe76e7becb89604012b12ac74661d7105d5dd94",899324,19,11716,5927,15368,0,0,14699578,678302,true,"reference-only; no full text or geometry distributed"
  "housing-license-02","宅地建物取引業変更届出書（様式第3号の4）","https://www.juutakuseisaku.metro.tokyo.lg.jp/documents/d/juutakuseisaku/takken_youshiki_02a_2025-1-","5e0863ca364ef644905e93dce3dd71717fc10c0a8e9eb965ac2ec3ef7eb77a05",483696,12,5906,1964,6621,0,0,6224233,316782,true,"reference-only; no full text or geometry distributed"
  "housing-license-04","宅地建物取引業廃業等届出書（様式第3号の5）","https://www.juutakuseisaku.metro.tokyo.lg.jp/documents/d/juutakuseisaku/takken_youshiki_03a_2025","910a6840107fd2cdf3394e9b2bfbd94415cebde06ddfc631269202bf674f963f",92229,1,511,88,197,202,0,281390,19268,true,"reference-only; no full text or geometry distributed"
  "housing-place-1","宅地建物取引業法第50条第2項の届出書（様式第12号）","https://www.juutakuseisaku.metro.tokyo.lg.jp/documents/d/juutakuseisaku/820-04-1?2022=","c5bc57461697443523508460da7ddff90b0e534aba02418d855518d527d8f187",73307,1,667,123,327,0,0,409879,26732,true,"reference-only; no full text or geometry distributed"
```

## 追加観測：東京都福祉局・医療費助成と介護給付費の申請様式（2026-12-30 07:15巡回）

東京都福祉局の自立支援医療（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/shougai/nichijo/tsuuin/iryouhijyosei`）、医療費支給申請（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/seikatsu/josei/tukaikata/s_maruto8287`）、介護給付費支給申請（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/seikatsu/josei/tukaikata/s_kaigo`） 等の未記入様式4 PDFを観測。既存71件とURL・原本SHA256重複なし。各PDFの第1頁のみを検証範囲とし、裏面の記載例・説明頁は除外した。A4別版2 PDFは画像のみのため文字層構造の集計対象外（A3版と同一手続の別レイアウト）。

第1頁4頁の文字層1,618文字、281 spans、描画辞書8,186、画像ブロック8（除外）、U+FFFD 0。原PDF合計12,911,931 B、対象頁の抽出構造TOON 33,562,059 B → zlib level 9 3,813,671 B、4/4で構造とTOONバイト完全復元。A3の2様式は文字層がそれぞれ118文字・27文字に限られ、画像ブロックも各4個あるため文字層から全項目を復元できない。画像に依存する帳票は文字・枠の表示再現を保証しない。OCR精度、原PDF復元、提出可否の測定ではない。

東京都福祉局サイトポリシー（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/policy`） の再配布条件に従い、出典・原本ハッシュ・観測値のみ記録。PDF、全文・座標、画像、フォント、記入例や個人情報を公開しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T07:15:52+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.fukushi.metro.tokyo.lg.jp/shougai/nichijo/tsuuin/iryouhijyosei"
reuse_policy: "https://www.fukushi.metro.tokyo.lg.jp/policy"
forms[4]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "welfare-tsuuin","自立支援医療費支給申請書兼口座振替依頼書","https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/youshiki-93","f346287885ecb081d26b42109e1855910abe8a35f54a52d7d26008cd813204c4",320231,1,988,148,362,0,0,537160,40089,true,"reference-only; first blank page only; no full text or geometry distributed"
  "welfare-maruto-a3","医療費支給申請書兼口座振替依頼書（38・82・87用・A3）","https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/r7_388287a3","3bf13432010128be7963d1c7033292082186f4cf614bef537eacb76afad41043",6846769,1,118,18,4794,4,0,19020838,2159029,true,"reference-only; first blank page only; no full text or geometry distributed"
  "welfare-kaigo-a3","介護給付費支給申請書兼口座振替依頼書（A3）","https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/r7_kaigoa3","db05d41bc256a9ad4fa9d2e87ac2d107cfa5f874ad30e3f11ab3807dbdc979cd",5646379,1,27,6,2925,4,0,13478455,1577578,true,"reference-only; first blank page only; no full text or geometry distributed"
  "welfare-ninko","医療費助成申請書","https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/ninko_shinseisho","fcf7ca63651114846e0150f5a88be9a900a1c1d1f8f57aa5a28ad5331cb5b42f",98552,1,485,109,105,0,0,525606,36975,true,"reference-only; first blank page only; no full text or geometry distributed"
```

## 2026-12-30 08:15 JST 産業労働局・旅行業関連の追加（7 PDF）

- 公式の[旅行業登録手続案内](https://www.sangyo-rodo.metro.tokyo.lg.jp/application/tourism/ryokotsuyaku/ryokotouroku)から、記入例とは別の未記入の廃止・公告・証明・供託・納付・取戻し・取引額報告用帳票を選定。手続案内と直接PDFの出典URLは区分した。
- [サイトポリシー](https://www.sangyo-rodo.metro.tokyo.lg.jp/policy)では無断転載・転用に制限があるため、参照・測定値のみ公開する。原PDF、全文、座標・図形の構造データ、フォント、記入済み個人情報は配布しない。
- 原本計 589,195 B、7 頁、文字 4,990、スパン 629、描画辞書 1,466、除外画像ブロック 0、置換文字 0、AcroForm widget 0。文字層・文字座標・枠等の描画辞書を抽出した構造TOON 2,335,959 B → zlib9 163,309 B、7件全てTOONバイト列と解析済み構造の往復一致。OCR精度、原PDF再生成や画面の完全一致を表すものではない。
- 既登録75件とURL・SHA256の重複なし。累計82件（参照・観測数であり、全てをPDF工房で編集可能とするものではない）。申請・届出は公式案内で確認する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T08:13:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.sangyo-rodo.metro.tokyo.lg.jp/application/tourism/ryokotsuyaku/ryokotouroku"
reuse_policy: "https://www.sangyo-rodo.metro.tokyo.lg.jp/policy"
forms[7]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "travel-closure","事業廃止等届出書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/bea1708e9a83809cb979b37d3dba5412","3da163d4b4776be313c3b8cb8763f1dd16d035bf8d9a4ba05b1a0184f9b2d70a",119918,1,996,103,199,0,0,406245,30371,true,"reference-only; no full text or geometry distributed"
  "travel-announcement","公告済届出書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/22291666c6a0b838f9dee65ffe57a1c9_1","3969ca891121df6c5c5d29011f84828513468b803f438c5fb9791152d4aab54c",70497,1,734,32,52,0,0,220796,19221,true,"reference-only; no full text or geometry distributed"
  "travel-certificate","証明書交付申請書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/9780fa0ab64c748de04b84a03ef8968a","8c49d1b8855395e3177960bd8182732dba1db34d7f559f229456eb3a00add816",112876,1,1159,100,533,0,0,618030,39880,true,"reference-only; no full text or geometry distributed"
  "travel-deposit","旅行業者営業保証金供託済届出書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/49776aeae29f68dc4a1c705e0d05160c","6d3583d66da565f366ee8110f202730418c23e67df54bf41057c4169d2d6fcf0",39600,1,254,44,4,0,0,92412,7995,true,"reference-only; no full text or geometry distributed"
  "travel-payment","弁済業務保証金分担金納付済届出書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/ff510247d89de04f34c678fcff111d50","baa298472d4646300255ff9d0249930eae4b5fb95e888fdfac14fdc5bcb95dbd",36479,1,251,36,8,0,0,88253,7422,true,"reference-only; no full text or geometry distributed"
  "travel-refund","営業保証金の取戻しに係る証明書交付申請書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/koufushinsei","6371e944c59ee2502e78d8cf28017453aaf5b97aecaddb94b486027af50842cc",91054,1,806,173,414,0,0,504817,32089,true,"reference-only; no full text or geometry distributed"
  "travel-trade-report","取引額報告書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/f5de8f17e3582dfaf3359164189f539a","197591c3c5c12b0527667087aa6ab6ff9e376260d8a6fb065907c7990b22329d",118771,1,790,141,256,0,0,405406,26331,true,"reference-only; no full text or geometry distributed"
```

## 2026-12-30 09:15 JST 産業労働局・家畜商免許関連の追加（8 PDF）

- 公式の[家畜商免許申請手続一覧](https://www.sangyo-rodo.metro.tokyo.lg.jp/application/nourin/kachiku)から、法人・個人の新規、再交付、書換、取消・返納、紛失、証明請求、同意書の未記入原本を選定。法人・個人・再交付・書換の第1頁の説明は対象外、各PDFのフォーム頁のみを抽出。公式手続案内と直接PDF URLを区分する。
- [サイトポリシー](https://www.sangyo-rodo.metro.tokyo.lg.jp/policy)は再配布に制限があるため参照・測定値のみ公開する。原本PDF・全文・座標・描画データ・個人情報・記入済み例は公開しない。
- 8原本は合計 1,505,178 B。対象 26 頁、文字 4,994、スパン 1,139、描画辞書 266、除外画像ブロック 0、置換文字 0、AcroForm widget 0。文字層・座標・描画辞書の抽出構造TOON 2,095,462 B → zlib9 152,141 B、8件全件バイト列・解析構造の往復一致。OCR精度、画面の一致、原本PDF再生成を証明するものではない。
- 既登録82件とURL・SHA256の重複なし。累計90件の原本参照。法人・個人の添付様式等は共通なので、独立した申請手続や固有頁数を90件と数えない。申請手続は公式案内を参照する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T09:15:43+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.sangyo-rodo.metro.tokyo.lg.jp/application/nourin/kachiku"
reuse_policy: "https://www.sangyo-rodo.metro.tokyo.lg.jp/policy"
forms[8]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "livestock-consent","法定代理人同意書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/9000-consentletter-1","3c0aff3ca65bf6deebf9a872d2eb89dec75526edc6e26fdd5caf8705bc525bb4",56162,1,184,45,5,0,0,73053,5209,true,"reference-only; no full text or geometry distributed"
  "livestock-corporate","家畜商免許申請書（法人・添付様式含む）","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/kachikusyou-shinki_pdf-pdf","8842e8d34a7b8275b0ed2960b350509774a85e0d5b1688ddaf2c60cb26e736d4",352086,5,827,254,50,0,0,399253,29212,true,"reference-only; blank form pages 2-6, instructions excluded; no full text or geometry distributed"
  "livestock-individual","家畜商免許申請書（個人・添付様式含む）","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/2025-02-04-172103-001","e9e13283f3d2143f0c04369a91cb7317d047c3d1ee50fe94b132ea32824d2fe3",180746,5,827,254,161,0,0,451963,31138,true,"reference-only; blank form pages 2-6, instructions excluded; no full text or geometry distributed"
  "livestock-reissue","家畜商免許証再交付申請書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/2025-02-04-172429-866","eed4b32e12eb4cd8cad41029082a8c91de43047520eae545cadb31a14bc929bd",203576,2,583,82,0,0,0,191427,12788,true,"reference-only; blank form pages 2-3, instructions excluded; no full text or geometry distributed"
  "livestock-change","家畜商免許証書換交付申請書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/kachikusyou-kakikae_pdf-pdf","23eb8abf82c3c245b710f8b0d450b3ccbde4bfe605fa5bd1993b1c3562cdc5e0",505395,9,1666,358,50,0,0,664917,49132,true,"reference-only; blank form pages 2-10, instructions excluded; no full text or geometry distributed"
  "livestock-closure","家畜商免許取消申請書・返納届","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/8500-withdrawal-1","1c64fe4c7dd83a15b942e68f5ccd4ffb01db4ed56109e5d67c564b9e59b216aa",73534,2,386,64,0,0,0,138169,11034,true,"reference-only; no full text or geometry distributed"
  "livestock-loss","家畜商免許証紛失届","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/8500-lost-1","1539c5bdbc0747d008dbd5502aecc48a6ae9c630b6b60ed5d4e3d3a010f7ca2a",68094,1,304,41,0,0,0,98457,6645,true,"reference-only; no full text or geometry distributed"
  "livestock-certificate","家畜商営業保証金規則第9条証明請求書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/8700-syoumeiseikyuu-1","bb473eafea36cf7e257d849df88cbaaf88b8e847decf1ae85f36b5c77fc87510",65585,1,217,41,0,0,0,78223,6983,true,"reference-only; no full text or geometry distributed"
```

## 2026-12-30 10:15 JST 産業労働局・蜜蜂飼育届等の追加（4 PDF）

- [蜜蜂飼育の申請書類一覧](https://www.sangyo-rodo.metro.tokyo.lg.jp/application/nourin/mitsubachi)から、飼育・変更届、転飼許可申請、土地貸与承諾書、補足の飼育状況調査を選定。飼育届の裏面説明は対象外。別配布の記載例PDFは取得せず、未記入の様式頁を目視確認した。調査書の印刷済み例は記入済み回答と区別する。
- [サイトポリシー](https://www.sangyo-rodo.metro.tokyo.lg.jp/policy)の再利用条件に従い参照・測定値のみ公開する。原PDF・全文・座標・枠・画像・個人情報を配布しない。申請方法は公式案内を参照する。
- 4原本は合計 439,462 B。対象 5 頁、文字 3,358、スパン 315、描画辞書 360、除外画像ブロック 0、置換文字 0、AcroForm widget 0。文字層・座標・描画辞書の抽出構造 TOON 1,206,499 B → zlib9 93,196 B、4/4 バイト列・解析構造の往復一致。原本PDF・OCR・表示再現性の一致を意味しない。
- 既登録90原本とURL・SHA256の重複なし、累計94原本の参照。申請書・添付・調査を別の手続数として数えない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T10:18:22+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.sangyo-rodo.metro.tokyo.lg.jp/application/nourin/mitsubachi"
reuse_policy: "https://www.sangyo-rodo.metro.tokyo.lg.jp/policy"
forms[4]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "bee-notification","蜜蜂飼育届・飼育変更届","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/04-1_-pdf","4950fb5c3ec40b693e5c3b32051ed059759a55fbd7e97328a2543e24c674ba70",102224,1,759,68,144,0,0,301434,22029,true,"reference-only; blank p1; reverse instructions omitted; no full text or geometry distributed"
  "bee-survey","蜜蜂等に関する調査","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/2026-12-21-094838-814","afdea35139fbd8a4f42564bedf5f3d0938f2b4c3332895ac633b952e83f7767e",138298,2,1424,114,8,0,0,429271,35589,true,"reference-only; blank survey form, printed examples not filled responses; no full text or geometry distributed"
  "bee-transfer","蜜蜂転飼許可申請書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/05-1_-pdf","82a6f2f57e78a52e35291ccc01f47f7f53782c9a6789064d2d74b16229c8ba9d",92546,1,844,79,142,0,0,327310,24735,true,"reference-only; blank form; no full text or geometry distributed"
  "bee-land-consent","土地貸与承諾書","https://www.sangyo-rodo.metro.tokyo.lg.jp/documents/d/sangyo-rodo/30-ground-approval-1","2d37c68de37f6e576d188eeaf0582b8bb055aa8c2f3153b802030100d4107c58",106394,1,331,54,66,0,0,148484,10843,true,"reference-only; blank consent form; no full text or geometry distributed"
```

## 2026-12-30 11:15 JST 都市整備局・建設業許可等の追加（7 PDF）

- [東京都都市整備局の建設業許可・申請書類一覧](https://www.toshiseibi.metro.tokyo.lg.jp/kenchiku_kaihatsu/kenchiku_shidou/gyosya_shido/kensetsu/kensetsu_kyoka_tebiki3)から許可申請、営業所一覧（新規・更新）、技術者一覧、変更届第一・第二面、廃業届の未記入PDFを選定。記入例は取得せず、対象全頁を目視した。
- [サイトポリシー](https://www.toshiseibi.metro.tokyo.lg.jp/policy)に基づき再配布許諾が確認できないため出典・ハッシュ・測定値のみ公開する。原PDF・全文・座標・枠・画像・個人情報は配布しない。
- 7原本 858,573 B、対象 8 頁、文字 3,882、スパン 1,212、描画辞書 10,586、除外画像ブロック 0、置換文字 0、AcroForm widget 0。抽出構造 TOON 7,323,104 B → zlib9 346,666 B。7/7 バイト列・解析構造の往復一致。原PDF・OCR・表示再現性の一致とは区別する。
- 既登録94原本とのURL・SHA256重複なし、累計101原本の参照。別紙・複数面を独立手続数とは数えない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T11:22:26+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.toshiseibi.metro.tokyo.lg.jp/kenchiku_kaihatsu/kenchiku_shidou/gyosya_shido/kensetsu/kensetsu_kyoka_tebiki3"
reuse_policy: "https://www.toshiseibi.metro.tokyo.lg.jp/policy"
forms[7]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "construction-license","建設業許可申請書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/r06_01yousiki1-pdf","6b44927480d7afcbca92ce1eab1b9a0958207c4c9cdca066a0645d49214f9a3e",277545,1,880,283,2861,0,0,1899293,83669,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "construction-office-new","営業所一覧表（新規許可等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_kensetsu_pdf_2024_R06_02yousiki1-2-1","ee72161aaf51285d4c68787a96dfae5a79131908e4fd0ca0613b98578e34f875",110751,2,571,238,2240,0,0,1474457,67681,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "construction-office-renew","営業所一覧表（更新）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_kensetsu_pdf_1605_H28_02yousiki1-2-2","e547aa4c278516e63eba6a16bd3a7344c08e93f4e568ba014b7c2091e4086690",26436,1,287,59,19,0,0,119181,11488,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "construction-engineer","営業所技術者等一覧表","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/r6_02yousiki1-4-pdf","4d156255f575503ac77feff85346d0acafa456c323289afc50a10f960581187e",54250,1,95,10,12,0,0,35861,4014,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "construction-change-first","変更届出書（第一面）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_kensetsu_pdf_2024_R06_27yousiki22-2-1","17b370f08541742b5b070715d95e19e2b6b488c7f26914e7e243a8ad74d0ac50",152155,1,760,177,1806,0,0,1257153,60252,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "construction-change-second","変更届出書（第二面）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_kensetsu_pdf_2024_R06_27yousiki22-2-2","f59f1de4b2dc5ffab9f586607c648764c3ce70e3b6619a44a215adab18c63c8b",127384,1,841,344,2988,0,0,2010732,91086,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "construction-closure","廃業届","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_kensetsu_pdf_2024_R06_29yousiki22-4","5ab39b4336da3a0f0c7e5bbde375b7df2d8fb3484ff6767a36560e94a5b04b2e",110052,1,448,101,660,0,0,526427,28476,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
```

## 2026-12-30 12:15 JST 港湾局・水域占用等の追加（8 PDF）

- [東京都港湾局の水域等の許認可事務に関する申請書一覧](https://www.kouwan.metro.tokyo.lg.jp/application/download/g)から、水域占用、土砂採取、水域施設建設・改良、構築物建設、返還、変更、住所・氏名等変更、権利承継の未記入PDFを選定し、全頁を目視した。
- [サイトポリシー](https://www.kouwan.metro.tokyo.lg.jp/policy)による再配布許諾は確認できないため、出典・ハッシュ・測定値のみ公開する。原PDF・全文・座標・枠・画像・個人情報は公開しない。申請方法は公式案内を参照する。
- 8原本 212,371 B、対象 8 頁、文字 5,287、スパン 1,258、描画辞書 1,409、除外画像ブロック 14、置換文字 0、AcroForm widget 0。抽出構造 TOON 2,454,702 B → zlib9 159,447 B。8/8 バイト列・解析構造の往復一致であり、原本PDF・OCR・表示再現性の一致ではない。
- 既登録101原本とのURL・SHA256の重複なし、累計109原本。市場見学様式は別の公式ページで11件を取得確認したが、いずれもPDFではないZIP形式の文書だったため本集計から除外した。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T12:16:45+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.kouwan.metro.tokyo.lg.jp/application/download/g"
reuse_policy: "https://www.kouwan.metro.tokyo.lg.jp/policy"
forms[8]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "harbor-earth","水域（公共空地）内土砂採取許可申請書","https://www.kouwan.metro.tokyo.lg.jp/documents/d/kouwan/5193_g011","d9e34da9bc7c969375546c2e9bfc42511998930611f675594f6ba7612fbc766b",9262,1,666,105,216,0,0,285923,18511,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "harbor-facility","水域施設等建設（改良）許可申請書","https://www.kouwan.metro.tokyo.lg.jp/documents/d/kouwan/5194_g021","9d7df541a76a7932abfe3d713c6ff37abb647a834cba15631467ff995b0edc3c",9033,1,700,105,195,0,0,282094,18211,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "harbor-structure","構築物建設許可申請書","https://www.kouwan.metro.tokyo.lg.jp/documents/d/kouwan/5195_g031","546e60c7aa7ed60002e807d9ae8ab1ae076d2b51d55cd09664d1072cce3e12a5",9117,1,705,109,203,0,0,289021,18526,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "harbor-return","水域占用返還届","https://www.kouwan.metro.tokyo.lg.jp/documents/d/kouwan/5197_g051","260ccbb0761bffcb4c56ec3ca007de1867e1d91edeb7c39dfbdf5747a66d7425",6642,1,1002,332,157,0,0,426490,26342,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "harbor-change-permit","水域占用許可事項変更許可申請書","https://www.kouwan.metro.tokyo.lg.jp/documents/d/kouwan/5198_g061","f1efeb4c320bb8ca67e72a5d97dde6f96c5162c96cd5733632cedeb1200b43f7",4932,1,493,166,66,0,0,214181,13966,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "harbor-address","住所・氏名等変更届","https://www.kouwan.metro.tokyo.lg.jp/documents/d/kouwan/5199_g071","a96ddeeef77b81b166395dedf93e8b034076d11a0f9f9c05374b8cfb8d361113",4180,1,213,59,0,0,0,76559,5603,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "harbor-succession","権利承継届","https://www.kouwan.metro.tokyo.lg.jp/documents/d/kouwan/5200_g081","c02adeec1c69ba542c62ef4191ec58e18eaa8cb341d0ccf53efe777d55125eff",4155,1,211,66,0,0,0,78888,5611,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "harbor-occupancy","水域（公共空地）占用許可申請書","https://www.kouwan.metro.tokyo.lg.jp/documents/d/kouwan/5379_g091","0b6462662320448cdb6820884a24628dfe8a11862949a166dcddb5220a40efb7",165050,1,1297,316,572,14,0,801546,52677,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
```

## 日次精度検証 2026-12-30 12:15 JST

- 12/29の10原本と福祉局4原本の全14 URL・SHA256を再取得照合し、全件同一版。既登録の第1頁だけを対象とした。福祉局の記載例・説明頁は含めない。PyMuPDF rawdict type=0、ページ寸法・描画辞書を全精度保持したIronmate TOON 35,823,755 B → zlib9 4,000,273 B（約89%減）、14/14バイト列・解析構造完全一致。除外画像ブロック8、置換文字0。A3の描画辞書には字形輪郭も含まれるため枠線だけの数ではない。元PDFのバイト列・画像・フォントの再現は別指標。
- 枠線は単純な塗り矩形のみの教育委員会6様式を対象に、原PDFの文字を塗りつぶさず除去（graphics=0、images=0、text=0）、新規ページへ抽出矩形を描画順・色・透明度で復元。PyMuPDFのRGB描画とBTK dark_foreground_overlap（閾値128）の18比較。IoUの範囲は72 dpi 50–100%、144 dpi 99.95765–100%、288 dpi 100%。72 dpiで委任状の細線が一致しない例は再現した。288 dpiの全一致を低解像度、文字・フォント、画像を含むページ全体の一致とはしない。
- OCRは前回と同じ固定版のCPU単字経路（openSingle/loadVision/normalize/rank、英数字readLatin）。14原本の文字層bboxを4倍で切り出し、灰度128未満を255の前景。各群各文字種でrawdict順に異なる文字最大20種（漢字U+3400..9FFF、ひらがな、カタカナ文字のみ・長音符/中点除外、Nd数字、NFKCでASCII英字）。英数字の評価はNFKC、数字はnumber、英字はcode。先頭候補は前回の69種64一致を再現（漢字19/20、ひらがな19/20、カタカナ11/13、数字14/14、英字1/2）。英字の上位5候補は今回単一部品の候補を先頭と重複しない形で追加したため、前回の上位5と完全に同条件とは扱わない。
- 福祉局4原本の文字層bbox群は先頭60/74、上位5で64/74。漢字16/20、ひらがな19/20、カタカナ9/14、数字14/18、英字2/2。別の評価として、文字層が極少のA3版2原本で第1頁の大見出し左側（8字と10字）を目視でラベル化・等幅矩形分割、印刷済み数字2字ずつも目視切出し。候補とラベルを独立に照合し18漢字18/18、4数字3/4、合計21/22。境界の線も含む実画像切出しであり、全頁セグメント・手書き・OCRの一般精度ではない。訓練、GPU、推論サーバーは不使用。
- 精度検証を受けて文字層を優先し、読取値は確認候補として扱う既存方針を維持。特に低dpi薄線、カタカナ・数字の誤読、画像・輪郭文字のみの頁には未確定フラグが必要。原PDF・フォント・モデル・切出し画像・全文字列/座標は配布せず、集計とハッシュだけ登録する。推論時RSS（終了時、ピークではない）を記録した。

```toon
schema: tokyo-pdf-daily-precision-v1
observed_at: "2026-12-30T12:29:13+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
ocr_sha: 68e701e70dee8042fdd3ac5bb34bc07bdd3331f5
btk_sha: 160eeefd8f63b067f8cc8b74457bd06bcb982733
ocr_initialization_ms: 513
ocr_rss_bytes_after: 103845888
structure[14]{id,sha256,pages,characters,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact}:
  "kaiji-governor","3c373ef09a46c38a506c52e549ca5d4f69fb2bb483f9ba7eec043c243097b40e",1,338,24,0,0,115228,10964,true
  "kaiji-other","e0f3736690682ef57ba6117e0cdac3dc33f3cafa6ba9193f0d8fcd2847dcebff",1,329,24,0,0,113115,10712,true
  "kaiji-education","a26e9c2e412c0c7552b9c302efea4d9b3d71f1d81ed2681ea17065e239674163",1,390,49,0,0,168417,13372,true
  "privacy-request","c46e0a3b3555e0ce035d3486cba86a193663024b58db3060602f8f623ea14e22",1,955,62,0,0,292045,24692,true
  "privacy-attorney","b7d1fa193a742a4e95f88e6d351af99950e97b847f0b3f2d1b809a57e6dd2598",1,664,17,0,0,193420,16724,true
  "privacy-revision","f2b47d449d21decd2bd9eb8377dd124cfe2f5900fa5a17cb478d99f283aa7739",1,943,72,0,0,299250,24641,true
  "privacy-revision-attorney","43513fd98f50549f4eeca6174f520ecffc765aa8e13cfe4133913b345c78abe3",1,571,17,0,0,167030,14397,true
  "privacy-suspension","6d1fada1a1bde98e8d14ee2919923903f8d8dc0245e09ac62d77a29215593a13",1,1015,72,0,0,315589,26214,true
  "privacy-suspension-attorney","bfb57b7080539b071a6a1f0e1a65f64170257095490a2c2fccb3a291d3e76f8f",1,559,17,0,0,164207,14298,true
  "career-certificate","e265edea490d6590a183011f5242d803120c946c999ea33aeef4a6643e4746c6",1,787,384,0,0,433395,30588,true
  "welfare-tsuuin","f346287885ecb081d26b42109e1855910abe8a35f54a52d7d26008cd813204c4",1,988,362,0,0,537160,40089,true
  "welfare-maruto-a3","3bf13432010128be7963d1c7033292082186f4cf614bef537eacb76afad41043",1,118,4794,4,0,19020838,2159029,true
  "welfare-kaigo-a3","db05d41bc256a9ad4fa9d2e87ac2d107cfa5f874ad30e3f11ab3807dbdc979cd",1,27,2925,4,0,13478455,1577578,true
  "welfare-ninko","fcf7ca63651114846e0150f5a88be9a900a1c1d1f8f57aa5a28ad5331cb5b42f",1,485,105,0,0,525606,36975,true
geometry[18]{id,dpi,iou,reference_pixels,candidate_pixels,intersection_pixels,union_pixels}:
  "privacy-request",72,0.9975918121613486,1657,1661,1657,1661
  "privacy-request",144,1.0,12136,12136,12136,12136
  "privacy-request",288,1.0,49276,49276,49276,49276
  "privacy-attorney",72,0.5,1,2,1,2
  "privacy-attorney",144,0.9997654234107436,4262,4263,4262,4263
  "privacy-attorney",288,1.0,18989,18989,18989,18989
  "privacy-revision",72,0.9964061096136568,1109,1113,1109,1113
  "privacy-revision",144,0.9995765224019649,11802,11807,11802,11807
  "privacy-revision",288,1.0,51078,51078,51078,51078
  "privacy-revision-attorney",72,1.0,671,671,671,671
  "privacy-revision-attorney",144,1.0,4959,4959,4959,4959
  "privacy-revision-attorney",288,1.0,18663,18663,18663,18663
  "privacy-suspension",72,0.9947183098591549,1130,1136,1130,1136
  "privacy-suspension",144,0.9996997447830656,13318,13322,13318,13322
  "privacy-suspension",288,1.0,47278,47278,47278,47278
  "privacy-suspension-attorney",72,1.0,671,671,671,671
  "privacy-suspension-attorney",144,1.0,4959,4959,4959,4959
  "privacy-suspension-attorney",288,1.0,18664,18664,18664,18664
ocr[12]{cohort,script,count,supported,top1,top5,milliseconds}:
  "baseline","kanji",20,20,19,20,1162
  "baseline","digit",14,14,14,14,14
  "baseline","latin",2,2,1,2,2
  "baseline","hiragana",20,20,19,20,1172
  "baseline","katakana",13,13,11,13,895
  "welfare-layer","kanji",20,20,16,18,1440
  "welfare-layer","digit",18,18,14,14,3
  "welfare-layer","katakana",14,14,9,10,832
  "welfare-layer","hiragana",20,20,19,20,1327
  "welfare-layer","latin",2,2,2,2,0
  "welfare-manual-crop","kanji",18,18,18,18,1174
  "welfare-manual-crop","digit",4,4,3,3,2
```

## 2026-12-30 13:15 JST 生活文化局・旅券申請添付書類の追加（6 PDF）

- [東京都生活文化局の旅券申請添付書類一覧](https://www.seikatubunka.metro.tokyo.lg.jp/passport/others/0000000440)から事情説明、出張証明、居所申出・証明、同意、損傷説明の未記入添付様式6件を取得し、全頁を目視確認した。旅券自体・個人の入力データ・記入例は対象外。
- [サイトポリシー](https://www.seikatubunka.metro.tokyo.lg.jp/policy)に基づき再配布許諾が確認できないため出典・ハッシュ・測定値のみ公開する。原PDF・全文・座標・枠・画像・個人情報を公開しない。提出可否の判断や代行ではない。
- 6原本 405,578 B、対象 6 頁、文字 3,427、スパン 331、描画辞書 319、除外画像ブロック 0、置換文字 0、AcroForm widget 0。抽出構造 TOON 1,192,447 B → zlib9 93,268 B、6/6バイト列・解析構造往復一致。原本PDF・OCR・表示再現（色や字体を含む）の一致ではない。
- 既登録109原本とのURL・SHA256重複なし、累計115原本の参照。添付の書類数を独立した旅券手続数には数えない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T13:20:02+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.seikatubunka.metro.tokyo.lg.jp/passport/others/0000000440"
reuse_policy: "https://www.seikatubunka.metro.tokyo.lg.jp/policy"
forms[6]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "passport-renewal-explanation","事情説明書兼確認書（旅券切替申請）","https://www.seikatubunka.metro.tokyo.lg.jp/documents/d/seikatubunka/jijosetsumei2","d0e75b2851dae08be5778c9708fe82ffdd8cb29d309c9d69f26d082a644997fa",87309,1,605,39,1,0,0,167973,12426,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "passport-business-trip","出張（赴任）命令証明書","https://www.seikatubunka.metro.tokyo.lg.jp/documents/d/seikatubunka/shucho1","d9eaa16620ba5f3c0113a07f6355ed55d6e6418a018887abb28f2c6468e6364e",70095,1,464,79,8,0,0,162066,13707,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "passport-residence-request","居所申請申出書","https://www.seikatubunka.metro.tokyo.lg.jp/documents/d/seikatubunka/kyosho2","e6666762e85a23b5450a22c6ad1af05508f50db85edd1fec0f71eb437956664b",62826,1,1057,69,21,0,0,300234,26216,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "passport-residence-certificate","居所証明書","https://www.seikatubunka.metro.tokyo.lg.jp/documents/d/seikatubunka/kyoshoshomei3","f3e6c212486ab4b9525b1476a95ff8416faedeeac71db6635e903880b0ef0f44",73627,1,424,62,265,0,0,290694,17997,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "passport-consent","旅券申請（届出）同意書","https://www.seikatubunka.metro.tokyo.lg.jp/documents/d/seikatubunka/2025-03-24-125356-786","09ba62b33b0b5ee92850433e392056bb7cca8b32498d2b727805db038d627fc8",30005,1,353,21,10,0,0,103742,9492,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "passport-damage-explanation","事情説明書（旅券損傷）","https://www.seikatubunka.metro.tokyo.lg.jp/documents/d/seikatubunka/sonsho5","48a91e581fc80287cb22e6fb5b8457c4fc1e149835a789f03f2dda83c6deabc7",81716,1,524,61,14,0,0,167738,13430,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
```

## 2026-12-30 14:15 JST 生活文化局・NPO法人設立認証関係の追加（8 PDF）

- [東京都生活文化局の法人設立認証申請様式一覧](https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/documents/form/0000001161.html)から設立認証申請、補正、役員名簿、確認書、設立趣旨書、事業計画書、活動予算書2種の未記入原本8件を取得し、全頁を目視確認した。記入例、実在法人の提出書類、個人の記録は対象外。申請書・補正書の2頁目は説明頁である。
- [サイトポリシー](https://www.seikatubunka.metro.tokyo.lg.jp/info/sitepolicy.html)で再配布許諾が確認できないため公式出典・ハッシュ・実測値のみ公開する。原PDF・全文・座標・枠・画像・個人情報は公開しない。法的判断や代理提出は対象外。
- 8原本 911,134 B、対象 10 頁、文字 4,081、スパン 637、描画辞書 1,475、除外画像ブロック 0、置換文字 0、AcroForm widget 0。抽出構造TOON 2,165,289 B → zlib9 152,994 B、8/8バイト列・解析構造往復一致。原PDFのバイト一致、OCR、表示再現の保証ではない。
- 既登録115原本とのURL・SHA256重複なし、累計123原本の参照。添付様式を独立した行政手続数とはみなさない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T14:14:23+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/documents/form/0000001161.html"
reuse_policy: "https://www.seikatubunka.metro.tokyo.lg.jp/info/sitepolicy.html"
forms[8]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "npo-establishment","設立認証申請書（第1号様式）","https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/documents/form/files/0000001161/001-youshiki1.pdf","2163a95af61ace31ca9e613aa7969cf989190a4dedc65fa1eaa9865bc5c6f497",150828,2,827,150,85,0,0,327861,28025,true,"reference-only; visually checked blank form/instruction pages; no full text or geometry distributed"
  "npo-correction","補正書（第1号様式の2）","https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/documents/form/files/0000001161/001-youshiki1no2.pdf","a267c1de64b856ddab8828e2ffa6f496dbc42b06db84f4cfc720215a5d0a5e1f",203665,2,998,75,23,0,0,301033,28501,true,"reference-only; visually checked blank form/instruction pages; no full text or geometry distributed"
  "npo-officer-list","役員名簿（書式第1号）","https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/documents/form/files/0000001161/003-shoshiki1.pdf","cb028d289d6b741bc6454781469733cde25f331b69932859bc1523ad02c9206e",96308,1,402,104,428,0,0,388346,21195,true,"reference-only; visually checked blank form/instruction pages; no full text or geometry distributed"
  "npo-confirmation","確認書（書式第5号）","https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/documents/form/files/0000001161/007-shoshiki5.pdf","046b379ebb8b3ac2a5a1d74c957dc6e145282626f6cbdf9e9bfc9ea9e6bce850",51606,1,191,25,21,0,0,73921,7294,true,"reference-only; visually checked blank form/instruction pages; no full text or geometry distributed"
  "npo-purpose","設立趣旨書（書式第6号）","https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/documents/form/files/0000001161/008-shoshiki6.pdf","6ddbdacff2bdf0463fd51061b9fa8cebda1211d1fd3fa083c61e812a5759acca",40051,1,97,17,23,0,0,47366,4182,true,"reference-only; visually checked blank form/instruction pages; no full text or geometry distributed"
  "npo-business-plan","事業計画書（書式第8号）","https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/documents/form/files/0000001161/010-shoshiki8.pdf","4e27f86e5325e2ee0253b56e79169303ba5ae1c021acb475f965f79edb6d8f50",91191,1,335,120,216,0,0,266664,15719,true,"reference-only; visually checked blank form/instruction pages; no full text or geometry distributed"
  "npo-budget-no-other","活動予算書・その他事業なし（書式第9号）","https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/documents/form/files/0000001161/011-shoshiki9.pdf","bf0e5919596d1f99f28fc106ea939b702d04ccfe4b53932bf85d5ccbf7242a5d",125894,1,582,70,257,0,0,326088,21836,true,"reference-only; visually checked blank form/instruction pages; no full text or geometry distributed"
  "npo-budget-other","活動予算書・その他事業あり（書式第10号）","https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/documents/form/files/0000001161/012-shoshiki10.pdf","dfcfc0312365c3962e3a4042066758e7e49aa1f0ee0128ebbb94d9d0ebfb3c10",151591,1,649,76,422,0,0,434010,26242,true,"reference-only; visually checked blank form/instruction pages; no full text or geometry distributed"
```

## 2026-12-30 15:15 JST 都市整備局・開発行為許可関係の追加（10 PDF）

- [東京都都市整備局ホームページ](https://www.toshiseibi.metro.tokyo.lg.jp/index.html) の開発許可制度・開発行為許可及び変更許可等申請様式から、許可・協議・変更・地位承継・工事着手・完了・廃止の未記入原本10件を取得し、全頁を目視確認した。
- サイトポリシーに基づき、再配布許諾は確認できないため下記の出典識別子・ハッシュ・測定値のみ公開する。原PDF・全文・座標・枠・画像・個人情報を公開せず、提出可否の判断や代行ではない。
- 10原本 828,844 B、対象 10 頁、文字 4,789、スパン 832、描画辞書 891、除外画像ブロック 0、置換文字 0、AcroForm widget 0。抽出構造TOON 2,125,156 B → zlib9 160,054 B、10/10バイト列・解析構造往復一致。原PDF・OCR・表示再現の一致ではない。
- 既登録123原本とのURL・SHA256重複なし、累計133原本の参照。食品衛生資料は引用・リンク条件が別のため今回は登録しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T15:22:11+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.toshiseibi.metro.tokyo.lg.jp/kenchiku_kaihatsu/jyutaku/kaihatsu/kaihatsu02"
reuse_policy: "https://www.toshiseibi.metro.tokyo.lg.jp/policy"
forms[10]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "development-permit","開発行為許可申請書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_bosai_kaihatsu_data_kaihatsu02a","68f18e0036b9e330307ba4f0e4182644d39f4d4612568098e7e6d19393fbb68e",141179,1,903,83,165,0,0,354439,27586,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "development-consult","開発行為協議申出書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_bosai_kaihatsu_data_kaihatsu02b","d66719dd62dbc574e096554be423f013beb235670191e876fc1fc28959d78244",83013,1,592,111,153,0,0,289090,21004,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "development-permit-change","開発行為変更許可申請書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_bosai_kaihatsu_data_kaihatsu02f","027af2e6703ab8d199f63fc295ea627a7c6f946660c419669817ae6a0f307027",89122,1,831,83,150,0,0,328457,22166,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "development-change-notice","開発行為変更届出書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_bosai_kaihatsu_data_kaihatsu02h","eabbc334552c11976f8e18f9837115fb0761a2a5de84051b866e89cec71dfc5d",70058,1,224,66,12,0,0,100848,8873,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "development-change-consult","開発行為変更協議申出書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_bosai_kaihatsu_data_kaihatsu02g","88c6d6600812c496f35b9a577ce7d1f30c0443435ef0f8cc1aa6c1105ac40ff9",83834,1,506,132,119,0,0,262303,18404,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "development-succession-notice","地位の承継届出書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_bosai_kaihatsu_data_kaihatsu02n","0ab16b237522a78c6bcb447daee6a62b446335365dc148e168e386670404cdd7",80509,1,378,98,67,0,0,183668,13885,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "development-succession-approval","地位の承継の承認申請書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_bosai_kaihatsu_data_kaihatsu02q","a24f3bfd56f40fadc7da5bbd95f7042d73c3ce4c7da13ad8fa306ee8a5540272",60528,1,346,43,81,0,0,154598,12071,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "development-start-notice","工事着手届出書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_bosai_kaihatsu_data_kaihatsu02s","14de5b8a07402edfd28dbd8faf90c0a4ee34212ea6f9344ab678ec9a4b1ee070",53657,1,348,69,83,0,0,175153,12502,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "development-completion-notice","工事完了届出書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_bosai_kaihatsu_data_kaihatsu02t","dac1add5a1f58f814551ef7fd72d232e4294158a71a8ba1dc297db61175011d3",102358,1,412,98,61,0,0,185807,14380,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
  "development-discontinuation","開発行為に関する工事の廃止の届出書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_bosai_kaihatsu_data_kaihatsu02v","5bd01fe220fc389c0afdc57a978f51ab56d0c32ee84a0731b03aba4728e6b9fb",64586,1,249,49,0,0,0,90793,9183,true,"reference-only; visually checked blank pages; no full text or geometry distributed"
```

## 2026-12-30 16:15 JST 都市整備局・景観計画区域内の届出・通知・事前協議（9 PDF）

- [東京都都市整備局ホームページ](https://www.toshiseibi.metro.tokyo.lg.jp/index.html) の「東京都景観条例に基づく届出または事前協議の提出及び関係様式等」から、当初・変更・完了（中止）の9原本を取得。3種の手続群の様式を分け、全15頁を目視し未記入と確認。第8号様式の第3頁は目視上白紙で、文字層は空白1文字のみ、描画・画像0。省略せず記録する。
- 公式サイトの再利用条件を確認し、原PDF・全文・座標・枠・画像・個人情報を公開しない。出典、ハッシュ、観測値だけを公開。看護師修学資金等は保健医療局サイトの途中リンクの事前許諾条件により、この回には登録しない。
- 原本 2,420,492 B、15 頁、文字 7,467、スパン 943、描画辞書 2,276、除外画像 0、置換文字 0。抽出構造TOON 3,608,247 B → zlib9 258,378 B、9/9 バイト列・解析構造往復一致。
- 全頁の文字有無を区別し、必須項目名・注意書き・選択肢の完全性は未判定。OCRを白紙に適用して文字を推測しない。微小座標差とは別に、原本にある必要な情報の網羅性・復元後の読順・訂正状態を今後日次で検証する。再現と公式受理可否は別。
- 既登録133原本に対するURL/SHA256重複なし、累計142原本の参照候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T16:17:52+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.toshiseibi.metro.tokyo.lg.jp/ryokuchi_keikan/kekan_kese/keikan/machinami_05"
source_title: "東京都景観条例に基づく届出または事前協議の提出及び関係様式等"
reuse_policy: "https://www.toshiseibi.metro.tokyo.lg.jp/policy"
forms[9]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "landscape-action-notice","景観計画区域内における行為の届出書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_01","60f4a78ff767f413ded03afdf9443870c61283fd79a32db761f1167959fff3ee",178336,3,1834,241,700,0,0,964298,63462,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-action-change-notice","景観計画区域内における行為の変更届出書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_38","d5fd792d0de87ea3e02b03078b4ca1f16d090e79ea4efdc7b77651461a1a7be3",112910,1,440,51,116,0,0,200807,15709,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-action-finish-notice","景観計画区域内における行為の完了（中止）届出書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_40","3e84316f27b3491642eef3c649b0cf8bebb463a628ad74a980c776f07da13438",383880,1,663,75,142,0,0,283805,22694,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-public-action-notification","景観計画区域内における行為の通知書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_02","921aceca5b154ffece4165e5feca6fa9ae73fe2ce7271c4fff9142409b3d5f99",174965,3,1741,240,694,0,0,937859,60719,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-public-action-change","景観計画区域内における行為の変更通知書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_41","403c2c622b3341151e64bdf2cfd85b821d534b9898d1fcbaca1d3d43c8fdef9e",338531,1,412,55,115,0,0,196692,15327,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-public-action-finish","景観計画区域内における行為の完了（中止）通知書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_42","ee05931c5342f57220ec282ceb1ed2ab01ffc60084d55bd45137cd4eed1c0eed",384513,1,664,75,142,0,0,283967,22673,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-large-building-consultation","大規模建築物等の建築等に係る事前協議書","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_03","9e6b89c7cebbaba2f9c6c01af6b92c04c867e388f08ec1f861f7a5ed96b6827c",189977,3,1041,129,281,0,0,479646,34561,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-large-building-change","大規模建築物等の建築等に係る事前協議書（変更報告書）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_43","c62f1cc70f1bc5670ac2e83b76f679dd8d43387b39ba9ca19a9f7d5c84ba70d8",319259,1,320,35,42,0,0,122843,11000,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-large-building-finish","大規模建築物等の建築等に係る事前協議書（完了（中止）報告書）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_44?1=","ac824ee355d96169c39337385273d0c00d42095b19f054383f029ff8298a494e",338121,1,352,42,44,0,0,138330,12233,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
```

## 2026-12-30 17:15 JST 都市整備局・景観形成基準の措置状況説明書（3基本軸、10 PDF）

- [東京都都市整備局ホームページ](https://www.toshiseibi.metro.tokyo.lg.jp/index.html) の景観条例関係様式から、臨海・隅田川・神田川の措置状況説明書を取得。建築物・工作物・開発行為、臨海の土地の開墾等を区別。全14頁の記載欄は未記入と目視確認。印刷済みの基準・説明と記入値を混同しない。
- 公式サイトの利用条件を確認し、原PDF・全文・座標・枠・画像・個人情報は公開しない。参照先の識別子、SHA256、数値測定だけを登録する。
- 原本 577,351 B、14 頁、文字 5,324、スパン 688、描画辞書 729、除外画像 0、置換文字 0。抽出構造TOON 2,046,760 B → zlib9 166,864 B、10/10 バイト列・解析構造往復一致。全頁に文字層あり。
- 指示・選択肢・基準・記入欄の網羅性、読順・最終表示と公式受理は未判定。位置の微差ではなく必要情報の欠落、OCR候補と訂正の別を日次評価で扱う。
- 既登録142原本とのURL/SHA256重複なし、累計152原本の参照候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T17:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.toshiseibi.metro.tokyo.lg.jp/ryokuchi_keikan/kekan_kese/keikan/machinami_05"
source_title: "東京都景観条例に基づく届出または事前協議の提出及び関係様式等"
reuse_policy: "https://www.toshiseibi.metro.tokyo.lg.jp/policy"
forms[10]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "landscape-measures-coastal-building","措置状況説明書（臨海景観基本軸・建築物の建築等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_04","14aa9e1944a1d16396e19a1be017c002b68168700375e9f3f2e0dc530ada9865",19288,2,1009,123,192,0,0,409054,26509,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-coastal-structure","措置状況説明書（臨海景観基本軸・工作物の建設等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_05","3141bffce1617c58544f61734787140dad4bc0fd2aed57fcf403f2b928012b48",93309,2,551,79,69,0,0,213191,17859,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-coastal-development","措置状況説明書（臨海景観基本軸・開発行為）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_06","0d4a6a84274e3c5dd2668e5d053499137a73dc954adee11184b82cf039f6d101",9906,1,367,55,47,0,0,143834,11668,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-coastal-land","措置状況説明書（臨海景観基本軸・土地の開墾・土石の堆積・水面の埋立て等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_33","3698d2cac06ec8d5d705c255787416637cb3f9d60cc271e60815137c493d760e",9844,1,294,41,35,0,0,112646,9579,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-sumida-building","措置状況説明書（隅田川景観基本軸・建築物の建築等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_07","cc5bbc229f622b21d719228b43ba82a9253995f1dfba2ef467cd0e74b5d55657",108412,2,980,113,117,0,0,360604,31064,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-sumida-structure","措置状況説明書（隅田川景観基本軸・工作物の建設等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_08","63782f89071af5580e4bbfa2ce0507199ad7b36730a3e102dce3a42e36fe34cb",82333,1,325,40,40,0,0,121911,11117,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-sumida-development","措置状況説明書（隅田川景観基本軸・開発行為）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_09","2fffcaffe45621e05052b91e7934aa45f78cdde9ef25461255bd492cfe343e0b",9219,1,217,36,35,0,0,91849,8014,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-kanda-building","措置状況説明書（神田川景観基本軸・建築物の建築等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_10","3bf041b4083d92d282ab840db91f0741095729ddb7dc1746c3947b3472c44e30",129317,2,1012,124,117,0,0,371994,30638,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-kanda-structure","措置状況説明書（神田川景観基本軸・工作物の建設等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_11","f4be4e0c8e4ee15be1fdc35ef799a601bbaaaad352f282d3bd02bfdf38c0ef09",105776,1,339,41,41,0,0,126188,11839,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-kanda-development","措置状況説明書（神田川景観基本軸・開発行為）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_12","b0fe10b195d5011233044e3aa6d6ad112bc27fd3f40cd43f1ceee27146c1b728",9947,1,230,36,36,0,0,95489,8577,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
```


## 2026-12-30 18:15 JST 都市整備局・景観形成基準の措置状況説明書（玉川上水・国分寺崖線・丘陵地、11 PDF）

- [東京都都市整備局ホームページ](https://www.toshiseibi.metro.tokyo.lg.jp/index.html) の景観条例関係様式一覧の3基本軸、建築物・工作物・開発行為、国分寺崖線と丘陵地の土地の開墾等の11原本を取得。全15頁の記載欄は未記入と目視確認。印刷済みの基準・説明と記入値を混同しない。
- 公式サイトの利用条件を確認し、原PDF・全文・文字座標・枠・画像・個人情報は公開しない。出典、原本SHA256と計測値のみ登録する。
- 原本750,539 B、15頁、文字6,992、スパン819、描画辞書788、除外画像0、置換文字0。PyMuPDF rawdictの文字ごとの座標・描画辞書を含む抽出構造TOON 2,560,152 B → zlib9 223,325 B、11/11バイト列・解析構造往復一致。
- 原本の説明・記入欄・必要情報の網羅性と読順、最終表示、公式受理は未判定。枠線の微差と文字欠落を別に扱う。OCR候補・確認済み訂正箇所を区別する。
- 既登録152原本とのURL/SHA256重複なし、累計163原本の参照候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T18:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.toshiseibi.metro.tokyo.lg.jp/ryokuchi_keikan/kekan_kese/keikan/machinami_05"
source_title: "東京都景観条例に基づく届出または事前協議の提出及び関係様式等"
reuse_policy: "https://www.toshiseibi.metro.tokyo.lg.jp/policy"
forms[11]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "landscape-measures-tamagawa-josui-building","措置状況説明書（玉川上水景観基本軸・建築物の建築等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_13","33b224133e7d6e729023efe492a1d0a34ecd20659e4fa8559ee9a81644271e47",131468,2,1119,127,119,0,0,403193,35231,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-tamagawa-josui-structure","措置状況説明書（玉川上水景観基本軸・工作物の建設等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_14","bd73a15c85ff36173d51b66189525808662afb555ac8214d56521240da5edc35",106445,1,349,46,37,0,0,130550,12172,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-tamagawa-josui-development","措置状況説明書（玉川上水景観基本軸・開発行為）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_15","3288230767f4ba47bebacbdba02dd41409e07e51ead4e5b922c31188d2c6fb31",10369,1,286,48,42,0,0,119354,10448,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-kokubunji-building","措置状況説明書（国分寺崖線景観基本軸・建築物の建築等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_16","8c884f7daa65b10f6940a110694c82623f03723b302f2edb787c32d1d1c4aa70",130203,2,1022,113,109,0,0,366387,32828,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-kokubunji-structure","措置状況説明書（国分寺崖線景観基本軸・工作物の建設等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_17","e67d2bec513981fd8ddf3b6d01d15ebb8306c2539583de3078e471f969e58964",122182,2,663,78,68,0,0,239080,21556,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-kokubunji-development","措置状況説明書（国分寺崖線景観基本軸・開発行為）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_18","bd4bb275fa925e8c9e7f1fa0c91bd7a171ab1f698b3efa250987809349bdf43b",11332,1,469,65,64,0,0,184167,15874,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-kokubunji-land","措置状況説明書（国分寺崖線景観基本軸・土地の開墾・土石の堆積・水面の埋立て等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_19","6e79c539b9572c9d3ba37ef7bda38767cf351a265566e79f48d46374fa5dd051",11128,1,416,54,52,0,0,158784,13855,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-hill-building","措置状況説明書（丘陵地景観基本軸・建築物の建築等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_20","0f10b0bd6e87653c7335576d2a3c9c08013f8b80b3a73ed2167bec04c344c46b",107685,2,1061,112,114,0,0,377426,31523,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-hill-structure","措置状況説明書（丘陵地景観基本軸・工作物の建設等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_21","14314f401955bf325eb698b79a8bc4db1e3d3419160fc310321fb9a8a7c61398",98848,1,678,68,69,0,0,236662,20944,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-hill-development","措置状況説明書（丘陵地景観基本軸・開発行為）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_22","3544b147caab3eb711c808e859806e28d965bf9350aa6d65c7f3ef33569fbbe5",10646,1,528,61,67,0,0,196747,16417,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-hill-land","措置状況説明書（丘陵地景観基本軸・土地の開墾・土石の堆積・水面の埋立て等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_23","886b0f460cbe64d7888a67e8136bfe8ed5d9a2cd404466c2cdd7145b32012dff",10233,1,401,47,47,0,0,147802,12477,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
```


## 2026-12-30 19:15 JST 都市整備局・景観形成基準の措置状況説明書（特別地区・一般地域、12 PDF）

- [東京都都市整備局ホームページ](https://www.toshiseibi.metro.tokyo.lg.jp/index.html) の景観条例関係様式一覧から文化財庭園等・水辺・小笠原（父島二見港周辺）の景観形成特別地区と一般地域の12原本。全22頁の記載欄は未記入と目視確認。印刷済み説明や基準は記入値と分ける。
- 公式サイトの利用条件を確認し、原PDF・全文・文字座標・画像は再配布せず、出典と原本SHA256・実測値のみ登録する。
- 原本643,584 B、22頁、文字9,060、スパン1,184、描画辞書1,253、除外画像0、置換文字0。PyMuPDF rawdictの文字座標・描画を含む抽出構造TOON 3,517,261 B → zlib9 284,527 B、12/12バイト列・解析構造往復一致。
- 必要な説明・項目・記載欄の網羅性、読順、最終表示と受理可否は未判定。文字欠落と枠線微差の区別、OCR候補の確認は日次へ。
- 既登録163原本とのURL/SHA256重複なし、累計175原本の参照候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T19:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.toshiseibi.metro.tokyo.lg.jp/ryokuchi_keikan/kekan_kese/keikan/machinami_05"
source_title: "東京都景観条例に基づく届出または事前協議の提出及び関係様式等"
reuse_policy: "https://www.toshiseibi.metro.tokyo.lg.jp/policy"
forms[12]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "landscape-measures-cultural-garden-building","措置状況説明書（文化財庭園等景観形成特別地区・建築物の建築等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_24","c3b323ecee18bee9b57987b11640a5abca8be77c66e5072131573ba883e2832f",105831,2,1007,117,119,0,0,370034,29485,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-cultural-garden-structure","措置状況説明書（文化財庭園等景観形成特別地区・工作物の建設等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_25","230c888087b7160d32a97db7c8484215e4f12726d86fb9b663dda7aa6a0bbcd4",83135,1,376,43,45,0,0,138488,12219,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-waterside-building","措置状況説明書（水辺景観形成特別地区・建築物の建築等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_26","7fd80bde911897c3087c8c3ca520786e1583135d66ebbaca3d195e9ac4dbca9c",107285,3,1127,132,131,0,0,414523,35040,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-waterside-structure","措置状況説明書（水辺景観形成特別地区・工作物の建設等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_27","8403fddee5a5dcea1fe521b7ee9670e34df6bff8c7761a5c12b943e0f10ca3ea",90865,2,517,68,66,0,0,198448,16793,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-ogasawara-building","措置状況説明書（小笠原（父島二見港周辺）景観形成特別地区・建築物の建築等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_34","cf778ba28c5cd0502e6b1f4bd02d196bf2427fc111097978213ab5493cc403cd",16123,3,1648,188,219,0,0,620529,48109,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-ogasawara-structure","措置状況説明書（小笠原（父島二見港周辺）景観形成特別地区・工作物の建設等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_35","efd234f9cf5e1bfa272a4da884f0f8a5362c104424d72409c607db90d1c21810",12158,2,644,94,125,0,0,277017,20386,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-ogasawara-development","措置状況説明書（小笠原（父島二見港周辺）景観形成特別地区・開発行為）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_36","12c8c25b0c2deff407251736c140e6bb1a3bb63467ad6a91fc234354459ef93c",12943,2,866,127,154,0,0,364802,28250,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-ogasawara-land","措置状況説明書（小笠原（父島二見港周辺）景観形成特別地区・土地の開墾・土石の堆積・水面の埋立て等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_37","b1860e878bf5a52096c58322bf3f7aaa9bc0e2cda6280aa9be1edff002c85167",12813,2,780,114,140,0,0,329710,25361,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-general-area-building","措置状況説明書（一般地域・建築物の建築等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_28","0cd0f8325dd7a4be26e6b93ed9948e85573c322f31fd89336dc9a0312bded100",97931,2,824,118,99,0,0,314604,26205,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-general-area-structure","措置状況説明書（一般地域・工作物の建設等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_29","70e321661b0e2dae5163e732be1e44a2619d5030ebae3a0fa7610b98bde1f1b6",83654,1,362,56,43,0,0,141074,12521,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-general-area-development","措置状況説明書（一般地域・開発行為）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_30","b68748478301eeec4300df336f79897f470c2b347f7470a648bec06428915a6f",10631,1,512,72,62,0,0,195329,16855,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
  "landscape-measures-general-area-land","措置状況説明書（一般地域・土地の開墾・土石の堆積・水面の埋立て等）","https://www.toshiseibi.metro.tokyo.lg.jp/documents/d/toshiseibi/pdf_kenchiku_keikan_machinami_05_31","1d5b04ee4eb1018d0dcd2cc7d4b64d8a25160b03de50fc849723da0b05aae108",10215,1,397,55,50,0,0,152703,13303,true,"reference-only; fully visually checked blank source pages; no full text or geometry distributed"
```

## 2026-12-30 20:15 JST — 東京都中小企業障害者雇用スタート支援奨励金の申請様式

産業労働局の公式申請案内で、支給申請、撤回届、変更報告、必要添付（誓約書、育成方針、労働時間確認表、口座振替依頼書）を確認した。手引き・チェックリスト・実際の申請者資料は対象外。全8頁を目視し、未記入の公表様式を取得した。文字単位の座標と描画を構造化してIronmateのTOONとzlibで往復し、全7原本の抽出構造が一致した。口座振替依頼書の画像135ブロックは除外し、画像や印刷の完全再現・法的提出可否は未検証。サイトポリシーは無断複製・転用を制限しリンクを原則認めているため、公開は公式出典とハッシュ・実測値のみとする。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T20:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.hataraku.metro.tokyo.lg.jp/shogai/josei/start/"
reuse_policy: "https://www.hataraku.metro.tokyo.lg.jp/policy.html"
forms[7]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "employment-start-application","障害者雇用スタート支援奨励金 支給申請書","https://www.hataraku.metro.tokyo.lg.jp/shogai/josei/%E2%91%A01%E5%8F%B7%20%E6%94%AF%E7%B5%A6%E7%94%B3%E8%AB%8B%E6%9B%B8.pdf","079c456b8230be45fd552ca386003e0784532972ef279ff8ccb64ead1d7ea598",125628,2,841,161,71,0,0,363921,28999,true,"reference-only; visually checked blank source pages; no full text or geometry distributed"
  "employment-start-pledge","障害者雇用スタート支援奨励金 誓約書","https://www.hataraku.metro.tokyo.lg.jp/shogai/josei/%E2%91%A11%E5%8F%B7-2%E8%AA%93%E7%B4%84%E6%9B%B8.pdf","f60d1977bddefe3a9f8a7acfd2c2a9d6dd7532efc704c6c1322af4ed95e827e0",135826,1,1442,82,2,0,0,416098,30577,true,"reference-only; visually checked blank source pages; no full text or geometry distributed"
  "employment-start-withdrawal","障害者雇用スタート支援奨励金 申請撤回届","https://www.hataraku.metro.tokyo.lg.jp/shogai/josei/%E2%91%A44%E5%8F%B7%20%E7%94%B3%E8%AB%8B%E6%92%A4%E5%9B%9E%E5%B1%8A.pdf","3543cb315449e36ff7b288afced8f01bda0df2f3dc7e86ecf5963f5302190f90",45736,1,193,32,0,0,0,69668,6753,true,"reference-only; visually checked blank source pages; no full text or geometry distributed"
  "employment-start-change","障害者雇用スタート支援奨励金 変更報告書","https://www.hataraku.metro.tokyo.lg.jp/shogai/josei/%E2%91%A55%E5%8F%B7%20%E5%90%8D%E7%A7%B0%E7%AD%89%E5%A4%89%E6%9B%B4.pdf","8a5aabfcb5a30036b83b6c3b1d360f180e7a2384ef472ae41a63ef1501094ee5",73714,1,363,59,0,0,0,131738,11041,true,"reference-only; visually checked blank source pages; no full text or geometry distributed"
  "employment-start-policy","障害者雇用スタート支援奨励金 育成方針","https://www.hataraku.metro.tokyo.lg.jp/shogai/josei/%E2%91%A8%E8%A6%81%E9%A0%98_%E5%88%A5%E6%B7%BB2%E8%82%B2%E6%88%90%E6%96%B9%E9%87%9D.pdf","2d0934eb03cced15d6ef2a1814657af3739bc1bf6e49be9d7bda4b746384b276",76437,1,278,49,48,0,0,148649,11033,true,"reference-only; visually checked blank source pages; no full text or geometry distributed"
  "employment-start-hours","障害者雇用スタート支援奨励金 週平均所定内実労働時間確認表","https://www.hataraku.metro.tokyo.lg.jp/shogai/josei/%E9%80%B1%E5%B9%B3%E5%9D%87%E6%89%80%E5%AE%9A%E5%86%85%E5%AE%9F%E5%8A%B4%E5%83%8D%E6%99%82%E9%96%93%E7%A2%BA%E8%AA%8D%E8%A1%A8.pdf","7c93b0de35dda141b0480baca9e7854a8389dfe50142112123b25a8d90879f3d",62020,1,428,48,10,0,0,145729,12847,true,"reference-only; visually checked blank source pages; no full text or geometry distributed"
  "employment-start-payment","障害者雇用スタート支援奨励金 支払金口座振替依頼書","https://www.hataraku.metro.tokyo.lg.jp/shogai/josei/%E6%94%AF%E6%89%95%E9%87%91%E5%8F%A3%E5%BA%A7%E6%8C%AF%E6%9B%BF%E4%BE%9D%E9%A0%BC%E6%9B%B8%EF%BC%88PDF%E5%BD%A2%E5%BC%8F%EF%BC%89.pdf","1da4bdec27adaf61ce1ec0a625cc25fd38f998b9cabeb678611337ffd7f7cacd",86976,1,755,94,146,135,0,365790,28735,true,"reference-only; visually checked blank source pages; image blocks excluded; no full text or geometry distributed"
```

## 2026-12-30 21:15 JST — 東京都主税局・自動車税の減免・免除・届出

[東京都主税局ホームページの申請様式一覧](https://www.tax.metro.tokyo.lg.jp/application/kakusyuyoshiki/shomei/z4) に掲載された提出用8原本（8頁）を取得し目視確認した。記入例を含む還付金受領委任状は除外し、相続人代表者届出書（10-b）は未記入の画像頁として区別する。住所変更届は提出欄付き説明頁であり、画像化された提出欄は抽出構造に含まれない。申請の条件・窓口は公式案内に従う。

原PDF 1,250,343 B、8頁、文字 3,935、スパン 763、描画辞書 3,578、画像ブロック 2 除外、置換文字 0。固定版Ironmate TOON 3,793,335 B → zlib9 248,332 B。8/8抽出構造およびTOONバイト列完全往復一致。画像のみ1頁の圧縮値はページ境界などの空に近い構造であり、帳票や枠の復元成功を意味しない。2原本の画像領域はOCR・目視照合を要し、必須項目・注意書きの網羅性、読み順、最終表示、受理可否は未判定。

[東京都主税局サイトポリシー](https://www.tax.metro.tokyo.lg.jp/policy) は著作権法上の例外以外の無断複製・転用を制限し、情報発信元を明記したリンクを原則自由（設定後にリンク元URLの連絡を案内）としている。今回は公式出典・原本SHA256・実測値のみを記録し、原本・画像・全文・座標の再配布はしない。既登録182原本とのURL/SHA256の重複なし、累計190原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T21:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 72445302eb552cbce564cd6302ce4a4015987ba0
source_index: "https://www.tax.metro.tokyo.lg.jp/application/kakusyuyoshiki/shomei/z4"
reuse_policy: "https://www.tax.metro.tokyo.lg.jp/policy"
forms[8]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "car-tax-11-a","自動車税 住所変更届","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/11-a","a78f9b9fb45455530a52481cde95a5a38eb3720584b3c6713113c32f88b3da75",304848,1,540,55,4,1,0,216931,18390,true,"reference-only; visually checked blank detachable form with instructions; embedded image excluded; no full text or geometry distributed"
  "car-tax-10-b","自動車税 相続人代表者届出書（還付金受領委任用）","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/10-b","8363775d5dd7d87a819d5260cf6a0f378fffae54a390f6af587381292e5a168d",15368,1,0,0,0,1,0,106,92,true,"reference-only; visually checked blank scanned page; no native text or frame extracted; OCR required; no full text or geometry distributed"
  "car-tax-z4-1","自動車税 納税管理人申告書","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/z4-1","ba37d36a0cf7d8a89ae1cddc4c8e0fcfc5f63d09ac63c88e1939f4a953ea4c9f",106310,1,625,69,21,0,0,205595,15794,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "car-tax-200229a","自動車税 事故車申立書","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/200229a","9e915a077c1f2c426aa1b1862bedf23291707fb329bed55abc0475f7572d22c8",189808,1,529,100,203,0,0,305333,23908,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "car-tax-a1-2019_1","自動車税 障害者減免申請書","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/a1-2019_1","8f145e88a6e24c7d82ee44bf96955a425f93141ee8fdc64ff6482462e0ab5f76",181376,1,990,235,59,0,0,773589,61225,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "car-tax-b1-2019","自動車税 公益減免申請書","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/b1-2019","e6131d1a2d117bf7cccd35aa74518ce6496d5f2257fde2173407cb426a001f60",173370,1,400,100,1587,0,0,1027281,56029,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "car-tax-c1-2019","自動車税 構造減免申請書","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/c1-2019","7c6794bcf8601d86a65b2489d925b6221d13956d49d8a6798de1307c7d2f366d",204504,1,509,126,1659,0,0,1106620,61088,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "car-tax-p1-2021","自動車税環境性能割 納税義務免除申請書（1か月以内の返還車）","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/p1-2021","8201987856b6ed090a655c98b922dc004fe37c00ab5684f5bf13eb99ed14d018",74759,1,342,78,45,0,0,157880,11806,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
```

## 2026-12-30 22:15 JST — 東京都主税局・固定資産税の減額・減免と期限延長

[東京都主税局の申請様式一覧](https://www.tax.metro.tokyo.lg.jp/application/kakusyuyoshiki/shomei/z9) の住宅の減額・減免、税に係る期限延長の提出用8原本（8頁）を取得し、全頁が未記入の様式であることを目視した。記載例は除外した。適用条件・提出先は公式案内で確認する。

原PDF 694,147 B、文字 4,158、スパン 775、描画辞書 1,250、画像 0 除外、置換文字 0。固定Ironmate TOON 2,306,697 B → zlib9 171,996 B。8/8抽出構造とTOONバイト列の完全往復。必須項目・注意書きの網羅性、読み順、最終表示、受理可否は未判定。

[東京都主税局サイトポリシー](https://www.tax.metro.tokyo.lg.jp/policy) により原本・全文・画像・座標を再配布せず、出典・SHA256・実測値のみ記録した。既登録190原本とのURL/SHA256重複なし、累計198原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T22:15:00+09:00"
extractor: "PyMuPDF 1.26.6"
ironmate_sha: "91c192478d5e983b4c598bc5b528f74d925b3404"
source_index: "https://www.tax.metro.tokyo.lg.jp/application/kakusyuyoshiki/shomei/z9"
reuse_policy: "https://www.tax.metro.tokyo.lg.jp/policy"
forms[8]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "property-tax-04-b","固定資産税減額申告書（新築住宅）","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/04-b","2639495770377b6249c2fd285c620b708a827b23b50eda7e00cc2fc43c241331",70811,1,506,107,515,0,0,465432,27819,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "property-tax-04-c","固定資産税減額申告書（認定長期優良住宅）","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/04-c","03106310173ca1669b2bae7c92dd46db2f3696ef817f2a65d08dfd316ddb1916",76740,1,606,109,507,0,0,487625,30089,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "property-tax-datab-1","固定資産税減額申告書兼減免申請書（耐震基準適合住宅）","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/datab-1","9c2d6fc52c1eab472525b7549c31109bc23172aa0d0f605b38131f55068cef67",112187,1,592,105,3,0,0,240379,21457,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "property-tax-20070727-2","固定資産税減額申告書（高齢者等居住改修住宅等）","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/20070727-2","446b1cd3c923fead0346b138a1c46003e63929947bc8ab1f9deba3e014bc8800",95169,1,530,110,4,0,0,237722,21960,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "property-tax-20080724-1","固定資産税減額申告書（熱損失防止改修等住宅等）","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/20080724-1","671e3717aeb0b2f3e99773526198e7d712122d1cd8a32e6c65d2fcf4d906dce6",96459,1,531,110,4,0,0,237950,21829,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "property-tax-20230620","固定資産税減額申告書（大規模の修繕等が行われたマンション）","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/20230620","1a984264c0ca7ca318be95961f29f3eec3606d573746aadd2e1ef48451be7a32",92080,1,513,108,3,0,0,229321,20177,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "property-tax-04-aa","固定資産税減免申請書","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/04-aa","a2478c368f19eb6d5e9e4756a9e32ee1530e4f18b51a2a08327fee1d4626ecc8",86909,1,394,70,97,0,0,194297,13554,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
  "property-tax-kigenentyoushinseisyo","税に係る期限延長申請書","https://www.tax.metro.tokyo.lg.jp/documents/d/tax/kigenentyoushinseisyo","3e5a6d46e3a304c95e688bc7ea02b1a910d7405b8c3d8b077f41e806bb76d3e6",63792,1,486,56,117,0,0,213971,15111,true,"reference-only; visually checked blank source page; no full text or geometry distributed"
```

## 2026-12-30 23:15 JST — 東京都主税局・個人事業税の申告・減免・証明申請

[東京都主税局の申請様式一覧](https://www.tax.metro.tokyo.lg.jp/application/kakusyuyoshiki/shomei/z2) に掲載の提出用5原本（6頁）を取得し、全頁を未記入様式として目視確認した。医療費の明細書はこの個人事業税減免申請に必要な添付様式であり、所得税の医療費控除とは別の制度。記載例は除外し、納税管理人申告書は自動車税の既登録原本（car-tax-z4-1）とSHA256が完全一致したため再加算しない。

原PDF 706,487 B、文字 1,953、スパン 337、描画辞書 295、画像 0 除外、置換文字 0。固定Ironmate TOON 951,528 B → zlib9 77,662 B。5/5抽出構造とTOONバイト列の完全往復。必須項目・注意書きの網羅性、画像部分のOCR・読み順、最終表示、受理可否は未判定。

[東京都主税局サイトポリシー](https://www.tax.metro.tokyo.lg.jp/policy) により原本・全文・画像・座標を再配布せず、出典・SHA256・実測値のみ記録した。既登録198原本と重複しない5原本を加え、累計203原本候補。前回のschemaの引用符を除去し、既存Portfolioの参照抽出が8原本を見落とさない正規表記に統一した（内容は不変）。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-30T23:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.tax.metro.tokyo.lg.jp/application/kakusyuyoshiki/shomei/z2"
reuse_policy: "https://www.tax.metro.tokyo.lg.jp/policy"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  sole-proprietor-tax-03-a,個人事業税 事業開始（廃止）等申告書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/03-a",a7a1df1e7d5d6a17dfbdccf0c53e280bb3ead3e70ff845418d0c6595c8cd48f0,126400,1,502,64,11,0,0,255573,22664,true,reference-only; visually checked blank source pages; no full text or geometry distributed
  sole-proprietor-tax-15-a,個人事業税減免申請書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/15-a",303c3d1d0c1d9cb59741fa9bd5582aabb705053c09efb657452899cee5573321,90546,1,526,102,117,0,0,256209,18325,true,reference-only; visually checked blank source pages; no full text or geometry distributed
  sole-proprietor-tax-kojin_iryouhi-p,個人事業税 医療費の明細書（医療費減免申請用）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/kojin_iryouhi-p",9793255eed789576c2efed5792a5c3c931743e8cc173d32f558afd3865d3cdcc,325277,2,335,42,6,0,0,128496,12529,true,reference-only; visually checked blank source pages; no full text or geometry distributed
  sole-proprietor-tax-form12a,事業開始等申告書提出済証明申請書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/form12a",56086cc82ae1aab697c002656663662cf5d45bfa44e58561939c65b42fb9eb1d,88648,1,306,58,93,0,0,161221,12282,true,reference-only; visually checked blank source pages; no full text or geometry distributed
  sole-proprietor-tax-form6a,繰越損失額に係る証明申請書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/form6a",d980dd4b6c51669e846b7373028fdf89e6ec99370092f363e6dc92b106f8b0d9,75616,1,284,71,68,0,0,150029,11862,true,reference-only; visually checked blank source pages; no full text or geometry distributed
```

## 2026-12-31 00:15 JST — 東京都主税局・事業所税の申告・減免・更正請求

[東京都主税局の申請様式一覧](https://www.tax.metro.tokyo.lg.jp/application/kakusyuyoshiki/shomei/z3) に掲載の提出用11原本（11頁）。申告・減免・更正請求、必要な別表・継続紙・明細書に限定し、全頁が未記入の様式であることを目視確認した。説明書、記載例、Excel版は含めない。

原PDF 1,304,208 B、文字 5,973、スパン 1,777、描画辞書 2,022、画像 10 除外、置換文字 0。固定Ironmate TOON 3,725,329 B → zlib9 249,797 B。11/11抽出構造とTOONバイト列の完全往復。みなし共同事業に関する明細書（32-a）は画像のみであり、文字も枠も抽出されていない。その他の画像領域とともにOCR・目視照合を要する。必須項目・注意書き網羅、読み順、表示、受理可否は未判定。

[東京都主税局サイトポリシー](https://www.tax.metro.tokyo.lg.jp/policy) により原本・全文・画像・座標を再配布せず、出典・SHA256・実測値のみ記録。既登録203原本とURL/SHA256重複なし、累計214原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T00:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.tax.metro.tokyo.lg.jp/application/kakusyuyoshiki/shomei/z3"
reuse_policy: "https://www.tax.metro.tokyo.lg.jp/policy"
forms[11]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  business-office-tax-81-a,事業所税の申告書（第44号様式）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/81-a",f4ba6f3269103fba19ea2cfb1ad4c2ccce1c94eaf76d79c9f7c51cfc33256cf7,175714,1,697,295,263,1,0,509140,32244,true,reference-only; visually checked blank source page; embedded images excluded; OCR required; no full text or geometry distributed
  business-office-tax-82-a,事業所等明細書（第44号様式別表1）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/82-a",9ad460f5bf73a0a8169dfa2c729041256c46ee2f5d374806ede5161b5e6b314b,118737,1,453,202,243,1,0,374404,22514,true,reference-only; visually checked blank source page; embedded images excluded; OCR required; no full text or geometry distributed
  business-office-tax-83-a,非課税明細書（第44号様式別表2）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/83-a",acbe798356c7c98a84d5ee9f23ea46e098b6be9ab2e6d0691b008d4ef1455179,93427,1,581,128,202,1,0,332781,22885,true,reference-only; visually checked blank source page; embedded images excluded; OCR required; no full text or geometry distributed
  business-office-tax-84-a-1,課税標準の特例明細書（第44号様式別表3）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/84-a-1",4c818d152298d997ebe367046f16f4a76c32f98bcc4e94766d968c6f43687dfe,104125,1,495,192,277,1,0,399863,25621,true,reference-only; visually checked blank source page; embedded images excluded; OCR required; no full text or geometry distributed
  business-office-tax-85-a-1,共用部分の計算書（第44号様式別表4）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/85-a-1",f152027afaaeb1949f6c4d51d831cbf437bc2134d7be107942225ab8b253752f,105572,1,640,118,167,1,0,318464,21823,true,reference-only; visually checked blank source page; embedded images excluded; OCR required; no full text or geometry distributed
  business-office-tax-31-a,事業所税減免申請書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/31-a",f8fa68ecf5de8411ce8b6ef7b5ab4f64f6bbff81c92961bf9ece8ae5abdc7031,125437,1,758,240,364,1,0,544561,33822,true,reference-only; visually checked blank source page; embedded images excluded; OCR required; no full text or geometry distributed
  business-office-tax-32-a,みなし共同事業に関する明細書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/32-a",8e5a259cb7e788e2f59b7a51a7e6b7e1ed6e68cdb618d816fcda715ba421c3bb,122854,1,0,0,0,1,0,101,95,true,reference-only; visually checked blank source page; embedded images excluded; OCR required; no full text or geometry distributed
  business-office-tax-28-a,事業所等新設・廃止申告書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/28-a",76620b4d1d29f1b84522afc3a251deae9000eb64656a2fc7135fdcd4304080a9,118089,1,427,133,154,1,0,279558,19323,true,reference-only; visually checked blank source page; embedded images excluded; OCR required; no full text or geometry distributed
  business-office-tax-29-a,事業所用家屋貸付等申告書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/29-a",2a87f05ca820630c05015c1c46b99bf0c4c2a3d0e9a2a41a532c33d86df45d00,136207,1,653,167,127,1,0,338608,25894,true,reference-only; visually checked blank source page; embedded images excluded; OCR required; no full text or geometry distributed
  business-office-tax-30-a,事業所用家屋貸付等申告書（継続紙）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/30-a",28954e77144b7b10dfdbec8120e958af3f2ae11f00be5e277c65240ae75384cb,96402,1,541,217,152,1,0,358483,23050,true,reference-only; visually checked blank source page; embedded images excluded; OCR required; no full text or geometry distributed
  business-office-tax-kouseiseikyu-1,事業所税更正請求書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/kouseiseikyu-1",8fd2fa855633b78d4f97d1273442cdab533a333f29919494b69749a9af570804,107644,1,728,85,73,0,0,269366,22526,true,reference-only; visually checked blank source page; no full text or geometry distributed
```

## 2026-12-31 01:15 JST — 東京都主税局・不動産取得税の申告・減免・免除

[東京都主税局の申請様式一覧](https://www.tax.metro.tokyo.lg.jp/application/kakusyuyoshiki/shomei/z11) の提出用6原本（14頁）。取得・減額・非課税・減免・免除予定・調査申請を含む。全頁を目視し、未記入の提出用・控用・原本内の記載要領と裏面であることを確認。別冊の記載例、説明資料、Excel版は除外した。納税管理人申告書は既登録の car-tax-z4-1 とSHA256一致のため再加算しない。

原PDF 6,550,490 B、文字 0、スパン 0、描画辞書 9,341、画像 8 除外、置換文字 0。固定Ironmate TOON 92,410,388 B → zlib9 9,965,073 B。6/6抽出構造とTOONバイト列の完全往復。ただし全6原本で文字層抽出が0で、文字を描画として含む可能性がある。圧縮後も原PDFを超えるため描画全量保存は軽量化にならない。文字・注意書きの網羅、OCR訂正、読み順、受理可否は未確認。日本語OCRモデルは今回の環境で未取得のため、画像・輪郭文字の読み取りは別途行う必要がある。

[東京都主税局サイトポリシー](https://www.tax.metro.tokyo.lg.jp/policy) により原本・全文・画像・座標を再配布せず、出典・SHA256・実測値のみを登録する。既登録214原本とのURL/SHA256重複なし、累計220原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T01:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.tax.metro.tokyo.lg.jp/application/kakusyuyoshiki/shomei/z11"
reuse_policy: "https://www.tax.metro.tokyo.lg.jp/policy"
forms[6]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  real-estate-tax-13-c,不動産取得税申告書（取得・減額・課税標準の特例適用申告）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/13-c?ver=20230720",cf20912b72e07b598cf51eee14d029b1a68fe2cb59f44af65f4c9466b385ec32,899724,3,0,0,2055,8,0,23726814,1657451,true,reference-only; visually checked blank source forms and included instruction pages; no native text; OCR and visual review required; embedded images excluded; no full text or geometry distributed
  real-estate-tax-59-a,不動産取得税非課税申告書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/59-a",7e27d04098c2182904a743eee0681cc9c3c1c4b2d7cc459273768b37552b2fa4,1128020,2,0,0,778,0,0,7223234,906956,true,reference-only; visually checked blank source forms and included instruction pages; no native text; OCR and visual review required; no full text or geometry distributed
  real-estate-tax-05-a,不動産取得税減免申請書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/05-a",31af9b492e4b1e28adffa71499d7123465f1ea170be3e8f9ac18ceb8c693d5c5,319116,2,0,0,746,0,0,6950471,860444,true,reference-only; visually checked blank source forms and included instruction pages; no native text; OCR and visual review required; no full text or geometry distributed
  real-estate-tax-68_02,不動産取得税納税義務免除・免除予定申告書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/68_02",821e03cf7e395d0e938098e6bd5d9c85fafedb09e7622dd935141769081eefb7,1834995,2,0,0,2630,0,0,25611057,3103596,true,reference-only; visually checked blank source forms and included instruction pages; no native text; OCR and visual review required; no full text or geometry distributed
  real-estate-tax-69_02,不動産取得税減額予定の申告書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/69_02",a93ad5980fae40f5163d60b0d203f35e762309801585881f1627adf4525ddd48,1774282,2,0,0,2618,0,0,24445019,2878912,true,reference-only; visually checked blank source forms and included instruction pages; no native text; OCR and visual review required; no full text or geometry distributed
  real-estate-tax-74,不動産取得税調査申請書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/74",de06abc866b9f5f1e76ea3851bbd1abc2adabf19980d65950f04baa5fe1f0428,594353,3,0,0,514,0,0,4453793,557714,true,reference-only; visually checked blank source forms and included instruction pages; no native text; OCR and visual review required; no full text or geometry distributed
```

## 2026-12-31 02:15 JST — 東京都主税局・納税が困難な場合の徴収猶予・換価の猶予

[東京都主税局の猶予制度と申請様式](https://www.tax.metro.tokyo.lg.jp/tozei_nouzei/new_virus_yuyo) に掲載の提出用8原本（全20頁）。徴収猶予・期間延長、換価の猶予・期間延長、申請に必要な財産収支・財産目録・収支明細等を対象とした。原本内の記載例11頁は目視で分離し、未記入の提出用9頁（収支明細の先頭2頁、他は先頭1頁）だけを抽出。共通添付は2制度で重複加算せず、記載例・別冊手引・Excel版は収集対象外。原本サイズ・頁数・SHAは全体、以下の抽出値は未記入頁だけの測定値である。

原PDF 2,610,645 B、文字 6,524、スパン 2,031、描画辞書 2,093、画像 91 除外、置換文字 0。固定Ironmate TOON 4,058,326 B → zlib9 271,320 B。8/8抽出構造とTOONバイト列の完全往復。画像領域のOCR・目視照合、記載項目・注意書きの網羅性・最終表示・受理可否は未確認。

[東京都主税局サイトポリシー](https://www.tax.metro.tokyo.lg.jp/policy) により原本・全文・画像・座標を再配布せず、出典・SHA256・実測値のみを登録する。記載例の値は抽出していない。既登録220原本とのURL/SHA256重複なし、累計228原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T02:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.tax.metro.tokyo.lg.jp/tozei_nouzei/new_virus_yuyo"
reuse_policy: "https://www.tax.metro.tokyo.lg.jp/policy"
forms[8]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  tax-deferment-choshu-yuyo-shinseisho_001,徴収猶予申請書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/choshu-yuyo-shinseisho_001",5e9565c9222e8f3fadb4852cbfb8b2da6b1eb82c241640e25621e376c8d0dddc,167641,1,1013,231,181,17,0,494843,36664,true,reference-only; original PDF 1 pages; measured only visually checked blank page 1-1; 0 example pages excluded; no full text or geometry distributed; embedded images excluded; OCR and visual review required
  tax-deferment-choshu-yuyo-encho-shinseisho_001,徴収猶予期間延長申請書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/choshu-yuyo-encho-shinseisho_001",7ca6190b3961ac8068a9bcc4143507e356cdb7701c5284810e18c76b0c0b4a45,151776,1,693,209,169,8,0,397762,27927,true,reference-only; original PDF 1 pages; measured only visually checked blank page 1-1; 0 example pages excluded; no full text or geometry distributed; embedded images excluded; OCR and visual review required
  tax-deferment-choshu-yuyo-zaisanshushizyokyosho_001,財産収支状況書（徴収猶予）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/choshu-yuyo-zaisanshushizyokyosho_001",9139ac5718571dcd567183d25865154115992c63256c417a0e0998bca1570727,431924,3,731,258,290,14,0,506900,33005,true,reference-only; original PDF 3 pages; measured only visually checked blank page 1-1; 2 example pages excluded; no full text or geometry distributed; embedded images excluded; OCR and visual review required
  tax-deferment-zaisanmokuroku,財産目録（徴収猶予・換価の猶予）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/zaisanmokuroku",0f8ce39dd734e7b5e0d689a1a47bc9dc4860d839dfdf6b9e683ec63dd561bd6d,527846,3,789,196,204,6,0,430444,31460,true,reference-only; original PDF 3 pages; measured only visually checked blank page 1-1; 2 example pages excluded; no full text or geometry distributed; embedded images excluded; OCR and visual review required
  tax-deferment-shushinomeisaisho_001,収支の明細書（徴収猶予・換価の猶予）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/shushinomeisaisho_001",1075892329d759da0d7b197c448b7e8fc3f41bebf7e570759bf8d3d5def6752f,576016,6,877,384,523,2,0,755070,44449,true,reference-only; original PDF 6 pages; measured only visually checked blank pages 1-2; 4 example pages excluded; no full text or geometry distributed; embedded images excluded; OCR and visual review required
  tax-deferment-kanka-no-yuyo-shinseisho,換価の猶予申請書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/kanka-no-yuyo-shinseisho",1ae8e4ef68f0ab24446ac4fd8842002179b53aa96c7790efb80282d80956fe9e,379537,3,1199,431,389,36,0,786138,51750,true,reference-only; original PDF 3 pages; measured only visually checked blank page 1-1; 2 example pages excluded; no full text or geometry distributed; embedded images excluded; OCR and visual review required
  tax-deferment-kanka-no-yuyo-encho-shinseisho_001,換価の猶予期間延長申請書,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/kanka-no-yuyo-encho-shinseisho_001",e11085041a216ae6ca474c0283dd529cdcc89db0f2116634fad577cf09297783,162091,1,698,173,133,8,0,352772,23697,true,reference-only; original PDF 1 pages; measured only visually checked blank page 1-1; 0 example pages excluded; no full text or geometry distributed; embedded images excluded; OCR and visual review required
  tax-deferment-kanka-no-yuyo-sonotanozaisanshushizyokyosho,その他の財産収支状況書（換価の猶予）,"https://www.tax.metro.tokyo.lg.jp/documents/d/tax/kanka-no-yuyo-sonotanozaisanshushizyokyosho",a68539632bbd8ba3260ccf97fe048ff75123839f4d275b38839b79d9cb2f6061,213814,2,524,149,204,0,0,334397,22368,true,reference-only; original PDF 2 pages; measured only visually checked blank page 1-1; 1 example pages excluded; no full text or geometry distributed
```

## 2026-12-31 03:15 JST — 東京都住宅政策本部・JKK東京の都営住宅収入再認定と変更届

[東京都住宅政策本部の都営住宅居住者関係](https://www.juutakuseisaku.metro.tokyo.lg.jp/application/820-03-0-0sinseiyousiki) が案内する東京都住宅供給公社（JKK東京）公式サイトの[収入再認定請求](https://www.to-kousya.or.jp/nyukyosha/toei/sinsei/s_shunyu_sainintei.html) 本体及び転職・転業・退職・税務署提出書類に応じた添付4様式、一般都営住宅用の[世帯員変更届](https://www.to-kousya.or.jp/nyukyosha/toei/sinsei/s_sehen.html)、[氏名変更届](https://www.to-kousya.or.jp/nyukyosha/toei/sinsei/s_simeihenkou.html)、[連絡先変更届](https://www.to-kousya.or.jp/nyukyosha/toei/sinsei/s_renrakusakiHenkou.html) の8原本。全8頁が未記入の提出用であることを目視確認し、記入例・説明書・Excel別版・他住宅種別の別様式は除外した。個々の必要添付や手続要件は公式案内で確認する。

原PDF 2,522,686 B、文字 4,124、スパン 919、描画辞書 1,385、画像ブロック 325 除外、置換文字 0。固定Ironmate TOON 2,506,093 B → zlib9 190,334 B、8/8抽出構造とTOONバイト完全往復。画像領域のOCR、公式必要情報の網羅性、提出可否は未確認。退職証明書1原本は文字層・描画辞書とも0で画像1ブロックのみ、世帯員変更届は画像324ブロックを含む。その2原本はOCRと目視照合が別途必要。退職証明書の101→95 Bは空の抽出構造の値であり、様式再現ではない。

[東京都住宅供給公社サイトポリシー](https://www.to-kousya.or.jp/site_p.html) に従い、原本・全文・画像・座標・ロゴを再配布せず、東京都住宅供給公社の公式出典・SHA256・実測値のみを登録する。既登録228原本とのURL/SHA重複なし、累計236原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T03:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.juutakuseisaku.metro.tokyo.lg.jp/application/820-03-0-0sinseiyousiki"
source_title: "都営住宅居住者関係"
reuse_policy: "https://www.to-kousya.or.jp/site_p.html"
forms[8]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  jkk-housing-000007911,JKK東京 都営住宅・収入再認定請求書,"https://www.to-kousya.or.jp/content/000007911.pdf",a1c12326850fd03cc1ba2297aa0b3b0b1f35bcbaf9667e8db2464a27d5018ff7,133069,1,847,80,258,0,0,391607,25434,true,reference-only; blank one-page source; no full text or geometry distributed
  jkk-housing-000007912,JKK東京 都営住宅・給与支払証明書,"https://www.to-kousya.or.jp/content/000007912.pdf",b79531ef3152186cab8a501127778dba14de187a40c856f8108fbef0c2efc9e0,287657,1,379,115,375,0,0,595160,52531,true,reference-only; blank one-page source; no full text or geometry distributed
  jkk-housing-000007914,JKK東京 都営住宅・収支明細書,"https://www.to-kousya.or.jp/content/000007914.pdf",8f0082accc328ddc9dc59c515b8b9d6b014eba0afa2a7f7d35db2595bd4e9a7a,77792,1,373,85,56,0,0,181534,13338,true,reference-only; blank one-page source; no full text or geometry distributed
  jkk-housing-000007915,JKK東京 都営住宅・退職証明書,"https://www.to-kousya.or.jp/content/000007915.pdf",04a1b325e3131873c6d9ab2f3b6a7da19602528c41d07af71aa334af442e440c,1552995,1,0,0,0,1,0,101,95,true,reference-only; blank one-page source; no full text or geometry distributed; image regions excluded; OCR and visual review required
  jkk-housing-000047336,JKK東京 都営住宅・税務署提出書類についての申立書,"https://www.to-kousya.or.jp/content/000047336.pdf",e864bad18c90a239882596b091fd43aba363893e5099914b3426880f3e023a3d,147920,1,298,34,6,0,0,93325,6162,true,reference-only; blank one-page source; no full text or geometry distributed
  jkk-housing-000007902,JKK東京 一般都営住宅・世帯員変更届,"https://www.to-kousya.or.jp/content/000007902.pdf",47c5b257d6ae088968a0d85fe5bbb4d931835020108f44d41c64ba82b019b081,61197,1,927,293,354,324,0,575409,41661,true,reference-only; blank one-page source; no full text or geometry distributed; image regions excluded; OCR and visual review required
  jkk-housing-000007925,JKK東京 一般都営住宅・氏名変更届,"https://www.to-kousya.or.jp/content/000007925.pdf",f7400f0027380c17639e5ae8d1fc2a1dbee8427d27cc4d2efbe345bec5dae175,128094,1,549,128,164,0,0,292774,22121,true,reference-only; blank one-page source; no full text or geometry distributed
  jkk-housing-000007882,JKK東京 一般都営住宅・連絡先変更届,"https://www.to-kousya.or.jp/content/000007882.pdf",fc121738daafa5dd429d4a6cb8bb1701491864bf4474d50e1bb2e996ed154abe,133962,1,751,184,172,0,0,376183,28992,true,reference-only; blank one-page source; no full text or geometry distributed
```

## 2026-12-31 04:15 JST — 東京都西多摩福祉事務所・障害児福祉手当と特別障害者手当

東京都西多摩福祉事務所の特別障害者手当等の認定及び支給（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/shisetsu/jigyosyo/nishifuku/tokubetusyogaisya`） に掲載の認定請求・現況届・所得状況届・扶養親族に関する申立書（両制度各4様式）と、資格喪失・未支払請求・異動・口座振替の共通4様式、計12原本16頁を観測。西多摩郡の町村に居住する申請者向けの参照であり、東京都全域の共通様式として扱わない。全頁目視で未記入様式と原本に付随する印刷済みの注意・一覧を確認し、裏面注意も抽出対象に含めた。独立の必要書類一覧と認定診断書はこの回の対象外。

原PDF 1,828,468 B、文字 13,516、スパン 1,285、描画辞書 2,217、画像ブロック 0 除外、置換文字 0。固定Ironmate TOON 5,215,517 B → zlib9 403,681 B、12/12抽出構造とTOONバイト完全往復。文字層の網羅性・画像領域のOCRと目視照合・受理可否は未確認。

東京都福祉局サイトポリシー（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/policy`） に従い、原本・全文・座標・画像・個人情報を再配布せず、公式出典・SHA256・実測値のみを登録する。既登録236原本とのURL/SHA重複なし、累計248原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T04:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.fukushi.metro.tokyo.lg.jp/shisetsu/jigyosyo/nishifuku/tokubetusyogaisya"
reuse_policy: "https://www.fukushi.metro.tokyo.lg.jp/policy"
forms[12]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nishitama-disability-2026-07-23-163029-989,西多摩 特別障害者手当認定請求書,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/2026-07-23-163029-989",c8a4f43105453ee8848d1c379f6607a08948f6da5c929252efbe50a7376d78bb,160134,2,1907,186,352,0,0,758619,54841,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
  nishitama-disability-shagenkyou,西多摩 特別障害者手当現況届,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/shagenkyou",4937a13ed2b6427ba9d979d1f981c73a7a2a351b421217a48f10b5d82fb06a63,61467,1,387,59,196,0,0,238088,15168,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
  nishitama-disability-2026-07-23-163041-859,西多摩 特別障害者手当所得状況届,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/2026-07-23-163041-859",7728e823a3dd5a8abeb9ca126012ab30d49fea2f6c9fd037a847cbdbcd7644b7,375619,2,3585,259,127,0,0,1083456,95802,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
  nishitama-disability-shafuyou,西多摩 特別障害者手当・16歳以上19歳未満の控除対象扶養親族に関する申立書,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/shafuyou",5bd90ef7c70d44efe43fcf53c413635d61d395fc72912d265ea84c041186d6ee,238898,1,879,79,135,0,0,321875,25002,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
  nishitama-disability-2026-07-23-163038-730,西多摩 障害児福祉手当認定請求書,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/2026-07-23-163038-730",49cb48d1ff8ef941217c4d82525954bed24d1530baa7b36f8f9552c973be0bf9,118151,2,1196,138,331,0,0,556122,39837,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
  nishitama-disability-jigenkyou,西多摩 障害児福祉手当現況届,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/jigenkyou",4b2cba2bd5bd69fc620a8d8a841c58d7cff13d7a4bbb6dfb1ae32ef5803d386e,61730,1,383,59,196,0,0,237092,14952,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
  nishitama-disability-2026-07-23-163034-942,西多摩 障害児福祉手当所得状況届,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/2026-07-23-163034-942",555abe610f251603f776b8f77bb6777d6a913c9c50590b6c98aea97dc04c3bf8,256208,2,2166,168,96,0,0,675598,58572,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
  nishitama-disability-jifuyou,西多摩 障害児福祉手当・16歳以上19歳未満の控除対象扶養親族に関する申立書,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/jifuyou",e6dce085198adccda9e124e696ab1e85a9357f7d879217480569e61bf1f0ce12,239694,1,882,79,135,0,0,322473,25043,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
  nishitama-disability-shikaku_1,西多摩 障害児福祉手当・特別障害者手当等資格喪失届,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/shikaku_1",d371dac530fa17ed358260a4112392457028664265ea83bf967bf01d38ef9ec1,77416,1,605,51,89,0,0,224628,17907,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
  nishitama-disability-mishiharai,西多摩 障害児福祉手当・特別障害者手当等未支払手当請求書,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/mishiharai",f3e9bed823b6058b49f06dd3fd34f1621534eb4d6aca943985432df9231ec84c,88249,1,384,51,50,0,0,151693,12570,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
  nishitama-disability-idou_1,西多摩 障害児福祉手当・特別障害者手当等受給資格者異動届,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/idou_1",01c26816654e41bb5d5712e7261fea366c9bbca20eade91c1e51cb84312c9c1c,73328,1,395,58,217,0,0,246573,15795,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
  nishitama-disability-koufuri,西多摩 支払金口座振替依頼書,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/koufuri",f2edc7306866df0eca719805125c4116f7bcad1fd4206e5877117b9f3afeab10,77574,1,747,98,293,0,0,399300,28192,true,reference-only; visually verified blank form with integral printed instructions where present; no full text or geometry distributed
```

## 2026-12-31 05:15 JST — 東京都西多摩福祉事務所・保護費追加給付の申出

東京都西多摩福祉事務所の最高裁判決を踏まえた生活保護費の追加給付（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/shisetsu/jigyosyo/nishifuku/saikousai`） が掲載する申出書1原本7頁。申出書4頁、同意書、口座振替依頼書、提出前チェックリストを同一原本として全頁目視確認。未記入の提出欄と印刷済み注意を区別し、全頁抽出対象とした。この様式は西多摩福祉事務所の対象者向けで、他自治体の様式として流用しない。東京都福祉局の追加給付案内（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/ja/tsuikakyufu`） にある申出期限（2027年7月31日）を確認したが、対象判定・受理可否は担当窓口への確認が必要。

原PDF 277,452 B（全7頁）、対象頁の文字 4,981、スパン 442、描画辞書 481、画像ブロック 1 除外、置換文字 0。固定Ironmate TOON 1,724,815 B → zlib9 134,445 B、1/1抽出構造とTOONバイト完全往復。 文字・注意の網羅性、公式提出可否は未確認。東京都福祉局サイトポリシー（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/policy`） に従い公式出典・SHA256・実測値のみを登録。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T05:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.fukushi.metro.tokyo.lg.jp/shisetsu/jigyosyo/nishifuku/saikousai"
reuse_policy: "https://www.fukushi.metro.tokyo.lg.jp/policy"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  welfare-additional-2026-08-24-163309-226,西多摩・生活扶助基準改定に関する最高裁判決を踏まえた保護費追加給付申出書,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/2026-08-24-163309-226",63e57379b57480215ca6fe26b1ec474e98dc631f23f619a8e403f6c6a5a5eb1f,277452,7,4981,442,481,1,0,1724815,134445,true,reference-only; all 7 pages blank including integral instructions/checklist; no full text or geometry distributed; images excluded; OCR and visual review required
```

## 2026-12-31 05:15 JST — 東京都福祉局・難病等の医療費支給申請

医療費支給申請書兼口座振替依頼書一覧（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/seikatsu/josei/tukaikata`） から、難病（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/seikatsu/josei/tukaikata/s_nanbyo`）、小児慢性特定疾病（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/seikatsu/josei/tukaikata/s_5452`）、難病・生活保護受給者（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/seikatsu/josei/tukaikata/s_nanbyo_seiho`）、難病（国疾病）・特殊医療（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/seikatsu/josei/tukaikata/s_jusyo`）、肝がん・重度肝硬変（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/seikatsu/josei/tukaikata/s_kangan`） のA3版5原本10頁を目視確認。未記入提出面の第1頁5頁だけを抽出し、裏面記載例（5頁）と同手続A4版は除外。裏面の注意は公式原本で確認できるよう参照を残した。

原PDF 18,040,625 B（全10頁）、対象頁の文字 8,520、スパン 918、描画辞書 10,991、画像ブロック 102 除外、置換文字 0。固定Ironmate TOON 44,160,273 B → zlib9 5,082,537 B、5/5抽出構造とTOONバイト完全往復。 抽出構造の往復であって原PDF・画像・全項目の再現ではない。特に難病用179文字・小児慢性特定疾病141文字と文字層が薄い2原本は描画文字・画像に依存するためOCRと目視補完が必須。画像領域と描画文字はOCR/目視補完対象、文字網羅性・受理可否は未確認。東京都福祉局サイトポリシー（参照識別子: `https://www.fukushi.metro.tokyo.lg.jp/policy`） に従い公式出典・SHA256・実測値のみを登録。今回2分類計6原本、既存248原本とURL/SHA重複なし、累計254原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T05:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.fukushi.metro.tokyo.lg.jp/seikatsu/josei/tukaikata"
reuse_policy: "https://www.fukushi.metro.tokyo.lg.jp/policy"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  welfare-medical-r7_nanbyoa3,医療費支給申請書兼口座振替依頼書（難病用・A3）,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/r7_nanbyoa3",38fd87ac0c181774cfa266d5c94a0612bf5d6f2a7e5b25d61764530bab93de77,8248536,2,179,21,4821,4,0,19972193,2351069,true,reference-only; measured blank page 1 only; example page 2 excluded; no full text or geometry distributed; images excluded; OCR and visual review required
  welfare-medical-r7_syoumana3,医療費支給申請書兼口座振替依頼書（小児慢性特定疾病・A3）,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/r7_syoumana3",4a115a7331b79c274a6bae84630dd3a9bd0023936bb6ad990acdf7f20ee27f47,8530464,2,141,20,5256,4,0,21179386,2484110,true,reference-only; measured blank page 1 only; example page 2 excluded; no full text or geometry distributed; images excluded; OCR and visual review required
  welfare-medical-r6_nanbyoseihoa3,医療費支給申請書兼口座振替依頼書（難病／生活保護受給者用・A3）,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/r6_nanbyoseihoa3",11dc789d933e993e81ae513dde702799b3b25b95cc0d1b01418467da4adea62c,431630,2,2970,320,334,40,0,1090992,88159,true,reference-only; measured blank page 1 only; example page 2 excluded; no full text or geometry distributed; images excluded; OCR and visual review required
  welfare-medical-r6_nanbyoukunisippeitokusyuiryoua3,医療費支給申請書兼口座振替依頼書（難病（国疾病）、特殊医療・A3）,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/r6_nanbyoukunisippeitokusyuiryoua3",9e51596a4fe956c965050d56b9c71239a76a67e55b2f791a7fd7d34c2e02aada,430936,2,2996,306,333,40,0,1088136,91039,true,reference-only; measured blank page 1 only; example page 2 excluded; no full text or geometry distributed; images excluded; OCR and visual review required
  welfare-medical-R6_kanganA3_v2_pdf,医療費支給申請書兼口座振替依頼書（肝がん・重度肝硬変用・A3）,"https://www.fukushi.metro.tokyo.lg.jp/documents/d/fukushi/R6_kanganA3_v2_pdf",3c8cf7feb14e8d263327a467024b58d7d2ec537d3108019d6c454e0a6d4beecb,399059,2,2234,251,247,14,0,829566,68160,true,reference-only; measured blank page 1 only; example page 2 excluded; no full text or geometry distributed; images excluded; OCR and visual review required
```

## 2026-12-31 06:15 JST — 東京都住宅政策本部・JKK東京の長期不在と一時転出の届出

[東京都住宅政策本部の都営住宅居住者関係](https://www.juutakuseisaku.metro.tokyo.lg.jp/application/820-03-0-0sinseiyousiki) が案内する東京都住宅供給公社（JKK東京）公式サイトの[長期不在届](https://www.to-kousya.or.jp/nyukyosha/toei/sinsei/s_chouki.html) の住宅種別3原本（それぞれ条例・様式番号が異なる）、帰宅通知書、[名義人及び配偶者等一時転出届](https://www.to-kousya.or.jp/nyukyosha/toei/sinsei/s_m_tenshutsu.html)・解除届、[世帯員一時転出届](https://www.to-kousya.or.jp/nyukyosha/toei/sinsei/s_s_tenshutsu.html)・解除届の計8原本。全12頁を目視し、未記入提出欄、同一原本内の誓約書及び裏面注意事項を保持。記入例と任意参考添付は対象外。住宅種別・対象者・提出条件は公式窓口で確認する。

原PDF 939,512 B、文字 6,744、スパン 1,547、描画辞書 1,715、画像ブロック 136 除外、置換文字 0。固定Ironmate TOON 3,441,505 B → zlib9 260,278 B、8/8抽出構造とTOONバイト完全往復。文字・注意事項の網羅性と提出可否は別途確認が必要。[東京都住宅供給公社サイトポリシー](https://www.to-kousya.or.jp/site_p.html) に従い、原本・全文・画像・座標・ロゴを再配布せず、公式出典・SHA256・実測値のみを登録する。既登録254原本とのURL/SHA重複なし、累計262原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T06:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.juutakuseisaku.metro.tokyo.lg.jp/application/820-03-0-0sinseiyousiki"
source_title: "都営住宅居住者関係"
reuse_policy: "https://www.to-kousya.or.jp/site_p.html"
forms[8]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  jkk-housing-000007817,JKK東京 一般都営住宅・住宅長期不在届及び誓約書,"https://www.to-kousya.or.jp/content/000007817.pdf",5a237329a4980ba76b6d2b35a6408a714af49e68fa5424a88c75b6af55ce290c,187216,2,1520,349,328,0,0,732721,56334,true,reference-only; visually verified blank form and integral pledge or printed instructions where present; no full text or geometry distributed
  jkk-housing-000007818,JKK東京 地域特別賃貸住宅・住宅長期不在届及び誓約書,"https://www.to-kousya.or.jp/content/000007818.pdf",a7329b81c4ef46c42082b45aeb6af672b8363b137c56097763db990f474cfd66,189927,2,1553,351,328,0,0,741429,57196,true,reference-only; visually verified blank form and integral pledge or printed instructions where present; no full text or geometry distributed
  jkk-housing-000007819,JKK東京 特定公共賃貸住宅・住宅長期不在届及び誓約書,"https://www.to-kousya.or.jp/content/000007819.pdf",d6506dbbcfabb103a7395fcfb9add910bc61e89415cfa5771a7cfef8fa4b5a0b,188911,2,1553,351,328,0,0,741488,57213,true,reference-only; visually verified blank form and integral pledge or printed instructions where present; no full text or geometry distributed
  jkk-housing-000007820,JKK東京 都営住宅・帰宅通知書,"https://www.to-kousya.or.jp/content/000007820.pdf",d0969628e5ca753496c10e997807a23edefbfd50f4d7e7b32c353ff12698e039,103935,1,442,117,184,0,0,275978,19078,true,reference-only; visually verified blank form and integral pledge or printed instructions where present; no full text or geometry distributed
  jkk-housing-000007850,JKK東京 都営住宅使用者、使用者の配偶者等一時転出届,"https://www.to-kousya.or.jp/content/000007850.pdf",5105cf6e4686963bc7fdef1eedaf01bde44ef9f02be7f6913d3ce58d0fc28a82,91423,2,734,152,172,136,0,367404,27714,true,reference-only; visually verified blank form and integral pledge or printed instructions where present; no full text or geometry distributed; images excluded; OCR and visual review required
  jkk-housing-000007851,JKK東京 都営住宅使用者、使用者の配偶者等一時転出解除届,"https://www.to-kousya.or.jp/content/000007851.pdf",41f871ea1c0aba7a2e75b1b0adf4c18ef823eb3d65d02d4f38764f8eaa928339,49291,1,319,66,101,0,0,179945,13516,true,reference-only; visually verified blank form and integral pledge or printed instructions where present; no full text or geometry distributed
  jkk-housing-000007892,JKK東京 都営住宅世帯員一時転出届,"https://www.to-kousya.or.jp/content/000007892.pdf",c1ff6bbb910a5998b712109f098eaf9261ebae16659438c8612a09602a537eae,68992,1,362,91,173,0,0,238653,16927,true,reference-only; visually verified blank form and integral pledge or printed instructions where present; no full text or geometry distributed
  jkk-housing-000007893,JKK東京 都営住宅世帯員一時転出解除届,"https://www.to-kousya.or.jp/content/000007893.pdf",129ca13d8ce08bc754e7689b49c661d7e710a16569cce23553f406758e30981d,59817,1,261,70,101,0,0,163887,12300,true,reference-only; visually verified blank form and integral pledge or printed instructions where present; no full text or geometry distributed
```

## 2026-12-31 07:15 JST — 世田谷区の児童手当（認定・変更・受給証明）

[世田谷区公式ホームページ・児童手当のご案内](https://www.city.setagaya.lg.jp/02413/18187.html) に掲載の認定・額改定請求書、対象者のみ必要となる年金加入証明書・監護相当及び生計費負担確認書・別居監護申立書、口座振込依頼・変更届、受給事由消滅届、受給証明交付願の7原本。世田谷区の様式であり他自治体の共通様式とはしない。全10頁を目視し、申請書の裏面貼付・注意事項は含め、別居監護及び監護相当の2原本の記入例（第2頁）は対象外とした。実測は未記入8頁であり、原本全頁数は10頁。必要な添付書類・提出条件は公式案内で確認する。

原PDF 1,069,335 B、文字 8,923、スパン 1,049、描画辞書 2,162、画像ブロック 1,948 除外、置換文字 0。固定Ironmate TOON 4,031,323 B → zlib9 289,019 B、7/7抽出構造とTOONバイト完全往復。文字・必要情報の網羅性、画像OCRと受理可否は別途確認する。 [世田谷区公式ホームページ・著作権・リンク・免責事項](https://www.city.setagaya.lg.jp/02002/7723.html) に従い、原本・全文・座標・画像を再配布せず公式出典・SHA256・実測値のみ登録する。既登録262原本とのURL/SHA重複なし、累計269原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T07:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02413/18187.html"
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[7]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-child-jidouteatesinsesho,世田谷区 児童手当認定（額改定）請求書,"https://www.city.setagaya.lg.jp/documents/18187/jidouteatesinsesho.pdf",803ff4155d9eee52c30966d00d0fc7901c1a29f9aba922dd7cd5337e44f4d8b0,656202,2,3263,450,211,0,0,1286083,118964,true,reference-only; blank submission pages and integral instructions; no full text or geometry distributed
  setagaya-child-nenkin,世田谷区 児童手当 年金加入証明書,"https://www.city.setagaya.lg.jp/documents/18187/nenkin.pdf",ca3ae66228a200383b1b4281782e9bc84450a62aac3ac7daf77e3abacf4b314f,87060,1,876,68,142,0,0,319803,23496,true,reference-only; blank submission pages and integral instructions; no full text or geometry distributed
  setagaya-child-kangokakuninsyo,世田谷区 監護相当・生計費の負担についての確認書,"https://www.city.setagaya.lg.jp/documents/18187/kangokakuninsyo.pdf",78fc1c6e31529985d5e7fb45db8b38a3561535a0a82c4b99c00e94a7093f5ad8,37715,2,1799,168,865,486,0,991265,54038,true,reference-only; blank submission pages and integral instructions; no full text or geometry distributed; measured page 1 only; example page 2 excluded; OCR and visual review required
  setagaya-child-bekkyokango,世田谷区 児童手当 別居監護の申立書,"https://www.city.setagaya.lg.jp/documents/18187/bekkyokango.pdf",46e14edba9be1130e4e8859898ac1b0d9615b5292b03a3c22d04a9fe37351843,100030,2,1170,133,496,1462,0,622640,33782,true,reference-only; blank submission pages and integral instructions; no full text or geometry distributed; measured page 1 only; example page 2 excluded; OCR and visual review required
  setagaya-child-koza,世田谷区 支払金口座振込依頼書・変更届,"https://www.city.setagaya.lg.jp/documents/18187/koza.pdf",c771e3559185378231e0fa2fd474f77dc8ef5ac52cf7d729983e883339f26794,87160,1,698,106,156,0,0,313423,20638,true,reference-only; blank submission pages and integral instructions; no full text or geometry distributed
  setagaya-child-syometu,世田谷区 児童手当受給事由消滅届,"https://www.city.setagaya.lg.jp/documents/18187/syometu.pdf",30e77c3b9b37996515711cec544b7a03e3678fffe37372d37f73d35d5ec8fb55,47465,1,702,71,115,0,0,275888,23384,true,reference-only; blank submission pages and integral instructions; no full text or geometry distributed
  setagaya-child-zyukyusyomei,世田谷区 児童手当受給証明交付願,"https://www.city.setagaya.lg.jp/documents/18187/zyukyusyomei.pdf",af5b3be40c483452bc6017e0195e870076c80f0e8f49d88c40a35d7a25b97cc0,53703,1,415,53,177,0,0,222221,14717,true,reference-only; blank submission pages and integral instructions; no full text or geometry distributed
```

## 2026-12-31 09:15 JST巡回 — 世田谷区の子ども等医療費助成（認定・再交付・保険変更・払い戻し）

[世田谷区公式・子ども等医療費助成制度](https://www.city.setagaya.lg.jp/02413/1305.html) と [子ども等医療助成費の払い戻しの申請](https://www.city.setagaya.lg.jp/02413/1302.html) に掲載する4原本。全4頁を目視し、未記入申請書・保険変更届・支給申請書を確認。記入例や説明資料は対象外。第6号様式はひとり親家庭等にも使用される共通の区様式。自治体独自の条件・必要書類・提出方法は公式案内で確認する。

原PDF 1,542,517 B、抽出文字2,517、スパン396、描画辞書2,761、画像ブロック0、置換文字0。固定Ironmate TOON 10,394,942 B → zlib9 1,196,478 B、4/4抽出構造とTOONバイト完全往復。認定申請書は見えている項目に比べ文字層が少なく、描画辞書を含めた圧縮が元PDFより大きい（941,377 B → 1,095,428 B）ため、OCR・目視で情報補完する候補とする。画像0は文字の網羅性を意味しない。 [世田谷区サイトポリシー](https://www.city.setagaya.lg.jp/02002/7723.html) に従い、原本・全文・座標・画像を再配布せず公式参照・SHA256・実測値のみ公開する。既登録269原本とのURL・SHA・ID重複なし、累計273原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T09:21:20+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02413/1305.html"
source_title: 世田谷区 子ども等医療費助成制度
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-medical-recognition,世田谷区 子ども等医療費助成制度受給資格認定申請書,"https://www.city.setagaya.lg.jp/documents/1305/kodomoiryousinseisho.pdf",cf2c854859224606b49a7846fe72cdd69ae0e4afbc89d21b6053f322a2412ab0,941377,1,384,90,979,0,0,8723545,1095428,true,reference-only; blank submission page verified visually; no full text or geometry distributed; sparse text layer relative to visible labels; OCR and visual review required
  setagaya-medical-reissue,世田谷区 子ども等医療費助成制度医療証再交付申請書,"https://www.city.setagaya.lg.jp/documents/1305/6_2.pdf",ee100998889b81e15e89707d43e8c7235ced82529929df7183f06d304b1ba4b3,239843,1,527,73,189,0,0,281932,20074,true,reference-only; blank submission page verified visually; no full text or geometry distributed
  setagaya-medical-insurance,世田谷区 子ども等医療費助成制度申請事項変更届（加入保険変更）,"https://www.city.setagaya.lg.jp/documents/1305/7.pdf",8d5937a49c9030c286716c1af5dfa9ba70cc795b9589c0e0d9e3c5d144d0a029,241598,1,553,93,275,0,0,343858,22029,true,reference-only; blank submission page verified visually; no full text or geometry distributed
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T09:21:20+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02413/1302.html"
source_title: 世田谷区 子ども等医療助成費の払い戻し
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-medical-reimbursement,世田谷区 子ども等・ひとり親家庭等医療助成費支給申請書,"https://www.city.setagaya.lg.jp/documents/1302/1.pdf",ec920159bcf10e022e3123a174b10323d45a7bef53c8dde5ae1dcec159ae8b96,119699,1,1053,140,1318,0,0,1045607,58947,true,reference-only; blank submission page verified visually; no full text or geometry distributed; drawing dictionaries may include outlined glyphs; compare visible text before use
```

## 2026-12-31 10:15 JST 巡回 — 世田谷区の妊娠・出産関連の申請と届出

[妊婦のための支援給付の申請書類](https://www.city.setagaya.lg.jp/02244/24456.html) の1回目認定・2回目胎児数届出、[世田谷区出産費助成制度](https://www.city.setagaya.lg.jp/02413/1206.html) の支給申請兼請求、[妊娠したら](https://www.city.setagaya.lg.jp/02244/1185.html) の妊娠届出書及びアンケートの4原本。全7頁を目視し、裏面の注意・添付確認・事務処理欄も原本構成として保持。妊娠届第2頁は事務処理用であり申請者の記入欄ではない。2回目申請書のページ内と添付欄の別URLは同一SHA256のため1原本として登録する。案内・対象者・提出方法は公式ページで確認する。

原PDF 1,647,454 B、抽出文字4,910、スパン682、描画辞書1,873、画像ブロック143除外、置換文字0。固定Ironmate TOON 2,847,507 B → zlib9 187,836 B、4/4抽出構造とTOONバイト完全往復。原本情報の網羅性・画像領域のOCR・自治体の受理可否は別途確認する。[世田谷区サイトポリシー](https://www.city.setagaya.lg.jp/02002/7723.html) に従い原本・全文・座標・画像は再配布せず、公式参照・SHA256・実測値のみを登録。既登録273原本とのID・URL・SHA重複なし、累計277原本候補。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T10:13:17+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02244/24456.html"
source_title: 世田谷区 妊婦のための支援給付の申請書類
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-pregnancy-support-first,世田谷区 妊婦給付認定申請書（妊婦支援給付金1回目）,"https://www.city.setagaya.lg.jp/documents/24456/1-1.pdf",0caa68085aa1015e3475195b3a1096cc7bc07756dfb159891f5fad3944e76192,230846,2,1162,168,429,143,0,615177,45819,true,reference-only; visually verified blank submission and integral printed instructions; no full text or geometry distributed; compare visible information before use; images excluded; OCR and visual review required
  setagaya-pregnancy-support-second,世田谷区 胎児の数の届出書（妊婦支援給付金2回目）,"https://www.city.setagaya.lg.jp/documents/24456/2_2.pdf",76c0c00236693b98e04a9253a2390df33c1df84cd5cda7e422169a7990f79dee,581566,2,1148,175,175,0,0,704354,49150,true,reference-only; visually verified blank submission and integral printed instructions; no full text or geometry distributed; compare visible information before use
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T10:13:17+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02413/1206.html"
source_title: 世田谷区出産費助成制度
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-birth-expense,世田谷区 出産費助成金支給申請書兼請求書,"https://www.city.setagaya.lg.jp/documents/1206/shussanhisinseisho.pdf",90f2128e2c235a604208bdef45b51c1f1f8a4fc67e1270e9b8bdd6bc6f37c0e1,606424,1,869,112,771,0,0,723189,37362,true,reference-only; visually verified blank submission and integral printed instructions; no full text or geometry distributed; compare visible information before use; official review fields are not applicant input
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T10:13:17+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02244/1185.html"
source_title: 世田谷区 妊娠したら（妊娠届から出産まで）
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-pregnancy-notice,世田谷区 妊娠届出書及びアンケート,"https://www.city.setagaya.lg.jp/documents/1185/1.pdf",8ed09e2c31f19bd6ba1861a214b1258194813d2aa6afa8f6ce154d8a7a17a3ac,228618,2,1731,227,498,0,0,804787,55505,true,"reference-only; visually verified blank submission and integral printed instructions; no full text or geometry distributed; compare visible information before use; page 2 is office-only, not applicant input"
```

## 2026-12-31 11:15 JST 巡回 — 世田谷区 国民健康保険の資格確認書等交付申請

[世田谷区公式・資格確認書等の交付等申請](https://www.city.setagaya.lg.jp/02060/online_tetsuzuki/291.html) に掲載された空欄申請様式1原本。第1頁を観測し、第2頁の記入見本は抽出対象外。職員記入欄は申請者の入力項目にしない。申請条件・必要書類・手続方法は最新の公式案内を参照する。

原PDF 306,886 B、空欄1頁の抽出文字915、スパン116、描画辞書13、画像ブロック3除外、置換文字0。固定Ironmate TOON 418,325 B → zlib9 35,258 B。抽出構造・TOONバイトの往復と圧縮復元は完全一致。取得済み原本SHA256の重複はない。画像領域・文字情報の網羅性と受理可否は未確認。 [世田谷区サイトポリシー](https://www.city.setagaya.lg.jp/02002/7723.html) に従い、原本・全文・座標・画像は再配布せず、公式参照と測定記録だけを追加する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T11:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02060/online_tetsuzuki/291.html"
source_title: 世田谷区 国民健康保険の資格確認書等交付申請
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-national-health-qualification,世田谷区 資格確認書等交付等申請書,"https://www.city.setagaya.lg.jp/documents/291/saikouhu.pdf",8759d340ea2cdd3b13c4bfb77e33ce45face9e24f273a1b0a8b1f5d5bb8e0ac3,306886,2,915,116,13,3,0,418325,35258,true,"reference-only; page 1 blank submission; page 2 filled example excluded; office-only section not applicant input; no full text or geometry distributed"
```

## 2026-12-31 12:15 JST 巡回 — 世田谷区の国保異動・介護認定・負担限度額

[国民健康保険加入の届出](https://www.city.setagaya.lg.jp/02060/online_tetsuzuki/288.html)、[要介護・要支援認定申請様式](https://www.city.setagaya.lg.jp/02061/2254.html)、[介護保険負担限度額認定証](https://www.city.setagaya.lg.jp/02061/online_tetsuzuki/2237.html) の4原本。原本全6頁を目視確認し、国保異動届の第2頁の記入見本を除く5頁だけを観測。第57・59号の新様式は2026年8月以降の公式案内に掲載されるもの。第28号は申請書・同意書の両頁を観測し、職員記入欄は申請者の入力項目にしない。国保異動届には自筆の条件があり、本人確認・資格喪失証明等は別途必要。介護認定の必要書類は[公式案内](https://www.city.setagaya.lg.jp/02061/online_tetsuzuki/2252.html)を参照し、第28号は通帳等・本人確認資料の写しを別途確認する。国保脱退届は[公式案内](https://www.city.setagaya.lg.jp/02060/online_tetsuzuki/295.html)の本文と添付欄で異なる版を案内しているため追加を保留した。

原PDF 1,768,039 B、抽出文字5,507、スパン826、描画辞書1,936、画像ブロック536除外、置換文字0。固定Ironmate TOON 2,943,709 B → zlib9 194,375 B。4/4抽出構造・TOONバイト・圧縮復元完全一致。第28号は画像ブロックが多く、文字情報の網羅性と画像領域のOCR・目視確認が必要。既登録278原本とのID・URL・SHA重複なし、累計282原本候補。 [世田谷区サイトポリシー](https://www.city.setagaya.lg.jp/02002/7723.html) に従い原本・全文・座標・画像は再配布せず公式参照・SHA256・測定値だけを公開する。申請受理・電子入力への置換可否・制度適用は未確認。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T12:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02060/online_tetsuzuki/288.html"
source_title: 世田谷区 国民健康保険加入の届出
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-nhi-change,世田谷区 国民健康保険異動届,"https://www.city.setagaya.lg.jp/documents/288/idou.pdf",03011fda84083bcb6a49334e60cc1f36bf99e43149463967017890c71a564c31,1246350,2,1098,164,27,3,0,443127,37278,true,"reference-only; page 1 blank submission; page 2 filled example excluded; office-only section not applicant input; official instructions require handwriting; no full text or geometry distributed; images excluded"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T12:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02061/2254.html"
source_title: 世田谷区 要介護・要支援認定申請様式
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-care-recognition,世田谷区 介護保険 要介護認定・要支援認定／要介護更新認定・要支援更新認定申請書（第57号様式）,"https://www.city.setagaya.lg.jp/documents/2254/2254_260801_2.pdf",847e50ff6828c7095482efb835b00d76eb5a23957c7f72e10a340ddd62be942c,143748,1,1293,204,652,1,0,782229,46584,true,"reference-only; current August 2026 blank application; consent and office-only fields distinct; no full text or geometry distributed; image excluded"
  setagaya-care-level-change,世田谷区 介護保険 要介護認定・要支援認定区分変更申請書（第59号様式）,"https://www.city.setagaya.lg.jp/documents/2254/2254_260801_4.pdf",f4eb00b7381d022bbeb1523da8744e530c2644f0296627ed89b71fc8c7952a26,137625,1,1197,194,664,0,0,760015,44095,true,"reference-only; current August 2026 blank application; consent and office-only fields distinct; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T12:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02061/online_tetsuzuki/2237.html"
source_title: 世田谷区 介護保険負担限度額認定証
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-care-limit,世田谷区 介護保険負担限度額認定申請書・同意書（第28号様式）,"https://www.city.setagaya.lg.jp/documents/2237/2.pdf",781d427a2cd29bc95cf5cabfbcf3b4499aa079212e1a645feb2ca8dc9444ae2f,240316,2,1919,264,593,532,0,958338,66418,true,"reference-only; pages 1 and 2 blank application and consent; office-only section not applicant input; no full text or geometry distributed; many image blocks excluded; OCR and visual review required"
```


## 日次精度検証 2026-12-31 12:15 JST（数字候補と薄線の条件追試）

- [前回の日次記録 #697](https://github.com/myon-bioinformatics/Aoi/pull/697) の14原本を同一公式URL・SHA256で再取得し、14/14一致。PyMuPDF 1.26.6 の第1頁 rawdict の文字層から、前回と同じ列挙順・コードポイント単位で各群最大20種類のNd数字を採り、NFKCで数字の正解を照合した。英数字専用の固定 [kana-power-context 68e701e](https://github.com/tsuyoshi-otake/kana-power-context/tree/68e701e70dee8042fdd3ac5bb34bc07bdd3331f5) の実 `readLatin(number)` と `latinAlternatives`（内蔵 latin-data 重み）をCPU/Node 24で実行した。外部モデル学習・GPU・推論サーバーなし。文字層を位置とラベルに使う単字条件であり、独立画像読取の一般精度ではない。
- 原条件（xybboxを4倍で切出し、灰度128未満を前景、余白0）では baseline 14/14、福祉局文字層14/18を再現し、未知0。事前に固定した0.5 ptの実周辺余白を全32例に同じように追加すると baseline 12/14（正→誤2）、福祉局11/18（正→誤3、誤→正0、誤→誤4）、未知0。余白が隣の印刷要素を取り込んで複数領域となった場合があり、採用しない。特定の誤例に合わせた条件最適化はしていない。
- 原条件の `latinAlternatives` は32例すべて1領域・候補2件（数字1、英字1）。数字として許す候補だけを `readLatin(number)` の先頭候補と重複除去すると baseline は全14例1件、福祉局は15例1件・3例2件（3例とも先頭出力が単一数字でない）。福祉局は先頭一致14/18、数字候補との和集合では15/18（誤→正候補1例、残3例未一致）。これは独立した確定値でなく候補集合の存在であり、上位5件を返すAPIやtop5精度とは呼ばない。候補は確認対象のまま維持し、表示済み文字を自動置換しない。
- A3版2原本の手動4数字画像について、前回の固定クロップ位置・独立ラベルを特定できなかったため今回の集計に含めない。前回3/4を新結果として再掲しない。文字層の網羅性、読取用としての全ページ・手書き・記入欄・注記・選択肢の完全性も別途必要。
- 枠線は同一SHAの委任状（privacy-attorney、#697掲載URL）の第1頁だけを再比較。17純塗り矩形を抽出、ページ全体の文字のみ除去（images=0, graphics=0, text=0）し、描画順・塗色・透明度・even-oddを保って矩形を復元。固定 [BTK 160eeef](https://github.com/myon-bioinformatics/BrowserTestKit/tree/160eeefd8f63b067f8cc8b74457bd06bcb982733) の実 `dark_foreground_overlap`（128）で72/144/288 dpiの前回数値を完全再現した。72 dpiの追加暗画素1は原灰度129・復元125、共有暗画素1は原115・復元112。閾値96と112では暗前景が空となりIoUなし、144では1.0、160では0.9991394148020654、192では1.0。閾値による見かけの改善を採用せず、標準128を維持する。元の細線の濃さ・画素支持数が極小な事例で、72 dpiの枠・全文字・画像の完全再現とはしない。
- 申請原本の必要項目・注記・選択肢、意図的な空頁を含むページ数と物理順は、原本から独立確認した情報と最終出力を別々に照合する。OCR候補と検証済み文字を分離し、版SHAで管理する。原本PDF・画像・モデル・全文・座標・切出しラベル・個人情報は配布しない。今回の測定は固定条件の限定した追試であり、PDF構造の14原本全体の再圧縮、漢字・かな、手書きの新評価はしていない。

```toon
schema: tokyo-pdf-daily-digit-thin-line-v1
observed_at: "2026-12-31T12:49:45+09:00"
baseline_receipt: "63585fe1126dfacd0d049ecf64f9b2508ea67bb3"
extractor: PyMuPDF 1.26.6
ocr_sha: 68e701e70dee8042fdd3ac5bb34bc07bdd3331f5
latin_blob: a8bf6fdf7d63bf46c8b7a99257ba4b325b59f052
latin_data_blob: 92859336e7e7e4579a94c0d7149923e71c64e1fa
btk_sha: 160eeefd8f63b067f8cc8b74457bd06bcb982733
btk_image_diff_blob: cb241cb55c9f60fb954ebeb1b7d18fe3662aadc8
source_sha_matches: 14
source_count: 14
digits[4]{cohort,padding_pt,count,top1,unknown,regions_one,regions_two,regions_three}:
  baseline,0,14,14,0,14,0,0
  baseline,0.5,14,12,0,12,2,0
  welfare-layer,0,18,14,0,18,0,0
  welfare-layer,0.5,18,11,0,15,2,1
original_crop_candidates[2]{cohort,count,one_unique,two_unique,union_label_present,duplicate_digit}:
  baseline,14,14,0,14,14
  welfare-layer,18,15,3,15,15
padding_transitions[2]{cohort,correct_to_correct,correct_to_wrong,wrong_to_correct,wrong_to_wrong,unknown}:
  baseline,12,2,0,0,0
  welfare-layer,11,3,0,4,0
geometry[3]{id,dpi,iou,reference_pixels,candidate_pixels,intersection_pixels,union_pixels}:
  privacy-attorney,72,0.5,1,2,1,2
  privacy-attorney,144,0.9997654234107436,4262,4263,4262,4263
  privacy-attorney,288,1.0,18989,18989,18989,18989
```

## 2026-12-31 13:15 JST 巡回 — 世田谷区 妊産婦・乳児の健診費用助成

[新生児聴覚検査](https://www.city.setagaya.lg.jp/02244/1199.html)、[妊婦健康診査](https://www.city.setagaya.lg.jp/02244/1193.html)、[1か月児健康診査（2026年10月以降）](https://www.city.setagaya.lg.jp/02244/10722.html)、[産婦健康診査](https://www.city.setagaya.lg.jp/02244/29565.html) の現行の空欄申請書4原本を公式添付欄から取得し、全4頁を目視確認した。いずれも別掲の記入見本は含めず、区の処理欄は申請者の入力対象外。1か月児の公式本文と添付欄は異なるファイルURLだが同一SHA256のため1原本とした。子ども等医療費払い戻しの既登録原本は重複追加しない。国保脱退届の版不整合は前回同様保留。

4件とも本人が手書きする案内がある。健診・検査の受診票（交付状況・該当手続により未使用票または所定票）、母子健康手帳の該当記録、医療機関の領収書・発行済み明細の写し等は別途確認する。海外受診時の翻訳や受診票未交付の場合の例外なども各公式案内を参照し、記載例・添付資料を申請書の入力頁として扱わない。提出・助成対象・手書きの置換可否は未確認。

原PDF 1,574,541 B、抽出文字4,105、スパン379、描画辞書1,670、画像ブロック4除外、置換文字0。固定Ironmate TOON 5,610,632 B → zlib9 640,422 B。全4原本で構造・TOONバイト・圧縮復元が完全一致した。ページ順のリストに幅・高さ・文字ブロック（rawdict type=0）・描画辞書を保持し、先行の資格確認書の空欄1頁を同条件で再検算（915文字、418,325 B → 35,258 B、一致）。今回の文字層では置換文字なしだが、原本の文字情報・画像・選択肢・注意書きの完全性や受理は保証しない。OCR候補は未測定。既登録282原本とのID・URL・SHA重複なし、累計286原本候補。[世田谷区サイトポリシー](https://www.city.setagaya.lg.jp/02002/7723.html) では一括再配布許諾を確認していないため、原PDF・抽出全文・座標・画像は配布せず公式参照とハッシュ・測定値のみ公開する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T13:18:31+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02244/1199.html"
source_title: 世田谷区 新生児聴覚検査
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-newborn-hearing,世田谷区 新生児聴覚検査費用助成金申請書兼口座振替依頼書,"https://www.city.setagaya.lg.jp/documents/1199/sinnseiji.pdf",7cc04d9050e2f9cd8d0513974531954ab97fdd6a481b3808b49e67733216796e,634260,1,938,107,591,0,0,2398187,284075,true,"reference-only; current R8 blank page; office-only section not applicant input; original unused ticket and copies are separate; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T13:18:31+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02244/1193.html"
source_title: 世田谷区 妊婦健康診査
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-prenatal-checkup,世田谷区 妊婦健康診査等費用助成金申請書兼口座振替依頼書,"https://www.city.setagaya.lg.jp/documents/1193/3.pdf",ba7cc18daaeee01471aba08d7165a711647b9d99805bb09b07e852bc4486dd7e,645562,1,1038,92,279,4,0,2163124,276865,true,"reference-only; current R8 blank page; office-only section not applicant input; four image blocks excluded; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T13:18:31+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02244/10722.html"
source_title: 世田谷区 1か月児健康診査
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-infant-one-month-checkup,世田谷区 1か月児健康診査費用助成金申請書兼口座振替依頼書,"https://www.city.setagaya.lg.jp/documents/10722/hpyousinnseisyo_1.pdf",0b8e9fb5f5172b20409e80c3f8b6ec12ec817986ebaad5d53f246d40d9ebca1a,147000,1,1032,87,402,0,0,513665,38402,true,"reference-only; current R8 blank page; two official link aliases same SHA; office-only section not applicant input; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T13:18:31+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02244/29565.html"
source_title: 世田谷区 産婦健康診査
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-postpartum-checkup,世田谷区 産婦健康診査費用助成金申請書兼口座振替依頼書,"https://www.city.setagaya.lg.jp/documents/29565/sannpusinnseisyo.pdf",c415a04a09de5d757a16fe814892b5708ca4ff4c8f9ede9be81bc0d95ea4a12d,147719,1,1097,93,398,0,0,535656,41080,true,"reference-only; current R8 blank page; office-only section not applicant input; separate ticket or documented exception; no full text or geometry distributed"
```

## 2026-12-31 14:15 JST 巡回 — 世田谷区 国保軽減・葬祭費・福祉用具・特定疾病

[葬祭費](https://www.city.setagaya.lg.jp/02060/329.html)、[非自発的失業者の軽減](https://www.city.setagaya.lg.jp/02060/online_tetsuzuki/10679.html)、[産前産後期間の国保保険料免除](https://www.city.setagaya.lg.jp/02060/296.html)、[福祉用具購入費](https://www.city.setagaya.lg.jp/02061/online_tetsuzuki/2250.html)、[後期高齢者医療特定疾病療養受療証](https://www.city.setagaya.lg.jp/02060/337.html) の5原本を現行公式添付欄から取得。原本9頁を目視し、非自発的失業・産前産後の各第2頁の記入見本は除外した（前者では文字検索で見本と判別できなかった）。葬祭費の裏面委任状は該当者用、福祉用具の裏面は条件付委任欄・理由欄・注意事項を含むため観測した。職員処理欄は申請者の入力対象外。非自発的失業は一般案内と個別手続のPDF、産前産後は本文と添付のPDFがそれぞれ異なるURLで同一SHA256のため、各1原本とした。国保脱退届の版不整合は引き続き保留。

葬祭費は領収書等と口座資料、離職者軽減は雇用保険の受給資格資料、産前産後は時期に応じ母子健康手帳等の証明、福祉用具購入費は領収証原本・製品資料等、後期高齢者特定疾病は診断書等と本人確認資料等が別途必要。条件付追加資料、提出期限・経路は各公式案内を参照する。委任・本人確認・個人番号に関する資料はここで収集しない。制度適用・申請受理・電子入力の可否は未確認。

原PDF 1,377,733 B、観測7頁、抽出文字4,492、スパン716、描画辞書2,269、画像ブロック905除外、置換文字0。固定Ironmate TOON 2,809,051 B → zlib9 185,383 B、5/5抽出構造・TOONバイト・圧縮復元完全一致。ただし後期高齢者特定疾病の1頁は画像のみで、文字層も描画辞書も0、TOON 68 B → 64 Bは空の抽出構造を保存しただけで、原本圧縮や内容復元を示さない。葬祭費と福祉用具でも多数の画像ブロックを除外しており、OCR・注意事項・選択肢・全必須項目の目視照合が必要。OCR精度は未測定。先行の資格確認書の空欄1頁を同条件で再検算（915文字、418,325 B → 35,258 B、一致）。既登録286原本とのID・URL・SHA重複なし、累計291原本候補。[世田谷区サイトポリシー](https://www.city.setagaya.lg.jp/02002/7723.html) に従い原本・全文・座標・画像は再配布せず公式参照・SHA256・測定値だけを公開する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T14:16:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02060/329.html"
source_title: 世田谷区 国民健康保険 葬祭費の支給
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-nhi-funeral,世田谷区 国民健康保険葬祭費支給申請書,"https://www.city.setagaya.lg.jp/documents/329/kokuhosousaihishinseisho.pdf",16f26b3e5b5e616a87fae6158553f4f059f0a526f25268a269022fe97c6aad3d,162874,2,1160,279,481,564,0,711246,48352,true,"reference-only; page 1 blank claim and page 2 conditional blank delegation observed; office-only section not applicant input; images excluded; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T14:16:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02060/online_tetsuzuki/10679.html"
source_title: 世田谷区 国民健康保険 非自発的失業者の軽減
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-nhi-involuntary-unemployment,世田谷区 特例対象被保険者等に係る届書（非自発的失業者軽減用）,"https://www.city.setagaya.lg.jp/documents/10679/tegaki.pdf",f64961c412559825103b0e74ed0a184ccac5d7142b70a89a565156f432b56473,304846,2,344,60,30,0,0,198744,15543,true,"reference-only; page 1 blank notice; page 2 visually identified filled example excluded even though text search did not identify it; official alias same SHA; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T14:16:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02060/296.html"
source_title: 世田谷区 産前産後期間の国民健康保険料免除
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-nhi-maternity-reduction,世田谷区 産前産後期間に係る保険料軽減届出書,"https://www.city.setagaya.lg.jp/documents/296/todokedesyo-tegaki.pdf",126621e69ae486dcb72f2470d72e1767d5bf06887f2c39282599ee88dfe9e47c,148430,2,826,86,956,0,0,767885,42532,true,"reference-only; page 1 blank notice; page 2 filled example excluded; official alias same SHA; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T14:16:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02061/online_tetsuzuki/2250.html"
source_title: 世田谷区 居宅介護・介護予防 福祉用具購入費の支給申請
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-care-equipment-reimbursement,世田谷区 介護保険居宅介護（介護予防）福祉用具購入費支給申請書,"https://www.city.setagaya.lg.jp/documents/2250/2250-3.pdf",ca87ec03649b3ac99382bf3fb55dfa063dad02fa0460d4b8e20f1d4eff9f9e75,275397,2,2162,291,802,340,0,1131108,78892,true,"reference-only; application and reverse conditional delegation and reasons/notes both observed; office-only section not applicant input; images excluded; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T14:16:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02060/337.html"
source_title: 世田谷区 後期高齢者医療特定疾病療養受療証の交付
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-late-elderly-specific-disease,世田谷区 後期高齢者医療特定疾病認定申請書,"https://www.city.setagaya.lg.jp/documents/337/tokuteisippei.pdf",eb4a7992b89338bd7ed7d83d48875fa560f1a4c0001a1387bfb5fb57a438c3b3,486186,1,0,0,0,1,0,68,64,true,"reference-only; image-only blank page; one image block excluded; zero text or geometry; no OCR or reconstruction; roundtrip concerns only empty extracted structure; no full text or geometry distributed"
```

## 2026-12-31 15:15 JST 巡回 — 世田谷区 介護保険住宅改修の事前申請・支給申請・変更・取下げ

[居宅介護（介護予防）住宅改修費の支給申請](https://www.city.setagaya.lg.jp/02061/online_tetsuzuki/2239.html)（公式案内の更新日2026年10月27日）の添付欄から、空欄の5原本を取得し、8頁すべて目視確認した。事前申請と償還払い・受領委任払いの支給申請は各2頁で、裏面の該当者用委任欄・注意事項も観測した。別掲の記入例、理由書のExcel、見積・図面の見本などは原本に含めない。工事変更報告書と取下げ依頼書は別手続の空欄1頁である。職員処理欄は申請者の入力対象外。

事前申請は工事着手前に所定の理由書・見積内訳・図面・施工前写真等（所有関係に応じた承諾書は条件付）、完了後の支給申請には承認通知・領収書原本・前後写真等が別途必要。受領委任払いは計算書、工事の軽微な変更時は変更資料、期限後着工時は別の報告書を確認する。公式案内で手続・期限・各様式と添付の条件を確認する必要があり、対象認定・電子入力・受理は未確認。旧国保脱退届の版不整合は引き続き保留。

原PDF 468,101 B、観測8頁、抽出文字6,320、スパン634、描画辞書1,330、画像ブロック246除外、置換文字0。固定Ironmate TOON 2,606,134 B → zlib9 213,091 B、5/5抽出構造・TOONバイト・圧縮復元完全一致。事前申請の多数の画像ブロックを除外し、取下げ依頼書の描画辞書は0。文字・画像・枠の欠落、注意事項・選択肢・必須項目の完全性や原PDFの再構成を保証しない。OCR精度は未測定。先行の資格確認書の空欄1頁を同条件で再検算（915文字、418,325 B → 35,258 B、一致）。既登録291原本とのID・URL・SHA重複なし、累計296原本候補。[世田谷区サイトポリシー](https://www.city.setagaya.lg.jp/02002/7723.html) に従い、原本・全文・座標・画像は再配布せず公式参照・SHA256・測定値だけを公開する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T15:14:36+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02061/online_tetsuzuki/2239.html"
source_title: 世田谷区 居宅介護（介護予防）住宅改修費の支給申請
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-care-home-renovation-preapproval,世田谷区 介護保険居宅介護（介護予防）住宅改修費支給・事前申請書,"https://www.city.setagaya.lg.jp/documents/2239/02.pdf",4a949207365fd4852b1e903880cb0383d6bd33c420acd9ac4b21d186e7f8d2f4,200784,2,2755,236,422,246,0,1024427,87561,true,"reference-only; blank preapproval and conditional delegation/notes both observed; image blocks excluded; office-only sections not applicant input where present; no full text or geometry distributed"
  setagaya-care-home-renovation-reimbursement,世田谷区 介護保険住宅改修・工事完了報告書兼支給申請書（償還払い用）,"https://www.city.setagaya.lg.jp/documents/2239/13.pdf",6f5fca76fdea103e5fe4e829ea65b05dd4a671263654b4f0e2e426af1cf35eda,77047,2,1405,136,341,0,0,602005,49240,true,"reference-only; blank reimbursement claim and conditional delegation both observed; office-only sections not applicant input where present; no full text or geometry distributed"
  setagaya-care-home-renovation-agent-payment,世田谷区 介護保険住宅改修・工事完了報告書兼支給申請書（受領委任払い用）,"https://www.city.setagaya.lg.jp/documents/2239/15.pdf",cc89d376a5c8c362e598305c0b3b2344bdaf0e09fbe4b2a9e5874682c73b3037,76515,2,1353,133,337,0,0,585442,48324,true,"reference-only; blank agent-payment claim and conditional delegation both observed; office-only sections not applicant input where present; no full text or geometry distributed"
  setagaya-care-home-renovation-change,世田谷区 介護保険住宅改修・工事変更報告書,"https://www.city.setagaya.lg.jp/documents/2239/19.pdf",ac4b765b9bf8d8cfab1a66dd04273468bfb83e4b8f5d5551d8af3421d3527a1f,50765,1,598,85,230,0,0,317792,22696,true,"reference-only; blank report; conditional changed detail documents separate; office-only sections not applicant input where present; no full text or geometry distributed"
  setagaya-care-home-renovation-withdrawal,世田谷区 介護保険住宅改修費支給・事前申請取下げ依頼書,"https://www.city.setagaya.lg.jp/documents/2239/23.pdf",f192196f82f55ec0ace5b4c6bc9d0a71b88c3af2667d5ca0337f20ee365785e2,62990,1,209,44,0,0,0,76468,5270,true,"reference-only; blank withdrawal request; zero drawing dictionaries not a visual completeness claim; office-only sections not applicant input where present; no full text or geometry distributed"
```

## 2026-12-31 16:15 JST 巡回 — 世田谷区 就学援助・新入学用品費・特別支援教育就学奨励

[就学援助費](https://www.city.setagaya.lg.jp/02046/3112.html)、[新入学用品費の入学前支給](https://www.city.setagaya.lg.jp/02046/15849.html)、[就学奨励費（通常学級）](https://www.city.setagaya.lg.jp/02046/15579.html) の現行公式添付欄から、令和8年度の就学援助、令和9年4月入学予定者の就学援助、令和8年度特別支援教育就学奨励の空欄3原本を取得した。6頁全てを目視確認し、別掲の記入見本を除外。就学援助の裏面には見本への参照文言があるが、実際は空欄の世帯状況申告欄なので含めた。新入学用品費の裏面も条件付の世帯状況欄、奨励費の裏面は学校生活上の制限等を記入する欄であり、原本のページ順に観測した。

就学援助では区外居住・海外所得等に応じた課税証明等が必要で、個別添付は[公式電子申請案内](https://www.city.setagaya.lg.jp/02046/8070.html)を確認する。入学前支給は令和9年1月15日の申請期限、入学後の援助申請は別手続。通常学級の特別支援教育就学奨励には該当する障害に関する証明等が必要で、提出期限は令和9年2月19日。特別支援学級等の申請書は学校等で配布するため、案内だけのPDFは原本に数えない。適用条件・提出受理・電子入力の可否は未確認。

[さくら証](https://www.city.setagaya.lg.jp/02061/2243.html) の公式リンクで取得した空欄一式は収入申告欄の対象年が令和6年のままで、12月申請の案内が前年書類を要求することと一致しない。原本の版を確定できないため今回は保留。既存の国保脱退届の版不整合も保留を継続する。

原PDF 787,384 B、観測6頁、抽出文字4,986、スパン520、描画辞書4,479、画像ブロック236除外、置換文字0。固定Ironmate TOON 3,893,680 B → zlib9 218,419 B、3/3抽出構造・TOONバイト・圧縮復元完全一致。画像を除外しているため、原本再構成、全必須項目・注意事項・選択肢の完全性は保証しない。OCR精度は未測定。先行の資格確認書の空欄1頁を同条件で再検算（915文字、418,325 B → 35,258 B、一致）。既登録296原本とのID・URL・SHA重複なし、累計299原本候補。[世田谷区サイトポリシー](https://www.city.setagaya.lg.jp/02002/7723.html) に従い原本・全文・座標・画像は再配布せず、公式参照・SHA256・測定値のみ公開する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T16:13:43+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02046/3112.html"
source_title: 世田谷区 就学援助費
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-school-expense-r8,世田谷区 令和8年度就学援助費受給申請書,"https://www.city.setagaya.lg.jp/documents/3112/shinsei.pdf",f4451f778918db919f212c5697324f6ba078e7c0d9b9843dd09eb0532f8854cf,447630,2,1810,136,3791,0,0,2529486,118638,true,"reference-only; both blank pages including conditional household details; page 2 refers to separate filled example but is blank; separate examples excluded; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T16:13:43+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02046/15849.html"
source_title: 世田谷区 就学援助費（新入学用品費）入学前支給
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-school-entry-expense-r9,世田谷区 令和9年4月小学校入学予定者 就学援助費受給申請書（兼口座振込依頼書）,"https://www.city.setagaya.lg.jp/documents/15849/02_sinnnyuugakusinnseisho.pdf",aed25a6e183115e57cb84a95f6e9967f6dd193835fa566643dc6f57e386d6834,141004,2,1822,138,118,50,0,588653,51279,true,"reference-only; both blank pages including conditional household details; image blocks excluded; separate examples excluded; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T16:13:43+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02046/15579.html"
source_title: 世田谷区 就学奨励費（通常学級）
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-special-education-expense-r8,世田谷区 令和8年度特別支援教育就学奨励費受給申請書,"https://www.city.setagaya.lg.jp/documents/15579/sinnseisyo_01.pdf",dd9ee280c995eb96b9e15bb7413649b46d76f96e9bbea45c38e911fb1c74bd9e,198750,2,1354,246,570,186,0,775541,48502,true,"reference-only; both blank pages including reverse school-life restriction notes; image blocks excluded; separate examples excluded; no full text or geometry distributed"
```

## 2026-12-31 17:15 JST 巡回 — 世田谷区 高齢者補聴器・障害福祉手当関連の申請と届出

[高齢者補聴器購入費助成](https://www.city.setagaya.lg.jp/02082/10803.html) と [心身障害者福祉手当](https://www.city.setagaya.lg.jp/02083/2692.html) の現行公式添付欄から、令和8年度の購入費助成申請書、福祉手当等の口座振替依頼書兼変更届、受給者異動届の空欄3原本を取得。4頁全てを目視確認した。補聴器申請の裏面は医師の意見とオージオグラムの記入・貼付欄なので含め、別掲の記入例と案内は除外した。補聴器の見積書が必要で、購入前の申請が要件。口座振替依頼書と異動届は給付を受ける人の変更手続であり、手当の新規認定申請とは区別する。振込先を示す資料、個別の認定・異動に必要な証明等は上記公式案内を確認する。事務処理欄は申請者記入欄とは区別。提出受理、資格判定、電子入力の可否は未確認。

原PDF 349,547 B、観測4頁、抽出文字2,820、スパン313、描画辞書448、画像ブロック479除外、置換文字0。固定Ironmate TOON 1,104,128 B → zlib9 87,089 B、3/3抽出構造・TOONバイト・圧縮復元完全一致。画像内の文字やQRコード、全必須項目・注意事項・選択肢の完全性は未確認であり、原本再構成を保証しない。OCR精度未測定。先行の資格確認書の空欄1頁を同じルート配列で再検算（915文字、418,325 B → 35,258 B、完全一致）。既登録299原本とのID・URL・SHA重複なし、累計302原本候補。[世田谷区サイトポリシー](https://www.city.setagaya.lg.jp/02002/7723.html) に従い、原本・全文・座標・画像・フォントは再配布せず、公式参照・SHA256・測定値のみ公開する。国保脱退届及びさくら証の版不整合は引き続き保留。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T17:14:05+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02082/10803.html"
source_title: 世田谷区 高齢者補聴器購入費助成
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-hearing-aid-purchase-r8,世田谷区 高齢者補聴器購入費助成申請書,"https://www.city.setagaya.lg.jp/documents/10803/reiwa8_sinseisyo.pdf",4c94a14c143cbc995213833d09c5328622afa4d5289fa35aa05818f97393782e,179252,2,1299,109,119,3,0,445137,38225,true,"reference-only; both blank pages including clinician opinion and audiogram attachment section; separate filled example excluded; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T17:14:05+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.setagaya.lg.jp/02083/2692.html"
source_title: 世田谷区 心身障害者福祉手当
reuse_policy: "https://www.city.setagaya.lg.jp/02002/7723.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  setagaya-disability-allowance-bank-change,世田谷区 口座振替依頼書（兼変更届）,"https://www.city.setagaya.lg.jp/documents/2692/kouzahurikae.pdf",4e9a68940ee289d21f16c979a9e42d6abc8ca88e6fe79f086500f0ec4da91632,115304,1,907,141,178,475,0,392746,28379,true,"reference-only; blank payment account instruction/change form; QR and image blocks excluded; not an initial entitlement claim; no full text or geometry distributed"
  setagaya-disability-allowance-recipient-change,世田谷区 心身障害者福祉手当受給者異動届,"https://www.city.setagaya.lg.jp/documents/2692/zyukyuusyaidoutodoke.pdf",cc99c1ca64abf45f6be5dd7b722c330d422c7433d3e175f94b40aa741f194008,54991,1,614,63,151,1,0,266245,20485,true,"reference-only; blank recipient change/withdrawal notification; QR image excluded; no full text or geometry distributed"
```

## 2026-12-31 18:15 JST 巡回 — 練馬区 介護保険負担限度額認定・生計困難者の利用者負担軽減

[負担限度額認定証](https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/futangendogaku.html) と [生計困難者等の利用者負担額軽減](https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/konnansha.html) の現行公式添付欄から、空欄の申請書・再交付申請書・必要な申告書5原本を取得した。令和8年度認定・軽減は令和9年7月31日までの有効期間と原本を照合。再交付は年度指定のない現行リンクで、新規認定とは別手続。認定申請書の裏面は区の処理欄で、原本のページ順として含めるが申請者記入欄ではない。軽減申請には収入・預貯金等申告書と資産・扶養の有無の申告書の両方が必要であり、収入申告は令和7年1月～12月の前年収入と現時点の預貯金を区別する。認定申請には本人・配偶者の資産関連資料、軽減申請では世帯収入・預貯金などの確認資料も必要になる。具体的な添付・認定条件・窓口は公式案内を確認する。6頁全てを目視確認し、未記入であることを確認。提出受理・電子入力の可否・資格判定は未確認。

原PDF 584,245 B、観測6頁、抽出文字4,301、スパン493、描画辞書2,946、画像ブロック0、置換文字0。固定Ironmate TOON 2,910,559 B → zlib9 186,903 B、5/5抽出構造・TOONバイト・圧縮復元完全一致。画像ブロックや置換文字が0でも、原本復元、全必須項目・注意事項・選択肢の完全性を保証しない。OCR精度未測定。先行の資格確認書の空欄1頁を同条件で再検算（915文字、418,325 B → 35,258 B、完全一致）。既登録302原本とのID・URL・SHA重複なし、累計307原本候補。[練馬区サイトポリシー](https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html) に従い、原本・全文・座標・画像・フォントは再配布せず、公式参照・SHA256・測定値のみ公開する。世田谷区の国保脱退届とさくら証の版不整合は引き続き保留。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T18:15:10+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/futangendogaku.html"
source_title: 練馬区 介護保険負担限度額認定証
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-burden-limit-r8,練馬区 令和8年度介護保険負担限度額認定申請書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/futangendogaku.files/20260601sinnseisho20260522.pdf",d087d765b6477ca3d4d5f873ea5ec6f2ccceb0a17f1bb8af2178fb79254177f5,248750,2,2185,196,2294,0,0,1856345,106778,true,"reference-only; applicant page and reverse office processing page retained in original order; not an applicant field on reverse; assets documents required; no full text or geometry distributed"
  nerima-care-burden-limit-reissue,練馬区 介護保険負担限度額認定証再交付申請書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/futangendogaku.files/20200601futan.saikouhu.pdf",e36cf086831597013018b771ae4208c86fc15b8d49fc605ead4837a7d3a9ddcf,73239,1,352,93,254,0,0,285212,18797,true,"reference-only; current official reissue form, not initial recognition; blank; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T18:15:10+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/konnansha.html"
source_title: 練馬区 生計困難者等に対する利用者負担額軽減対象確認証
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-hardship-reduction-r8,練馬区 令和8年度生計困難者等に対する利用者負担額軽減対象確認申請書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/konnansha.files/20260601sinnseishoexcel.pdf",67d71b50345facf23b0ff4d078d4280bbb23335adee24abd229eeb620f624b86,113221,1,1004,100,340,0,0,483333,36927,true,"reference-only; application with two required declaration attachments and supporting evidence; office section excluded from applicant entry; no full text or geometry distributed"
  nerima-care-hardship-income-assets-r8,練馬区 収入および預貯金等申告書（令和8年度用）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/konnansha.files/20260601shuunyuusinnkokusho.pdf",5f174a2c498ba5e54a5f2b80489492454f0f443f60d16347038ed52647814565,89415,1,510,87,54,0,0,211024,16666,true,"reference-only; mandatory attachment, prior-year R7 income and current deposits; supporting evidence required; no full text or geometry distributed"
  nerima-care-hardship-assets-support-r8,練馬区 資産および扶養の有無に関する申告書（令和8年度用）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/konnansha.files/20260601sisannsikokushoexcel.pdf",7eba55f5d83a9df3aaa6f4581cc9e903e2847601622d945831090d4566c84e59,59620,1,250,17,4,0,0,74645,7735,true,"reference-only; mandatory separate declaration; no full text or geometry distributed"
```

## 2026-12-31 19:15 JST 巡回 — 練馬区 子ども医療証・医療助成費支給

練馬区公式「子ども医療費助成の申請書類」（2025年10月1日更新）および「子ども医療助成費（マル乳・マル子・マル青）の払い戻し（償還払い）申請」（2026年8月1日更新）の現行PDF添付から、新規交付・マル青別居監護・再交付・変更消滅・償還払いの5原本を取得した。2025年9月30日までの転入者向けの経過措置用申立書は収集対象外とした。変更消滅届は全5頁の第1頁のみが未記入、残り4頁は記入例、償還払い請求書も全2頁の第1頁のみ未記入で、第2頁は記入例である。記入例の文字・座標は保存せず計測から除外した。マル青別居監護は対象を限定する付属申立書であり、新規交付そのものではない。区の処理欄は申請者入力対象と区別する。受付条件・提出物・期限は公式案内で確認する。

原PDF 858,130 B（10頁）、観測未記入5頁、文字2,670、スパン446、描画辞書796、rawdict画像ブロック0、置換文字0。固定Ironmate TOON 1,384,525 B → zlib9 104,793 B、5/5抽出構造・TOONバイト・圧縮復元完全一致。rawdict画像ブロック0であっても実配置画像は新規交付14箇所、別居監護2箇所（get_image_info）あり、画像部分・文字の完全性・選択肢・注意事項・OCR・印刷再現・提出適否は未検証。既登録307原本とID・URL・SHAの重複なし、累計312原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止し、リンク元URLの連絡を求める。原PDF・全文・画像・座標・フォント・個人情報を再配布せず、公式参照識別子・SHA256・計測値のみ公開する。連絡は未実施。世田谷区の国保脱退届とさくら証の版不整合は引き続き保留。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T19:16:36+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/shussan/download.html"
source_title: 練馬区 子ども医療費助成の申請書類
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[4]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-child-medical-certificate-issue,練馬区 子ども医療証交付申請書,"https://www.city.nerima.tokyo.jp/dl/shussan/download.files/kodomo_koufu_r7.10.pdf",71899d2b71739e9633ae373061cd48e3bfae2f753cf2e1f5161f4e92b8c5bf80,206136,1,672,107,71,0,0,288923,23271,true,"reference-only; current blank new issue form from R7 October; 14 placed images outside native rawdict; no full text or geometry distributed"
  nerima-child-medical-separate-care,練馬区 マル青医療証 別居監護申立書,"https://www.city.nerima.tokyo.jp/dl/shussan/download.files/ao_bekkyokango_5.pdf",9e7786c3639e9de5e353c753fc9a65d6fdf9e808fb11cc2fab9bc4de3f906ba5,61883,1,330,34,18,0,0,110295,10757,true,"reference-only; blank statement for separated child and guardian; not initial issue; 2 placed images; no full text or geometry distributed"
  nerima-child-medical-certificate-reissue,練馬区 子ども医療証再交付申請書,"https://www.city.nerima.tokyo.jp/dl/shussan/download.files/kodomo_saikoufu_5.pdf",ee92ab0957b6d6f7b0353a4172b1c794bfa75fed02cfa94b8f112f7a9dd58ef1,107616,1,293,56,120,0,0,173021,12581,true,"reference-only; blank reissue form; not initial issue; no full text or geometry distributed"
  nerima-child-medical-certificate-change,練馬区 子ども医療証交付申請事項変更・消滅届,"https://www.city.nerima.tokyo.jp/dl/shussan/download.files/kodomo_henkou_5_.pdf",4e34bbc3f258d2025cbf4875b4720d6162bcc783199010b2cbc4fafbaca193b8,236369,1,614,148,184,0,0,346483,24490,true,"reference-only; original 5 pages; measured blank p1 only; filled examples pp2-5 excluded; no full text or geometry distributed"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T19:16:36+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/kosodatekyoiku/kodomo/teateiryo/shinsei.html"
source_title: 練馬区 子ども医療助成費の払い戻し（償還払い）申請
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-child-medical-reimbursement,練馬区 子ども医療助成費支給申請兼請求書,"https://www.city.nerima.tokyo.jp/kosodatekyoiku/kodomo/teateiryo/shinsei.files/kodomo_haraimodoshi_5_2.pdf",5f942cdc82d084934bed4e190d41a64a6ade06b4a3011ad9c2d9e8774783d85b,246126,1,761,101,403,0,0,465803,33694,true,"reference-only; original 2 pages; measured blank p1 only; filled example p2 excluded; office fields distinguished; no full text or geometry distributed"
```


## 2026-12-31 20:15 JST 巡回 — 練馬区 保育園等の認定変更・保育料・退園

練馬区公式「保育園等申込書および各種書類ダウンロード」（2026年10月6日更新、10月1日の新様式掲載を明記）から、教育・保育給付認定変更、通園停止兼保育料免除、保育料減額、内定辞退・利用申込取下げ、認可保育園の退園の5原本を取得した。現在掲載しているPDFリンクと取得先の公式ドメインを照合した。保育料減額の第2頁は第1頁と一緒に使用する申請理由のチェック欄と説明で、未記入の両頁を観測対象とした。全6頁をローカル画面で確認し、記入済みのサンプルは含まれなかった。区・施設の処理欄や確認欄は申請者入力と区別する。対象者・添付・窓口・期限は公式案内で確認し、認定変更の様式を新規申込みや退園の代替としない。ファイル名にR9が付く版はそれを参照識別子に保持し、単なるファイル名から提出適否を推定しない。

原PDF 894,059 B（6頁）、未記入の申請・チェック頁6頁、抽出文字6,603、スパン513、get_drawings辞書6,424、rawdict画像ブロック219、置換文字0。ページ寸法・rawdict文字ブロック・ネイティブ描画辞書を型付きJSON構造へ正規化し、固定Ironmate TOON 5,444,594 B → zlib9 314,803 B、5/5の抽出構造・TOON再生成バイト・圧縮復元完全一致。get_image_infoによる配置画像は認定変更1箇所・認可保育園退園218箇所（延べ219箇所）。抽出構造から画像バイトを除いており、画像部分、選択肢と注意書きの網羅性、OCR、原字形・印刷再現、提出適否は未検証である。get_drawings辞書数は意味上の枠線の数ではない。既登録312原本のID・URL・SHA256と重複なし、累計317原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止し、リンク元URLの連絡を求める。原PDF・全文・画像・座標・フォント・個人情報は再配布せず、公式参照識別子・SHA256・集計値のみ公開する。連絡未実施。世田谷区の国保脱退届とさくら証の版不整合は引き続き保留。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T20:24:19+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/shussan/hoikuen.html"
source_title: 練馬区 保育園等申込書および各種書類ダウンロード
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-childcare-recognition-change,練馬区 子どものための教育・保育給付認定変更申請書兼教育・保育給付認定変更届,"https://www.city.nerima.tokyo.jp/dl/shussan/hoikuen.files/37_kodomokyufuninteihenkotodoke.pdf",0051745867bd59d4131852145cef9c6b8eccca8e2bbc45ef9bcd1ecf4d774a93,174670,1,1647,86,4066,1,0,2748139,127122,true,reference-only; measured 1 blank/checklist page(s); no full text or geometry distributed; original untouched
  nerima-childcare-attendance-suspension-fee-waiver-r9,練馬区 通園停止申請書兼保育料免除申請書,"https://www.city.nerima.tokyo.jp/dl/shussan/hoikuen.files/14_R9_tuuennteisisinseisyo.pdf",cfc462b93bb6469600b71f548465cf9218fcf1a15803df73b32c4bf72bee38db,106690,1,640,104,467,0,0,458706,29480,true,reference-only; measured 1 blank/checklist page(s); no full text or geometry distributed; original untouched
  nerima-childcare-fee-reduction-r9,練馬区 保育料減額申請書,"https://www.city.nerima.tokyo.jp/dl/shussan/hoikuen.files/40_R9_hoikuryougengakusinnseisyo.pdf",828e8fa3bff0f555b5f679b1ad2a1af954eb115610f62b5384adfd768e85a0bf,286156,2,2077,171,698,0,0,975412,70500,true,reference-only; original p1 application and p2 required checklist/instructions; no full text or geometry distributed
  nerima-childcare-admission-decline-withdrawal-r9,練馬区 保育園等内定辞退届・利用申込取下げ書,"https://www.city.nerima.tokyo.jp/dl/shussan/hoikuen.files/08_R9_naiteizitai_torisage.pdf",c59de8f4c4aec30d2007e77cb19b1a9d2eeadc3b23ef6fc705102b63dd9a03fd,194139,1,791,66,711,0,0,613806,39425,true,reference-only; measured 1 blank/checklist page(s); no full text or geometry distributed; original untouched
  nerima-childcare-authorized-nursery-withdrawal-r9,練馬区 認可保育園用 退園（継続通園）届,"https://www.city.nerima.tokyo.jp/dl/shussan/hoikuen.files/18_R9_taienntodoke.pdf",4871ea61dec307cb08fa779df1cf76814c93ad4a57042b037c971942e72782b0,132404,1,1448,86,482,218,0,648531,48276,true,reference-only; measured 1 blank/checklist page(s); no full text or geometry distributed; original untouched
```


## 2026-12-31 21:15 JST 巡回 — 練馬区 障害者福祉手当の認定・変更・資格喪失

練馬区公式の心身障害者福祉手当届出案内（2024年4月1日更新）と特別障害者手当等の届出案内（2024年1月26日更新）で現在掲載されている公式PDFリンクから、心身障害者福祉手当の認定・異動・口座振替変更、特別障害者手当等の氏名住所変更・資格喪失の5様式を取得した。各1頁をローカル画面で確認し、全頁が未記入用である。別リンクの記入例・案内は対象外。処理欄・受給資格、手当区分、口座欄は用途を区別し、特別障害者手当等の様式を新規認定申請と取り違えない。提出条件・添付書類・窓口は公式案内で確認する。死亡時の届出は別様式である。

原PDF 437,569 B（5頁）、抽出文字3,648、スパン636、get_drawings辞書1,929、rawdict画像ブロック407、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書を型付きJSON構造へ正規化し、固定Ironmate TOON 2,423,489 B → zlib9 137,141 B、5/5の構造一致・TOON再生成バイト一致・圧縮復元一致。get_image_infoによる配置画像は407箇所。画像バイトは抽出構造から除外し、画像/OCR、注意事項・選択肢の網羅性、原字形・印刷、提出適否は未検証。get_drawings辞書数は意味上の枠線数ではない。既登録317原本のID・URL・SHA256と重複なし、累計322原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止し、リンク元URLの連絡を求めるため、連絡未実施の参照登録として原PDF・全文・画像・座標・フォント・個人情報を再配布せず、公式参照識別子・SHA256・集計値のみ記録する。世田谷区の国保脱退届およびさくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T21:18:26+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/shogai/kusyou2.html"
source_title: 練馬区 心身障害者福祉手当の各種届出書類について
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-disability-welfare-recognition-r6,練馬区 心身障害者福祉手当認定申請書,"https://www.city.nerima.tokyo.jp/dl/shogai/kusyou2.files/060401nintei.pdf",ecdadd2af52679fe4750a48c7c267f81e6339dc7327971e00161a93dfa8956bf,224634,1,1196,236,767,0,0,896823,52570,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-disability-welfare-change-notice,練馬区 心身障害者福祉手当異動届,"https://www.city.nerima.tokyo.jp/dl/shogai/kusyou2.files/idou.pdf",a25bfe2c1dc10bb95a8e8122f35e59b1e7cb2d413a942b680ce6a1c89cae90ef,82798,1,383,67,113,0,0,209885,14556,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-disability-welfare-bank-change-r6,練馬区 心身障害者福祉手当 口座振替（変更）依頼書,"https://www.city.nerima.tokyo.jp/dl/shogai/kusyou2.files/060401kouza.pdf",c881a6913c26da80c2b51d55f8cc453a482e97654a208fc80dc4841cf6b9ae86,109236,1,694,116,598,1,0,590161,29057,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T21:18:26+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/shogai/tokusyou2.html"
source_title: 練馬区 特別障害者手当等の各種届出書類について
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-special-disability-welfare-name-address-change,練馬区 特別障害者手当等 氏名住所変更届,"https://www.city.nerima.tokyo.jp/dl/shogai/tokusyou2.files/shimeijyuushohennkoutodoke.pdf",46efb8647035443624dde01aa1edbfdbf42f9780c87b5d59ea70fcc47ce1658b,8632,1,464,115,309,164,0,361668,19324,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-special-disability-welfare-disqualification,練馬区 特別障害者手当等 資格喪失届,"https://www.city.nerima.tokyo.jp/dl/shogai/tokusyou2.files/shikakusousitutodoke.pdf",d621257b942987de44a1e701f88a6d5629dc1c31343dede28e1dea04f6cf2263,12269,1,911,102,142,242,0,364952,21634,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```


## 2026-12-31 22:15 JST 巡回 — 練馬区 障害者の紙おむつ・福祉タクシー・燃料費助成

練馬区公式の紙おむつ（2026年2月27日更新）、福祉タクシー（2024年1月26日更新）、自動車燃料費助成（2024年4月1日更新）の届出案内から、紙おむつ受給登録・受給資格の消滅変更辞退、福祉タクシー券受給異動、自動車燃料費助成受給異動・口座変更の5原本を現在掲載の公式PDFリンクで取得した。検索キャッシュに表示された旧94KBの紙おむつ登録様式を採用せず、現行公式案内が掲載する6KBの登録様式（実測6,535 B）のみを観測した。各1頁をローカル画面で確認し、すべて未記入用である。別リンクの記入例・手引きは除外した。区の処理欄と申請者入力欄を区別し、福祉タクシー・燃料費の異動届を新規認定の代替としない。対象・添付・窓口は公式案内で確認する。

原PDF 285,439 B（5頁）、抽出文字2,822、スパン501、get_drawings辞書1,550、rawdict画像ブロック87、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書を型付きJSON構造へ正規化し、固定Ironmate TOON 1,919,949 B → zlib9 104,413 B、5/5の構造一致・TOON再生成バイト一致・圧縮復元一致。画像バイトは抽出構造から除外し、画像/OCR、選択肢・注意事項の網羅性、原字形・印刷再現、提出適否は未検証。get_drawings辞書数は意味上の枠線数ではない。既登録322原本のID・URL・SHA256と重複なし、累計327原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止し、リンク元URLの連絡を求めるため、連絡未実施の参照登録として原PDF・全文・画像・座標・フォント・個人情報を再配布せず、公式参照識別子・SHA256・集計値のみ記録する。世田谷区の国保脱退届およびさくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T22:19:10+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/shogai/omutu2.html"
source_title: 練馬区 心身障害者（児）紙おむつの各種届出書類について
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-disability-diaper-registration,練馬区 心身障害者（児）紙おむつ受給者登録申請書,"https://www.city.nerima.tokyo.jp/dl/shogai/omutu2.files/sinseisho.pdf",5614b81a45d0067f16a4ed822fd704f7bf431bdb0d8d58c1f6e9b3903b53a69b,6535,1,610,113,434,0,0,481088,24294,true,reference-only; measured 1 blank page; no full text or geometry distributed; original untouched
  nerima-disability-diaper-status-change,練馬区 心身障害者（児）紙おむつ受給資格（消滅・変更・辞退）届,"https://www.city.nerima.tokyo.jp/dl/shogai/omutu2.files/syoumetu.pdf",077e2ca78033ed4366dd642214d7ca220f97fdb16155859f0805b9fe62e12ba1,77580,1,475,61,116,0,0,230408,13506,true,reference-only; measured 1 blank page; no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T22:19:10+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/shogai/taxi2.html"
source_title: 練馬区 心身障害者福祉タクシーの各種届出書類について
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-disability-welfare-taxi-status-change,練馬区 心身障害者福祉タクシー券受給者資格異動届,"https://www.city.nerima.tokyo.jp/dl/shogai/taxi2.files/ido.pdf",a364a79323d962a0a64b6d589352fa98925c3bd4674d043be74987a4b63447f4,79158,1,291,105,255,0,0,285755,14377,true,reference-only; measured 1 blank page; no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T22:19:10+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/shogai/nennryouhi2.html"
source_title: 練馬区 心身障害者自動車燃料費（ガソリン代）助成の各種届出書類について
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-disability-fuel-subsidy-status-change,練馬区 心身障害者自動車燃料費助成受給資格者異動届,"https://www.city.nerima.tokyo.jp/dl/shogai/nennryouhi2.files/idoutodoke2022.pdf",3571e540cd113e8a9e329b8f930d69113a67592f833aa0aa48e6a7509e0a61ef,9201,1,747,93,251,86,0,387192,24893,true,reference-only; measured 1 blank page; no full text or geometry distributed; original untouched
  nerima-disability-fuel-subsidy-bank-change,練馬区 心身障害者自動車燃料費助成 口座振込（変更）依頼書,"https://www.city.nerima.tokyo.jp/dl/shogai/nennryouhi2.files/kouzairai.pdf",a90cd4214e301fb4d730d141e87a75152f6dc4509c2a8305fde0b5e8359060bd,112965,1,699,129,494,1,0,535506,27343,true,reference-only; measured 1 blank page; no full text or geometry distributed; original untouched
```


## 2026-12-31 23:15 JST 巡回 — 練馬区 心身障害者・ひとり親家庭等の医療費助成

練馬区公式のマル障申請書類（2024年3月27日更新）、マル親医療証（2026年12月7日更新）、マル親の払い戻し申請（2026年8月1日更新）の現行PDFリンクから、マル障医療助成費支給、マル親健康保険変更・消滅・減員、マル親医療助成費支給兼請求の5原本を取得した。原本は各2頁。全10頁をローカル表示で確認し、マル障支給申請書の第1・2頁（未記入の申請書と診療別明細）及びマル親4原本の第1頁（未記入用）だけを計測対象とした。マル親4原本の第2頁は記入例のため抽出構造と集計から除外し、別リンクの記入例・手引きも登録しない。区の処理欄と申請者入力欄を区別する。変更・消滅・減員の届出を新規認定の代替とせず、対象、添付、窓口、提出期限は公式案内で確認する。

原PDF 1,132,141 B（原本10頁）、未記入の観測対象6頁、抽出文字3,434、スパン458、get_drawings辞書3,422、rawdict画像ブロック0、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書を型付きJSON構造へ正規化し、固定Ironmate TOON 3,213,639 B → zlib9 172,730 B、5/5で抽出構造・TOON再生成バイト・圧縮復元完全一致。pagesは原本頁数であり、他の抽出集計は上記の未記入頁のみである。画像/OCR、選択肢・注意事項の網羅性、原字形・印刷再現、提出適否は未検証。get_drawings辞書数は意味上の枠線数ではない。既登録327原本のID・URL・SHA256と重複なし、累計332原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止しリンク元URLの連絡を求めるため、連絡未実施の参照登録として原PDF・全文・画像・座標・フォント・個人情報を再配布せず、公式参照識別子・SHA256・集計値のみ記録する。世田谷区の国保脱退届およびさくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T23:23:05+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/shogai/marusyou.html"
source_title: 練馬区 心身障害者医療費助成における申請書類について
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-disability-medical-reimbursement,練馬区 マル障医療助成費支給申請書,"https://www.city.nerima.tokyo.jp/dl/shogai/marusyou.files/marusyoushinnseisyo.pdf",91cf748c60548b9115fabbceeb9b5bf12386d0085a171b57395bc33252a707ea,155819,2,1444,192,2595,0,0,2049517,94174,true,reference-only; measured 2 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T23:23:05+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/iryo/iryojosei/hitorioya.html"
source_title: 練馬区 ひとり親家庭等医療費助成（マル親医療証）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-single-parent-medical-insurance-change,練馬区 ひとり親家庭等医療費助成制度 健康保険変更届,"https://www.city.nerima.tokyo.jp/hokenfukushi/iryo/iryojosei/hitorioya.files/202412maruoya_hokenhenkou.pdf",8cceabd7ce1a6fe7befb1e0a49b973667d03bd60dab5aca7aadd7d2218bc4760,147281,2,431,64,131,0,0,218584,12978,true,reference-only; measured original p1 blank; p2 filled instruction sample excluded; no full text or geometry distributed
  nerima-single-parent-medical-disqualification,練馬区 ひとり親家庭等医療費助成制度 消滅届,"https://www.city.nerima.tokyo.jp/hokenfukushi/iryo/iryojosei/hitorioya.files/202406maruoya_syoumetu.pdf",afe68a1a117c8c28ed3321b7c3bb38071a703bfbb9829daad28a9afec454e669,250091,2,295,44,70,0,0,144021,10825,true,reference-only; measured original p1 blank; p2 filled instruction sample excluded; no full text or geometry distributed
  nerima-single-parent-medical-member-decrease,練馬区 ひとり親家庭等医療費助成制度 減員届,"https://www.city.nerima.tokyo.jp/hokenfukushi/iryo/iryojosei/hitorioya.files/202604maruoya_genin.pdf",8b7ac86aa4ebd180b3bf082fc808f35a39ad2d2a8bff3ebd8063efec5c262048,146268,2,362,60,101,0,0,195713,13999,true,reference-only; measured original p1 blank; p2 filled instruction sample excluded; no full text or geometry distributed
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2026-12-31T23:23:05+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/kosodatekyoiku/kodomo/teateiryo/haraimodoshi.html"
source_title: 練馬区 ひとり親家庭等医療費助成（マル親）の払い戻し（償還払い）申請
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-single-parent-medical-reimbursement,練馬区 ひとり親家庭等医療助成費支給申請兼請求書,"https://www.city.nerima.tokyo.jp/kosodatekyoiku/kodomo/teateiryo/haraimodoshi.files/50603maruoya_haraimodoshi.pdf",517d8806c3af34bf84e5d1a5d0789df0f6bd45d5eb7294bc8c4d89bdf4191b7d,432682,2,902,98,525,0,0,605804,40754,true,reference-only; measured original p1 blank; p2 filled instruction sample excluded; no full text or geometry distributed
```



## 2027-01-01 00:15 JST 巡回 — 練馬区 高齢者の日常生活支援・住宅改修

練馬区公式の紙おむつ等（2026年11月11日更新）、寝具乾燥・クリーニング事業と出張調髪（各2026年4月1日更新）、車いす・介護用ベッドの短期貸出（2025年4月1日更新）、住宅改修予防給付（2026年3月18日更新）の現行PDFリンクから5申請原本を取得した。原本6頁をローカル表示で確認し、紙おむつ登録申請書の第2頁は記入説明のみであるため計測対象外とした。他4原本は各1頁の未記入様式であり、全5未記入頁のみ計測した。住宅改修の申請書は設備改修の公式案内にも別URLで掲載され、実取得のSHA256・全バイトが同一であったため重複登録しない。制度ごとの対象・添付・窓口・着工前申請の要件は各公式案内で確認し、区処理欄と申請者欄を区別する。

原PDF 515,662 B（原本6頁）、未記入の観測対象5頁、抽出文字3,409、スパン541、get_drawings辞書1,085、rawdict画像ブロック0、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書を型付きJSON構造へ正規化し、固定Ironmate TOON 1,807,323 B → zlib9 113,021 B、5/5で抽出構造・TOON再生成バイト・圧縮復元完全一致。pagesは原本頁数であり他の抽出集計は未記入頁のみである。画像/OCR、選択肢・注意事項の網羅性、原字形・印刷再現、提出適否は未検証。get_drawings辞書数は意味上の枠線数ではない。既登録332原本のID・URL・SHA256と重複なし、累計337原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止しリンク元URLの連絡を求めるため、連絡未実施の参照登録として原PDF・全文・画像・座標・フォント・個人情報を再配布せず、公式参照識別子・SHA256・集計値のみ記録する。世田谷区の国保脱退届およびさくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T00:24:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/kamiomutsu.html"
source_title: 練馬区 高齢者等の紙おむつなどの支給
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-elderly-diaper-registration,練馬区 高齢者等紙おむつ等受給者登録申請書,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/kamiomutsu.files/0703272.pdf",2320a87c8890fa58802ebc7875409421747c43f457e9ef238e4a3ed2d252aa8e,128752,2,877,144,458,0,0,576676,32746,true,reference-only; measured original p1 blank; p2 instruction-only page excluded; no full text or geometry distributed
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T00:24:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/futon.html"
source_title: 練馬区 高齢者寝具乾燥・クリーニング事業
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-elderly-bedding-service,練馬区 高齢者寝具乾燥・クリーニング事業利用申請書,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/futon.files/sinnsei.pdf",52758a51810d7e08fdbeace155e293c646c33bfb1da456fb378d46a5df25b730,89074,1,598,98,157,0,0,295759,17852,true,reference-only; measured 1 blank page; no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T00:24:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/shucchochohatsu.html"
source_title: 練馬区 高齢者の出張調髪サービス
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-elderly-haircut-service,練馬区 出張調髪利用申請書,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/shucchochohatsu.files/sinsei.pdf",1c4708b9d6537a25ce428fbc6baaae736f65d74c2c113bfa515b054d4265461f,79061,1,442,102,135,0,0,250665,14729,true,reference-only; measured 1 blank page; no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T00:24:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/wheelchair_bed.html"
source_title: 練馬区 車いす・介護用ベッドの貸し出し（短期）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-wheelchair-bed-loan,練馬区 車いす等貸与申請書,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/wheelchair_bed.files/2025032501.pdf",147eff5e8079bdbf0fbd1f8fece25ab2f299c8b9760c37b07b85969451fb0127,88558,1,642,97,84,0,0,259330,20140,true,reference-only; measured 1 blank page; no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T00:24:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/jutaku/yobo_kaishu.html"
source_title: 練馬区 自立支援住宅改修給付　予防給付
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-elderly-independent-home-renovation,練馬区 高齢者自立支援住宅改修給付申請書,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/jutaku/yobo_kaishu.files/2704jiritusinseisyo.pdf",87afcbddf5eeddf97809662c1f3154db95c5410eea9299b0ed472079f7e64e3e,130217,1,850,100,251,0,0,424893,27554,true,reference-only; measured 1 blank page; no full text or geometry distributed; original untouched
```



## 2027-01-01 01:15 JST 巡回 — 練馬区 住宅改修の工事計画・補聴器・見守りICT助成

練馬区公式の住宅改修予防給付（2026年3月18日更新）、高齢者聞こえのコミュニケーション支援事業（2024年9月18日更新、現行掲載の令和7年4月申請書）、見守りICT機器導入費用助成（2026年12月1日更新）の現行PDFリンクから工事計画書、補聴器購入費用助成申請書、ICT助成申請兼請求書（高齢者用・障害者用の別様式）及び委任状の5原本を取得した。原本9頁をローカル表示で確認し、すべて未記入用である。計画書背面は図面欄、補聴器申請背面は検査結果の貼付欄、ICT申請背面は添付書類欄であり、未記入の原本頁として計測した。別リンクの記入見本・チラシ・事業者の外部資料・旧制度様式は登録しない。区の処理欄、医師意見欄、代理人欄及び申請者欄を区別し、工事前申請・医師意見・代理委任等の要件は公式案内で確認する。

原PDF 554,817 B（原本9頁・未記入9頁）、抽出文字3,372、スパン464、get_drawings辞書620、rawdict画像ブロック0、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書を型付きJSON構造へ正規化し、固定Ironmate TOON 1,481,758 B → zlib9 99,547 B、5/5で抽出構造・TOON再生成バイト・圧縮復元完全一致。画像/OCR、選択肢・注意事項の網羅性、原字形・印刷再現、提出適否は未検証。get_drawings辞書数は意味上の枠線数ではない。既登録337原本のID・URL・SHA256と重複なし、累計342原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止しリンク元URLの連絡を求めるため、連絡未実施の参照登録として原PDF・全文・画像・座標・フォント・個人情報を再配布せず、公式参照識別子・SHA256・集計値のみ記録する。世田谷区の国保脱退届およびさくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T01:18:45+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/jutaku/yobo_kaishu.html"
source_title: 練馬区 自立支援住宅改修給付　予防給付
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-elderly-renovation-prevention-plan,練馬区 高齢者自立支援住宅改修給付工事計画書（予防給付）,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/jutaku/yobo_kaishu.files/2704jiritukeikakusyo.pdf",44740748f286dcccf1202625dc3e410c3edf0878d452fe9d0a5d5e183a478b15,84027,2,476,99,2,0,0,181176,13450,true,reference-only; measured 2 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T01:18:45+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/20210419134246065.html"
source_title: 練馬区 高齢者聞こえのコミュニケーション支援事業（補聴器購入費用助成）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-elderly-hearing-aid-grant,練馬区 高齢者聞こえのコミュニケーション支援事業 補聴器購入費用助成申請書,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/20210419134246065.files/R70401sinseisyo.pdf",d24b5b4c364b1d2860df61e766df08329eb1e7b61ad27c0b92dd9c413e340c87,178704,2,797,66,33,0,0,253579,21234,true,reference-only; measured 2 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T01:18:45+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/mimamoriict.html"
source_title: 練馬区 見守りICT機器導入費用の助成
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-monitoring-ict-grant,練馬区 見守りICT機器導入費用助成事業申請書兼請求書,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/mimamoriict.files/040328.pdf",40e649cbaee23a27b4d952e782e217accdcb33a3c9865ba4d757eaaa3a017c05,115543,2,761,123,286,0,0,435561,27425,true,reference-only; measured 2 blank page(s); no full text or geometry distributed; original untouched
  nerima-monitoring-ict-disability-grant,練馬区 見守りICT機器導入費用助成事業申請書兼請求書（障害者用）,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/mimamoriict.files/Shougaisinnsei.pdf",1d01f266d5459e527c32e5594a1da8a8b8cb914538ba93227f4352e9adcc611a,123897,2,810,126,299,0,0,457015,29061,true,reference-only; measured 2 blank page(s); no full text or geometry distributed; original untouched
  nerima-monitoring-ict-proxy,練馬区 見守りICT機器導入費用助成委任状,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/nichijo/mimamoriict.files/ininjou.pdf",098aa89c98231f0df9bcebb17b77b183eed9494c9012f442c2ee64a9ba3ea3bf,52646,1,528,50,0,0,0,154427,8377,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```



## 2027-01-01 02:15 JST 巡回 — 練馬区 福祉用具購入費（償還払い・受領委任払い）

練馬区公式の福祉用具購入費支給申請（償還払い・受領委任払い）の現行掲載ページ（いずれも2027年1月1日更新）から、償還払いの支給申請書と請求書、受領委任払いの承認申請書・支給申請書・請求書を取得した。5原本6頁をローカル表示で確認し、すべて未記入用（償還払い申請背面は追加品目欄）。記入見本・案内・別リンクの委任状は今回の集計に含めない。固定印字と個人欄を区別し、添付資料・承認手順・提出経路は公式案内で確認する。

原PDF 100,821 B（6頁）、抽出文字5,023、スパン715、get_drawings辞書2,030、rawdict画像ブロック59、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書の型付きJSON構造に対して、固定Ironmate TOON 2,838,385 B → zlib9 159,156 B、5/5で抽出構造・TOON再生成バイト・圧縮復元完全一致。画像部分は計測対象構造から除外し、OCR、選択肢・注意事項の網羅性、原字形・印刷再現、提出適否は未検証。get_drawings辞書数は意味上の枠線数ではない。既登録342原本のID・URL・SHA256と重複なし、累計347原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止しリンク元URLの連絡を求めるため、連絡未実施の参照登録として原PDF・全文・画像・座標・フォント・個人情報を再配布せず、公式参照識別子・SHA256・集計値のみ記録する。世田谷区の国保脱退届およびさくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T02:20:49+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougukounyuuhi.html"
source_title: 練馬区 福祉用具購入費支給申請（償還払い）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-equipment-reimbursement-application,練馬区 介護保険 居宅介護（介護予防）福祉用具購入費支給申請書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougukounyuuhi.files/syoukansinsai.pdf",6196813194f541922fb373a2592cb33e418ef10080ae78afda00d8e5b9328c91,16544,2,1837,251,980,59,0,1182855,62095,true,reference-only; measured 2 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-equipment-reimbursement-claim,練馬区 介護保険福祉用具購入費請求書（償還払い）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougukounyuuhi.files/202301seikyuusyo.pdf",844116377820d833b0021dd52bc171e949982eca01f65b0c45e8b034d0f0c9ef,56707,1,499,48,35,0,0,170534,15975,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T02:20:49+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougujuryouinin.html"
source_title: 練馬区 福祉用具購入費支給申請（受領委任払い）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-equipment-delegated-approval,練馬区 介護保険居宅介護（介護予防）福祉用具購入費受領委任払い承認申請書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougujuryouinin.files/syouninsinsei.pdf",632ad34973d264436b75215e0419651fd4420df42bc59f5af4cc04975d552e47,8172,1,987,151,428,0,0,578916,32020,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-equipment-delegated-application,練馬区 介護保険福祉用具購入費支給申請書（受領委任払い用）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougujuryouinin.files/sikyusinsei.pdf",b1ee929f2d8bb35ac62e1d8d69f81ea5ecbb29e75cad514c223fba33c91445dc,13209,1,955,175,300,0,0,505397,27573,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-equipment-delegated-claim,練馬区 福祉用具購入費請求書（受領委任払い用）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougujuryouinin.files/seikyusyojuryouinin.pdf",2ec684bb7e1b554fe19e0ca644406735379bdcce051365e2e7ab9822d9564c33,6189,1,745,90,287,0,0,400683,21493,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```


## 2027-01-01 03:15 JST 巡回 — 練馬区 住居確保給付金（家賃補助）の求職・就職報告

練馬区公式の住居確保給付金（家賃補助）案内（2026年9月1日更新）の現行掲載から、求職活動等状況報告書、職業相談確認票、常用就職届（様式6）の3原本を確認した。公式PDFをブラウザ表示して各1頁の全体を目視し、すべて未記入用（氏名・住所、日付、確認欄、選択欄、就職先等の記入欄は空欄）。常用就職活動状況報告書は記入例の存在を検出したため今回採用しない。入居住宅に関する状況通知書も画像部分・未記入範囲の確認が未完了のため保留する。既登録の福祉タクシー・自動車燃料費の同趣旨の別URLは追加しない。

原PDF 558,801 B（3頁）、抽出文字2,407、スパン269、get_drawings辞書674、rawdict画像ブロック4、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書を型付きJSON構造へ正規化し、固定Ironmate TOON 1,155,544 B → zlib9 78,384 B、3/3で抽出構造・TOON再生成バイト・圧縮復元完全一致。原本と抽出構造は別物であり、画像部分、OCR、選択肢・注意事項の網羅性、原字形・印刷再現、提出適否は未検証。get_drawings辞書数は意味上の枠線数ではない。既登録347原本のID・URL・SHA256と重複なし、累計350原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止しリンク元URLの連絡を求めるため、連絡未実施の参照登録とし、原本・原文・画像・座標・フォント・個人情報を再配布しない。公式参照識別子・照合ハッシュ・集計値のみ記録する。世田谷区の国保脱退届・さくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T03:15:00+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/kurashi/jinken/komatta/jyukyokakuhokyuhukin.html"
source_title: 練馬区 住居確保給付金（家賃補助）のご案内
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-housing-benefit-job-search-report,練馬区 住居確保給付金 求職活動等状況報告書,"https://www.city.nerima.tokyo.jp/kurashi/jinken/komatta/jyukyokakuhokyuhukin.files/kyusyokuhoukoku.pdf",0992ddad7de1307a552ef38939f48bdb4e99d6c6f0a03acbebfe2e3d71fb3e6a,308760,1,847,84,12,2,0,263319,24199,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-housing-benefit-occupational-consultation,練馬区 住居確保給付金 職業相談確認票,"https://www.city.nerima.tokyo.jp/kurashi/jinken/komatta/jyukyokakuhokyuhukin.files/syusyokukakunin.pdf",334004bb8e3ea514ca23f887669fdf45c602792b1e29609fd60cd54b422df773,243370,1,923,112,280,2,0,463521,28347,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-housing-benefit-employment-notice,練馬区 住居確保給付金 常用就職届,"https://www.city.nerima.tokyo.jp/kurashi/jinken/komatta/jyukyokakuhokyuhukin.files/20260701.pdf",f896febad1ee61ce3fe21718717990d3e288d0f3c14e327119d5dbafa6ad84e8,6671,1,637,73,382,0,0,428704,25838,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```


## 2027-01-01 04:15 JST 巡回 — 練馬区 福祉用具購入費の条件付添付書類・軽度者貸与確認申請

練馬区公式の福祉用具購入費支給申請（償還払い・受領委任払い、2027年1月1日更新）および軽度者の福祉用具貸与に係る確認申請（2024年9月3日更新）の現行リンクから、福祉用具購入費の受領委任状、被保険者死亡時の請求申立書、2回目給付理由書、排せつ予測支援機器確認調書、軽度者の福祉用具貸与に係る確認申請書の5原本を確認した。公式PDFビューアで全6頁を目視し、いずれも未記入用（軽度者確認申請の背面は判断基準の選択欄、表面には区の処理欄及び固定番号印字がある）。2回目理由書・排せつ予測機器確認調書は受領委任払いの別URLと原本SHA256がそれぞれ完全一致したため、重複登録しない。記入例・案内等は除外した。

原PDF 117,432 B（6頁）、抽出文字4,810、スパン378、get_drawings辞書1,605、rawdict画像ブロック1、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書を型付きJSON構造へ正規化し、固定Ironmate TOON 2,478,294 B → zlib9 158,384 B、5/5で抽出構造・TOON再生成バイト・圧縮復元完全一致。画像部分・OCR、選択肢・注意事項の網羅性、原字形・印刷再現、提出適否は未検証。get_drawings辞書数は意味上の枠線数ではない。既登録350原本のID・URL・SHA256と重複なし、累計355原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止しリンク元URLの連絡を求めるため、連絡未実施の参照登録とし、原PDF・全文・画像・座標・フォント・個人情報は再配布せず、公式参照識別子・照合ハッシュ・集計値のみ記録する。世田谷区の国保脱退届およびさくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T04:17:10+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougukounyuuhi.html"
source_title: 練馬区 福祉用具購入費支給申請（償還払い）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[4]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-equipment-reimbursement-proxy,練馬区 介護保険福祉用具購入費受領委任状,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougukounyuuhi.files/202204ininnjou.pdf",0b80e1fefb11a4da9604243487a5ca36e0870c89d00dd067e05bd2295daed576,45899,1,330,27,7,0,0,99796,6024,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-equipment-deceased-claim-declaration,練馬区 介護給付費に係る請求申立書（福祉用具購入費）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougukounyuuhi.files/mousitatesyo-yougu.pdf",d316ba021db110ffbf754b8b86c016aeeaeb025529a22e5c7e23dceec1017990,35167,1,370,56,41,0,0,150781,12875,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-equipment-repeat-benefit-reason,練馬区 介護保険特定福祉用具購入費2回目給付理由書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougukounyuuhi.files/nikaimekyuuhu.pdf",5ed51868cf2450e48fa1af29c1347ccf01d022b63309d8871b9eb1e58acecabc,8937,1,615,33,70,1,0,207729,17489,true,reference-only; measured 1 blank page(s); same original also linked by delegated-payment page; no full text or geometry distributed; original untouched
  nerima-care-equipment-excretion-prediction-confirmation,練馬区 排せつ予測支援機器確認調書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/yougukounyuuhi.files/202208haisetuyosoku.pdf",4b534853925600c9146418191b74f08ef84337aba2cd9caa921388430994c06e,6647,1,827,58,189,0,0,377067,24640,true,reference-only; measured 1 blank page(s); same original also linked by delegated-payment page; no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T04:17:10+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/keidosha.html"
source_title: 練馬区 軽度者の福祉用具貸与に係る確認申請（軽度者申請）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-equipment-exceptional-lending-application,練馬区 介護保険 軽度者の福祉用具貸与に係る確認申請書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/keidosha.files/20240903keidosha.pdf",faa359587d61c4a8b0c909ca2bdcbb78486b379cb293b63b69c95009d28cf024,20782,2,2668,204,1298,0,0,1642921,97356,true,reference-only; measured 2 blank page(s); no full text or geometry distributed; original untouched
```


## 2027-01-01 05:15 JST 巡回 — 練馬区 居宅・介護予防サービス計画届出と被保険者証等再交付

練馬区公式の居宅サービス計画作成依頼（変更）、小規模多機能・看護小規模多機能用、依頼取下げ、介護予防サービス計画作成・介護予防ケアマネジメント依頼（変更・終了）の各案内（2027年1月1日更新）、被保険者証・負担割合証再交付申請（2026年12月22日更新）の現行リンクを確認した。小規模多機能・取下げ・介護予防は検索時の旧バージョンを採らず、2027年1月の現行様式を採用した。すべて公式PDFビューアで各1頁の未記入用を確認し、記入例・注意書きは除外した。

原PDF 357,239 B（5頁）、抽出文字4,150、スパン570、get_drawings辞書1,388、rawdict画像ブロック1,898、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書を型付きJSON構造へ正規化し、固定Ironmate TOON 2,511,940 B → zlib9 153,047 B、5/5で抽出構造・TOON再生成バイト・圧縮復元完全一致。画像部分・OCRは対象外であり、画像ブロック数と描画辞書数は意味上の図形や枠線の数ではない。全必須項目・選択肢の完全性、原字形・印刷再現、提出適否は未検証。既登録355原本のID・URL・SHA256と重複なし、累計360原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止しリンク元URLの連絡を求めるため、連絡未実施の参照登録とし、原PDF・全文・画像・座標・フォント・個人情報は再配布せず、公式参照識別子・照合ハッシュ・集計値のみ記録する。世田谷区国保脱退届・さくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T05:25:11+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/plan-todokede.html"
source_title: 練馬区 居宅サービス計画作成依頼（変更）届出書
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-plan-home-request-change,練馬区 居宅サービス計画作成依頼（変更）届出書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/plan-todokede.files/01a_202104_kyotaku.pdf",f7aa8fb04ec71131518863f1873df80da46a5c3b7c20fe6feefef17c54c7442a,14033,1,757,129,290,190,0,427224,24370,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T05:25:11+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/plan-shoukibo.html"
source_title: 練馬区 居宅サービス計画作成依頼（変更）届出書（小規模多機能・看護小規模多機能用）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-plan-small-multifunction-request-change,練馬区 居宅サービス計画作成依頼（変更）届出書（小規模多機能・看護小規模多機能）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/plan-shoukibo.files/02a_202701_syoutaki.pdf",69aabf86ecbc6490f8c088af845bac863277c37c097d5f5abafa80659186ed0a,150396,1,1239,160,258,1147,0,548302,40968,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T05:25:11+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/plan-torisage.html"
source_title: 練馬区 居宅サービス計画作成依頼取下届
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-plan-home-withdrawal,練馬区 居宅サービス計画作成依頼等取下届,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/plan-torisage.files/03a_202701_torisage.pdf",faf705bc722d61318e77588873e075c8d1251186b83edc3e8ec1d9744d31a8c1,59684,1,425,70,113,0,0,212727,14675,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T05:25:11+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/kaigoyoboutodokedesy.html"
source_title: 練馬区 介護予防サービス計画作成・介護予防ケアマネジメント依頼（変更・終了）届出書
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-plan-preventive-request-change-end,練馬区 介護予防サービス計画作成・介護予防ケアマネジメント依頼（変更・終了）届出書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/kaigoyoboutodokedesy.files/04a_202701_yobou.pdf",062a063a361ab73029e86de4617649af34785a724816e4238c2255e1643baa07,109742,1,1084,103,338,190,0,524963,33520,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T05:25:11+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/saikoufu.html"
source_title: 練馬区 介護保険被保険者証・負担割合証再交付申請書
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-insured-ratio-certificate-reissue,練馬区 介護保険 被保険者証・負担割合証再交付申請書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/saikoufu.files/0409saikouhu.sinnseisyo.pdf",80df7f235bcdede70f3f38f7d7a5aaebe135cf541694ca4f6c15193249fae567,23384,1,645,108,389,371,0,798724,39514,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```


## 2027-01-01 06:15 JST 巡回 — 練馬区 介護保険認定・資格異動・送付先・入所・住所地特例

練馬区公式の要介護認定・要支援認定申請書案内（2026年10月27日更新、令和8年4月改訂様式）、介護保険資格取得・喪失届および住所地特例に係る届出書（2026年12月23日更新）、送付先設定（解除）申請書（2026年4月1日更新）、特別養護老人ホーム入所申込書（2022年4月1日更新、同月版標準様式）の現行リンクを確認した。資格異動届は公式案内に定める限定事由に用いる様式であり、通常の転入・転居等に一律提出を求めるものではない。公式PDFのページ描画で全7頁を確認し、送付先設定申請の裏面1頁は固定の注意事項で記入欄がないため集計対象外、残り6頁を未記入の申込・届出用として観測した。住所地特例届は検索側の描画で日本語文字が欠けたため公式PDFビューアでも確認し、文字と未記入欄が表示された。原本SHAは7頁を含む全原本の値、抽出値は6頁のみである。

原PDF 1,640,811 B（5原本7頁中、測定6頁）、抽出文字5,318、スパン1,228、get_drawings辞書3,095、rawdict画像ブロック1,687、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書を型付きJSON構造へ正規化し、固定Ironmate TOON 4,141,212 B → zlib9 239,924 B、5/5で抽出構造・TOON再生成バイト・圧縮復元完全一致。画像部分・OCRは対象外であり、画像ブロック数と描画辞書数は意味上の図形・枠線数ではない。全必須項目・選択肢の完全性、原字形・印刷再現、提出適否は未検証。既登録360原本のID・URL・SHA256と重複なし、累計365原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止しリンク元URLの連絡を求めるため、連絡未実施の参照登録とし、原PDF・全文・画像・座標・フォント・個人情報は再配布せず、公式参照識別子・照合ハッシュ・集計値のみ記録する。世田谷区国保脱退届・さくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T06:26:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/nintei-shinsei.html"
source_title: 練馬区 要介護認定・要支援認定申請書
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-support-certification-application,練馬区 要介護認定・要支援認定申請書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/nintei-shinsei.files/20260401sinnseishopdf2.pdf",23ef5ba075f24d240fb7e59a75b1759db49cac3f9c659c5fff636b4b7d6ed4dd,997857,1,1435,164,287,0,0,628176,50799,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T06:26:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/kaigo-shikaku.html"
source_title: 練馬区 介護保険 資格取得・喪失届
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-insurance-qualification-status-notice,練馬区 介護保険資格取得・異動・喪失届,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/kaigo-shikaku.files/shikakusyutoku_PDF_0409.pdf",fc737ad05ee4d23255c704c28b8510caa494b2b961826484b2caa7a08091a132,122267,1,578,170,459,341,0,660054,34678,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T06:26:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/kaigo_souhusaki.html"
source_title: 練馬区 介護保険 送付先設定（解除）申請書
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-mailing-destination-application,練馬区 介護保険送付先設定（解除）申請書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/kaigo_souhusaki.files/shinseisyo_R8.4.1.pdf",70fff4aab3357d9566812ce0b93b00ccd37862cda94244cc01b093fa2903fe56,219771,1,578,90,1318,9,0,1001542,46273,true,"reference-only; measured 1 blank page(s); original 2 pages, static caution page 2 excluded; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T06:26:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/nyuusho.html"
source_title: 練馬区 特別養護老人ホーム入所申込書
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-nursing-home-admission-application,練馬区 特別養護老人ホーム入所申込書（練馬区標準様式）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/nyuusho.files/tokuyoumousikomisyo.pdf",bb5c9c98239b209a2c194d57dd2da92594c95ac243655352dd9f87fc63169783,267313,2,2134,652,576,595,0,1205684,76430,true,reference-only; measured 2 blank page(s); no full text or geometry distributed; original untouched
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T06:26:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/shinsei.html"
source_title: 練馬区 介護保険 住所地特例に係る届出書（被保険者向け）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-address-exception-notice,練馬区 介護保険住所地特例適用・変更・終了届,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/shinsei.files/0409.pdf",07111a0ece850479bb1b1c023f557bd5707c0adda96e67d554cb07ea618216e9,33603,1,593,152,455,742,0,645756,31744,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```


## 2027-01-01 07:15 JST 巡回 — 練馬区 介護保険住宅改修費（償還払い）

練馬区公式「介護保険住宅改修費支給（償還払い）」（2027年1月1日更新）の現行リンクから、住宅改修費事前承認申請書、住宅改修承諾書、住宅改修費支給申請書、住宅改修工事完了報告書、請求書の5原本を確認した。事前承認申請書・支給申請書は検索で得た旧URLでなく、公式案内の2027年1月現行版を採用した。各1頁を公式PDFビューアで目視し、いずれも未記入用である（2申請書の保険者番号は様式固定の印字、個人記入欄には記入なし）。受領委任払い用・自立支援住宅改修給付（予防給付・設備給付）とは区別し、案内や記入例は採録しない。

原PDF 226,206 B（5頁）、抽出文字3,186、スパン302、get_drawings辞書604、rawdict画像ブロック690、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書を型付きJSON構造へ正規化し、固定Ironmate TOON 1,308,073 B → zlib9 87,494 B、5/5で抽出構造・TOON再生成バイト・圧縮復元完全一致。画像部分・OCRは対象外であり、描画辞書数と画像ブロック数は意味上の枠線数や図形数ではない。全必須項目・選択肢の完全性、原字形・印刷再現、提出適否は未検証。既登録365原本のID・URL・SHA256と重複なし、累計370原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）は転載・複製を原則禁止しリンク元URLの連絡を求めるため、連絡未実施の参照登録とし、原PDF・全文・画像・座標・フォント・個人情報は再配布せず、公式参照識別子・照合ハッシュ・集計値のみ記録する。世田谷区国保脱退届・さくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T07:17:38+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhi.html"
source_title: 練馬区 介護保険住宅改修費支給（償還払い）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-renovation-reimbursement-preapproval,練馬区 介護保険 居宅介護（介護予防）住宅改修費事前承認申請書（償還払い用）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhi.files/202701syoukanjizen.pdf",f007fad2a2d2df4e9d8b0e0a6f4e552dd97eab74ea0314478c939c146bb6b290,18343,1,914,86,239,292,0,413496,24664,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-renovation-owner-consent,練馬区 住宅改修承諾書,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhi.files/04zyukai-syodakusyo.pdf",f301661d88385b532b50162a81b8db3732b3009bd5a84845504162e712e4c080,46344,1,568,31,12,0,0,162540,12694,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-renovation-reimbursement-application,練馬区 介護保険 居宅介護（介護予防）住宅改修費支給申請書（償還払い用）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhi.files/202701syokanjigopdf.pdf",66e57c3d6e3a30b5e491099b45266e6ea376045344175585e23cc58ecfcf387b,21485,1,914,81,313,398,0,454834,27495,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-renovation-reimbursement-completion-report,練馬区 介護保険住宅改修工事完了報告書（償還払い）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhi.files/202204kannryouhoukokusyo.pdf",23295dbb36dd410bcf9a51bc20fa4c87322773203f37169cac1d483cf47b377d,78952,1,293,55,5,0,0,105393,6662,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-renovation-reimbursement-claim,練馬区 介護保険住宅改修費請求書（償還払い）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhi.files/202301seikyuusyo.pdf",b149fc92fc284dc948b69b5808941a2376db2f9172b8d59e8e767a7989fe016d,61082,1,497,49,35,0,0,171810,15979,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```


## 2027-01-01 09:15 JST 巡回 — 練馬区 介護保険住宅改修費（受領委任払い）

練馬区公式「介護保険住宅改修費支給（受領委任払い）」（2027年1月1日更新）の現行PDFリンクから、事前承認申請書、住宅改修承諾書、支給申請書、工事完了報告書、請求書の5原本を再取得した。2027年1月の受領委任払い用の現行様式として確認し、前回の償還払いとは区別する。08:15巡回で5原本の全頁を日本語表示付きで目視し、いずれも未記入用と確認した。09:15巡回の原本SHA256はその5件と完全一致し、申請書2件の保険者番号は様式固定の印字であり個人欄は空白、請求書の口座欄等も未記入。承諾書は償還払い案内の既登録原本と同題だが、現行公式案内の別URL・別SHAである（同一制度の別原本）。案内文・記入例・理由書は今回の対象から除いた。

原PDF 57,552 B（5頁）、抽出文字3,421、スパン383、get_drawings辞書742、rawdict画像ブロック925、置換文字0。ページ寸法・回転、文字ブロックおよびネイティブ描画辞書をメモリ内で型付きJSON互換構造に正規化（浮動小数点は厳密なhex文字列、tupleとPyMuPDF型を区別）し、Aoi固定Ironmate TOON 2,859,518 B → zlib9 98,823 B、5/5で正規化構造のJSONバイト・TOON再生成バイト・圧縮復元が完全一致。今回の型付き正規化による測定であり、原PDFの圧縮率や画像・OCR再現を示さない。画像ブロックと描画辞書の数は意味上の図形や枠線数ではない。全必須項目・選択肢の完全性、原字形・印刷再現、提出適否は未検証。既登録370原本のID・URL・SHA256との重複なし、累計375原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）の転載・複製制限とリンク元URL連絡の記載を再確認した。連絡未実施につき参照登録に限り、原PDF、全文、座標、画像、フォント、個人情報は保存・再配布せず、出典識別子・ハッシュ・集計値だけ記録する。世田谷区国保脱退届・さくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T09:19:12+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhijury.html"
source_title: 練馬区 介護保険住宅改修費支給（受領委任払い）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-renovation-delegated-preapproval,練馬区 介護保険 居宅介護（介護予防）住宅改修費事前承認申請書（受領委任払い用）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhijury.files/202701jyuryouininjizenpdf.pdf",8f4f6dc6e58d602c3c7c904ff7cae2d589d396095f0b5d83bc2e060affe323a8,18924,1,977,97,278,292,0,866839,29516,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-renovation-delegated-owner-consent,練馬区 住宅改修承諾書（受領委任払い案内の現行版）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhijury.files/202701syoudakusyoPDF.pdf",e28405256848c7ba8413476fb1adc1dc8991b8e3d1e3ddc70d1afb29d841a50e,4657,1,504,31,10,0,0,301426,10234,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-renovation-delegated-application,練馬区 介護保険 居宅介護（介護予防）住宅改修費支給申請書（受領委任払い用）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhijury.files/202701jyuryouininjigopdf.pdf",1232b9c944ff9c38617fce3604edf3718620c0bbf4f0e3e6776723b2d5fc2339,17577,1,1055,111,316,283,0,956763,32479,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-renovation-delegated-completion-report,練馬区 住宅改修工事完了報告書（受領委任払い用）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhijury.files/202701koujikannryouhoukokusyopdf.pdf",f23f1988adc9d481e763fac17497d4c9e24ef0d6757f0f1426de3ea6d5cc59a4,4671,1,362,68,8,0,0,257561,9548,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
  nerima-care-renovation-delegated-claim,練馬区 介護保険住宅改修費請求書（受領委任払い）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/juutakukaisyuuhijury.files/202701seikyuusyopdf.pdf",1a67600a80ff2fe3727671801f407fbdbffbd916ea56245e2881d1ae93100b43,11723,1,523,76,130,350,0,476929,17046,true,reference-only; measured 1 blank page(s); no full text or geometry distributed; original untouched
```


## 2027-01-01 10:15 JST 巡回 — 練馬区 ケアプラン認定資料請求・自立支援住宅設備改修・住所地特例施設連絡

練馬区公式「ケアプラン作成のための要介護・要支援認定関係資料の提供について」（2025年4月30日更新）、「自立支援住宅改修給付　設備改修」（2025年4月1日更新）、「介護保険　住所地特例対象施設 入所・退所連絡票（事業者向け）」（2023年10月25日更新）の現在の添付PDFから、認定資料請求書・在職証明書、設備改修工事計画書・承諾書、施設入退所連絡票の5原本を確認した。記載日は公式案内の更新日で、様式の施行日とは扱わない。ケアプラン資料請求書と施設連絡票は事業者用であり、本人による介護保険認定申請・住所地特例届とは区別する。設備改修は既登録の予防給付および介護保険住宅改修費と区別する。全7頁を公式PDFの日本語表示で目視し、未記入の提出欄6頁を測定した。認定資料請求書の裏面（遵守事項）は除き、表の被保険者番号の固定印字・例示住所は様式の説明で個人記入ではない。在職証明書は未記入10片の1頁、設備工事計画書の裏面は未記入の図面欄。予防給付の別承諾書は目視表示で字形を確認できず保留とした。実際の被保険者の認定資料は取得しない。

原PDF 436,601 B（全7頁、測定6頁）、抽出文字4,620（空白を含む）、スパン488、get_drawings辞書698、rawdict画像ブロック0、置換文字0。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書をメモリ内の型付きJSON互換構造に正規化（浮動小数点を厳密なhex値と型で保持し、tupleとPyMuPDF型を区別）、Aoi固定Ironmate TOON 4,139,129 B → CCCCの正規DEFLATE level 9 134,921 B（CaChereCyCle commit `c390b44a2bd54b01730cafef90fa11426742d22d`、`cccc.py` blob `b51f71630b195efa58d300a6e0650c7c4150d277` の `DeflateWriter`・`inflate_verified` を入出力BytesIOで使用）。5/5で正規化構造のJSONバイト・TOON再生成バイト・独立した元TOON SHA256と復元バイトが完全一致した。原PDF自体の圧縮やOCR・画像再現、入力必須項目や原字形、印刷再現、提出適否の完全性は未検証。描画辞書数は意味上の図形・枠線数ではない。既登録375原本のID・URL・SHA256と新規5件相互に重複なし、累計380原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）の転載・複製制限とリンク元URL連絡の記載を再確認し、連絡未実施の参照登録に限る。原PDF・抽出全文・座標・画像・フォント・個人情報は保存・再配布せず、公式参照識別子・照合ハッシュ・集計値のみ記録する。世田谷区国保脱退届・さくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T10:22:35+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/shiryoteikyo.html"
source_title: 練馬区 ケアプラン作成のための要介護・要支援認定関係資料の提供について
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-plan-certification-record-request,練馬区 ケアプラン作成のための認定資料請求書（事業者用）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/shiryoteikyo.files/shiryoseikyusho20250424.pdf",6021b40002d418984adfe271004e40f8ec7ccd4ad9596f1ce5fc45b5d33d7b86,148448,1,1091,130,401,0,0,1239876,40349,true,"reference-only; measured 1 blank page(s); original 2 pages, reverse static compliance instructions page 2 excluded; fixed insurer-number prefix and example address are preprinted; no full text or geometry distributed; original untouched"
  nerima-care-plan-employment-certificate,練馬区 在職証明書（ケアプラン認定資料請求用）,"https://www.city.nerima.tokyo.jp/dl/kaigohoken/service/shiryoteikyo.files/zaishokushomeisho202504.pdf",b2de66bddb058d98db2b9a04f4fe3bad6e3674e4b4e8c7f7a5ebd3d5582fdf8e,65436,1,791,131,69,0,0,743361,25776,true,"reference-only; measured 1 blank page(s); ten unfilled certificate blocks on one page; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T10:22:35+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/jutaku/setsubi_kaishu.html"
source_title: 練馬区 自立支援住宅改修給付　設備改修
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-elderly-renovation-equipment-plan,練馬区 高齢者自立支援住宅改修給付工事計画書（設備改修）,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/jutaku/setsubi_kaishu.files/04jiritsusien-koujikeikakusyo.pdf",242febd7431fda049491c95e76afeb518765380eff178ee19deeaedfca0cf828,85444,2,1769,128,2,0,0,1196567,36300,true,"reference-only; measured 2 blank page(s); blank plan and reverse drawing fields; no full text or geometry distributed; original untouched"
  nerima-elderly-renovation-equipment-consent,練馬区 高齢者自立支援住宅改修給付承諾書（設備改修）,"https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/jutaku/setsubi_kaishu.files/05jiritsusien-syoudakusyo.pdf",5c99604a84d2e986000d49a5bc43f78fe93bc78ebf39f7106be41a144239de35,62318,1,713,56,0,0,0,487133,15957,true,"reference-only; measured 1 blank page(s); blank consent; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T10:22:35+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/kaigohoken/jigyo/sonota/jyutoku-renraku.html"
source_title: 練馬区 介護保険 住所地特例対象施設 入所・退所連絡票（事業者向け）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-address-exception-facility-transfer-notice,練馬区 介護保険住所地特例対象施設 入所・退所連絡票（事業者向け）,"https://www.city.nerima.tokyo.jp/hokenfukushi/kaigohoken/jigyo/sonota/jyutoku-renraku.files/H31_renrakuhyo_hp.pdf",808e2238514aa900bbec91b32c343340ce9a272bb0a9e0d58d0511d44480ba33,74955,1,256,43,226,0,0,472192,16539,true,"reference-only; measured 1 blank page(s); blank facility notice; no full text or geometry distributed; original untouched"
```


## 2027-01-01 11:15 JST 巡回 — 練馬区 要介護認定の連絡・申請取り下げ・取消

練馬区公式「申請関係」（事業者向け、2025年3月14日更新）の現行添付PDFから、認定申請時の連絡事項、申請取り下げ届（更新・区分変更用）、申請取り下げ届（新規用）、認定取消届の4原本を取得し、全4頁の未記入用様式を日本語表示で目視した。連絡事項は申請時に状況を補足する任意の提出欄で、認定申請書本体や記入例とは区別する。新規用の確認チェック欄も未記入、更新・区分変更用と新規用は別原本、認定取消届も申請取り下げ届とは区別する。公式案内の更新日は様式の施行日とは扱わない。高額介護サービス費は公式案内上、対象者に通知・申請書が送付されるもので公開用空欄PDFを確認できず、介護保険料減額・減免は年度の表示に不整合があるため今回の対象外とした。

原PDF 272,551 B（4頁）、抽出文字1,597（空白を含む）、スパン165、get_drawings辞書281、rawdict画像ブロック1,340、置換文字0。連絡事項PDFのWeb表示で日本語の一部が欠落したため、PyMuPDFのメモリ内日本語表示で空欄と原字形を追加確認した。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書をメモリ内の型付きJSON互換構造へ正規化（浮動小数点を厳密なhex値と型で保持し、tupleとPyMuPDF型を区別）し、Aoi固定Ironmate TOON 1,478,705 B → CCCCの正規DEFLATE level 9 53,331 B（CaChereCyCle commit `c390b44a2bd54b01730cafef90fa11426742d22d`、`cccc.py` blob `b51f71630b195efa58d300a6e0650c7c4150d277` の `DeflateWriter`・`inflate_verified` を入出力BytesIOで使用）。4/4で正規化構造のJSONバイト・TOON再生成バイト・独立した元TOON SHA256と復元バイトが完全一致した。原PDFそのものの圧縮やOCR・画像再現、印刷再現、必須項目・選択肢及び提出適否の完全性は未検証。画像ブロックと描画辞書の個数を意味上の図形・枠線数とは扱わない。既登録380原本のID・URL・SHA256と新規4件相互に重複なし、累計384原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）の転載・複製制限とリンク元URL連絡の記載を確認し、連絡未実施の参照登録に限る。原PDF・抽出全文・座標・画像・フォント・個人情報は保存・再配布せず、公式参照識別子・照合ハッシュ・集計値のみ記録する。世田谷区国保脱退届・さくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T11:17:13+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/kaigohoken/jigyo/nintei/sinnseikannkei.html"
source_title: 練馬区 要介護認定の申請関係（事業者向け）
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[4]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-care-certification-application-contact-note,練馬区 要介護認定申請に伴う連絡事項,"https://www.city.nerima.tokyo.jp/hokenfukushi/kaigohoken/jigyo/nintei/sinnseikannkei.files/rennrakujikou.pdf",6592cab1ec923e2a02e7968fb21a7e0c3928050f6c55dbe3ae2a3aedc0e09e20,12541,1,321,56,178,1340,0,454453,15251,true,reference-only; measured 1 blank page(s); optional communication form; Japanese glyphs visually checked in local render; image blocks not reproduced; no full text or geometry distributed; original untouched
  nerima-care-certification-application-withdrawal-renewal-change,練馬区 介護保険 要介護認定・要支援認定申請取り下げ届（更新・区分変更用）,"https://www.city.nerima.tokyo.jp/hokenfukushi/kaigohoken/jigyo/nintei/sinnseikannkei.files/torisage-hen010501.pdf",52cb8f4bb5ba773811fe705c53b69aa2d7dda4d1e996752602810dba4097571c,64590,1,206,26,29,0,0,193130,7151,true,reference-only; measured 1 blank page(s); renewal/change withdrawal form; no full text or geometry distributed; original untouched
  nerima-care-certification-application-withdrawal-new,練馬区 介護保険 要介護認定・要支援認定申請取り下げ届（新規用）,"https://www.city.nerima.tokyo.jp/hokenfukushi/kaigohoken/jigyo/nintei/sinnseikannkei.files/torisage-sin010501.pdf",9322e1ac8c076d2e24c4aff5ba0dace0ea997c4c975f3aa5d9a9211416627ffd,144499,1,869,53,44,0,0,633316,23708,true,reference-only; measured 1 blank page(s); new application withdrawal and unfilled confirmation checklist; no full text or geometry distributed; original untouched
  nerima-care-certification-cancellation-notice,練馬区 介護保険 要介護認定・要支援認定取消届,"https://www.city.nerima.tokyo.jp/hokenfukushi/kaigohoken/jigyo/nintei/sinnseikannkei.files/torikesi010501.pdf",9134f35046366c45dfe3e7e2e0e30cdbd528a99d314152001e60183c4f172708,50921,1,201,30,30,0,0,197806,7221,true,reference-only; measured 1 blank page(s); certification cancellation form distinct from application withdrawal; no full text or geometry distributed; original untouched
```


## 2027-01-01 12:15 JST 巡回 — 練馬区立敬老館の個人・団体・夜間利用

練馬区公式「敬老館の利用に係る申請書ダウンロード」（2025年4月1日更新）の現行添付PDFから、個人利用申請書、団体登録申請書、団体利用申請書、夜間団体登録申請書、夜間団体利用申請書の5原本を確認した。公式案内の更新日は様式の施行日とは扱わない。個人の利用登録、団体の登録、登録後の利用申請、夜間用の登録・利用は別原本として扱う。全5頁を計測と同じ原PDFバイトからメモリ内で日本語表示して目視し、氏名・住所・関係者情報・利用日等の個人・団体記入欄は未記入と確認した。個人用の自治体名・選択肢は様式固定の印字で選択済みではない。団体構成員名簿そのものや健康情報、本人の書類は取得しない。三原台敬老館の日曜日専用2様式は今回の範囲外、見守り配食の事業者向け募集は利用者本人用と区別し、旧食事サービスの現行制度との対応も未確認のため採録しない。

原PDF 204,858 B（5頁）、抽出文字1,793（空白を含む）、スパン302、get_drawings辞書429、rawdict画像ブロック0、置換文字0。団体登録・夜間団体登録・夜間団体利用のWeb表示で日本語が欠落したため、PyMuPDFの実レンダリングで日本語表示と空欄を追加確認した。ページ寸法・回転・rawdict文字ブロック・ネイティブ描画辞書をメモリ内の型付きJSON互換構造へ正規化（浮動小数点を厳密なhex値と型で保持し、tupleとPyMuPDF型を区別）し、Aoi固定Ironmate TOON 1,914,124 B → CCCCの正規DEFLATE level 9 64,230 B（CaChereCyCle commit `c390b44a2bd54b01730cafef90fa11426742d22d`、`cccc.py` blob `b51f71630b195efa58d300a6e0650c7c4150d277` の `DeflateWriter`・`inflate_verified` を入出力BytesIOで使用）。5/5で正規化構造のJSONバイト・TOON再生成バイト・独立した元TOON SHA256と復元バイトが完全一致した。原PDFそのものの圧縮やOCR・画像再現、原字形・印刷再現、必須項目・選択肢及び提出適否の完全性は未検証。描画辞書数は意味上の図形・枠線数ではない。既登録384原本のID・URL・SHA256と新規5件相互に重複なし、累計389原本候補。練馬区サイトポリシー（https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html）の転載・複製制限及びリンク元URL連絡の記載を直接確認し、連絡未実施の参照登録に限る。原PDF・抽出全文・座標・画像・フォント・個人情報は保存・再配布せず、公式参照識別子・照合ハッシュ・集計値だけ記録する。世田谷区国保脱退届・さくら証の版不整合は保留を継続する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T12:15:15+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/koreisha/keiroukannsinnseisyo.html"
source_title: 練馬区 敬老館の利用に係る申請書ダウンロード
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  nerima-elderly-hall-individual-use-application,練馬区立敬老館 個人利用申請書,"https://www.city.nerima.tokyo.jp/dl/koreisha/keiroukannsinnseisyo.files/keiroukan-kojinnriyour7.pdf",da3595369f60e1fc780e3e551abdac693795a0f52941d3df0b1c2f8557120d1a,141217,1,647,110,124,0,0,639609,21603,true,"reference-only; measured 1 blank page(s); blank personal use registration; preprinted municipality label and choices, no selected or personal values; no full text or geometry distributed; original untouched"
  nerima-elderly-hall-group-registration-application,練馬区立敬老館 団体登録申請書,"https://www.city.nerima.tokyo.jp/dl/koreisha/keiroukannsinnseisyo.files/danntaitourokusinnseisyo.pdf",216d9783f492f77185a82ce518bf49e1e8001c287d8a40d0e79af9924e70a91a,3002,1,258,44,73,0,0,294316,9588,true,reference-only; measured 1 blank page(s); blank group registration; Japanese glyphs visually checked using local rendering; no full text or geometry distributed; original untouched
  nerima-elderly-hall-group-use-application,練馬区立敬老館 団体利用申請書,"https://www.city.nerima.tokyo.jp/dl/koreisha/keiroukannsinnseisyo.files/danntairiyousinnseir7.pdf",18fa8ca7af870a0b93b27443b7241c9ae6b13f3c6f4484726eb966d90515dd8b,54021,1,299,62,102,0,0,370822,12774,true,reference-only; measured 1 blank page(s); blank daytime group use application; distinct from registration; no full text or geometry distributed; original untouched
  nerima-elderly-hall-evening-group-registration-application,練馬区立敬老館 夜間団体登録申請書,"https://www.city.nerima.tokyo.jp/dl/koreisha/keiroukannsinnseisyo.files/yakanndanntaitourokusinnsei.pdf",a540f285617a9926145d0fc041e3c996da225f372f7d0b46aba58aa025680f94,3170,1,229,40,57,0,0,254700,8801,true,reference-only; measured 1 blank page(s); blank evening group registration; Japanese glyphs visually checked using local rendering; no full text or geometry distributed; original untouched
  nerima-elderly-hall-evening-group-use-application,練馬区立敬老館 夜間団体利用申請書,"https://www.city.nerima.tokyo.jp/dl/koreisha/keiroukannsinnseisyo.files/yakanndanntairiyousinnsei.pdf",64bbf138db036c32f00da1a1bdf7dd962f94484b4659b0f7f06d4ca8d40c5044,3448,1,360,46,73,0,0,354677,11464,true,reference-only; measured 1 blank page(s); blank evening group use application; Japanese glyphs visually checked using local rendering; no full text or geometry distributed; original untouched
```


## 日次精度検証 2027-01-01 12:15 JST（文字層・数字前景閾値の追試）

- 12/30の日次記録 #697 および 12/31 の数字候補追試と同じ14原本を公式URLから取得し、既登録SHA256が14/14一致。第1頁のみを対象とし、福祉局原本の別頁・記入例・画像8ブロックは対象外。版の同一性を確認しただけで提出適否・法的効力は判定しない。新しい帳票登録ではない。
- PyMuPDF 1.26.6のrawdict type=0、ページ寸法、描画辞書を保持。今回の型付き表現はfloat.hex()、tuple、Point/Rect/Quad/Matrixの型と成分を明示しており、過去のTOON容量との直接比較はしない。文字8,169、描画8,924、画像8除外、置換文字0。Aoi現行固定IronmateのTOON 80,069,854 B → CCCC Deflate9 3,317,310 B。14/14で正規JSON解析構造・TOON再符号化バイト列・圧縮復元バイト列とSHAの完全一致を確認した。原PDF合計13,646,783 B（原本全体の容量であり、再構成原稿の元サイズではない）。完全往復は抽出した情報だけの結果で、原PDF・画像・フォント・文字層にない情報の完全再現ではない。
- 前回と同じ固定英数字CPU経路のreadLatin(number)・latinAlternatives、Node 24.24.0、rawdict順の異なるNd各群最大20種、NFKC正解、余白0・4倍の同一bbox。原条件の灰度128未満でbaseline 14/14、福祉局14/18（未知0）、数字候補を含む和集合は15/18。readLatinの先頭結果でありtop5ではない。事前に単一条件として固定した灰度112未満を全32例に同じように適用するとbaseline 13/14（正→誤1、誤→正0）、福祉局14/18（14正→正、4誤→誤）で改善なし。128を維持する。手書き、画像のみのページ、A3手動クロップの新評価は行っていない。既存固定JS内蔵重み以外のモデル取得・学習・GPU・外部推論なし。
- 同じ版のprivacy-attorney第1頁の17純塗り矩形について、文字のみを除去し抽出矩形を描画順・塗色・透明度・even-oddで復元。固定BTK dark_foreground_overlap（128）で72dpiのIoU 0.5、144dpi 0.9997654234107436、288dpi 1.0を完全再現した。72dpiは原暗画素1・候補2という小支持数であり、全頁の見た目や文字の精度を示さない。
- 現行Aoiの独立した合成情報網羅性検査12件（必要な注記・選択肢欠落、未確認候補、ページ物理順、空頁、版SHA不一致等）に成功し、既存の合成TOON原稿と受領記録のcodec往復も確認した。公式帳票全頁の必要項目・注記・読み順・画像内文字を独立目視で網羅して最終出力と照合する検査、印刷・受理可否は未判定のまま。PDF・画像・全文・座標・クロップ・個人情報は保存・配布せず集計のみとする。

```toon
schema: tokyo-pdf-daily-threshold-v1
observed_at: "2027-01-01T12:46:00+09:00"
baseline_receipt: "63585fe1126dfacd0d049ecf64f9b2508ea67bb3"
aoi_sha: b4eac9a77d72c9434b38a00dc363a8fb7d02bdb7
extractor: PyMuPDF 1.26.6
ironmate_codec_blob: b20c414967e304fd6004c2a9a27b3a70524c4194
cccc_sha: c390b44a2bd54b01730cafef90fa11426742d22d
cccc_blob: b51f71630b195efa58d300a6e0650c7c4150d277
ocr_sha: 68e701e70dee8042fdd3ac5bb34bc07bdd3331f5
latin_blob: a8bf6fdf7d63bf46c8b7a99257ba4b325b59f052
latin_data_blob: 92859336e7e7e4579a94c0d7149923e71c64e1fa
btk_sha: 160eeefd8f63b067f8cc8b74457bd06bcb982733
btk_image_diff_blob: cb241cb55c9f60fb954ebeb1b7d18fe3662aadc8
source_sha_matches: 14
source_count: 14
roundtrip_exact_count: 14
toon_bytes: 80069854
compressed_bytes: 3317310
digits[4]{cohort,gray_threshold,count,top1,unknown}:
  baseline,128,14,14,0
  baseline,112,14,13,0
  welfare-layer,128,18,14,0
  welfare-layer,112,18,14,0
threshold_transitions[2]{cohort,correct_to_correct,correct_to_wrong,wrong_to_correct,wrong_to_wrong}:
  baseline,13,1,0,0
  welfare-layer,14,0,0,4
geometry[3]{id,dpi,iou,reference_pixels,candidate_pixels,intersection_pixels,union_pixels}:
  privacy-attorney,72,0.5,1,2,1,2
  privacy-attorney,144,0.9997654234107436,4262,4263,4262,4263
  privacy-attorney,288,1.0,18989,18989,18989,18989
```


## 2027-01-01 13:15 JST 巡回 — 練馬区 三原台敬老館の日曜日利用

練馬区公式「敬老館の利用に係る申請書ダウンロード」（2025年4月1日更新）の添付欄から、先行の通常・夜間5原本に含めなかった三原台敬老館の日曜日専用の団体登録申請書と団体利用申請書を確認した。日曜利用の登録条件は原案内に詳細確認を求める注記があるため、対象資格の独自推定はしない。全2頁の利用者記入欄は未記入、使用料欄は申請者の入力対象外と目視した。団体規約・名簿・個人情報等は取得しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T13:13:15+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/dl/koreisha/keiroukannsinnseisyo.html"
source_title: 練馬区 敬老館の利用に係る申請書ダウンロード
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "nerima-miharadai-elderly-hall-sunday-group-registration","練馬区立三原台敬老館 日曜日利用団体登録申請書","https://www.city.nerima.tokyo.jp/dl/koreisha/keiroukannsinnseisyo.files/miharadainichiyoudanntaitourokusinnsei.pdf","86f91fa8ce955872864c7d69bf72f6ba82aaa5606cad7adb0de9c3cb2f522c04",4155,1,257,50,57,0,0,280758,9270,true,"reference-only; measured 1 blank page; Sunday-specific group registration; separate group rules not acquired; no full text or geometry distributed; original untouched"
  "nerima-miharadai-elderly-hall-sunday-group-use","練馬区立三原台敬老館 日曜日利用団体利用申請書","https://www.city.nerima.tokyo.jp/dl/koreisha/keiroukannsinnseisyo.files/miharadainichiyoudanntairiyousinnsei.pdf","48f516edea7a276491f196740e0d049c8980ecba127a66b1c55d6a6cf895acb8",4502,1,391,70,65,0,0,394073,12815,true,"reference-only; measured 1 blank page; Sunday-specific group use; fee field not applicant input; no full text or geometry distributed; original untouched"
```

## 2027-01-01 13:15 JST 巡回 — 練馬区 はつらつセンター個人・団体利用

区の申請書ダウンロード案内からリンクされた公式「はつらつセンター」（直接取得した現行ページの更新日2026年1月26日）で、個人利用、団体登録、団体利用の3原本を確認した。全3頁を同じ原PDFバイトからメモリ内で表示し、氏名、住所、連絡先、健康状態等の本人記入欄と団体情報が未記入であることを目視した。自治体名・選択肢は様式固定の印字。豊玉センター目的外利用の別様式7件は次回候補として今回範囲外。更新日は案内ページの更新日であり、様式の施行日と同一視しない。

今回の計5原本について既登録389件のID・公式URL・原本SHA256と新規相互を照合し、重複なし。原本29,946 B、未記入5頁、文字1,898・スパン379・描画639、置換文字0。実際の固定Ironmate TOONとCCCC Deflate9を使い、型付き抽出構造2,287,697 B → 74,281 B、5/5正規JSON構造・TOON再符号化・圧縮復元バイト列/SHAの完全一致。団体登録申請書の画像145ブロックは圧縮対象外、画像内文字・OCR・必要項目の独立網羅・印刷適合・受理可否は未検証。原本・画像・全文・座標・個人情報は保存/配布しない。練馬区公式サイトはリンク元URL連絡を求め、無断転載・複製を制限するため、公式URLは参照識別子だけとする。許諾・連絡を代行した扱いにはしない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T13:13:15+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.html"
source_title: 練馬区 はつらつセンター
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "nerima-hatsuratsu-center-individual-use","練馬区立はつらつセンター 個人利用申請書","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.files/050401kojinnriyousinnsei.pdf","c765e0fd28029cd0a8edb0cccbd1c0f8680cba154ac6da02ad7fd84a618ce629",7204,1,648,96,124,0,0,622890,21744,true,"reference-only; measured 1 blank page; personal and health fields unfilled; no full text or geometry distributed; original untouched"
  "nerima-hatsuratsu-center-group-registration","練馬区立はつらつセンター 団体登録申請書","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.files/a100FG00033452.pdf","7944cbf1303b78d22a23aa073abc54a9c881d7dc25f7532b26dda8d92d65a237",9799,1,249,69,120,145,0,368358,11939,true,"reference-only; measured 1 blank page; embedded image blocks excluded; OCR and visual review required; no full text or geometry distributed; original untouched"
  "nerima-hatsuratsu-center-group-use","練馬区立はつらつセンター 団体利用申請書","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.files/a100FG00033573.pdf","e14fee4e0b0525dc13b4006886a207bf0be410c3fe2aed3db1f9601f877a0d3a",4286,1,353,94,273,0,0,621618,18513,true,"reference-only; measured 1 blank page; group use; no full text or geometry distributed; original untouched"
```


## 2027-01-01 14:15 JST 巡回 — 練馬区 はつらつセンター豊玉の目的外利用・使用料申請

練馬区公式「はつらつセンター」の現行案内（ページ更新日2026年1月26日）の目的外利用添付欄から、豊玉センターの団体登録申請・団体登録変更届・利用申請・使用料減額／免除申請・使用料還付申請の5原本を確認した。更新日は案内ページの更新日であり、様式の施行日と同一視しない。全5頁を計測と同じ原PDFバイトからメモリ内で表示し、申請者・団体・利用日時・理由等の記入欄は未記入であることを目視した。印刷済み自治体名・選択肢・使用料の表は申請者の記入値ではない。料金表の現行適用、減額・免除・還付の条件・受理可否は独自推定しない。承認欄、還付額・根拠などの記入不要欄は申請者入力対象外。構成員名簿・規約・本人情報は取得しない。利用変更・承認取消の2様式は今回範囲外。

既登録394件のID・公式URL・原本SHA256と新規相互を照合し重複なし。原本47,185 B、未記入5頁、文字1,830・スパン406・描画826、画像552ブロック除外、置換文字0。固定Ironmate TOONとCCCC Deflate9で型付き抽出構造2,502,382 B → 77,656 B、5/5正規JSON構造・TOON再符号化・圧縮復元バイト列/SHA完全一致。画像・輪郭等の文字情報、OCR、必要項目の独立網羅・印刷適合は未検証。原本・画像・全文・座標・個人情報は保存／配布しない。練馬区公式サイトはリンク元URL連絡を求め、無断転載・複製を制限するため、公式URLは参照識別子だけとし、許諾・連絡済みとは扱わない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T14:19:06+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.html"
source_title: 練馬区 はつらつセンター
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "nerima-toyotama-hatsuratsu-purpose-external-group-registration","練馬区立はつらつセンター豊玉 団体登録申請書（目的外利用団体）","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.files/danntaitourokumokutekigai.pdf","e4cabca5b81ab0f079a7126dc63e2c0bc176ce24c7075e8fac7e7f40b14c90e5",13724,1,265,70,100,279,0,356688,11643,true,"reference-only; measured 1 blank page; group registration; attachment roster/rules not acquired; embedded image blocks excluded; OCR and visual review required; no full text or geometry distributed; original untouched"
  "nerima-toyotama-hatsuratsu-purpose-external-group-registration-change","練馬区立はつらつセンター豊玉 団体登録変更届（目的外利用団体）","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.files/danntaitourokuhenkoumokutekigai.pdf","3e9c4d1f7fbf31bcf3b8feb5e32e882b13179a9e08d9246e769387db49e282fd",13948,1,339,69,101,273,0,399824,12756,true,"reference-only; measured 1 blank page; group registration change; choices unmarked; embedded image blocks excluded; OCR and visual review required; no full text or geometry distributed; original untouched"
  "nerima-toyotama-hatsuratsu-purpose-external-use","練馬区立はつらつセンター豊玉 目的外利用申請書","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.files/mokutekigairiyousinnsei.pdf","388013f38ea58e988d7fb10d0b514fab992815f78aa975770d8683ee6132d72a",9272,1,562,143,469,0,0,1025246,29622,true,"reference-only; measured 1 blank page; separate purpose-external use request; printed fees not applicant values and not verified as current tariff; no full text or geometry distributed; original untouched"
  "nerima-toyotama-hatsuratsu-purpose-external-fee-reduction-exemption","練馬区立はつらつセンター豊玉 目的外利用 使用料減額・免除申請書","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.files/mokutekigaigengakumenjyo.pdf","b619724f164b7705c9c32c5c092cbce35225f5c07e0c2412e1aa3ffdf6c74498",4600,1,316,60,74,0,0,345146,11423,true,"reference-only; measured 1 blank page; fee reduction or exemption; approval/grounds issuer-only; no eligibility inferred; no full text or geometry distributed; original untouched"
  "nerima-toyotama-hatsuratsu-purpose-external-fee-refund","練馬区立はつらつセンター豊玉 目的外利用 使用料還付申請書","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.files/mokutekigaikannpu.pdf","9b184b028383406115198f815d666c1655de054d0951d4e984f143e4f2011d8a",5641,1,348,64,82,0,0,375478,12212,true,"reference-only; measured 1 blank page; fee refund; refund amount and grounds issuer-only; no eligibility inferred; no full text or geometry distributed; original untouched"
```

## 2027-01-01 15:15 JST 巡回 — 練馬区 はつらつセンター豊玉の目的外利用変更・取消

区公式「はつらつセンター」の現行案内（2026年1月26日更新）に残っていた目的外利用変更申請と承認取消申請の2原本を確認した。変更前後の利用内容・申請理由・代表者などの記入欄は未記入で、料金・取消の適用要件を独自推定しない。追加の規約や個人情報は取得しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T15:17:55+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.html"
source_title: 練馬区 はつらつセンター
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "nerima-toyotama-hatsuratsu-purpose-external-use-change","練馬区立はつらつセンター豊玉 目的外利用変更申請書","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.files/mokutekigairiyouhenkou.pdf","bd30866ae9183780ab95637e725f80a41b5b71c57720eec88923e032b54f7d77",7119,1,492,100,335,0,0,774971,22910,true,"reference-only; measured 1 blank page; purpose-external use change before/after request; no full text or geometry distributed; original untouched"
  "nerima-toyotama-hatsuratsu-purpose-external-use-cancellation","練馬区立はつらつセンター豊玉 目的外利用承認取消申請書","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/shisetsu/0000111111122.files/mokutekigairiyousyounintorikesi.pdf","343a1ebc075ae67643ebd8b96fbf8996af32528f86876913c5dc12597f3e3296",4398,1,245,62,82,0,0,315729,10202,true,"reference-only; measured 1 blank page; purpose-external approval cancellation request; no full text or geometry distributed; original untouched"
```

## 2027-01-01 15:15 JST 巡回 — 練馬区 高齢者筋力向上トレーニング・いきがいデイサービス

公式各案内の現行添付（筋力向上トレーニングは2026年12月16日、いきがいデイサービスは2026年10月30日更新）で、利用申請書の2原本を確認した。案内更新日は様式の施行日と同一視しない。各2頁を計測原本バイトと同じメモリ内で表示し、氏名・健康状態・緊急連絡先・介護予防支援事業者等の記入欄は未記入と目視した。選択肢・説明・施設名は固定印刷で、個人の回答・診断・利用可否は推定しない。既登録の寝具、調髪、紙おむつ、車いす各申請書は今回追加しない。

今回の4原本は既登録399件のID・公式URL・原本SHA256と新規相互で照合し重複なし。181,211 B、未記入6頁、文字4,848・スパン562・描画2,059、画像45ブロック除外、置換文字0。固定Ironmate TOONおよびCCCC Deflate9で型付き抽出構造5,794,929 B → 175,790 B、4/4正規JSON構造・TOON再符号化・圧縮復元バイト列とSHA完全一致。画像内文字・OCR・必要項目の独立網羅・印刷適合・受理可否は未検証。原本・画像・全文・座標・個人情報は保存／配布しない。練馬区公式サイトはリンク元URLの連絡を求め、無断転載・複製を制限するため、公式URLは参照識別子に限定し、許諾・連絡済みとは扱わない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T15:17:55+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/kenko/kinryoku_training.html"
source_title: 練馬区 高齢者筋力向上トレーニング事業
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "nerima-senior-strength-training-use","練馬区高齢者筋力向上トレーニング事業利用申請書","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/kenko/kinryoku_training.files/riyoushinseisyo.pdf","f51b711b600d00f910e6ca52634b7e36f2add8910a0dbb66601ab1f2359c7570",151712,2,1718,118,448,0,0,1646561,49537,true,"reference-only; measured 2 blank pages; includes health/safety questionnaire and provider field; no personal values acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T15:17:55+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/kenko/kenkochojuhatsuratsu/ikigai.html"
source_title: 練馬区 いきがいデイサービス事業
reuse_policy: "https://www.city.nerima.tokyo.jp/aboutweb/sitepolicy.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "nerima-senior-ikigai-day-service-use","練馬区いきがいデイサービス事業利用申請書","https://www.city.nerima.tokyo.jp/hokenfukushi/koreisha/kenko/kenkochojuhatsuratsu/ikigai.files/080401shinseisyo.pdf","a631a69fbfd4a294385c53307037a654c40c90bcaabd54b7bce3935dd8b9a744",17982,2,2393,282,1194,45,0,3057668,93141,true,"reference-only; measured 2 blank pages; includes health checklist and emergency-contact/provider fields; embedded image blocks excluded; OCR and visual review required; no personal values acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-01 16:15 JST 巡回 — 板橋区 介護認定・負担軽減・給付・証の交付

板橋区公式ホームページの現行各案内から要介護・要支援認定（更新日2026年4月1日）、負担限度額認定（8月1日）、住宅改修費支給の償還払い（3月27日）、福祉用具購入費支給（6月1日）、被保険者証等交付・再交付（12月1日）の申請書5原本を確認した。要介護・要支援認定の案内は2026年4月1日からの様式変更を明示する。ほかの更新日は案内ページの更新日であり、様式の施行日・制度要件と同一視しない。各案内の記入例・説明・チェックリスト・委任状・その他支払方式は今回対象外とした。全9頁を計測原本と同じバイトからメモリ内で表示し、住所・氏名・個人番号・健康状態・資産・口座・加入番号などの本人記入欄は未記入と目視した。印刷済み保険者番号、自治体窓口情報、選択肢は固定印字。裏面の連絡事項・同意・受付欄も除外せず、申請者に記入不要な処理欄と区別した。本人の申請データや本人確認書類は取得しない。

今回の5原本は既登録403件のID・公式URL・原本SHA256と新規相互で照合し重複なし。原本956,484 B、未記入9頁、文字7,057・スパン822・描画3,247、画像ブロック0、置換文字0。固定Ironmate TOONとCCCC Deflate9で型付き抽出構造9,097,862 B → 299,834 B、5/5正規JSON構造・TOON再符号化・圧縮復元バイト列とSHA完全一致。画像ブロック0は画像内文字や輪郭文字の不存在を意味しない。OCR、必要項目の独立網羅、印刷適合、受理可否、制度の適用・対象判定は未検証。板橋区公式サイトはトップページへのリンクを原則自由としているが、深いURLは変更・削除され得ることと出典明示、無断複製・転用の制限を示す。原本・画像・全文・座標・個人情報は保存／配布せず、公式URLは出典識別子のみとし、許諾済みとは扱わない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T16:16:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1003690.html"
source_title: 板橋区 介護保険 要介護・要支援認定申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-need-certification","板橋区 介護保険 要介護・要支援認定申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/690/r8shinseisyo.pdf","d250fd062a0d800e9c4fdbe8336b8904ee9433eeb1093114d11b3ce396d509ad",239317,2,2194,198,1044,0,0,2650277,89360,true,"reference-only; measured 2 blank pages; includes visit-assessment contact sheet; printed insurer number is issuer data; no individual numbers acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T16:16:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1003692.html"
source_title: 板橋区 介護保険負担限度額認定申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-cost-limit-certification","板橋区 介護保険負担限度額認定申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/692/20260801hutangendosinseisyo.pdf","e95f1c4e99dd346a241c47188c79668bd104c166e6756eb1f004fea41063e76c",195304,2,2390,320,742,0,0,2585617,85222,true,"reference-only; measured 2 blank pages; front and back including consent and issuer-only review; no personal financial values acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T16:16:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1003693.html"
source_title: 板橋区 介護保険居宅介護（介護予防）住宅改修費支給申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-home-renovation-reimbursement","板橋区 介護保険居宅介護（介護予防）住宅改修費支給申請書（償還払い用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/693/jukaishoukanshinseisho.pdf","f78cbe9e52e7231aaec3079c2367f8657238b1e24a6bac0d8a1894c219a8edd9",228797,2,1039,113,716,0,0,1683741,56464,true,"reference-only; measured 2 blank pages; front and back including pre/post submission and issuer processing; no bank details or personal values acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T16:16:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1003694.html"
source_title: 板橋区 介護保険居宅介護（介護予防）福祉用具購入費支給申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-equipment-purchase-reimbursement","板橋区 介護保険居宅介護（介護予防）福祉用具購入費支給申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/694/fukushiyogu0529.pdf","0b1f3cee6f17b1bf7d48d6d2316368c4a24e0b10c5f1e966307b44cd2201982d",179289,2,890,92,7,0,0,882258,34534,true,"reference-only; measured 2 blank pages; front and back including receipt-side fields; no bank details or personal values acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T16:16:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1066748.html"
source_title: 板橋区 介護保険 被保険者証等交付（再交付）申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-insurance-card-reissue","板橋区 介護保険 被保険者証等交付（再交付）申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/066/748/sinseisyo.pdf.pdf","fad0865092f6a613cc6bd674d6d2b304acb938f730247f0d6c11badd593d9bc9",113777,1,544,99,738,0,0,1295969,34254,true,"reference-only; measured 1 blank page; issue/reissue selection and applicant fields unfilled; no individual identifiers acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-01 17:15 JST 巡回 — 板橋区 介護関係書類の送付先・控除対象の認定

板橋区公式ホームページの現行添付から介護保険関係書類の送付先変更依頼書（生存・死亡分）と成年後見人・保佐人・補助人向けの関係通知送付先変更届（各案内2026年4月1日更新）、障がい者控除対象者認定申請書とおむつ代の医療費控除に関する認定申請書（各案内2026年12月1日更新）の5原本を確認した。後者2原本は第1号様式の裏面に令和8年4月改正の印字を確認した。案内更新日は様式施行日と区別する。記入例・判定基準・証明資料・介護保険負担割合証等の再交付申請書は今回対象外。全8頁を計測と同じ原本バイトからメモリ内で表示し、住所・送付先・本人や代理人氏名・保険番号・健康状態・控除対象年などの本人記入欄は未記入と目視した。選択肢、印刷済み保険の記号、案内・区処理欄は固定印字又は発行者欄。本人確認資料・後見等を示す資料・課税資料・診断情報や個人値は取得しない。複数の保険制度に関する通知は同じ申請様式でも制度の判定を統合しない。控除の適用・対象可否・税額を独自推定しない。

今回の5原本は既登録408件のID・公式URL・原本SHA256と新規相互で照合し重複なし。原本1,052,686 B、未記入8頁、文字3,854・スパン350・描画508、画像ブロック0、置換文字0。固定Ironmate TOONとCCCC Deflate9で型付き抽出構造3,339,340 B → 122,355 B、5/5正規JSON構造・TOON再符号化・圧縮復元バイト列とSHA完全一致。画像ブロック0は画像内文字や輪郭文字の不存在を意味しない。OCR、必要項目の独立網羅、印刷適合、受理可否は未検証。板橋区公式サイトはトップページへのリンクを原則自由としているが、深いURLは変更・削除され得ることと出典明示、無断複製・転用の制限を示す。原本・画像・全文・座標・個人情報は保存／配布せず、公式URLは出典識別子のみとし、許諾済みとは扱わない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T17:16:40+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1060810.html"
source_title: 板橋区 介護保険関係書類の送付先変更依頼書（生存）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-mailing-address-change-living","板橋区 介護保険関係書類の送付先変更依頼書（生存）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/060/810/souhusaki01.pdf","56157a541282b106a2f27f454455f3b223964b9a6ba710e4f4c300be2c7b9fbd",70843,1,346,35,79,0,0,341671,11234,true,"reference-only; measured 1 blank page; living recipient mailing change/cancellation; no individual addresses or values acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T17:16:40+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1060811.html"
source_title: 板橋区 介護保険関係書類の送付先変更依頼書（死亡分）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-mailing-address-change-deceased","板橋区 介護保険関係書類の送付先変更依頼書（死亡分）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/060/811/souhusaki03.pdf","2edd7faa40524efa1e2d8627393411a0271aaed0e9dbf84b8d91bdb655b89e40",50345,1,168,20,48,0,0,182893,7144,true,"reference-only; measured 1 blank page; deceased insured recipient mailing change; no personal details acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T17:16:40+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1062153.html"
source_title: 板橋区 介護保険・国民健康保険・後期高齢者医療制度関係通知 送付先変更届（法定代理人等）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-insurance-mailing-address-change-guardian","板橋区 介護保険・国民健康保険・後期高齢者医療制度関係通知 送付先変更届（法定代理人等）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/062/153/saisyu.pdf","12d062f20c7234bed40486b4f2ac0fc2da7697a258e97d5e268ddc29bb500d2e",369197,2,1465,96,207,0,0,1236890,44000,true,"reference-only; measured 2 blank pages; guardian/caretaker mailing change across distinct insurance notices; printed insurer prefix fixed; reverse instructions and issuer fields included; no identity/appointment documents acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T17:16:40+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1041611.html"
source_title: 板橋区 障がい者控除対象者認定申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-disabled-deduction-certification","板橋区 障がい者控除対象者認定申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/041/611/shogai.pdf","c8527fa8cf860b61eddc06e99c2fd901cf49c702fcfcbd6e8746fd8e050d0bba",290187,2,993,105,81,0,0,821908,31171,true,"reference-only; measured 2 blank pages; first form with printed revision Reiwa 8.4; front and reverse issuer review; no personal/health values or eligibility inferred; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T17:16:40+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1041617.html"
source_title: 板橋区 おむつ代の医療費控除に関する認定申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-diaper-medical-deduction-certification","板橋区 おむつ代の医療費控除に関する認定申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/041/617/omutsu2.pdf","b8764159c7c34f0fb4e00bf28c3d95cb73af95f198b142a2fbabdf24af7cb600",272114,2,882,94,93,0,0,755978,28806,true,"reference-only; measured 2 blank pages; first form with printed revision Reiwa 8.4; front and reverse issuer review; no personal/health values or tax eligibility inferred; no full text or geometry distributed; original untouched"
```


## 2027-01-01 18:15 JST 巡回 — 板橋区 介護証の再交付・居宅／介護予防サービス計画

板橋区公式ホームページの現行添付から、介護保険負担割合証及び減額等認定証再交付申請書（案内2026年12月1日更新）、居宅サービス計画作成依頼等届出書の通常・小規模多機能・看護小規模多機能の3原本（同12月8日更新）、介護予防サービス計画作成依頼（変更）届出書（同4月3日更新）の5原本を確認した。案内更新日は様式の施行日と同一視しない。記入例や保険証原本、事業者記録は対象外。全9頁を計測と同じ原PDFバイトからメモリ内で表示し、氏名・個人番号・住所・計画作成者・選択欄等の提出者記入欄は未記入と目視した。裏面の窓口情報・受付欄も除外せず、固定印字・発行者欄と個人値を区別する。各サービスの対象・手続要件は独自推定しない。

既登録413件のID・公式URL・原本SHA256と新規相互の照合で重複なし。原本513,168 B、未記入9頁。うちテキスト層あり3原本5頁は286,286 B、文字2,783・スパン238・描画695、画像0・置換文字0で、固定Ironmate TOONとCCCC Deflate9の型付き抽出構造2,758,294 B → 97,192 B（3/3正規JSON構造・TOON再符号化・圧縮復元バイト列/SHA完全一致）。通常の居宅計画と介護予防計画の残り2原本4頁は画像のみ（226,882 B、文字・スパン・描画いずれも0、画像4ブロックを除外）。この2原本の680 B → 232 Bはページ寸法・番号等の空抽出構造に限る2/2完全往復であり、文字内容・画像・様式の復元、原PDF全体の圧縮とは扱わない。表の roundtrip_exact は各型付き抽出構造の往復だけを示す。OCR、必要項目の独立網羅、印刷適合、受理可否は別途未検証。板橋区公式サイトはトップページへのリンクを原則自由としているが、深いURLは変更・削除され得ることと出典明示、無断複製・転用の制限を示す。原本・画像・全文・座標・個人情報は保存／配布せず、公式URLは出典識別子のみとし、許諾済みとは扱わない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T18:21:25+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1003695.html"
source_title: 板橋区 介護保険負担割合証及び減額等認定証再交付申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-cost-share-certificate-reissue","板橋区 介護保険負担割合証及び減額等認定証再交付申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/695/attach_74644_1.pdf","166d0f355788be8417319994c587dbce948f45452cf988a7af73f35319cdab13",74254,1,470,66,373,0,0,792593,25051,true,"reference-only; measured 1 blank page; distinct cost-share/reduction certificate reissue; no identifiers acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T18:21:25+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1003691.html"
source_title: 板橋区 居宅サービス計画作成依頼等届出書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-home-service-plan-notice","板橋区 介護保険居宅サービス計画作成依頼等届出書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/691/attach_1143_11.pdf","9a1c594998ed862607182da1a9c1754609f823887170a523e0b333b46580ce69",104550,2,0,0,0,2,0,340,116,true,"reference-only; measured 2 blank pages; raster-only two pages; no text layer or vector drawings; 2 image blocks excluded; roundtrip exact for page metadata only; OCR and visual review required; no full text or geometry distributed; original untouched"
  "itabashi-care-home-service-plan-small-scale-notice","板橋区 介護保険居宅サービス計画作成依頼等届出書（小規模多機能型居宅介護用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/691/attach_1143_8.pdf","e48a9ebde36bbe9e88ee52362ee37645f03a23f02fce50b68084f42d0f59c2f3",69282,2,1157,87,161,0,0,985268,36221,true,"reference-only; measured 2 blank pages; small-scale multifunctional home-care variant; reverse contact/issuer fields; no personal values acquired; no full text or geometry distributed; original untouched"
  "itabashi-care-home-service-plan-nursing-small-scale-notice","板橋区 介護保険居宅サービス計画作成依頼等届出書（看護小規模多機能型居宅介護用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/691/kaangoshoukibo202612.pdf","9a5ffdbcefb0ea36209294e17fd1ffcc6177f508c7dde645f491f2c90cd75f4e",142750,2,1156,85,161,0,0,980433,35920,true,"reference-only; measured 2 blank pages; nursing small-scale multifunctional home-care variant; reverse contact/issuer fields; no personal values acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T18:21:25+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1003696.html"
source_title: 板橋区 介護予防サービス計画作成・ケアマネジメント依頼（変更）届出書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-prevention-service-plan-notice","板橋区 介護予防サービス計画作成依頼（変更）届出書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/696/attach_76998_11.pdf","664b9ab37f12b55509992bb1dc7629cd1fa3b6028a884dd4435622f83539fc58",122332,2,0,0,0,2,0,340,116,true,"reference-only; measured 2 blank pages; raster-only two pages; no text layer or vector drawings; 2 image blocks excluded; roundtrip exact for page metadata only; OCR and visual review required; no full text or geometry distributed; original untouched"
```


## 2027-01-01 19:15 JST 巡回 — 板橋区 住宅改修費受領委任・認定情報提供・再交付の委任状

板橋区公式ホームページの現行添付から、住宅改修費受領委任払いの支給申請・委任状兼承諾書・工事完了届（案内2026年3月27日更新）、要介護・要支援認定情報提供申請書（同4月2日更新）、介護保険被保険者証の再交付に係る委任状（同12月1日更新）の5原本を確認した。認定情報提供申請書は様式1で令和4年4月以降を示す印字があるが、案内更新日と様式施行日を同一視しない。住宅改修費の償還払い用申請は既登録のため追加しない。住宅改修の公式案内見出しは両支払方式を扱うため、先行の同一 source_index のグループ表示名から償還払い限定の補記だけを外し、既登録原本のID・名称・URL・SHA・計測値は維持した。住宅改修費等の委任状兼承諾書は福祉用具購入費の公式案内にも別URLで添付されるが、原本SHAが同一（e0e12903fa940d81ebaaab20d41b111e983cc034e9b087b2d3d4cfe8bdc67d6b）のため後者を別原本として数えない。出典識別子: https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/694/attach_24348_4_02.pdf 。記入例・チェックリスト・在職証明書・認定情報そのもの・個人本人確認書類・添付写真等は今回対象外とした。全6頁を計測と同じ原PDFバイトからメモリ内で表示し、住所・氏名・個人番号・口座／費用・工事内容・申請者／受任者情報・同意署名などの記入欄は未記入と目視した。固定印字の保険者番号・通知先・選択肢と区処理欄は本人値ではない。個別の権限・利用可否・給付額は独自推定せず、同意・委任・提出を代行しない。

既登録418件のID・公式URL・原本SHA256と新規相互で照合し、同一SHAの別添付を除いた5原本で重複なし。原本644,064 B、未記入6頁、文字3,451・スパン384・描画1,014、画像ブロック0・置換文字0。固定Ironmate TOONとCCCC Deflate9で型付き抽出構造3,792,543 B → 124,742 B、5/5正規JSON構造・TOON再符号化・圧縮復元バイト列とSHA完全一致。画像ブロック0は画像内文字や輪郭文字の不存在を意味しない。OCR、必要項目の独立網羅、印刷適合、受理可否は未検証。板橋区公式サイトはトップページへのリンクを原則自由としているが、深いURLは変更・削除され得ることと出典明示、無断複製・転用の制限を示す。原本・画像・全文・座標・個人情報を保存／配布せず、公式URLは出典識別子のみとし許諾済みとは扱わない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T19:19:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1003693.html"
source_title: 板橋区 介護保険居宅介護（介護予防）住宅改修費支給申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-home-renovation-delegated-payment","板橋区 介護保険居宅介護（介護予防）住宅改修費支給申請書（受領委任払い用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/693/jukaijuryouinin.pdf","2e1fee6b4a9269079f70664d8c13a0934eed7d640da9695c3ce24ddda87fedc0",231099,2,1041,117,659,0,0,1619365,49669,true,"reference-only; measured 2 blank pages; delegated-payment claim, not previously registered reimbursement variant; reverse contact/issuer fields included; no personal values acquired; no full text or geometry distributed; original untouched"
  "itabashi-care-home-renovation-delegated-payment-consent","板橋区 介護保険住宅改修費・福祉用具購入費 受領委任払いに係る委任状・受任承諾書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/693/attach_24347_5_02.pdf","e0e12903fa940d81ebaaab20d41b111e983cc034e9b087b2d3d4cfe8bdc67d6b",84982,1,580,52,74,0,0,488659,14955,true,"reference-only; measured 1 blank page; mandate and acceptance, common to home renovation and equipment payment; same-byte official equipment attachment not separately registered; no signed values acquired; no full text or geometry distributed; original untouched"
  "itabashi-care-home-renovation-delegated-payment-completion","板橋区 介護保険住宅改修費 工事完了届（受領委任払い用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/693/attach_24347_6.pdf","0a94f87c896a6978fde3fe723875a0196cde224e2b63fef700e6254661584a35",67528,1,301,60,89,0,0,348047,11702,true,"reference-only; measured 1 blank page; delegated-payment completion notice; listed attachments not acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T19:19:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1028913.html"
source_title: 板橋区 介護保険 要介護・要支援認定情報 提供申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-certification-information-request","板橋区 介護保険 要介護・要支援認定情報 提供申請書（様式1）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/028/913/r4sinnseisyoyousiki.pdf","0914deb6ca6ca454f49dea2551001bc64298f48794a5e86f09909940dd1a9ac4",177892,1,1241,132,187,0,0,1128071,41193,true,"reference-only; measured 1 blank page; form 1 information request, printed R4.4 onwards marker; no care-certification records acquired; consent not provided; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T19:19:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kaigo/shinseisho/1066748.html"
source_title: 板橋区 介護保険 被保険者証等交付（再交付）申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-care-certificate-issuance-proxy","板橋区 介護保険被保険者証再交付に係る委任状","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/066/748/ininzyou.pdf","6836c4669a5c2840ae0a306fc8d8d25f5ec90ae02dd107719d20190cd370e8e3",82563,1,288,23,5,0,0,208401,7223,true,"reference-only; measured 1 blank page; proxy mandate for insurance card reissue as printed; no delegation signed or identity values acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-01 20:15 JST 巡回 — 板橋区 国民健康保険の軽減・介護保険適用除外・証明申請

板橋区公式ホームページの現行添付から、非自発的離職等に係る国民健康保険特例対象被保険者等該当届（案内2023年4月1日更新）、産前産後期間に係る保険料減額届出書（同2025年10月1日更新）、介護保険適用除外（該当・非該当）届（同2025年4月1日更新）、国民健康保険に係る証明申請書の窓口用・郵送用（同2024年12月12日更新）の5原本を確認した。公式案内更新日は様式施行日ではない。介護保険適用除外の現行添付はHTTP Last-Modified 2020年12月22日、他の添付も案内更新日と異なるため、原本SHAを別途保持する。記入例・雇用保険受給資格・母子健康手帳・施設入退所証明・本人確認書類・実際の証明書は対象外とした。計測した同一原PDFを5頁すべてメモリ内で表示し、住所・氏名・個人番号・保険資格番号・出産／離職／施設情報・証明請求の個別記入欄が未記入であることを目視した。固定印字の保険者番号・事由コード・選択肢・区処理欄は個人値ではない。個別の制度該当性・保険料額・手数料の現行有効性は推定せず、届出や証明請求を代行しない。

既登録423原本のID・公式URL・原本SHA256と相互照合し、新規5原本に重複なし。原本518,246 B、未記入5頁、文字4,142・スパン639・描画1,400、画像ブロック0・置換文字0。固定Ironmate TOONとCCCC Deflate9で型付き抽出構造4,014,382 B → 148,051 B、5/5正規JSON構造・TOON再符号化・圧縮復元バイト列とSHA完全一致。画像ブロック0は画像内文字や輪郭文字の不存在を意味しない。OCR、必要項目の独立網羅、印刷適合、受理可否は未検証。板橋区公式サイトの無断複製・転用制限と出典明示を尊重し、原本・画像・全文・座標・個人情報を保存／配布せず、公式URLは出典識別子として保持する。許諾済みとは扱わない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T20:21:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/shinsei/1003160.html"
source_title: 板橋区 国民健康保険特例対象被保険者等該当届
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-involuntary-unemployment-reduction","板橋区 国民健康保険特例対象被保険者等該当届（様式第18号の2）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/160/2023032301.pdf","81a0350817ab645e1f846ef0d06bd8f7de46f099e8daf162d2ea11d3302c8115",109659,1,965,240,628,0,0,1291978,43608,true,"reference-only; measured 1 blank page; involuntary employment-loss premium reduction notice, printed form 18-2; no employment record or consent acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T20:21:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/shinsei/1049855.html"
source_title: 板橋区 産前産後期間に係る保険料減額届出書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-maternity-premium-reduction","板橋区 産前産後期間に係る保険料減額届出書（様式第18号の4）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/049/855/003.pdf","920b4f0689e28b43025eef191404a865de939c13560d8de46583337dced34463",169607,1,1167,147,488,0,0,1173833,42502,true,"reference-only; measured 1 blank page; childbirth-related insurance premium reduction notice, printed form 18-4; no pregnancy or identity documentation acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T20:21:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/shinsei/1003162.html"
source_title: 板橋区 介護保険適用除外（該当・非該当）届（国民健康保険）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-care-insurance-exclusion","板橋区 介護保険適用除外（該当・非該当）届（国民健康保険）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/162/502122201.pdf","4aae2794c63ab58e8d7b0a7589a22425763f04b5c425eba66ad235e4b78a2913",94261,1,529,58,70,0,0,392961,17211,true,"reference-only; measured 1 blank page; care-insurance applicability notice for national health insurance, official guide links older attachment bytes; no facility or identity records acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T20:21:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/shinsei/1003158.html"
source_title: 板橋区 国民健康保険に係る証明申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-certificate-window","板橋区 国民健康保険に係る証明申請書（第1号様式・窓口用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/158/madoguchi20241202.pdf","0474c7b8263fd4c98a2ebb2dfc5091257dca4626904747787516de165782e2ca",69546,1,684,99,102,0,0,548690,20941,true,"reference-only; measured 1 blank page; counter certificate request, distinct official form 1; no certificate or personal values acquired; no full text or geometry distributed; original untouched"
  "itabashi-nhi-certificate-postal","板橋区 国民健康保険に係る証明申請書（第1号様式の2・郵送用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/158/yuusou20241202.pdf","f1d74d38ce8506acaba91b51db3c2a7d9636cd9ac17335d261f725caee665af1",75173,1,797,95,112,0,0,606920,23789,true,"reference-only; measured 1 blank page; postal certificate request, distinct official form 1-2; no certificate or personal values acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-01 21:15 JST 巡回 — 板橋区 国民健康保険資格異動・郵送同意・資格確認書等交付

板橋区公式ホームページの現行添付から、国民健康保険資格異動（取得・喪失）届窓口用（案内2025年4月1日更新）、資格異動届・同意書の郵送加入用2原本（同2024年12月2日更新）、資格異動届郵送喪失用（同2026年8月31日更新）、資格確認書等交付（発行）申請書郵送用（同2024年12月2日更新）を確認した。案内更新日は様式施行日ではなく、原本SHAと区別する。既登録の軽減・証明申請とは別の資格申告／交付原本である。記入例・別添の保険資格／本人確認書類・委任証等は対象外とした。測定した原PDFの7頁をメモリ内で表示し、5頁の申請／同意記入欄（氏名・住所・資格番号・個人番号・日付・署名等）は未記入、残り2頁は印字の注意・案内であることを目視した。郵送喪失用の案内頁にQRが見えるが、画像内容を抽出・復元・解読したとは扱わない。実際の本人情報や同意内容は取得せず、届出や提出を代行せず、個別の適格性は推定しない。

既登録428原本と新規相互のID・公式URL・原本SHA256を照合し、新規5原本は重複なし。原本1,549,665 B、7頁（未記入様式5頁、説明2頁）、文字6,668・スパン1,171・描画730、画像ブロック1・置換文字0。固定Ironmate TOONとCCCC Deflate9で型付き抽出構造5,816,009 B → 219,492 B、5/5正規JSON構造・TOON再符号化・圧縮復元バイト列とSHA完全一致。画像ブロック1は除外し、OCR・画像内情報・必要項目の独立網羅・印刷適合・受理可否は未検証。板橋区公式サイトの無断複製・転用制限と出典明示を尊重し、原本・画像・全文・座標・個人情報を保存／配布せず、公式URLは出典識別子として保持する。許諾済みとは扱わない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T21:12:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/shinsei/1003157.html"
source_title: 板橋区 国民健康保険資格異動（取得・喪失）届（窓口申請用）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-qualification-change-window","板橋区 国民健康保険資格異動（取得・喪失）届（窓口申請用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/157/01.pdf","a436535a1a9e2a3c9ccb6385ecbe7fafa3127882f05f9d7cff1986467c0eaafa",357467,1,1228,406,196,0,0,1282798,50176,true,"reference-only; measured 1 blank page; counter acquisition/loss notice; no proof of previous insurer or personal values acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T21:12:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/shinsei/1029080.html"
source_title: 板橋区 資格異動届、同意書（郵送加入申請用）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-qualification-acquisition-postal","板橋区 国民健康保険資格異動（取得）届（郵送加入用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/029/080/1202.pdf","2855006c951c44eb3427c90d78a002b83192fd54fda372b8d5c7c48b71dbec7e",356740,1,1173,398,192,0,0,1246821,48551,true,"reference-only; measured 1 blank page; postal acquisition notice, distinct from counter form; no insurance or identity documents acquired; no full text or geometry distributed; original untouched"
  "itabashi-nhi-qualification-acquisition-consent-postal","板橋区 国民健康保険資格異動 同意書（加入・郵送）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/029/080/1204.pdf","f97bb564f99bdd28bcdb19036ae5b965c3c223b13fb5160d7037afb9d42b3d25",170187,2,1546,101,90,0,0,933485,31715,true,"reference-only; measured 2 pages, blank consent form and printed instructions; no consent or signature submitted; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T21:12:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/shinsei/1055431.html"
source_title: 板橋区 資格異動届（郵送喪失申請用）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-qualification-loss-postal","板橋区 国民健康保険資格喪失届出書（郵送喪失用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/055/431/soushitsu.pdf","f854bc42c3d5ed9693141653ada89d486c6b08d932b6ce7bc7b319c562a247da",362539,2,1944,116,126,1,0,1666909,60403,true,"reference-only; measured 2 pages, blank notice and printed instructions; 1 image block on instructions (visible QR), excluded from extraction and never decoded; QR/image coverage unverified; no personal documents acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T21:12:58+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/shinsei/1029081.html"
source_title: 板橋区 国民健康保険資格確認書等交付（発行）申請書（郵送申請用）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-qualification-certificate-postal","板橋区 国民健康保険資格確認書等交付（発行）申請書（郵送申請用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/029/081/031.pdf","82f975db9363404f8626a9f872c55ec9d727da25fffde918d72131c0d8909fe3",302732,1,777,150,126,0,0,685996,28647,true,"reference-only; measured 1 blank page; postal issuance/reissuance application as printed; no identity or insurance documents acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-01 22:15 JST 巡回 — 板橋区 国民健康保険の資格確認書交付・利用登録解除・委任・出産／葬祭給付

板橋区公式ホームページの現行添付から、国民健康保険資格確認書等交付（発行）申請書窓口用（案内2024年12月3日更新）、マイナンバーカードの健康保険証利用登録解除申請書（同2025年10月1日更新）、委任状（同2025年3月25日更新）、出産育児一時金支給申請書（同2026年4月1日更新）、75歳未満の方の葬祭費支給申請書（同2025年10月8日更新）の5原本を確認した。案内更新日と様式施行日は同一視せず、利用登録解除は現行案内の添付0001.pdfを採用し旧添付や記入例は取得しない。窓口交付は要配慮者用の公式案内（2025年6月27日更新）にも別URLで同じ原本が添付されている。原本SHA256 823fbaaf5f418a7301584899707e4c28cc757328096a795348b1f09696ee25fa と全バイトが一致したため別原本として加算しない。別出典識別子 https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/058/543/21.pdf 。全5頁を計測した同一原PDFからメモリ内で表示し、氏名・住所・資格番号・個人番号・口座・出産／葬祭情報や委任署名等の個別記入欄は未記入であることを目視した。固定印字の保険者番号・制度額・選択肢・区処理欄は本人値ではない。既登録の郵送資格確認書等交付申請とは別原本である。本人確認・資格・母子健康手帳・死亡や葬祭の証明・領収書等は取得しない。制度利用解除、委任・給付申請や提出は代行せず、個別の適格性・額の現行有効性は独自推定しない。

既登録433原本のID・公式URL・原本SHA256と新規相互を照合し、同一SHAの別添付を除いた新規5原本は重複なし。原本1,005,747 B、未記入5頁、文字3,541・スパン474・描画714、画像ブロック0・置換文字0。固定Ironmate TOONとCCCC Deflate9で型付き抽出構造2,956,948 B → 117,858 B、5/5正規JSON構造・TOON再符号化・圧縮復元バイト列とSHA完全一致。画像ブロック0は画像内文字や輪郭文字の不存在を意味しない。OCR、必要項目の独立網羅、印刷適合、受理可否は未検証。板橋区公式サイトの無断複製・転用制限と出典明示を尊重し、原本・画像・全文・座標・個人情報を保存／配布せず、公式URLは出典識別子として保持する。許諾済みとは扱わない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T22:15:04+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/shinsei/1003159.html"
source_title: 板橋区 国民健康保険資格確認書等交付（発行）申請書（窓口申請用）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-qualification-certificate-window","板橋区 国民健康保険資格確認書等交付（発行）申請書（窓口申請用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/159/21.pdf","823fbaaf5f418a7301584899707e4c28cc757328096a795348b1f09696ee25fa",301850,1,777,163,129,0,0,704853,29106,true,"reference-only; measured 1 blank page; window issuance form, exact same original bytes as official accessibility-assistance guide attachment; alias not counted separately; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T22:15:04+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/shinsei/1054890.html"
source_title: 板橋区 マイナンバーカードの健康保険証利用登録の解除申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-my-number-insurance-registration-cancellation","板橋区 マイナンバーカードの健康保険証利用登録の解除申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/054/890/0001.pdf","af1e3ba0504bb19ead4b3dd7f485d482e4c1ecebd4485e8a247c4fe38191787e",211145,1,1128,127,116,0,0,811446,34837,true,"reference-only; measured 1 blank page; current 2025-10-01 guide attachment, not the older attachment; no cancellation requested or identifiers acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T22:15:04+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/shinsei/1003161.html"
source_title: 板橋区 委任状（国民健康保険）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-proxy-mandate","板橋区 委任状（国民健康保険）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/161/202503.pdf","97525714542375f1c2bea4ba5d38a7e2f6cd2872e78c0e70172eeae8a4f78cbe",62855,1,279,49,6,0,0,192435,6445,true,"reference-only; measured 1 blank page; national-health-insurance proxy mandate; no signed authority or identity values acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T22:15:04+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/kyufu/1003149.html"
source_title: 板橋区 出産したとき（出産育児一時金）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-childbirth-lump-sum","板橋区 国民健康保険 出産育児一時金支給申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/149/shutuikushinnseisho.pdf","b5b4a5767756a867ee011e56e8755e62c117d6d79e559a87725d99c774bd125e",357019,1,863,81,304,0,0,793212,28913,true,"reference-only; measured 1 blank page; childbirth benefit application, no pregnancy/birth/financial records acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T22:15:04+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/kyufu/1003148.html"
source_title: 板橋区 亡くなられたとき（葬祭費）（75歳未満の方）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-funeral-benefit","板橋区 国民健康保険 葬祭費支給申請書（75歳未満の方の案内）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/148/sousai.pdf","bc7817aac14a5284719efc76b412d6253a0aa2ced6c50869dcee615e497a3baa",72878,1,494,54,159,0,0,455002,18557,true,"reference-only; measured 1 blank page; national-health-insurance funeral benefit, printed fixed amount is not a personal value or independent eligibility determination; no death or financial records acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-01 23:15 JST 巡回 — 板橋区 国民健康保険の療養費・海外療養費明細・第三者行為傷病届

板橋区公式ホームページの現行添付から、療養費支給申請書（療養費・補装具共通、案内2025年12月25日更新）、海外療養費の診療内容明細書Form A・領収明細書Form B（同2025年12月25日更新）、第三者行為等による傷病届（1）・（2）（同2023年11月28日更新）の5原本を確認した。案内更新日と様式施行日を同一視せず、原本SHAを保持する。Form A の公式添付見出しは診療報酬明細書だが原本の印字は診療内容明細書である。Form A/B は現地医師等が記入して提出する書類として扱い、本人が医師の記入を代用するものではない。傷病届（1）の斜線と別紙を参照する固定印字は原本どおりで、（2）は別紙の届出原本として数える。全5頁を計測した同一原PDFからメモリ内で表示し、氏名・住所・資格番号・口座・医師／診療・事故等の個別記入欄は未記入と目視した。例示、国際疾病分類表、案内・チェックリスト、実際の診療報酬明細書・領収書・医師証明・事故証明・本人確認書類は追加しない。個別の支給・事故責任・適用条件は推定せず、署名や提出も代行しない。

既登録438原本と新規相互のID・公式URL・原本SHA256を照合し、新規5原本は重複なし。原本685,216 B、未記入5頁。うち文字レイヤー2頁は原本330,768 B・文字4,003・スパン607・描画44で、固定Ironmate TOONとCCCC Deflate9による型付き抽出構造2,481,163 B → 94,248 B。残る画像のみの3頁は原本354,448 B・文字・スパン・ベクタ描画0、画像ブロック3を除外し、ページ番号・寸法等のメタデータ453 B → 315 Bのみ完全往復。5/5の対象構造・TOON再符号化・圧縮復元バイト列とSHAは一致したが、画像のみの様式内容を再構成したとは扱わない。置換文字0はOCRや画像内文字の正確性を証明しない。OCR・画像復元・項目の独立網羅・印刷適合・受理可否は未検証。板橋区公式サイトの無断複製・転用制限と出典明示を尊重し、原本・画像・全文・座標・個人情報を保存／配布せず、公式URLは出典識別子として保持する。許諾済みとは扱わない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T23:14:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/kyufu/1003143.html"
source_title: 板橋区 いったん全額を自己負担したときなど（療養費）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-medical-treatment-reimbursement","板橋区 国民健康保険療養費支給申請書（療養費・補装具共通）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/143/ryouyou.sougu.pdf","0f48eca93f070b68dd15e21e2f93b4c25590f9ce2eb5602ede4fbd9151e3a3a8",128278,1,0,0,0,1,0,151,105,true,"reference-only; measured 1 blank raster-only page; no text layer or vector drawings; one image excluded; exact roundtrip for page metadata only, not form reconstruction; no OCR or actual claimant values; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T23:14:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/kyufu/1003147.html"
source_title: 板橋区 海外で診療を受けたとき
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-overseas-treatment-form-a","板橋区 海外療養費 診療内容明細書（Form A）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/147/attach_62331_2.pdf","5b035da152daab603be3ae084acf5c5c27a8e90080e9dc97c19f5a5ce8da5dde",184971,1,2157,353,24,0,0,1344925,50184,true,"reference-only; measured 1 blank bilingual text-layer form, guide attachment heading differs from printed form name; to be completed by treating physician; no healthcare records acquired; no full text or geometry distributed; original untouched"
  "itabashi-nhi-overseas-treatment-form-b","板橋区 海外療養費 領収明細書（Form B）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/147/attach_62331_3.pdf","9dcea9fda28ef135e2535b2fbcd6df739b4e28887422d66ecb2366b77dd568e4",145797,1,1846,254,20,0,0,1136238,44064,true,"reference-only; measured 1 blank bilingual text-layer form; no receipts, charges or physician information acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-01T23:14:28+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/kyufu/1003146.html"
source_title: 板橋区 交通事故にあったときなどの治療費
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-third-party-injury-notice-1","板橋区 第三者行為等による傷病届（1）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/146/3sha1.pdf","11ff5490755cedd79a7dd72644e21498d9559435fa8c9b07701aae77c5068067",88530,1,0,0,0,1,0,151,105,true,"reference-only; measured 1 blank raster-only page; printed crossing and reference to separate sheet are fixed marks, no applicant values; one image excluded; exact page metadata only, no OCR or content reconstruction; no full text or geometry distributed; original untouched"
  "itabashi-nhi-third-party-injury-notice-2","板橋区 第三者行為等による傷病届（2）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/146/3shab2.pdf","cf0e51e4cafc5fa826cea547e75a5948e5141d652639c361606a52d0f366b75f",137640,1,0,0,0,1,0,151,105,true,"reference-only; measured 1 blank raster-only page; separate notice sheet, no incident or personal values acquired; one image excluded; exact page metadata only, no OCR or content reconstruction; no full text or geometry distributed; original untouched"
```


## 2027-01-02 00:15 JST 巡回 — 板橋区 第三者行為傷病届の添付様式・マル障医療助成費申請

既登録443原本の ID・公式URL・SHA-256 と照合し、同一の第三者行為案内（案内ページの更新表示2023-11-28）に掲載された未登録の同意書、誓約書、事故発生状況報告書、人身事故証明書入手不能理由書と、マル障の医療費請求案内（案内ページの更新表示2021-03-29）掲載の医療助成費支給申請書を確認した。別掲の記入例は対象外とした。各原本の全7頁を目視し、固定印刷事項と空欄のある未記入提出様式であることを確認した。記入済み個人情報、実際の事故・医療・診療費の記録は取得していない。公式添付の HTTP Last-Modified は順に2021-04-07、2022-12-16、2021-07-09、2023-11-28、2024-11-12。案内更新日・ファイル配信日を制度施行日とは解釈しない。

公式著作権案内に従い参照メタデータと集計値のみを登録する。文字層ありの3原本4頁は文字2,889、331 span、235 vector drawings、TOON 2,000,803B→80,295B。事故発生状況報告書1頁は文字層もベクトル図形もなく画像1件を除外、ページ情報151B→105Bのみ。マル障2頁も文字層なしだがベクトル図形7,797件を抽出でき、画像22件を除外した構造30,734,703B→962,712B。これら3頁の文字認識・帳票欄の完全性・画像再現は未検証で、帳票そのものの復元を意味しない。5原本の抽出範囲を既存のIronmate TOON・CCCC経路で厳密往復し、抽出構造、復元バイト列、SHA-256が完全一致した。原本PDF、全文、座標、画像は配布しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T00:19:52+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kokuho/kokuho/kyufu/1003146.html"
source_title: 板橋区 交通事故にあったときなどの治療費
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[4]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-nhi-third-party-injury-consent","板橋区 第三者行為 同意書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/146/douisho.pdf","44c1646b30c82fb2cad22b02d83c7ed9a13d2e77825df3182a3f508159cce1a4",109010,1,843,98,4,0,0,505989,20388,true,"reference-only; measured 1 blank text-layer submission form; no personal or consent values acquired; no full text or geometry distributed; original untouched"
  "itabashi-nhi-third-party-injury-pledge","板橋区 第三者行為 誓約書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/146/seiyakusho1.pdf","62f1b9318fae4d4176629620884a972ee23fd06b67e77ccc6dba6c7054fed6eb",360104,1,495,17,7,0,0,264909,10848,true,"reference-only; measured 1 blank text-layer submission form; no personal or pledge values acquired; no full text or geometry distributed; original untouched"
  "itabashi-nhi-third-party-accident-occurrence-report","板橋区 事故発生状況報告書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/146/jikojyoukyou.pdf","f700bc3e5c5758d654ca15c5843c989a11893cf2ce44218be6585b048b3fa947",106506,1,0,0,0,1,0,151,105,true,"reference-only; measured 1 blank raster-only page; one image excluded; exact metadata only, not OCR or form reconstruction; no full text or geometry distributed; original untouched"
  "itabashi-nhi-third-party-accident-certificate-unavailable-reason","板橋区 人身事故証明書入手不能理由書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/146/riyusho.pdf","c0e15572d37f314b6d345db03e680b9e667f555eb24932eb412e8b5551017d3b",116974,2,1551,216,224,0,0,1229905,49059,true,"reference-only; measured 2 blank text-layer submission pages; no accident or applicant values acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T00:19:52+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kenko/shogai/josei/1003220.html"
source_title: 板橋区 心身障害者医療費助成（マル障）の医療費の請求
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-disability-medical-aid-payment-claim","板橋区 マル障医療助成費支給申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/220/0120241112.pdf","c1c5cab6921bde195546f4442ae4d0d518093d1635c61f43f1ff6417ee74418b",413395,2,0,0,7797,22,0,30734703,962712,true,"reference-only; measured 2 blank pages without a text layer, with vector geometry and 22 image occurrences excluded; exact extracted structure only, not OCR, label completeness or form reconstruction; no health, bank or applicant values acquired; no full text or geometry distributed; original untouched"
```

## 2027-01-02 01:15 JST 巡回 — 板橋区 子ども医療証の交付・変更・再交付、ひとり親家庭等医療証の再交付

既登録448原本の ID・公式URL・SHA-256 と照合し、板橋区の子ども医療証の資格手続きおよびひとり親家庭等医療証の資格手続きの公式案内（いずれも案内ページの更新表示2026-12-01）に掲載された新規5原本を確認した。子ども医療証の交付申請、交付申請に添付する申立書、変更（消滅）届、再交付申請、ひとり親家庭等医療証の再交付申請を対象とした。別掲の記入例は除外した。全5頁を目視し、固定印刷事項と未記入欄がある提出用の原本であることを確認した。医療証の公費負担者番号は固定印刷された選択表示であり、個人の受給者番号や記入済み家族情報は取得していない。公式添付の HTTP Last-Modified は順に2024-11-22、2024-05-29、2024-11-22、2024-05-29、2026-07-07。案内更新日・ファイル配信日を制度施行日とは解釈しない。

公式著作権案内に従い参照メタデータと集計値のみを登録する。5原本5頁の文字層と描画構造を抽出し、文字2,624、528 span、2,805 vector drawings、画像ブロック0、置換文字0、TOON 4,564,102B→157,866B。既存のIronmate TOON・CCCC経路で抽出構造、復元バイト列、SHA-256が完全一致した。OCR、ラベルの網羅性、元帳票画像の完全再現、実際の受給資格・個人入力は未検証。原本PDF、全文、座標、画像は配布しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T01:16:17+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/teate/iryohi/1053428/1053047.html"
source_title: 板橋区 子ども医療証の資格に係る関係手続きについて
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[4]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-child-medical-certificate-issue","板橋区 子ども医療証交付申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/053/047/09.pdf","716f2877c9a5d4b5b904c0d7e980a3802634ab7e088cb1b6c78ca375a026a49d",237225,1,811,170,1511,0,0,2077845,67450,true,"reference-only; measured 1 blank certificate issue application; fixed printed labels and unfilled applicant and child fields; no personal values acquired; no full text or geometry distributed; original untouched"
  "itabashi-child-medical-certificate-statement","板橋区 子ども医療証交付申請の申立書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/053/047/03.pdf","8c6be02b40fcd33cb72c5a16194bb390ad903a9b8c8083980cd57a9ab6790f45",84797,1,338,56,725,0,0,883058,28429,true,"reference-only; measured 1 blank statement attached to delayed certificate issue application; no reasons selected or filled; no personal values acquired; no full text or geometry distributed; original untouched"
  "itabashi-child-medical-certificate-change","板橋区 子ども医療費助成制度変更（消滅）届","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/053/047/11.pdf","7f06fcfc574eb48b2fea381463d68a2f22db316cd4932fade60835157fa33700",109845,1,755,125,297,0,0,810155,32082,true,"reference-only; measured 1 blank change or extinguishment notification; fixed printed choices and unfilled household fields; no personal values acquired; no full text or geometry distributed; original untouched"
  "itabashi-child-medical-certificate-reissue","板橋区 子ども医療証再交付申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/053/047/06.pdf","41ceceeb3f0157dacdb6d6d10bc7cf99a1123dd9507e8f1213c98936b49427aa",117281,1,424,119,193,0,0,512515,18879,true,"reference-only; measured 1 blank child medical certificate reissue application; printed public-cost payer numbers are fixed form labels, not claimant identifiers; no personal values acquired; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T01:16:17+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/teate/iryohi/1053935/1065175.html"
source_title: 板橋区 ひとり親家庭等医療証の資格に係る関係手続きについて
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-single-parent-medical-certificate-reissue","板橋区 ひとり親家庭等医療費助成制度 医療証再交付申請書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/175/pdf20250701.pdf","07521760c21e72eec63fd638e0926da34aa9c51f62b7b0a5ddae05a130785a91",96540,1,296,58,79,0,0,280529,11026,true,"reference-only; measured 1 blank single-parent medical certificate reissue application; no certificate number or reason supplied; no personal values acquired; no full text or geometry distributed; original untouched"
```

## 2027-01-02 02:15 JST 巡回 — 板橋区 児童手当の認定・監護確認・変更・消滅

既登録453原本の ID・公式URL・SHA-256 と照合し、板橋区の児童手当申請手続きおよび変更・消滅の届出の公式案内（いずれも案内ページの更新表示2026-12-01）に掲載された5原本を確認した。認定請求書、監護事実の同意書、監護相当・生計費の負担についての確認書、変更届、受給事由消滅届である。全10頁を目視して未記入提出6頁を選定した。同意書の2頁目、監護・生計費確認書の3頁目、変更届の3頁目は記入例のため除外し、確認書の2頁目は説明専用のため除外した。変更届の1・2頁は一般変更用と振込先変更用の未記入様式である。別掲の記入例、他の手続きの説明、個人の記入済み書類は対象外。公式添付の HTTP Last-Modified は前3原本2026-08-25、後2原本2026-09-10。案内更新日・ファイル配信日を制度施行日とは解釈しない。

公式著作権案内に従い参照メタデータと集計値のみ登録。表の pages は測定対象の未記入提出頁数、pdf_bytes と SHA-256 は添付原本全体の値である。記入例・説明専用頁を除いた6頁から文字4,189、666 span、1,484 vector drawings、画像ブロック0、置換文字0、TOON 5,951,988B→223,983B。既存Ironmate TOON・CCCC経路で抽出構造、復元バイト列、SHA-256が完全一致した。OCR、ラベル・記入欄の網羅性、帳票画像の完全再現、実際の個人情報や受給資格は未検証。原本PDF、全文、座標、画像は配布しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T02:21:46+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/teate/teate/1063955/1065840.html"
source_title: 板橋区 児童手当の申請手続きについて
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-child-allowance-recognition","板橋区 児童手当認定請求書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/840/01.pdf","988a8175c7ba6f233178e5d15b6f72ccf939cc214b1755b1945837543de08ee5",159011,1,1203,228,59,0,0,1341936,57121,true,"reference-only; original 1 page, measured blank submission p1; recognition and amount revision choices are printed options; no actual personal values acquired or distributed; no full text or geometry distributed; original untouched"
  "itabashi-child-allowance-custody-consent","板橋区 監護事実の同意書（児童手当用）","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/840/03.pdf","1a5132727634aa29db8c9736f3e17850a0ec96cb8805c74c43d1cdce628bc709",194896,1,548,63,11,0,0,549758,22558,true,"reference-only; original 2 pages, measured blank submission p1 only; filled example p2 excluded; no actual personal values acquired or distributed; no full text or geometry distributed; original untouched"
  "itabashi-child-allowance-care-support-confirmation","板橋区 監護相当・生計費の負担についての確認書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/840/04.pdf","5cac391d03c55f39003e2c8443c46f0aeb41b3f31ad68af25b4d2e19a584e250",272675,1,1252,107,6,0,0,1844599,64836,true,"reference-only; original 3 pages, measured blank submission p1 only; explanation p2 and filled example p3 excluded; no actual personal values acquired or distributed; no full text or geometry distributed; original untouched"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T02:21:46+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/teate/teate/1063955/1064007.html"
source_title: 板橋区 児童手当の変更・消滅の届出について
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-child-allowance-change","板橋区 児童手当変更届","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/064/007/11.pdf","692fdf61eaf6499d05649c89ab2e402b58a04cdf12da11fc25d7b8a62e8b959b",181654,2,681,183,1113,0,0,1576682,55697,true,"reference-only; original 3 pages, measured blank pp1-2 (general and bank change only variants); filled example p3 excluded; no actual personal values acquired or distributed; no full text or geometry distributed; original untouched"
  "itabashi-child-allowance-termination","板橋区 児童手当受給事由消滅届","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/064/007/12.pdf","2d1dbc417693d9034258ec15280e779de56725ce0b501cbf1fa5d3220041ae67",95516,1,505,85,295,0,0,639013,23771,true,"reference-only; original 1 page, measured blank termination notice p1; no termination reason or actual claimant values supplied; no actual personal values acquired or distributed; no full text or geometry distributed; original untouched"
```

## 2027-01-02 03:15 JST 巡回 — 板橋区 令和9年度 保育施設申込み提出書類

既登録458原本の ID・公式URL・SHA-256 と照合し、板橋区の公式「申込み手続きに必要な書類一覧 (令和9年度)」（案内ページの更新表示2026-10-07）から5原本を確認した。教育・保育給付認定申請書兼保育施設利用申込書、希望施設追加用紙、申込児童の健康状況等、家庭状況届出書、就労証明書である。全6頁を目視して未記入提出5頁を選定した。就労証明書の裏面は提出不要と明記された注意事項であり、測定から除外した。別掲の就労証明書記載例は対象外。公式添付の HTTP Last-Modified は前4原本2026-09-10、就労証明書2026-09-09。案内更新日・ファイル配信日を制度施行日とは解釈しない。

公式著作権案内に従い参照メタデータと集計値のみ登録。表の pages は測定対象の未記入提出頁数、pdf_bytes と SHA-256 は添付原本全体の値である。文字層のある2原本2頁は文字4,549、216 span、392 vector drawings、画像ブロック2件を除外し、TOON 2,790,385B→105,544B。申込書、健康状況、就労証明書の3原本3頁には抽出可能な文字層がなく、4,526 vector drawings の抽出構造59,036,791B→2,584,715Bのみを往復した。画像・文字認識、ラベルや記入欄の網羅性、帳票そのものの復元は未検証。5原本について既存Ironmate TOON・CCCC経路で抽出構造、復元バイト列、SHA-256が完全一致した。原本PDF、全文、座標、画像、実際の児童・世帯・健康・就労に関する個人情報は配布しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T03:20:15+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/ninka/1064903/1065165.html"
source_title: 板橋区 申込み手続きに必要な書類一覧 (令和9年度)
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  "itabashi-childcare-application-r9","板橋区 令和9年度 教育・保育給付認定申請書兼保育施設利用申込書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/sinnseisyo.pdf","11b34b8dedc567f131170a66f4a5fcf72be2b9b5b7f8261269ecb2954983bf5c",477380,1,0,0,1630,0,0,21756871,957421,true,"reference-only; measured 1 blank application page; no extractable text layer, vector structure only; no OCR, label completeness or original reconstruction; no full text or geometry distributed; original untouched"
  "itabashi-childcare-preferred-facility-addition-r9","板橋区 令和9年度 希望施設追加用紙","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/kibouenntuika.pdf","bf02131562d7fb07f30df2a2f48e8f38dfa4a740a5d884c2606cf6d87fad5267",113640,1,170,59,390,0,0,536745,15732,true,"reference-only; measured 1 blank additional preference form with text layer; no facility or child values supplied; no full text or geometry distributed; original untouched"
  "itabashi-childcare-child-health-r9","板橋区 令和9年度 申込児童の健康状況等について","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/2kennkou.pdf","0d1c8c3762d183c8c6234c814099e82b2c1510ed568f3dbe1b9c69f9aee913ab",445496,1,0,0,1564,0,0,20666941,922711,true,"reference-only; measured 1 blank child health submission page; no extractable text layer, vector structure only; no OCR or health records; no full text or geometry distributed; original untouched"
  "itabashi-childcare-household-status-r9","板橋区 令和9年度 家庭状況届出書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/3katei.pdf","8bb18882193edc6611fd3af951145f8122e7fac6fce5e57f8eb8630730ddac46",307650,1,4379,157,2,2,0,2253640,89812,true,"reference-only; measured 1 blank household status form with text layer; 2 image blocks excluded; no household values acquired; no full text or geometry distributed; original untouched"
  "itabashi-childcare-employment-certificate-r9","板橋区 令和9年度 就労証明書","https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/syuurousyou.pdf","700b86cff9d3b11cf98ee1747f9120fef3c213f9483e791a9d9f5c9a0928582b",894152,1,0,0,1332,0,0,16612979,704583,true,"reference-only; original 2 pages; measured blank submission p1 only, p2 explicit non-submission instructions excluded; no extractable text layer, vector structure only, not OCR or employment data; no full text or geometry distributed; original untouched"
```


## 2027-01-02 08:15 JST 巡回 — 板橋区 令和9年度 保育施設申込み（求職・介護・転入関係）

既登録463原本の ID・公式URL・SHA-256 と照合し、板橋区の公式「申込み手続きに必要な書類一覧 (令和9年度)」（案内ページの更新表示2026-10-07）から、新規の求職活動申告書・求職活動記録表、介護・看護に関する申立書、タイムスケジュール表、転入に関する誓約書、同居予定申立書の5原本・6頁を目視確認した。求職活動記録表は裏面も提出用であり、原本の印刷済み記載例1行（仮名の会社・活動時刻）は個人の記入値ではない。別掲のタイムスケジュール表記載例は取得・測定対象外。公式添付の HTTP Last-Modified は前3原本2026-09-09、後2原本2026-09-10。案内更新日・ファイル配信日を制度施行日とは解釈しない。

公式著作権案内に従い参照メタデータと集計値のみ登録する。4原本4頁には抽出文字1,481（170 span）、描画3,785項目、画像ブロック19件（抽出構造から除外）があり、TOON 2,463,704B→112,436B。求職活動申告書は1頁目に印刷マーク1文字・1 span のみ、2頁目には抽出可能文字層がなく、原本の全ラベル・文字復元は未検証である。同原本2頁のベクトル描画89項目と微少な文字層の抽出構造だけを TOON 7,235,281B→1,039,457B で往復した。表の pages は測定した提出用頁数、pdf_bytes とSHA-256は添付原本全体の値。既存の固定版Ironmate TOON・CaChereCyCle CCZ経路により、全5原本の抽出構造、TOON復元バイト列とSHA-256は完全一致した。OCR、文字・記入欄の網羅性、原本画像の復元、提出適否、個人の記入値は未検証。原本PDF、全文、座標、画像、フォント、実際の児童・世帯・就労・介護に関する個人情報は配布しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T08:19:22+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/ninka/1064903/1065165.html"
source_title: 板橋区 申込み手続きに必要な書類一覧 (令和9年度)
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-childcare-job-search-r9,板橋区 令和9年度 求職活動申告書・求職活動記録表,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/kyuusyoku.pdf",18f8d1d691f7b84079af90787751c2b013ee99444c75263f755a8eeceb2f99bb,636403,2,1,1,89,0,0,7235281,1039457,true,"reference-only; original 2 pages, measured blank submission p1 and job-search activity log p2; p1 one extractable printed mark, p2 no extractable text; printed illustrative first log row is not an applicant record; vector structure only for remaining glyphs, no OCR, label completeness or original reconstruction; no full text or geometry distributed; original untouched"
  itabashi-childcare-care-statement-r9,板橋区 令和9年度 介護・看護に関する申立書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/kanngo.pdf",99e616a54cab74fab72750ce76641d0b612fd7027d47c13ce945aed1edf176cf,162310,1,494,60,75,16,0,197461,14014,true,"reference-only; measured 1 blank care statement; 16 image blocks excluded; no actual caregiver, child or medical values acquired; no full text or geometry distributed; original untouched"
  itabashi-childcare-care-schedule-r9,板橋区 令和9年度 タイムスケジュール表,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/timeschedule.pdf",3dc4264c9eb4d8b98f96ef7a668229144074ea0307574ab9c2c6181deaa3d444,147935,1,292,47,3661,0,0,2034387,81258,true,"reference-only; measured 1 blank weekly time schedule; separate filled example excluded; no applicant, child or care schedule values acquired; no full text or geometry distributed; original untouched"
  itabashi-childcare-move-in-pledge-r9,板橋区 令和9年度 転入に関する誓約書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/tennyuu.pdf",ae0d3bb94c50836a5346fe9676197976fa4f860a77de6cd3e1d0798dd95a649c,158624,1,449,36,23,0,0,143344,10318,true,reference-only; measured 1 blank move-in pledge; no address or household values acquired; no full text or geometry distributed; original untouched
  itabashi-childcare-cohabitation-statement-r9,板橋区 令和9年度 同居予定申立書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/doukyo.pdf",30b36d6b4a7aac679628899f4a6c5d07a38bf61d8eedf8e0364f3c0d7aa75370,123669,1,246,27,26,3,0,88512,6846,true,"reference-only; measured 1 blank cohabitation statement; 3 image blocks excluded; no applicant, child, relative or address values acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-02 09:15 JST 巡回 — 板橋区 令和9年度 保育施設申込み（在園・住宅契約・就労関係）

既登録468原本のID・公式URL・SHA-256と照合し、板橋区公式の「申込み手続きに必要な書類一覧 (令和9年度)」（案内更新表示2026-10-07）から、新規5原本の保育施設等在園証明書、売買契約書・賃貸契約書等の提出不可理由申立書、育児休業復職証明書、転職に関する誓約書、勤務実績証明書を選定した。全5頁を目視し、実際の児童・世帯・就労先等の記入値はない提出用未記入様式と確認した。公式添付のHTTP Last-Modifiedは在園・転職・勤務実績2026-09-09、住宅契約・復職2026-09-10。サイト更新・配信日は制度の施行日ではない。

公式著作権案内に従い、出典メタデータと集計値のみ参照登録する。文字層のある4原本は文字1,798・172 span、描画203項目、画像ブロック0件（抽出構造から除外）、TOON 651,431B→CCZ 47,197B。抽出文字層なしの1原本は文字0・0 span、描画56項目、画像ブロック0件（抽出構造から除外）、TOON 3,450,475B→CCZ 488,042Bの構造往復のみ。文字認識・原本復元は未検証。 ページ寸法・rawdict type=0・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー比較は整列）に正規化し、固定版Ironmate TOON・CaChereCyCle CCZ経路で全5原本の抽出構造、復元バイト列とSHA-256が完全一致した。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。OCR、ラベル・記入欄の網羅性、原本画像・PDFそのものの復元、提出適否は未検証。原PDF、全文、座標、画像、フォント、実際の児童・家族・就労情報は配布しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T09:16:26+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/ninka/1064903/1065165.html"
source_title: 板橋区 申込み手続きに必要な書類一覧 (令和9年度)
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-childcare-facility-enrollment-certificate-r9,板橋区 令和9年度 保育施設等在園証明書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/zaiennsyou.pdf",a5510bfc70a3a9f7289100224c25d4f08bc76f00e46d5fbfb2c5194a2a147ca0,210891,1,873,82,118,0,0,323870,23503,true,"reference-only; measured 1 blank enrollment certificate; no applicant, child or employment values acquired; no full text or geometry distributed; original untouched"
  itabashi-childcare-housing-contract-unavailable-statement-r9,板橋区 令和9年度 売買契約書・賃貸契約書等の提出不可理由申立書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/baibaikeiyaku.pdf",31068f9bdb1c6462fc0f942917c2e4ba47f991859bf2b6039a1a1e509a1477ed,123562,1,243,17,12,0,0,76127,5768,true,"reference-only; measured 1 blank housing-contract unavailability statement; no applicant, child or employment values acquired; no full text or geometry distributed; original untouched"
  itabashi-childcare-return-to-work-certificate-r9,板橋区 令和9年度 育児休業復職証明書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/fukusyoku.pdf",1d79bbdf9626328cdd54bfa51ce893c508ea2d8081cfe86744328910273f8e7d,274212,1,0,0,56,0,0,3450475,488042,true,"reference-only; measured 1 blank return-to-work certificate; no extractable text layer, vector structure only; OCR and label completeness unverified; no applicant, child or employment values acquired; no full text or geometry distributed; original untouched"
  itabashi-childcare-job-change-pledge-r9,板橋区 令和9年度 転職に関する誓約書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/tennsyoku.pdf",7df3d8d65d297ad954666ff6ecd4583daae3147b713d224427c21445fd74f898,141180,1,356,26,19,0,0,113060,8237,true,"reference-only; measured 1 blank job-change pledge; no applicant, child or employment values acquired; no full text or geometry distributed; original untouched"
  itabashi-childcare-work-record-certificate-r9,板橋区 令和9年度 勤務実績証明書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/kinnmujisseki.pdf",399940b0fb13fbb6e856d7d424e7b6e3d16dc3851d9722456bfb4b18eb9bac55,140736,1,326,47,54,0,0,138374,9689,true,"reference-only; measured 1 blank work-record certificate; no applicant, child or employment values acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-02 10:15 JST 巡回 — 板橋区 令和9年度 保育施設申込み（出生前・変更・辞退・取下げ・収入）

既登録473原本のID・公式URL・SHA-256と照合し、板橋区公式の「申込み手続きに必要な書類一覧 (令和9年度)」（案内更新表示2026-10-07）から、出生前児童の入園申請に関する誓約書、希望施設等変更届、保育施設内定辞退届、保育施設申込取下届、収入申告書の新規5原本を選定した。全5頁をレンダリングして目視し、児童・保護者・収入等の実記入値がない提出用未記入様式と確認した。公式添付のHTTP Last-Modifiedは出生前・収入2026-09-09、変更・辞退・取下げ2026-09-10。ページ更新・配信日は制度の施行日ではない。

公式著作権案内に従い、出典メタデータと集計値のみ参照登録する。内容の文字層がある4原本は抽出文字2,521・258 span、描画2,502項目、画像ブロック0件（抽出構造から除外）、TOON 2,096,905B→CCZ 119,509B。内定辞退届は抽出文字がチェック記号1字・1 spanのみで本文の文字層は利用できず、描画321項目・画像ブロック0件、TOON 7,846,930B→CCZ 1,138,270Bの構造往復のみ。ページ番号・寸法、rawdict type=0のブロックおよび描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キーを整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）で全5原本の抽出構造、復元バイト列とSHA-256が完全一致した。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。QR・画像等の視覚要素、OCR、ラベル・記入欄の網羅性、原本PDF/画像の復元、提出適否は未検証。画像ブロック数が0でも視覚要素がないことを意味しない。原PDF、全文、座標、画像、フォント、実際の児童・家族・収入情報は配布しない。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T10:24:07+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/ninka/1064903/1065165.html"
source_title: 板橋区 申込み手続きに必要な書類一覧 (令和9年度)
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-childcare-prenatal-enrollment-pledge-r9,板橋区 令和9年度 出生前児童の入園申請に関する誓約書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/syussyoumae.pdf",4c18636ac554de292e42541fd5c9b3467642e61447fa7c8c76bc37c54403a706,150585,1,471,23,10,0,0,133550,9499,true,reference-only; measured 1 blank prenatal enrollment pledge; no applicant or child values acquired; no full text or geometry distributed; original untouched
  itabashi-childcare-facility-change-notice-r9,板橋区 令和9年度 希望施設等変更届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/hennkoutodoke.pdf",b6f11af38dd301eaf9e7e3042d81d34f784ab01c8f78e8e54aa92b37f96dc557,270965,1,1207,110,1629,0,0,1219571,64633,true,reference-only; measured 1 blank requested-facility change notice; QR/visual element fidelity unverified; no applicant or child values acquired; no full text or geometry distributed; original untouched
  itabashi-childcare-admission-decline-notice-r9,板橋区 令和9年度 保育施設内定辞退届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/jitaitodoke.pdf",5b87b802b3a334e90d97ff39dc5fb7dc6af2fafe4318f70a6604d2d4b5b38886,713421,1,1,1,321,0,0,7846930,1138270,true,"reference-only; measured 1 blank admission decline notice; only 1 extractable checkbox symbol, substantive text layer unavailable; vector structure only, OCR and label completeness unverified; no applicant or child values acquired; no full text or geometry distributed; original untouched"
  itabashi-childcare-application-withdrawal-r9,板橋区 令和9年度 保育施設申込取下届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/torisagetodoke.pdf",dc14c4b1ee342af6fe25dc10b0497e2f8dc247a28258afcf2daad28bd7997ecb,251938,1,498,48,701,0,0,521438,30714,true,reference-only; measured 1 blank application withdrawal notice; QR/visual element fidelity unverified; no applicant or child values acquired; no full text or geometry distributed; original untouched
  itabashi-childcare-income-declaration-r9,板橋区 令和9年度 収入申告書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/065/165/syuunyuu.pdf",03e4f12e0e45b64750e45c6cd08e5155bdf071a67ec9c243b5423decb7f719fa,145300,1,345,77,162,0,0,222346,14663,true,"reference-only; measured 1 blank income declaration; no actual income, household or applicant values acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-02 11:15 JST 巡回 — 板橋区 保育施設入所後（家庭状況変更・添付書類）

既登録478原本のID・公式URL・SHA-256と照合した。板橋区公式「家庭状況の変更に関する手続きについて」（案内更新表示2026-10-07）で現に案内する家庭状況変更届と添付書類3原本を新規参照登録する。就労証明書・求職活動申告書は既登録の令和9年度入所申込書類とは原本URL・バイト・SHA-256が異なる入所後向け案内上の原本であり、年度の互換性や提出適否を推定しない。公式添付のHTTP Last-Modifiedは家庭状況変更2023-08-04、就労2026-10-05、求職2023-09-26、育児休業取得2023-10-04。ページ更新・配信日は制度の施行日ではない。就労証明書の第2頁は注意事項のみで測定対象外、求職活動記録表の印刷済み例示行は実際の応募者の記録ではない。

次節の退園届を含めて全7原本頁を目視し、説明1頁を除いた未記入様式6頁を測定した。抽出文字4,717・756 span、描画740項目、画像ブロック0件（抽出構造から除外）、TOON 2,008,258B→CCZ 153,467B。ページ番号・寸法・rawdict type=0・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）で抽出構造、復元バイト列、SHA-256が全5原本完全一致した。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素、OCR、ラベル・記入欄の網羅性、原本PDF・画像の復元、提出適否は未検証。画像ブロック0でも視覚要素がないことを示さない。公式著作権案内に従い原PDF、全文、座標、画像、フォント、実際の応募者・児童・家族・就労情報は配布せず、出典メタデータと集計値のみ参照登録する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T11:21:53+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/ninka/1037128.html"
source_title: 板橋区 家庭状況の変更に関する手続きについて
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[4]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-childcare-enrolled-family-status-change,板橋区 保育施設入所後 家庭状況変更届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/037/128/kateijyoukyou8.pdf",7c20ba4520c1b5437c76b5ded7b2b9bdb796b1ba96c53b0368a202e0a6ff1951,144321,1,1134,119,96,0,0,391232,32110,true,"reference-only; measured 1 blank change notice for an enrolled household; no applicant, child, marital or address values acquired; no full text or geometry distributed; original untouched"
  itabashi-childcare-enrolled-employment-certificate,板橋区 保育施設入所後 就労証明書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/037/128/syuurousyou.pdf",099ab16026edc6d9c9815dd26ebb882eeaf001d23d9d3d1b98fb836794a17960,397789,1,1206,323,328,0,0,679982,45453,true,"reference-only; currently listed for changes after enrollment; measured blank certificate p1, excluded instruction-only p2; distinct from the R9 admission original; no applicant, child or employer values acquired; no full text or geometry distributed; original untouched"
  itabashi-childcare-enrolled-job-search-declaration,板橋区 保育施設入所後 求職活動申告書・求職活動記録表,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/037/128/kyuushoku.pdf",d8e3a24473df8d962d130cf761e0c7934c62e87b7537039a9d775afa10155d3b,174666,2,1287,139,133,0,0,472892,38663,true,"reference-only; measured blank declaration p1 and submission activity-log p2; printed example row is illustrative, not an applicant record; distinct from the R9 admission original; no applicant, child or job-search values acquired; no full text or geometry distributed; original untouched"
  itabashi-childcare-enrolled-parental-leave-certificate,板橋区 保育施設入所後 育児休業取得証明書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/037/128/3.pdf",a45705e0f14a6c508e117aa4aa0d7b7208b906c98ce8f1b64f303289cf1ff678,119182,1,530,73,60,0,0,207648,17528,true,"reference-only; measured 1 blank parental-leave certificate; no applicant, child or employer values acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-02 11:15 JST 巡回 — 板橋区 保育施設退園届

板橋区公式「退園手続きのご案内」（更新表示2023-10-06）に現に掲載する退園届を1原本追加する。入所内定辞退届・申込取下届とは別の入所後の提出様式であり、未記入1頁、HTTP Last-Modified 2023-08-04を確認した。前節の往復検証・参照登録条件を同じく適用する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T11:21:53+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/ninka/1027120.html"
source_title: 板橋区 退園手続きのご案内
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-childcare-facility-withdrawal-notice,板橋区 保育施設退園届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/027/120/taienn8.pdf",5420a25cfbeffada70acf29a22694a6388f8eb36ddc001e0e4064b641120bef3,114747,1,560,102,123,0,0,256504,19713,true,"reference-only; measured 1 blank withdrawal notice after enrollment; distinct from admission decline and application withdrawal; no applicant, child, household or address values acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-02 12:15 JST 巡回 — 板橋区 あいキッズ（利用登録・変更・休止・辞退・取下げ）

既登録483原本のID・公式URL・SHA-256と照合し、板橋区公式「あいキッズきらきらタイム利用申請」（案内更新表示2026-11-02）から5原本の新規提出様式を参照登録する。公式添付HTTP Last-Modifiedは登録申請2026-10-14、変更・休止・辞退・取下げ2026-10-29。案内更新・配信日は制度の施行日ではない。利用登録申込書兼利用申請書の第3・4頁は印刷済み記入例のため除外し、未記入2頁のみ測定した。他4原本を含む全8頁を目視し、記入例以外の未記入6頁を対象とした。

抽出文字3,956・792 span、描画677項目、画像ブロック44件（抽出構造から除外）、TOON 3,411,844B→CCZ 269,761B。ページ番号・寸法・rawdict type=0のブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）で全5原本の抽出構造、復元バイト列、SHA-256が完全一致した。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素、OCR、ラベル・記入欄の網羅性、原本PDF・画像の復元、提出適否は未検証。画像ブロック数が0でも視覚要素がないことを意味しない。公式著作権案内に従い、原PDF、全文、座標、画像、フォント、実際の応募者・児童・家族情報は配布せず、出典メタデータと集計値のみ参照登録する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T12:20:32+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kyoikuiinkai/houkago/aikids/1036388.html"
source_title: 板橋区 あいキッズきらきらタイム利用申請
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-aikids-registration-application-r9,板橋区 令和9年度 あいキッズ利用登録申込書兼利用申請書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/036/388/sinsei_2026.pdf",a4936706f29a3235603995e9308dd5c5e65df7b6c356106ab980a5cc25f061f5,804713,2,1813,328,394,0,0,1276352,111822,true,"reference-only; measured blank submission pp1-2; printed sample pp3-4 excluded; no actual applicant, child or household values acquired; no full text or geometry distributed; original untouched"
  itabashi-aikids-change-notice,板橋区 あいキッズ申請事項変更届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/036/388/henkou_2026.pdf",ad6c78822787905c77e9ba33302ec3a4915b47515db027c4a2807e3f56b2b268,179770,1,618,113,82,11,0,519765,39645,true,"reference-only; measured blank change notice; no actual applicant, child or household values acquired; no full text or geometry distributed; original untouched"
  itabashi-aikids-kirakira-suspension,板橋区 あいキッズきらきらタイム利用休止届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/036/388/kyusi_2026.pdf",309b54cda833f003961549fe0a72f8828ecde4896ae5967b7016aaee6d12e614,172220,1,566,138,80,11,0,582207,42270,true,"reference-only; measured blank suspension notice; no actual applicant, child or household values acquired; no full text or geometry distributed; original untouched"
  itabashi-aikids-decline-notice,板橋区 あいキッズ利用辞退届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/036/388/jitai_2026.pdf",5a111c8aaa6f617b78d28d8735c5ab2ffea640d1f268512cde614e589fa6064c,167258,1,529,114,62,11,0,532578,39509,true,"reference-only; measured blank decline notice; no actual applicant, child or household values acquired; no full text or geometry distributed; original untouched"
  itabashi-aikids-application-withdrawal,板橋区 あいキッズ申請取下届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/036/388/torisage_2026.pdf",de7fec8bb62560c0571417afcabb3c1cbfa83f42dbf0d1590ac2399ee05088d6,162519,1,430,99,59,11,0,500942,36515,true,"reference-only; measured blank withdrawal notice; no actual applicant, child or household values acquired; no full text or geometry distributed; original untouched"
```


## 日次精度検証 2027-01-02 12:15 JST（数字の微小余白・原本文字項目と枠線）

12/30の日次記録 #697 の同一14原本を登録済み公式URLから取得し、14/14の原本SHA-256が一致した。観測対象は各第1頁のみ（記入例を対象外）。原本全体の合計13,646,783 B。PyMuPDF 1.26.6 の文字層 rawdict type=0、ページ番号・寸法・回転、描画辞書を型付きJSON構造に変換（float.hex()、tuple、Point/Rect/Quad/Matrixを明示し、辞書キーを整列する今回の表現）。抽出文字8,169、765 spans、描画8,924項目、画像ブロック8除外、置換文字0。固定Ironmate TOON 59,758,111 B→固定CCCC CCZ 3,436,823 B。14/14で解析構造・TOON再符号化バイト列・CCZ復元バイトとSHA-256の完全一致を確認した。今回の型付き構造は直前の日次記録と表現が異なるため容量差を改善と見なさない。画像・原PDF・フォントの復元や全頁の表示再現とは別である。

固定kana-power-contextのApache-2.0の公開 `readLatin(number)`、`latinAlternatives` と内蔵英数字重みをNode 24.24.0でCPU実行した。従来と同じrawdict順の各群の異なるNd文字、NFKC正解、4倍bbox、灰度128未満で前景を作る。全32例への事前固定の実周辺余白0.25 ptは従来の余白0に比べ、baseline 14/14、福祉局文字層14/18で変化せず（正→正28、誤→誤4、他0、未知0、両条件で各32例が1領域）。候補集合は元条件で福祉局15/18に正解を含むがtop5精度ではない。改善がなく余白0を維持する。これは位置・分類・ラベルが既知の単字画像試験で、手動A3数字4例の固定位置・独立ラベルが未取得のため前回3/4を再測定したとはしない。漢字・かな・全頁・手書きの新規OCR評価は未実施。

同じ版のprivacy-attorney第1頁の純塗り矩形17項目を順序・塗色・透明度・even-oddを維持して復元し、文字のみ除去した元頁と固定BTK dark_foreground_overlap（閾値128）で照合した。IoU 72dpi 0.5（暗画素1対2）、144dpi 0.9997654234107436、288dpi 1.0を再現した。低解像度細線・文字・画像・全頁の完全表示と区別する。

同一の委任状第1頁を別途レンダリングし視認した限定22項目（見出し2、入力欄ラベル8、選択肢6、注意・指示6）を文字層との照合前に独立目視で列挙した。NFCかつ空白を比較対象外にした原文句の順序付き存在検査は22/22。これは1頁の限定された元原本のNative文字層照合であり、厳密空白・書式、全項目網羅、最終出力の文字一致や受理可否を示さない。原本のページ物理順、空頁、必須注記・選択肢、未確認候補と検証済み訂正を分ける既存合成13検査も維持成功。法的効力は判定しない。原PDF・全文・座標・フォント・画像・モデル・クロップ・個人情報を公開せず、既登録の出典ハッシュと集計値だけを記録する。

```toon
schema: tokyo-pdf-daily-crop-inventory-v1
observed_at: "2027-01-02T12:44:06+09:00"
baseline_receipt: 63585fe1126dfacd0d049ecf64f9b2508ea67bb3
aoi_sha: e0020762043388e777075a0bd01b64f297930339
extractor: PyMuPDF 1.26.6
ironmate_codec_blob: b20c414967e304fd6004c2a9a27b3a70524c4194
cccc_sha: 75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59
cccc_sha256: 29452f35fed2d61872111dc9b596c9cbe1b1bf4de7ebcf63b5fed5dac77468e8
ocr_sha: 68e701e70dee8042fdd3ac5bb34bc07bdd3331f5
latin_blob: a8bf6fdf7d63bf46c8b7a99257ba4b325b59f052
latin_data_blob: 92859336e7e7e4579a94c0d7149923e71c64e1fa
btk_sha: 160eeefd8f63b067f8cc8b74457bd06bcb982733
btk_image_diff_blob: cb241cb55c9f60fb954ebeb1b7d18fe3662aadc8
source_count: 14
source_sha_matches: 14
roundtrip_exact_count: 14
original_pdf_bytes: 13646783
toon_bytes: 59758111
compressed_bytes: 3436823
crop_margin_pt: 0.25
gray_threshold: 128
digits[2]{cohort,count,baseline_correct,baseline_unknown,variant_correct,variant_unknown,baseline_candidate_union,correct_to_correct,correct_to_wrong,wrong_to_correct,wrong_to_wrong,one_region_baseline,one_region_variant}:
  baseline,14,14,0,14,0,14,14,0,0,0,14,14
  welfare-layer,18,14,0,14,0,15,14,0,0,4,18,18
geometry[3]{iou,reference_pixels,candidate_pixels,intersection_pixels,union_pixels,dpi}:
  0.5,1,2,1,2,72
  0.9997654234107436,4262,4263,4262,4263,144
  1,18989,18989,18989,18989,288
visual_source_inventory[4]{kind,observed,native_ordered_phrase_match}:
  heading,2,2
  field,8,8
  instruction,6,6
  option,6,6
visual_source_pages: 1
visual_final_rendered_output_verified: false
synthetic_text_coverage_passed: 13
structure[14]{id,source_sha256,pdf_bytes,pages,characters,spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact}:
  kaiji-governor,3c373ef09a46c38a506c52e549ca5d4f69fb2bb483f9ba7eec043c243097b40e,29143,1,338,29,24,0,0,198323,10862,true
  kaiji-other,e0f3736690682ef57ba6117e0cdac3dc33f3cafa6ba9193f0d8fcd2847dcebff,28937,1,329,29,24,0,0,194488,10647,true
  kaiji-education,a26e9c2e412c0c7552b9c302efea4d9b3d71f1d81ed2681ea17065e239674163,102100,1,390,79,49,0,0,281656,14469,true
  privacy-request,c46e0a3b3555e0ce035d3486cba86a193663024b58db3060602f8f623ea14e22,87596,1,955,58,62,0,0,512610,24506,true
  privacy-attorney,b7d1fa193a742a4e95f88e6d351af99950e97b847f0b3f2d1b809a57e6dd2598,80389,1,664,39,17,0,0,340727,16822,true
  privacy-revision,f2b47d449d21decd2bd9eb8377dd124cfe2f5900fa5a17cb478d99f283aa7739,80323,1,943,60,72,0,0,517857,24919,true
  privacy-revision-attorney,43513fd98f50549f4eeca6174f520ecffc765aa8e13cfe4133913b345c78abe3,72919,1,571,34,17,0,0,295036,14613,true
  privacy-suspension,6d1fada1a1bde98e8d14ee2919923903f8d8dc0245e09ac62d77a29215593a13,83621,1,1015,60,72,0,0,548739,26364,true
  privacy-suspension-attorney,bfb57b7080539b071a6a1f0e1a65f64170257095490a2c2fccb3a291d3e76f8f,71988,1,559,34,17,0,0,289922,14437,true
  career-certificate,e265edea490d6590a183011f5242d803120c946c999ea33aeef4a6643e4746c6,97836,1,787,62,384,0,0,685942,32160,true
  welfare-tsuuin,f346287885ecb081d26b42109e1855910abe8a35f54a52d7d26008cd813204c4,320231,1,988,148,362,0,0,876030,43689,true
  welfare-maruto-a3,3bf13432010128be7963d1c7033292082186f4cf614bef537eacb76afad41043,6846769,1,118,18,4794,4,0,31730971,1843536,true
  welfare-kaigo-a3,db05d41bc256a9ad4fa9d2e87ac2d107cfa5f874ad30e3f11ab3807dbdc979cd,5646379,1,27,6,2925,4,0,22449522,1322244,true
  welfare-ninko,fcf7ca63651114846e0150f5a88be9a900a1c1d1f8f57aa5a28ad5331cb5b42f,98552,1,485,109,105,0,0,836288,37555,true
```


## 2027-01-02 13:15 JST 巡回 — 板橋区 あいキッズ（申立・勤務・求職・産休育休）

既登録488原本のID・公式URL・SHA-256と照合し、同じ板橋区公式「あいキッズきらきらタイム利用申請」（更新表示2026-11-02）の添付書類から、新規5原本を参照登録する。手書き用申立書、直近4週間の勤務表、求職活動申告書、産休・育休用確認書（一斉受付から三次受付）、産休・育休用申立書（随時受付）の別様式である。HTTP Last-Modifiedは一斉確認書2026-10-09、勤務表2026-10-15、他3原本2026-10-14。案内更新・配信日は制度の施行日ではない。全8頁を目視し、申立書の記入例第2頁と勤務表の記入例第2・3頁を除く未記入各第1頁の計5頁のみを測定した。随時受付の申立書は同一頁に未記入様式が2面あるため頁数1として扱う。

抽出文字5,166・625 span、描画1,579項目、画像ブロック0件（抽出構造から除外）、TOON 3,036,089B→CCZ 213,012B。ページ番号・寸法・rawdict type=0のブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）で全5原本の抽出構造、復元バイト列、SHA-256が完全一致した。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素、OCR、ラベル・記入欄の網羅性、原本PDF・画像の復元、提出適否は未検証。公式著作権案内に従い、原PDF、全文、座標、画像、フォント、実際の応募者・児童・家族・就労情報は配布せず、出典メタデータと集計値のみ参照登録する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T13:12:49+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kyoikuiinkai/houkago/aikids/1036388.html"
source_title: 板橋区 あいキッズきらきらタイム利用申請
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-aikids-statement,板橋区 あいキッズ申立書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/036/388/mousitate_2026.pdf",4c49f4ede02ab71b439e410fb0f366bcc800f8553bac8d4a382e67c010b884b0,261343,1,1311,230,718,0,0,856884,57270,true,"reference-only; measured blank p1; printed sample p2 excluded; no actual applicant, child or household values acquired; no full text or geometry distributed; original untouched"
  itabashi-aikids-four-week-work-schedule,板橋区 あいキッズ直近4週間の勤務表,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/036/388/tyokin_2026.pdf",674d293591e05f218168184ccd7a12e1f074e53c1c6b39b92a0f05f284613775,400402,1,516,154,424,0,0,458195,27476,true,"reference-only; measured blank p1; printed samples pp2-3 excluded; no actual applicant, child or household values acquired; no full text or geometry distributed; original untouched"
  itabashi-aikids-job-search-declaration,板橋区 あいキッズ求職活動申告書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/036/388/kyusyoku_2026.pdf",8b1bf976e3a727a4df623f0ac1e4902ddd6df8e31a1621fcf1607a4ed8afd81f,210113,1,845,49,94,0,0,695595,49863,true,"reference-only; measured blank declaration p1; no actual applicant, child or household values acquired; no full text or geometry distributed; original untouched"
  itabashi-aikids-parental-leave-initial-confirmation,板橋区 あいキッズ産休・育休用確認書（一斉受付から三次受付）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/036/388/sanikukyu_1009.pdf",1a7ec7f93f077e26e653eebd15a2bd598b813f5e17e106134c79b41e64266263,227618,1,1361,113,196,0,0,629438,46245,true,"reference-only; measured blank confirmation p1; no actual applicant, child or household values acquired; no full text or geometry distributed; original untouched"
  itabashi-aikids-parental-leave-rolling-statement,板橋区 あいキッズ産休・育休用申立書（随時受付）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/036/388/sankyu_zuiji_2026.pdf",7da28594c9790f795a44507cc8d7afa2e8496847e1ba24b2c3795e971f33704f,201364,1,1133,79,147,0,0,395977,32158,true,"reference-only; measured blank p1 with two repeated blank form panels; no actual applicant, child or household values acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-02 14:15 JST 巡回 — 板橋区 認可外保育施設等の無償化（認定・利用費請求）

既登録493原本のID・公式URL・SHA-256と照合し、板橋区公式「幼児教育・保育無償化（認可外保育施設）」（更新表示2026-11-10）に現に掲載する認定申請書、施設等利用費請求書（償還払い用）、提供に係る領収証、提供証明書、保護者用委任状の5原本を追加参照登録する。認定申請書は以前の令和9年度入所申込原本とはURL・SHA-256が異なる当案内掲載版であり、年度間の適用可否は推定しない。HTTP Last-Modifiedは認定申請2025-10-08、請求2026-11-05、領収証・提供証明2021-06-04、委任状2023-05-19。案内更新・配信日は制度の施行日ではない。全7頁を目視し、委任状の記入例第2頁を除く未記入6頁を測定した。施設等利用費請求書の第2頁は未記入の月別請求欄を含むため対象。

抽出文字2,495・369 span、描画2,145項目、画像ブロック61件（抽出構造から除外）、TOON 11,280,859B→CCZ 824,489B。ページ番号・寸法・rawdict type=0のブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）で全5原本の抽出構造、復元バイト列、SHA-256が完全一致した。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。文字層のある4原本はTOON 1,092,891B→CCZ 91,264B。請求書2頁は抽出文字0・画像ブロック61除外であり、TOON 10,187,968B→CCZ 733,225Bは描画・頁構造だけの往復で、本文・OCR・記入欄復元は未確認。画像・視覚要素、OCR、ラベル・記入欄の網羅性、原本PDF・画像の復元、提出適否は未検証。公式著作権案内に従い、原PDF、全文、座標、画像、フォント、実際の応募者・児童・家族・施設・口座情報は配布せず、出典メタデータと集計値のみ参照登録する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T14:17:09+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/1039614/1004114.html"
source_title: 板橋区 幼児教育・保育無償化（認可外保育施設）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-unlicensed-childcare-benefit-certification,板橋区 認可外保育施設等 教育・保育給付認定申請書兼保育施設利用申込書・施設等利用給付認定申請書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/004/114/sinseisyo.pdf",2c2e22d87ef78f6385118905df37f5516e2e8fe596bf35583299d2564e79f94a,172785,1,1422,181,385,0,0,661643,54824,true,"reference-only; measured blank certification/application p1 currently linked for unlicensed facility use; no actual applicant, child, provider, account or household values acquired; no full text or geometry distributed; original untouched"
  itabashi-unlicensed-childcare-fee-reimbursement,板橋区 施設等利用費請求書（償還払い用）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/004/114/20261106seikyuusyopdf.pdf",9f51921c2cda42a1820b5ec72edd3d5cb58b055c524c17a55cb414a434ea7aec,380604,2,0,0,1661,61,0,10187968,733225,true,"reference-only; measured blank reimbursement claim pp1-2 including blank monthly detail table; no actual applicant, child, provider, account or household values acquired; no full text or geometry distributed; original untouched; no native text; OCR and label completeness unverified"
  itabashi-unlicensed-childcare-service-receipt,板橋区 特定子ども・子育て支援の提供に係る領収証,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/004/114/20210604_205.pdf",c3f0971e8b6798cd70339aa529d390e37201fc98a3b2ef7015ad3a31113dcd0e,82296,1,298,27,21,0,0,101250,9861,true,"reference-only; measured blank provider receipt p1; no actual applicant, child, provider, account or household values acquired; no full text or geometry distributed; original untouched"
  itabashi-unlicensed-childcare-service-certificate,板橋区 特定子ども・子育て支援提供証明書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/004/114/20210604_206.pdf",4d1a069ee84689a4c18351805eb82001a7ed7155f7d8da09e238d8ff1c6dcd02,112885,1,458,90,75,0,0,209012,16015,true,"reference-only; measured blank service certificate p1; no actual applicant, child, provider, account or household values acquired; no full text or geometry distributed; original untouched"
  itabashi-unlicensed-childcare-fee-proxy,板橋区 委任状（施設等利用費請求書・保護者用）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/004/114/20230519ininjyou.pdf",3c6a60d92902d35e0bffb2e7cb0b14031a02618989beafd271ae92ffeaa975dd,113311,1,317,71,3,0,0,120986,10564,true,"reference-only; measured blank authorization p1; printed example p2 excluded; no actual applicant, child, provider, account or household values acquired; no full text or geometry distributed; original untouched"
```


## 2027-01-02 15:15 JST 巡回 — 板橋区 延長保育・保育所入所停止

既登録498原本のID・公式URL・SHA-256と照合し、板橋区公式の延長保育案内、延長保育料助成制度、入所後の案内に現に掲載する延長保育辞退届、延長保育申込書・家庭状況届、延長保育用就労証明書、延長保育料助成申請書、保育所入所停止申請書の5原本を追加参照登録する。就労証明書は既登録の令和9年度入所申込版とはURL・SHA-256が異なり、当延長保育案内に掲載された令和8年度版である。古い別URLの退園届・延長辞退届、記載例、案内のみのPDFは追加対象外。HTTP Last-Modifiedは辞退2024-06-13、申込・就労2025-10-02、助成2026-03-27、停止2020-10-05。掲載・配信日は制度の施行日ではなく、申請時の適用可否は推定しない。全7頁を目視し、全て未記入の書類・付随する記入欄と説明であることを確認した。就労証明書第2頁は未記入の保護者記載欄と記入説明を含むため測定対象。

抽出文字4,948・721 span、描画1,059項目、画像ブロック0件、置換文字0。TOON 2,211,253B→CCZ 170,152B。ページ番号・寸法・rawdict type=0ブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）で全5原本の抽出構造、復元バイト列、SHA-256完全一致。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素、OCR、ラベル・記入欄の網羅性、原本PDF・画像の復元、提出適否は未検証。公式著作権案内に従い、原PDF、全文、座標、画像、フォント、実際の申請者・児童・家族・施設・勤務先・口座情報は配布せず、出典メタデータと集計値のみ参照登録する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T15:19:56+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/ninka/1053448.html"
source_title: 板橋区 延長保育のご案内
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-extended-care-withdrawal,板橋区 延長保育辞退届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/053/448/r6/4.pdf",95b9bc5f375bb28f1f6069d1e074c6ea92cb9b9fd82c31646100c1bfbeaa355c,41318,1,170,18,114,0,0,115639,8790,true,"reference-only; reviewed blank form pp1-1 including blank fields and printed instructions; no actual applicant, child, household, provider, account or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
  itabashi-extended-care-application,板橋区 延長保育申込書・延長保育家庭状況届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/053/448/r8entyoumoushikomi.pdf",b084355d2e774509d4981aa9d2744317f717e276a8b5360b3fa609aaa956561a,267735,2,1187,155,393,0,0,595631,42185,true,"reference-only; reviewed blank form pp1-2 including blank fields and printed instructions; no actual applicant, child, household, provider, account or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
  itabashi-extended-care-employment-proof,板橋区 延長保育用就労証明書（令和8年度案内掲載版）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/053/448/r8syurousyoumeisyo.pdf",dc389063ca420386b87d7a82e968c7a11224b5043a1b29e0507446afcb3aa7d4,257164,2,2380,359,352,0,0,991516,78440,true,"reference-only; reviewed blank form pp1-2 including blank fields and printed instructions; no actual applicant, child, household, provider, account or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T15:19:56+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/ninka/1027692.html"
source_title: 板橋区 延長保育料助成制度について
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-extended-care-fee-subsidy,板橋区 延長保育料助成申請書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/027/692/entyohoiku.pdf",01e829b965d7c95af7f1d8766c7943df5ebfbf727f94834b6d86d87b72c80e4e,98436,1,834,114,138,0,0,339327,26532,true,"reference-only; reviewed blank form pp1-1 including blank fields and printed instructions; no actual applicant, child, household, provider, account or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T15:19:56+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/ninka/1027119.html"
source_title: 板橋区 その他・問い合わせ（入所後）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-enrolled-care-suspension,板橋区 保育所入所停止申請書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/027/119/teisi.pdf",bb7393910b76e782dfb6daab2375a960c7c5936178cdafc717dad320c12e6fa4,86848,1,377,75,62,0,0,169140,14205,true,"reference-only; reviewed blank form pp1-1 including blank fields and printed instructions; no actual applicant, child, household, provider, account or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```


## 2027-01-02 16:15 JST 巡回 — 板橋区 私立幼稚園保護者補助金・病児病後児保育利用登録

既登録503原本のID・公式URL・SHA-256と照合し、板橋区公式の私立幼稚園補助制度（移行園・現行園、両ページ更新表示2026-12-11）と病児・病後児保育利用登録（更新表示2026-11-06）に現に掲載する、移行園と現行園の令和8・9年度の手書き用認定申請兼補助金交付申請4原本、病児・病後児保育事業利用登録書・児童票1原本を参照登録する。幼稚園の別年度・別制度様式は別URL・別SHA-256で、公式の併記を維持する。記入例・案内のみ・必要書類一覧・フローチャートは含めない。HTTP Last-Modifiedは移行園／現行園の令和8年度版2025-09-29、令和9年度版は移行園2026-10-27・現行園2026-10-26、病児登録2024-12-02。掲載・配信日は制度の施行日ではなく、申請時の適用可否は推定しない。全10頁を目視し、記入欄が空欄の様式と印刷済み説明であることを確認した。児童票は健康情報等の記入欄を含むが、実際の児童情報は取得していない。

抽出文字19,357・2,133 span、描画2,813項目、画像ブロック0件、置換文字0。TOON 7,445,831B→CCZ 573,410B。ページ番号・寸法・rawdict type=0ブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）で全5原本の抽出構造、復元バイト列、SHA-256完全一致。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素、OCR、ラベル・記入欄の網羅性、原本PDF・画像の復元、提出適否は未検証。公式著作権案内に従い、原PDF、全文、座標、画像、フォント、実際の申請者・児童・健康・家族・施設・勤務先・口座情報は配布せず、出典メタデータと集計値のみ参照登録する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T16:16:19+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kyoikuiinkai/youchien/shiritsu/1034499.html"
source_title: 板橋区 子ども・子育て支援新制度へ移行している私立幼稚園（移行園）の補助制度
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-kindergarten-new-system-certification-r8,板橋区 移行園 認定申請書兼保護者補助金交付申請書（令和8年度・手書き用）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/034/499/r8sinseisyotegaki.pdf",72a1888064b5a6f95c54d4665800eb47be505cbcda9d9b98e623f4795d6e18f5,367795,2,4337,410,505,0,0,1563607,122593,true,"reference-only; reviewed blank form pp1-2 including blank fields and printed instructions; no actual applicant, child, household, provider, account, health or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
  itabashi-kindergarten-new-system-certification-r9,板橋区 移行園 認定申請書兼保護者補助金交付申請書（令和9年度・手書き用）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/034/499/r9shinseisyo.pdf",4bafbdaea7a30fe55f412db3836e72f58d5e9e150e1af909e59496864875b130,367289,2,4310,408,505,0,0,1556260,121729,true,"reference-only; reviewed blank form pp1-2 including blank fields and printed instructions; no actual applicant, child, household, provider, account, health or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T16:16:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kyoikuiinkai/youchien/shiritsu/1013100.html"
source_title: 板橋区 子ども・子育て支援新制度へ移行していない私立幼稚園（現行園）の補助制度
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-kindergarten-existing-system-certification-r8,板橋区 現行園 施設等利用給付認定申請書兼私立幼稚園保護者補助金交付申請書（令和8年度・手書き用）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/013/100/r8sinseisyotegaki.pdf",ba99f0d423fee66e1c1c57994c80480f280efd67c2188aa0858e0dbf7aa71274,352972,2,4230,476,524,0,0,1589024,121835,true,"reference-only; reviewed blank form pp1-2 including blank fields and printed instructions; no actual applicant, child, household, provider, account, health or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
  itabashi-kindergarten-existing-system-certification-r9,板橋区 現行園 施設等利用給付認定申請書兼私立幼稚園保護者補助金交付申請書（令和9年度・手書き用）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/013/100/r9shinsei.pdf",c92624bacb3175df77eb6d6cd94175031f54688dff40ac6dab46eb76606f2c71,352519,2,4203,474,524,0,0,1581760,121426,true,"reference-only; reviewed blank form pp1-2 including blank fields and printed instructions; no actual applicant, child, household, provider, account, health or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T16:16:21+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 91c192478d5e983b4c598bc5b528f74d925b3404
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/myouni/1055493.html"
source_title: 板橋区 病児・病後児保育のご案内（利用登録）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-sick-childcare-registration-child-sheet-r8,板橋区 病児・病後児保育事業利用登録書・児童票（令和8年度案内掲載版）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/055/493/0.pdf",5f6fbc416451f34ad91e24f1696e2bf97c9ca7f87302275c905c161f6da0124e,235480,2,2277,365,755,0,0,1155180,85827,true,"reference-only; reviewed blank form pp1-2 including blank fields and printed instructions; no actual applicant, child, household, provider, account, health or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```


## 2027-01-02 17:15 JST 巡回 — 板橋区 ショートステイ・トワイライトステイ／ベビーシッター利用料助成

既登録508原本のID・公式URL・SHA-256と照合し、板橋区公式のショートステイ・トワイライトステイ（ページ更新表示2026-12-14）、乳児ショートステイ・子どもショートステイ（協力家庭）（両2026-12-11）、ベビーシッター利用料助成（2026-09-28）に現に掲載する未記入申請書3原本と、令和8年度の郵送申請用補助金交付申請兼請求書・利用内訳表2原本を参照登録する。3種類のショートステイは別の施設・制度の書式として別URL・SHA-256である。HTTP Last-Modifiedはショートステイ3原本2023-03-29、ベビーシッター2原本2026-04-13で、現在の公式案内に掲載される配信版であることのみ確認し、施行日・個別の適用可否は推定しない。申請書5頁と申請書に付属する未記入添付書類チェックリスト1頁の全6頁を目視し、記入欄・チェック欄が空欄であることを確認した。記入例、利用案内、Q&A、Excel版は含めない。申請者・児童・口座・施設・健康情報を記入する欄が存在するが、実際の個人情報は取得していない。

抽出文字3,971・510 span、描画1,083項目、画像ブロック4件、置換文字0。TOON 1,868,903B→CCZ 148,880B。ページ番号・寸法・rawdict type=0ブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）で全5原本の抽出構造、復元バイト列、SHA-256完全一致。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素、OCR、ラベル・記入欄の網羅性、原本PDF・画像の復元、提出適否は未検証。公式著作権案内に従い、原PDF、全文、座標、画像、フォント、実際の申請者・児童・健康・家族・施設・勤務先・口座情報は配布せず、出典メタデータと集計値のみ参照登録する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T17:34:26+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 23b8d8b157ee53343b98c03ebf93b868b124cc2d
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/short/1004469.html"
source_title: 板橋区 ショートステイ・トワイライトステイ事業
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-shortstay-twilight-application-r8,板橋区 ショートステイ・トワイライトステイ事業利用申請書（令和8年度案内掲載版）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/004/469/230401matsuba.pdf",c08bb0e995f750b427a031205b58d0836dfd4c3fd3abc42f65fc30da42983b39,105266,1,807,95,104,0,0,311906,27054,true,"reference-only; reviewed blank form pp1-1 including blank fields, printed instructions, and any blank checklist; no actual applicant, child, household, provider, account, health or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T17:34:26+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 23b8d8b157ee53343b98c03ebf93b868b124cc2d
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/soudan/soudanjo/1035359/1054985/1045069.html"
source_title: 板橋区 乳児ショートステイ事業
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-infant-shortstay-application-r8,板橋区 乳児ショートステイ事業利用申請書（令和8年度案内掲載版）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/004/470/230401nyuuji.pdf",d1981863e0838ceb30eeb746d3993a35b56d214793fa5dfc3409671171ccd250,105697,1,779,95,104,0,0,305978,25852,true,"reference-only; reviewed blank form pp1-1 including blank fields, printed instructions, and any blank checklist; no actual applicant, child, household, provider, account, health or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T17:34:26+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 23b8d8b157ee53343b98c03ebf93b868b124cc2d
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/short/1031687.html"
source_title: 板橋区 子どもショートステイ（協力家庭）事業
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-cooperative-family-shortstay-application-r8,板橋区 子どもショートステイ（協力家庭）事業利用申請書（令和8年度案内掲載版）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/031/687/230401kyouryokukate.pdf",bc3365a051df8eaae1037ab6a8cb375f4a7bc20d31bf44f8a19f26007c6623aa,104169,1,748,92,98,0,0,292890,26118,true,"reference-only; reviewed blank form pp1-1 including blank fields, printed instructions, and any blank checklist; no actual applicant, child, household, provider, account, health or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T17:34:27+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 23b8d8b157ee53343b98c03ebf93b868b124cc2d
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/1048822.html"
source_title: 板橋区 ベビーシッター利用料助成事業（郵送申請用様式）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-babysitter-fee-grant-claim-r8,板橋区 ベビーシッター利用料助成事業 補助金交付申請書兼請求書（令和8年度・郵送用PDF）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/048/822/08sinseisho.pdf",2f6e08bb87a725f2bb80b55df4df5d3db3f02494de8a844ec8cc75cf09544fc8,282845,2,1028,76,468,4,0,544189,41673,true,"reference-only; reviewed blank form pp1-2 including blank fields, printed instructions, and any blank checklist; no actual applicant, child, household, provider, account, health or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
  itabashi-babysitter-fee-use-details-r8,板橋区 ベビーシッター利用支援事業（一時預かり利用支援）利用内訳表（令和8年度・郵送用PDF）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/048/822/08uchiwake.pdf",845a7a8f76d5bbe3ba4edd2ecef892d63b0b2dfa7feacacef76f253a51a16493,241477,1,609,152,309,0,0,413940,28183,true,"reference-only; reviewed blank form pp1-1 including blank fields, printed instructions, and any blank checklist; no actual applicant, child, household, provider, account, health or employer values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```


## 2027-01-02 18:15 JST 巡回 — 板橋区 産後ケア／妊婦健康診査等助成金

既登録513原本のID・公式URL・SHA-256と照合し、板橋区公式の産後ケア事業（ページ更新表示2026-11-26）、里帰り出産等による妊婦健康診査等助成金（2026-12-14）、多胎妊娠の妊婦健康診査支援事業（2025-04-01）に現に掲載する、産後ケア事業利用登録申請・承認決定通知再交付申請・利用登録変更届の3原本と、里帰り出産等による妊婦健康診査等助成金、多胎妊娠の妊婦健康診査支援事業助成金の各交付申請兼請求書2原本を参照登録する。HTTP Last-Modifiedは産後ケア3原本2025-03-19、多胎妊娠2025-03-27、里帰り出産2026-03-24。掲載・配信日は制度の施行日ではなく、個別の適用可否・支給額は推定しない。全5頁を目視し、申請記入欄・チェック欄が空欄の様式と印刷済みの説明であることを確認した。記入例、案内、施設・助産師一覧、チェック質問票は含めない。妊産婦・児童・健康・所得・受診・口座情報等の記入欄があるが、実際の個人情報は取得していない。

抽出文字4,663・569 span、描画845項目、画像ブロック0件、置換文字0。TOON 1,940,588B→CCZ 155,944B。ページ番号・寸法・rawdict type=0ブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）で全5原本の抽出構造、復元バイト列、SHA-256完全一致。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素、OCR、ラベル・記入欄の網羅性、原本PDF・画像の復元、提出適否は未検証。公式著作権案内に従い、原PDF、全文、座標、画像、フォント、実際の申請者・児童・健康・所得・受診・口座情報は配布せず、出典メタデータと集計値のみ参照登録する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T18:20:44+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 23b8d8b157ee53343b98c03ebf93b868b124cc2d
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/ninshin/ninshin/1051233.html"
source_title: 板橋区 産後ケア事業
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-postpartum-care-registration-current,板橋区 産後ケア事業利用登録申請書（令和8年度案内掲載版）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/051/233/r7touroku.pdf",eddb3c26bbd5a064b9e942e1cb303da71b5751736658b01304fa1689f178d1bf,272613,1,1217,91,77,0,0,388269,32558,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields and printed instructions; no actual personal, household, health, medical provider or account values acquired; no full text or geometry distributed; original untouched; OCR unverified"
  itabashi-postpartum-care-approval-reissue-current,板橋区 産後ケア事業利用登録承認決定通知再交付申請書（令和8年度案内掲載版）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/051/233/r7kettei.pdf",4a77f528fe202a24ddcf74a558c6fe48018ed7f292327b30845f13c9d6e042e7,57434,1,253,34,26,0,0,96432,8442,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields and printed instructions; no actual personal, household, health, medical provider or account values acquired; no full text or geometry distributed; original untouched; OCR unverified"
  itabashi-postpartum-care-registration-change-current,板橋区 産後ケア事業利用登録変更届（令和8年度案内掲載版）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/051/233/r7henko.pdf",77d6e1be88efbdcc8df79aa05d2131d0d8d19e7249e52bec53bead8b9a3a2747,218028,1,458,76,54,0,0,188536,16531,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields and printed instructions; no actual personal, household, health, medical provider or account values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T18:20:45+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 23b8d8b157ee53343b98c03ebf93b868b124cc2d
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/teate/ninshin/1004615.html"
source_title: 板橋区 里帰り出産等による妊婦健康診査等助成金
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-return-birth-prenatal-exam-grant-claim-r8,板橋区 里帰り出産等による妊婦健康診査等助成金交付申請書兼請求書（令和8年度掲載版）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/004/615/20260324_shinnseisyokennseikyuusyo.pdf",50d2ab88136a09559487da10058cb59af8ab878abf4b8604b0eb43a9206da1f1,306130,1,1775,249,502,0,0,857289,63849,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields and printed instructions; no actual personal, household, health, medical provider or account values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T18:20:45+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 23b8d8b157ee53343b98c03ebf93b868b124cc2d
source_index: "https://www.city.itabashi.tokyo.jp/kosodate/ninshin/ninshin/1056548.html"
source_title: 板橋区 多胎妊娠の妊婦健康診査支援事業
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-multiple-pregnancy-exam-grant-claim-current,板橋区 多胎妊娠の妊婦健康診査支援事業助成金交付申請書兼請求書（現行案内掲載版）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/056/548/shinseisyokenseikyuusyo.pdf",ba4e0f4d64f2b9d7779b25c9d34f68717d2b6c6d28edd4273705427015bcd476,114462,1,960,119,186,0,0,410062,34564,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields and printed instructions; no actual personal, household, health, medical provider or account values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```


## 2027-01-02 19:15 JST 巡回 — 板橋区 高齢者緊急通報・住宅改修／区域外就学援助

既登録518原本のID・公式URL・SHA-256と照合し、板橋区公式の高齢者緊急通報システム（ページ更新表示2026-07-01）、高齢者の住宅改修費助成事業（2026-09-08）、区域外就学者申請書（2026-04-01）に現に掲載する、高齢者緊急通報システム利用申請書、添付就労証明書、機器設置承諾書、高齢者住宅設備改修費助成申請書、令和8年度区域外就学援助費受給申請書兼委任状及び同意書の5原本を参照登録する。HTTP Last-Modifiedは緊急通報利用申請・機器設置承諾2023-03-29、就労証明2021-03-29、住宅改修2025-04-01、区域外就学援助2026-03-23。これは配信日であり制度施行日・適用可否・支給額を推定しない。全7頁を目視し、申請記入欄・チェック欄・署名欄が空欄であること及び印刷済みの説明を確認した。住宅改修の付属申請事項・添付書類表は原本第2頁の一部で、単独案内・記入例を別原本として加えない。利用者、家族、緊急連絡先、就労先、健康、所得、口座及び児童に関する記入欄はあるが、実際の情報値は取得していない。

抽出文字4,235・683 span、描画2,017項目、画像ブロック0件、置換文字0。TOON 2,513,391B→CCZ 169,536B。ページ番号・寸法・rawdict type=0ブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）で全5原本の抽出構造、復元バイト列、SHA-256完全一致。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素、OCR、ラベル・記入欄の網羅性、原本PDF・画像の復元、提出適否は未検証。公式著作権案内に従い、原PDF、全文、座標、画像、フォント、実際の申請者・児童・健康・所得・緊急連絡先・就労先・口座情報は配布せず、出典メタデータと集計値のみ参照登録する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T19:15:54+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 23b8d8b157ee53343b98c03ebf93b868b124cc2d
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1003556.html"
source_title: 板橋区 高齢者緊急通報システム
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-elderly-emergency-system-application-current,板橋区 高齢者緊急通報システム申請書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/556/kintuusinsei.pdf",ad62305bdd6975a521f5af68fa65549b2a6a919dfedaacbd9cf3b801830cb0f8,199532,2,1730,127,926,0,0,996358,62609,true,"reference-only; reviewed blank form pp1-2 with blank applicant fields and printed instructions; no actual applicant, child, household, health, emergency contact, employer, income or account values acquired; no full text or geometry distributed; original untouched; OCR unverified"
  itabashi-elderly-emergency-system-employment-certificate-current,板橋区 高齢者緊急通報システム就労証明書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/556/2_syurosyomeisyo.pdf",29d1949e3dbfa6ac45dd1096759fbf0b1f869ebeab094922fb8c79d80ffdaf52,89297,1,514,78,427,0,0,393041,24474,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields and printed instructions; no actual applicant, child, household, health, emergency contact, employer, income or account values acquired; no full text or geometry distributed; original untouched; OCR unverified"
  itabashi-elderly-emergency-system-installation-consent-current,板橋区 高齢者緊急通報システム機器設置承諾書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/556/yatinsyoyuusya.pdf",12d79552b3b7a1ea7411abf1c2a1cf282ed7bbbc13480234a6296d7296481b36,54405,1,197,35,4,0,0,70555,5201,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields and printed instructions; no actual applicant, child, household, health, emergency contact, employer, income or account values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T19:15:54+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 23b8d8b157ee53343b98c03ebf93b868b124cc2d
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1003554.html"
source_title: 板橋区 高齢者の住宅改修費助成事業
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-elderly-housing-renovation-grant-current,板橋区 高齢者住宅設備改修費助成申請書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/554/sinseisyo.pdf",5dbfbb1ec07f7f46c37b5e39f0a94fd14cb2b94cd11152acc651e2a9b35e6924,186138,2,952,293,355,0,0,589195,41825,true,"reference-only; reviewed blank form pp1-2 with blank applicant fields and printed instructions; no actual applicant, child, household, health, emergency contact, employer, income or account values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T19:15:55+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 23b8d8b157ee53343b98c03ebf93b868b124cc2d
source_index: "https://www.city.itabashi.tokyo.jp/kyoikuiinkai/shugakuenjo/1044885/1012233.html"
source_title: 板橋区就学援助 区域外就学者申請書
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-school-expense-aid-outside-district-r8,板橋区 区域外就学援助費受給申請書兼委任状及び同意書（令和8年度）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/012/233/r8_kuikigai_shinseisyo.pdf",6a73ff2de999f00619dac20e3ef21f2bd0ad2fc67d89c78af2e7b5ca76833bb8,181850,1,842,150,305,0,0,464242,35427,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields and printed instructions; no actual applicant, child, household, health, emergency contact, employer, income or account values acquired; no full text or geometry distributed; original untouched; OCR unverified"
```


## 2027-01-02 20:15 板橋区の障害者福祉手当・高齢者紙おむつ・理美容師派遣の現行申請・届出5原本

板橋区公式の[心身障害者福祉手当（区制度）](https://www.city.itabashi.tokyo.jp/kenko/shogai/teate/1003209.html)（2026年8月1日更新）、[高齢者紙おむつ等の支給](https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1044737/index.html)（ページ更新日記載なし、観測時の公式添付欄を確認）、[高齢者理・美容サービス](https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1003563.html)（2026年7月1日更新）に掲載されている認定申請・異動届・口座変更届、紙おむつ支給・購入費助成申請、理美容師派遣利用申請の5原本・6頁を取得。認定申請書の表面と未記入の事務処理欄の裏面を含み、全6頁を個別確認した。記入例・制度案内・資格判定・既記入資料は対象外。口座変更届の印刷済み元号欄は旧元号表記だが、観測時の公式リンクであることのみを確認し、現行提出可否・様式改定日は推定しない。HTTP最終更新観測（認定・異動・口座変更各2026年3月17日、紙おむつ2023年2月10日、理美容2020年1月25日）は様式の施行日ではない。

抽出文字4,261・659 span、描画1,845項目、画像ブロック69件（理美容利用申請のみ、画像データは測定対象外）、置換文字0。ページ番号・寸法・rawdict type=0ブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）でTOON 2,429,566B→CCZ 183,528B、全5原本の抽出構造・復元バイト列・SHA-256完全一致。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素・OCR・ラベルと記入欄の網羅性・原本PDFや画像の復元・提出適否は未検証。公式著作権案内に従い、原PDF、全文、座標、画像、フォント、実際の申請者・個人番号・健康・口座・連絡先・世帯情報は配布せず、出典メタデータと集計値のみ参照登録する。

### 板橋区 心身障害者福祉手当（区制度）

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T20:17:44+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 9f9a7040182738aa4cb546e3ac19242f0b3abb11
source_index: "https://www.city.itabashi.tokyo.jp/kenko/shogai/teate/1003209.html"
source_title: 板橋区 心身障害者福祉手当（区制度）
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[3]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-disability-welfare-recognition-current,板橋区 心身障害者福祉手当認定申請書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/209/nintei.pdf",a91df8e839a62d73d71ec73999dc1d9f9e7fc0e8ce2eacb9aaf636de1aacba6a,152718,2,1536,205,1278,0,0,1205569,88055,true,"reference-only; reviewed blank form pp1-2 with blank applicant and processing fields; no actual applicant, personal number, health, bank, address or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified"
  itabashi-disability-welfare-change-current,板橋区 心身障害者福祉手当異動届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/209/idou.pdf",f1fb27d4e23f3ac0ce4a318d90a6165543e27b621b40f8d4e4741dcf866d3b09,84999,1,552,105,87,0,0,241645,18304,true,"reference-only; reviewed blank form pp1-1 with blank applicant and processing fields; no actual applicant, personal number, health, bank, address or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified"
  itabashi-disability-welfare-bank-change-current,板橋区 心身障害者福祉手当口座変更届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/209/kouzahenkou.pdf",572e88d2c7080146f16a06a6a7568ee9de3c4e36cc6ca2150bb575e70d6b98dd,68708,1,365,27,29,0,0,121515,11473,true,"reference-only; reviewed blank form pp1-1 with blank applicant and processing fields; no actual applicant, personal number, health, bank, address or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified"
```

### 板橋区 高齢者紙おむつ等の支給

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T20:17:44+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 9f9a7040182738aa4cb546e3ac19242f0b3abb11
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1044737/index.html"
source_title: 板橋区 高齢者紙おむつ等の支給
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-elderly-diaper-assistance-current,板橋区 高齢者紙おむつ等支給事業（支給・購入費等助成）申請書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/044/737/040401shinseisho.pdf",e85bcf0ee8bce74d8dc8b9dcbd53c82d650b389a7a6beb09b8403b3330287713,132932,1,985,224,232,0,0,484886,37686,true,"reference-only; reviewed blank form pp1-1 with blank applicant and processing fields; no actual applicant, personal number, health, bank, address or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified"
```

### 板橋区 高齢者理・美容サービス

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T20:17:44+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 9f9a7040182738aa4cb546e3ac19242f0b3abb11
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1003563.html"
source_title: 板橋区 高齢者理・美容サービス
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-elderly-hairdresser-dispatch-application-current,板橋区 高齢者理美容師派遣事業利用申請書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/563/attach_35834_1.pdf",344f617ff294e5406229ecfd1dd1d52647f9baa1f105a4916b2e14c02cec2c6d,129539,1,823,98,219,69,0,375951,28010,true,"reference-only; reviewed blank form pp1-1 with blank applicant and processing fields; no actual applicant, personal number, health, bank, address or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified; 69 image blocks excluded from extraction"
```


## 2027-01-02 21:15 板橋区の高齢者理美容師派遣異動・日常生活用具給付・家具転倒防止の現行申請・届出5原本

板橋区公式の[高齢者理・美容サービス](https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1003563.html)と[高齢者日常生活用具給付](https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1003564.html)（いずれも2026年7月1日更新）、[高齢者家具転倒防止器具取付費用の助成](https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1003562.html)の観測時の公式添付欄にある異動届、用具給付利用申請・調査票、家具転倒防止助成申請・家屋所有者承諾書の5原本・6頁を取得。家具転倒防止助成申請書の未記入裏面も含め全6頁を個別確認した。記入例・制度案内・既記入資料は対象外。家具転倒防止助成申請書の取得は一時503後の再試行で成功し、HTTP最終更新観測は2025年5月15日（施行日でない）。残り4原本のHTTP最終更新は記録なし。提出適否・資格・給付額は推定しない。

抽出文字3,993・470 span、描画955項目、画像ブロック69件（理美容師派遣異動届のみ、画像データは測定対象外）、置換文字0。ページ番号・寸法・rawdict type=0ブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）でTOON 1,757,216B→CCZ 127,767B、全5原本の抽出構造・復元バイト列・SHA-256完全一致。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素・OCR・ラベルと記入欄の網羅性・原本PDFや画像の復元・提出適否は未検証。公式著作権案内に従い、原PDF、全文、座標、画像、フォント、実際の申請者・個人番号・健康・住所・連絡先・世帯情報は配布せず、出典メタデータと集計値のみ参照登録する。

### 板橋区 高齢者理・美容サービス

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T21:22:57+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 9f9a7040182738aa4cb546e3ac19242f0b3abb11
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1003563.html"
source_title: 板橋区 高齢者理・美容サービス
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[1]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-elderly-hairdresser-dispatch-change-current,板橋区 高齢者理美容師派遣事業異動（変更・消滅）届,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/563/attach_35834_2.pdf",5ee06c2d641bc2c623e9a8af57ae9dbacc01e55f8f1e3eb92279b7cc577d7221,119410,1,872,115,233,69,0,407662,29591,true,"reference-only; reviewed blank form pp1-1 with blank applicant and processing fields; no actual applicant, personal number, health, address, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified; 69 image blocks excluded from extraction"
```

### 板橋区 高齢者日常生活用具給付

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T21:22:56+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 9f9a7040182738aa4cb546e3ac19242f0b3abb11
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1003564.html"
source_title: 板橋区 高齢者日常生活用具給付
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-elderly-daily-living-aid-application-current,板橋区 高齢者日常生活用具給付事業利用申請書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/564/sinsei.pdf",b2d0eda9aead73a60f93e82e9b81b30284d6cdb450545efc6227ec43a8cc276e,113091,1,960,101,230,0,0,416027,31386,true,"reference-only; reviewed blank form pp1-1 with blank applicant and processing fields; no actual applicant, personal number, health, address, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified"
  itabashi-elderly-daily-living-aid-survey-current,板橋区 高齢者日常生活用具給付調査票,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/564/cyousa.pdf",2f62d0987d27f498f55b6e4d5cce95c94695c72c348035c04465534b48e94386,128988,1,726,72,137,0,0,291238,23295,true,"reference-only; reviewed blank form pp1-1 with blank applicant and processing fields; no actual applicant, personal number, health, address, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified"
```

### 板橋区 高齢者家具転倒防止器具取付費用の助成

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T21:23:31+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 9f9a7040182738aa4cb546e3ac19242f0b3abb11
source_index: "https://www.city.itabashi.tokyo.jp/kenko/kourei/josei/1003562.html"
source_title: 板橋区 高齢者家具転倒防止器具取付費用の助成
reuse_policy: "https://www.city.itabashi.tokyo.jp/kusei/kouhou/about/index.html"
forms[2]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  itabashi-elderly-furniture-fall-prevention-application-current,板橋区 高齢者世帯家具転倒防止器具取付費用助成事業申請書,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/562/r7.sinnseisyo.pdf",6b4234d775f4b46c9f668f4ee7e0c3aa7565a2284cee11249cf0ea6e70ef8ada,102164,2,1232,146,351,0,0,569855,38265,true,"reference-only; reviewed blank form pp1-2 with blank applicant and processing fields; no actual applicant, personal number, health, address, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified"
  itabashi-elderly-furniture-fall-prevention-owner-consent-current,板橋区 家屋所有者承諾書（家具転倒防止器具）,"https://www.city.itabashi.tokyo.jp/_res/projects/default_project/_page_/001/003/562/kaokusyoudakusyo.pdf",25ce1b5a8c77754263812039b920ea69655cc16ff15255d24c75c5767615f903,56783,1,203,36,4,0,0,72434,5230,true,"reference-only; reviewed blank form pp1-1 with blank applicant and processing fields; no actual applicant, personal number, health, address, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified"
```


## 2027-01-02 22:15 足立区の介護保険認定・再交付・委任・送付先変更・居宅サービス計画の現行5原本

板橋区の追加候補5件は既登録原本とURL・SHA-256が一致していたため追加せず、未登録の足立区公式[申請書ダウンロード：税・保険｜介護保険](https://www.city.adachi.tokyo.jp/on-line/shinsesho/kaigohoken.html)の観測時の現行添付欄で、被保険者証・負担割合証等再交付申請書、委任状、後期高齢者医療・介護保険送付先住所（登録・変更・解除）申請書、要介護・要支援認定申請書、居宅サービス計画作成依頼（変更）届出書の5原本を確認した。各原本のHTTP最終更新観測は2026年11月18日（様式の施行日ではない）。原本の全8頁を個別確認し、送付先住所申請書の説明3頁目、居宅サービス計画届出書の記入例2頁目を除いた未記入6頁を測定対象とした。記入済み資料・記入例・制度案内・申請可否判定は対象外。認定申請書の印刷済み版表記は令和8年4月再改正で、現行添付の提供を確認したのみ。

抽出文字5,523・635 span、描画1,957項目、画像ブロック210件（居宅サービス計画届出書のみ、画像データは測定対象外）、置換文字0。ページ番号・寸法・rawdict type=0ブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）でTOON 2,757,234B→CCZ 199,942B、全5原本の抽出構造・復元バイト列・SHA-256完全一致。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素・OCR・ラベルと記入欄の網羅性・原本PDFや画像の復元・提出適否は未検証。足立区公式[このサイトの考え方](https://www.city.adachi.tokyo.jp/hodo/kangae/index.html)の著作権・リンク方針に従い、足立区公式への出典リンクを明記し、原PDF、全文、座標、画像、フォント、実際の申請者・個人番号・健康・住所・連絡先・世帯情報は配布せず、出典メタデータと集計値のみ参照登録する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T22:19:34+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 9f9a7040182738aa4cb546e3ac19242f0b3abb11
source_index: "https://www.city.adachi.tokyo.jp/on-line/shinsesho/kaigohoken.html"
source_title: 足立区 介護保険申請書ダウンロード
reuse_policy: "https://www.city.adachi.tokyo.jp/hodo/kangae/index.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  adachi-care-insurance-card-reissue,足立区 介護保険被保険者証・負担割合証等再交付申請書,"https://www.city.adachi.tokyo.jp/documents/47201/hokennshosaikoufu.pdf",28ddd672cb17dc081019b656c69cf5f7647c6429063f70601e2910dac19dddf2,136154,1,840,72,248,0,0,378712,28563,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields; no actual applicant, personal number, health, address, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified"
  adachi-care-insurance-proxy,足立区 介護保険被保険者証等再交付に係る委任状,"https://www.city.adachi.tokyo.jp/documents/47201/saikoufuininjyou.pdf",9679225aecb5e54a29d853d9ed7e2bca10468c7dde193c6401fb9bab351a91cd,70210,1,404,35,0,0,0,116419,11704,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields; no actual applicant, personal number, health, address, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified"
  adachi-care-insurance-mail-address-change,足立区 後期高齢者医療・介護保険送付先住所（登録・変更・解除）申請書,"https://www.city.adachi.tokyo.jp/documents/47201/soufusakitourokusinseisho.pdf",62a6056013e43d13e42ba0780ea529f604a4ba74eb128d07adab3ba96f53e334,217509,2,1913,174,733,0,0,956225,66451,true,"reference-only; reviewed blank form pp1-2 with blank applicant fields; no actual applicant, personal number, health, address, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified; source page 3 is explanatory, excluded"
  adachi-care-insurance-recognition,足立区 介護保険要介護・要支援認定申請書,"https://www.city.adachi.tokyo.jp/documents/47201/kaigoninnteisinnseisyo.pdf",8916db3ff7783881875648587a7854dfe990fb6f046cf726dfe98fda224ec555,186246,1,1507,208,623,0,0,826863,60439,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields; no actual applicant, personal number, health, address, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified"
  adachi-care-home-service-plan-notice,足立区 居宅サービス計画作成依頼（変更）届出書,"https://www.city.adachi.tokyo.jp/documents/47201/taku_1.pdf",468e9e015ab6a181df7fb94093af84ae64dd6cbcbcefda43d30bac8e9a77f697,203620,1,859,146,353,210,0,479015,32785,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields; no actual applicant, personal number, health, address, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified; source page 2 is filled example, excluded; 210 image blocks excluded from extraction"
```


## 2027-01-02 23:15 足立区の介護保険負担限度額認定・生計困難者負担軽減・家族介護慰労金の現行5原本

足立区公式の[申請書ダウンロード：税・保険｜介護保険](https://www.city.adachi.tokyo.jp/on-line/shinsesho/kaigohoken.html)の現行添付欄から、介護保険負担限度額認定申請書・同意書（令和8年用）、負担限度額認定証再交付申請書、生計困難者等に対する利用者負担額軽減申請書・申告書、軽減確認証再交付申請書、家族介護慰労金支給申請書・交付請求書兼口座振替依頼書の5原本を取得した。各原本のHTTP最終更新観測は2026年11月18日（様式の施行日ではない）。負担限度額認定申請書の公式添付欄は令和8年8月1日から有効と表示しているが、個別の利用者資格や提出適否は判定しない。全11頁を個別確認し、負担限度額認定申請書の記入例3・4頁目、家族介護慰労金支給申請書の記入例2頁目を除いた未記入8頁を測定。家族介護慰労金は原本1・3頁目（未記入申請書および請求・振込依頼書）を対象とし、3頁目の印刷済み金額欄は原本の表記そのものに限り、給付額・適用条件・現行支払可否は推定しない。

抽出文字6,238・1,067 span、描画1,768項目、画像ブロック560件（画像データは測定対象外）、置換文字0。ページ番号・寸法・rawdict type=0ブロック・描画辞書をJSON互換値（整数相当の浮動小数点は整数、辞書キー整列）に正規化し、固定Ironmate TOON・CaChereCyCle CCZ（75abe4f08c3934bc0fd1d9ff8b3e5233309dcd59）でTOON 3,095,453B→CCZ 222,059B、全5原本の抽出構造・復元バイト列・SHA-256完全一致。表のpagesは測定対象頁、pdf_bytesとSHA-256は原本全体の値。画像・視覚要素・OCR・ラベルと記入欄の網羅性・原本PDFや画像の復元・提出適否は未検証。足立区公式[このサイトの考え方](https://www.city.adachi.tokyo.jp/hodo/kangae/index.html)の著作権・リンク方針に従い、足立区公式への出典リンクを明記し、原PDF、全文、座標、画像、フォント、実際の申請者・個人番号・口座・健康・住所・連絡先・世帯情報は配布せず、出典メタデータと集計値のみ参照登録する。

```toon
schema: tokyo-pdf-source-intake-v1
observed_at: "2027-01-02T23:14:59+09:00"
extractor: PyMuPDF 1.26.6
ironmate_sha: 9f9a7040182738aa4cb546e3ac19242f0b3abb11
source_index: "https://www.city.adachi.tokyo.jp/on-line/shinsesho/kaigohoken.html"
source_title: 足立区 介護保険申請書ダウンロード
reuse_policy: "https://www.city.adachi.tokyo.jp/hodo/kangae/index.html"
forms[5]{id,name,url,source_sha256,pdf_bytes,pages,characters,text_spans,drawings,images,replacement_characters,toon_bytes,compressed_bytes,roundtrip_exact,publication}:
  adachi-care-insurance-burden-limit-r8,足立区 介護保険負担限度額認定申請書・同意書（令和8年用）,"https://www.city.adachi.tokyo.jp/documents/47201/8futangennshinsei.pdf",aebd74e4e71478d8ca727a6c7532a1b7c3e557d5ec51442231f5ffaa6cbd2b45,331381,2,2191,246,571,34,0,972138,66401,true,"reference-only; reviewed blank form pp1-2 with blank applicant fields; no actual applicant, personal number, health, address, bank, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified; source pages 3-4 are filled examples, excluded; 34 image blocks excluded from extraction"
  adachi-care-insurance-burden-limit-certificate-reissue,足立区 介護保険負担限度額認定証再交付申請書,"https://www.city.adachi.tokyo.jp/documents/47201/saikoufu.pdf",71656d0616ed5263a2bb8e4912d0f06d4f84caf28ee3b057bb629d2b0ee3123d,11810,1,397,102,249,122,0,283579,17075,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields; no actual applicant, personal number, health, address, bank, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified; 122 image blocks excluded from extraction"
  adachi-care-insurance-low-income-reduction-application,足立区 生計困難者等に対する利用者負担額軽減申請書,"https://www.city.adachi.tokyo.jp/documents/47201/sinseisyo.pdf",d85ba820b4b1e1d2eb49cce03a2abbb13fe193ea185eb1bacce50cab729674f9,230179,2,1952,308,595,282,0,961988,71611,true,"reference-only; reviewed blank form pp1-2 with blank applicant fields; no actual applicant, personal number, health, address, bank, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified; 282 image blocks excluded from extraction"
  adachi-care-insurance-low-income-reduction-certificate-reissue,足立区 生計困難者に対する利用者負担額軽減確認証再交付申請書,"https://www.city.adachi.tokyo.jp/documents/47201/seikeikonsaikouhusinsei.pdf",52cfe1dbf42bfa708a4a67c76c134db4ddba8a9e41ef345f90bec08af59d708e,93019,1,345,104,212,122,0,255016,16211,true,"reference-only; reviewed blank form pp1-1 with blank applicant fields; no actual applicant, personal number, health, address, bank, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified; 122 image blocks excluded from extraction"
  adachi-family-care-allowance-application,足立区 家族介護慰労金支給申請書,"https://www.city.adachi.tokyo.jp/documents/47201/iroukinsinsei.pdf",02cbf561745f267dc0412bf5a486f9ad3c897dfecdbd14048234b4827c60b98d,327745,2,1353,307,141,0,0,622732,50761,true,"reference-only; reviewed blank form pp1 and 3 with blank applicant fields; no actual applicant, personal number, health, address, bank, contact or household values acquired; no full text, geometry or images distributed; original untouched; OCR and submission acceptance unverified; source page 2 is filled example, excluded; original page 3 contains preprinted claim amount, not an inferred benefit"
```
