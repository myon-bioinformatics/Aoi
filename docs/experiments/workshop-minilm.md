# Aoi バイキルト × PSWB MiniLM 比較実験

Aoi #445 / PSWB #310 の既存実装を接続する実験用コード。新しいモデル・学習・パッケージ依存・GitHub Actions ワークフローは追加しない。実行時にチェックアウトに書き込まず、一時ディレクトリへ PSWB の `write_js()` が生成した既存 Worker を観測用に計装する。BTK の `chrome_eval()` と既存 HTTP ブラウザ環境を利用する。

## ファイル

- `scripts/workshop_benchmark.py`: 10 件の固定架空事例、手動 0/5/20/50/100 と現行 auto の比較、実行・集計。
- `scripts/workshop_benchmark_runner.mjs`: 実際の `createNliJudge().score()` を逐次呼び出す。終了時に close。Worker 起動数、実トークン、実行時間、取得可能な Resource Timing を保持。
- `tests/test_workshop_benchmark.py`: オフライン回帰検査。モデルはモックであり、結果を実モデル実測と混ぜない。
- `docs/evidence/workshop-minilm-20261217.jsonl`: 2026-12-17 の実行証跡（ヘッダー、全事例、セッション、集計）。

## 実行

Python 3.12+ と既存の Aoi / PSWB / BTK のローカルチェックアウトを使用。実モデルの計測には Chromium、PSWB の固定 CDN / Hugging Face 資産への接続または既存のアクセス可能なキャッシュが必要。ネットワーク取得を伴わない準備のみがデフォルト。

```sh
PYTHONPATH=.:pythdragoras:queryu:sakanalytics:nagoyaction python -S -m unittest discover -s tests -p "test_workshop*.py" -v
python scripts/workshop_benchmark.py \
  --aoi . --pswb ../PySaiyanWeBoo --btk ../BrowserTestKit \
  --out preparation.json
```

実モデルを明示的に実行（初回は大きなモデルのダウンロードが発生し得る）。既存のチェックアウトと使用可能な Chromium を指定すること。実行環境の `--runner-label` は GitHub Actions 上の該当する runner が確定している場合に限って指定する。

```sh
python scripts/workshop_benchmark.py \
  --aoi . --pswb ../PySaiyanWeBoo --btk ../BrowserTestKit \
  --out observation.json --run-model --repeat 3 \
  --makimono ../MAKIMONO --makimono-assets /path/to/existing/assets
```

`--makimono` と `--makimono-assets` は省略可。既存の Transformers.js / ONNX Runtime Web の `--plan` を読み取るだけで、再取得・再ビルドしない。PSWB 現行の固定 CDN / モデル revision の経路と、MAKIMONO の別の資産 receipt を同一資産だとはみなさない。モデル資産をローカルに保持している場合、`--verified-model-manifest /path/to/assets.jsonl` により既存 CCCC `verify_stream` で、manifest と同じディレクトリ以下にある実ファイルを照合できる。各行は `path`（相対パス）、`bytes`（バイト数）、`sha256`（期待SHA-256）。これもブラウザが実際にロードした完全な資産集合とは別の観測。

`--verify-instrumentation` は別ブラウザで計装前後の全70スコアを比較し、CacheStorageの実体をストリームで数える。タイム計測には混ぜない。

同一 Chromium プロファイルを反復単位で再利用するには `--shared-browser`。各段階で Worker は閉じるため、初回 Worker と同一 Worker の再利用を区別できる。最初の非空段階だけがモデルの取得を伴う可能性があり、以降と同じ冷キャッシュ条件ではない。CDP 失敗時もグループ単位の確認済み結果を回収する。

GitHub Actions の CPU/runner 時間ベースの推定 J は `--runner-label ubuntu-24.04` などの明示指定時のみ既存 NagoyAction `ci_energy_estimate()` で求める。ローカルの電力実測、GPU 電力、ブラウザの真の消費電力量ではない。ローカル測定時間を仮の標準公開 runner 条件に当てはめる場合は `--reference-runner-label ubuntu-24.04` を用い、実際の runner と混同しない。

## 計測設計と判定

- 事実（状態判定用）と自然言語の正解ラベル（NLI 用）を別に固定する。スコアは事実に昇格させない。未確認・否定・別件・引用を混同しない。今回は架空の10件のみで、統計的な一般化や閾値の校正はしていない。
- 明示テンションは強制比較、auto は現行 `budgeted_case()` の選択をそのまま使う。各条件の最初の非空リクエストを Worker 初回、以降を再利用と分類。既定では条件ごとに BTK セッションを分け、`--shared-browser` では同一プロファイル内で Worker を分ける。順番は反復ごとに変える。Worker cold とブラウザのディスク/ネットワークキャッシュ cold は区別し、後者を保証しない。
- モデルの `attention_mask` の非padding数（特殊トークン・切り詰め後を含む）とpadding込みテンソル要素数を分離する。生成トークンではない。PSWB の最大長256、既存の FP32/WASM、固定 revision とスコア計算は変更しない。
- 正解率は選択・観測された仮説のみを分母にし、別に全7仮説に対する観測カバレッジと各条件の共通仮説 `repair` の正解率・対応比較（100 を基準）を出力。仮の entailment 閾値は 0.5。推論していない仮説は正解にも不正解にも数えない。反復は同一事例であり独立サンプルではない。
- `hypothesis_bytes` は Aoi の予算契約上の仮説JSON容量（空は0）、`request_bytes` は実際に渡す premise と仮説のシリアライズ容量（RPC外枠を除く）。spell は CCCC の実際の発行・照合を別計測する。Worker の転送容量・モデル資産は Resource Timing の可視範囲に限り記録する。0/非公開/欠落は null とし、クロスオリジンやキャッシュのため完全な容量を確定できない場合、全モデル容量・全通信容量は null のままとする。ローカル manifest の保持容量や MAKIMONO の receipt で上書きしない。
- 結果は JSON に記録。状態判定、Worker first/reuse、tokenize/model forward、推定 J を分離。失敗は null とエラーを記録し、連続2回で同じセッションの残りを blocked とする。モデル無しで0件の処理は skip として区別する。`yourself.collect()` で観測環境、git SHA/dirty、生成した JS の SHA-256 を保持する。`SakAnalytics` の既存 `describe` / `observed_proportion` / `paired_sample_summary` を使用する。

## 2026-12-17 JST 実行結果（1反復、架空10件）

Aoi d41e865fac0f04a7ccdfddd8f40c4932431375a1、PSWB 16ff96345cab7ab9e0641663394d80e6bbe9f466、BTK d487bee2701e7d2e1279eafaa352e02578d2b564、MAKIMONO 8e9c22b3fd62d218c26ac9f193f46ccb2b6951d4 の clean checkout を観測。Chromium 151.0.7922.34 headless shell、WASM FP32、1 thread、固定 MiniLM revision。モデル・Worker の実行は全条件成功。

| Tension | selected accuracy | observed pairs | nonpad / padded tokens | hypothesis B/case | Worker first ms | reuse mean ms | reuse reference J |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | N/A | 0 | 0 / 0 | 0 | N/A | N/A | N/A |
| 5 | 6/10 | 10 | 411 / 411 | 70 | 3986.1 | 47.9 | 0.816 |
| 20 | 21/30 | 30 | 1183 / 1233 | 178 | 81678.5 | 140.2 | 2.389 |
| 50 | 39/50 | 50 | 1945 / 2055 | 311 | 4739.8 | 240.7 | 4.101 |
| 100 | 54/70 | 70 | 2757 / 3087 | 478 | 3727.9 | 358.0 | 6.100 |
| auto | 14/18 | 18 | 705 / 735 | 106.8 (mean) | 4916.3 | 160.0 | 2.727 |

実行順 20 → auto → 0 → 100 → 50 → 5。20 は最初のダウンロードと起動込み。他段階は同一プロファイルの資産キャッシュを使い、Worker のみ新規。初回値の差をテンション固有の効果とは解釈しない。再利用回数は固定非ゼロ9回、auto 5回。`ubuntu-24.04` （4 vCPU × 4.26 W）の参照シナリオをローカルで得られた実時間へ当てはめた推定Jであり、実機の電力測定ではない。

状態判定は60/60。auto は request / sent / booked / declined の4件で推論なし（Worker起動・tokenとも実測0）。100との比較でペア数70→18、トークン2757→705、74.4%減。共通 repair の精度は5/20/50/100で同じ6/10、auto の共通観測6件では同じ4/6。観測するラベル集合が変わるため、全仮説の見かけの正解率をモデル能力向上と解釈しない。テンション0のNLI精度は未定義。

CCCC実測: 元の仮説パック537 B、圧縮コンテナ379 B、可搬呪文597 B。符号化後の呪文は元テキストより大きく、ネットワーク圧縮効果とはみなさない。SHA-256とサイズを使う復元検証は成功。別ブラウザの計装前後比較は70/70ペアのスコアが一致（最大絶対差0）。CacheStorage の実バイト数は ONNX 428,127,016 B、tokenizer.json 17,082,854 B、tokenizer_config.json 1,255 B、config.json 921 B、合計445,212,046 B。ONNX配布先Content-Lengthも一致した。これらは実際のキャッシュレスポンス本文サイズであり、暗号学的資産照合、ディスク占有量または転送量ではない。JS/WASMの取得可能なResource Timingは証跡に記録し、全ランタイム資産・転送容量は未確認。MAKIMONOのplanに実資産receiptはなかったので総容量・推定Jを補完していない。

実電力量、ネットワーク完全な冷キャッシュの反復比較、標本外精度、Aoi/PSWBの統合後CIは未検証。新規モデル・依存・ワークフローはない。計装アンカーが変わった場合は停止する。

参照: https://github.com/myon-bioinformatics/Aoi/pull/445 / https://github.com/myon-bioinformatics/PySaiyanWeBoo/pull/310 / https://github.com/myon-bioinformatics/MAKIMONO/blob/main/docs/browser-modules.md / https://github.com/myon-bioinformatics/yourself / https://github.com/myon-bioinformatics/SakAnalytics / https://github.com/myon-bioinformatics/CaChereCyCle


## #586: NLI・LLMの同時起動と量子化比較（2026-12-21）

既存の架空10件・7仮説・正解ラベルを再利用し、PSWBの生成済み未計装モジュールをBTKの独立プロファイルで実行する。
PSWBの#586差分適用済みチェックアウト、Aoi、BTKを用いる。明示の `--run-model` がない限りモデル・Workerを起動しない。

```bash
python -S scripts/workshop_benchmark.py --aoi . --pswb ../PySaiyanWeBoo --btk ../BrowserTestKit \
  --out precision.json --compare-precision --runtime-json /path/to/approved-runtime.json --all-precisions --repeat 3 --run-model
```

`--runtime-json` は利用者が既存のPSWB設定から用意した `{"wllama":"…/","model":"…gguf","lite":"…gguf"}`（lite任意）である。
指定しなければNLIのみ。実環境のメモリガードを迂回せず、fullが許可される場合だけ共同起動を測る。
各NLI形式単独と、共同起動（q8、元fp32、同一community版fp32 × nCtx 1024/2048）でケースID・仮説IDを照合。
同一community版fp32との対応比較により、配布元変更と量子化の影響を分離する。
fp16/uint8/q4/bnb4/q4f16は明示指定の単独条件。int8はq8と同一LFS SHA-256のため重複計測しない。
閾値0.5の対応正誤・最大絶対スコア差、NLI起動、LLM初回1トークンを含むwarm、両方のwarm、
NLIのみ停止後のLLM応答、LLMのみ停止後のNLI Worker再利用を別記する。
Page JS heapは参考値。yourself.process_rss_snapshot() を0.25秒間隔で用い、隔離されたBTK子孫の可視RSS総和のサンプル最大値・観測件数・欠測を別記する。共有ページを重複計上し、厳密な全物理RAMピークではない（未測定はnull）。
CacheStorageは保存された応答本文のみで通信量やRAMと区別する。物理iOS/Safari動作は未測定。
実測時は固定されたモデルURLを使い、ブラウザキャッシュや実行環境が違う観測を同一条件に混ぜない。

固定版の配布ファイル一覧は確認済み:
[community ca5daf3](https://huggingface.co/onnx-community/multilingual-MiniLMv2-L6-mnli-xnli-ONNX/tree/ca5daf3d11b6c4b3143b1f4602a2edfb64c3ad7e/onnx);
[original 0a71e92](https://huggingface.co/MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli/tree/0a71e92a985b6e1ad1828cf67ce9c459639c1dca/onnx)。
モデルファイルの存在とWASMでの動作は別。2026-12-21の環境ではBTKのChromiumランチャーに実行本体がなく、q8/fp32の実モデル測定は未実施。上記12月17日の歴史的観測は今回の値ではない。

## 2026-12-27: 端末の推定RAMとコンテキスト予算

Pixel 9a（Google公式仕様は8GB RAM）で通常の短い質問が拒否された。PSWB の端末ヒントは
deviceMemory と JS heap 上限の小さい値であり、WASM を含む割当可能な空きRAMの実測ではない。
Portfolio #950 は 1024 の計画でも短縮した通常プロンプトを使い、道具スキーマを送らない。

Aoi の `inference_ram_budget()` は TalkCompress の推定トークン（o200k 校正、Qwen の実トークンとは別）、
テンプレート、生成予約、確保コンテキストを分ける。KVデータのモデル別概算は次式で、固定長確保の場合は入力を短縮しても同じ確保長のRAMは減らない。

`KV = attention_layers × kv_heads × head_dim × (key_bytes + value_bytes) × allocated_context_tokens`

`estimated_ram = assumed_resident_weights + KV + runtime_overhead + safety_margin`

- 通常の Qwen3.5-0.8B-Q4_0 GGUF: [固定版配布元](https://huggingface.co/ggml-org/Qwen3.5-0.8B-GGUF/tree/1c0b5292de5ccd62235595d1557c0d70d46c3d9d)。配布メタデータの容量563,036,064B、LFS SHA-256 `57d1997790d1744fba5b40a7317df71ea5e2acee28c47e78f0cce39c0703f8cf`。本文取得・実ロードではない。
- [Qwen3.5固定設定](https://huggingface.co/Qwen/Qwen3.5-0.8B/blob/2fc06364715b967f1860aea9cf38778875588b17/config.json) の SHA-256 `b90b86f35c8e6925ef74ee04d0e758f0a845c83a42089ad82bbaa948de9b4204`。24層中6全注意層、18線形注意層、KVヘッド2、head_dim=256。K/V 各FP16と仮定すると全注意KV 12,288B/token。1024と2048でそれぞれ12、24MiB。線形注意の循環状態、MTP、パディング、WASM、Pyodide、Worker、モデル同時常駐等は別。GGUFファイル容量は実常駐RAMとは異なる。
- 軽量Qwen2.5-0.5Bは [MAKIMONO固定登録](https://github.com/myon-bioinformatics/MAKIMONO/blob/b586f3b9c1248b0223d778f88980199dab1c5364/fixtures/budget_compression/models.toon) の491,400,032B、[固定設定](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/blob/2b01de6d1108f9b2b5e46a726aa678a359b6c03b/config.json) は24注意層・KVヘッド2・head_dim=64。FP16仮定では同じ12,288B/token。
- `context_overhead_profile()` は同一モデル、実行器、ホスト、観測範囲の実測ピークから固定費の観測範囲を抽出する。異なるスコープや1点のみを拒否。観測最大値は将来の上限保証ではない。現状の計算器は固定費不明時に合計RAMを null とし、搭載メモリ・ブラウザヒントだけの場合も判定未確認とする。実測割当可能予算がある場合のみ推定比較を返す。
- 質問「ジュールのSI基本単位は？」について、空の索引で Portfolio #950 候補の実際の `ask_messages()` を比較。ツールスキーマ・チャットテンプレートは未計数、本文連結のTalkCompress推定179→40トークン（UTF-8 648→162B）。モデル実トークン、回答精度、実機ピークRAM・消費電力は未測定。
- SSIS の `electric_energy(5, .5, 4)` は仮定5V、0.5A、4sの10J。実電力を観測した結果ではない。既存 NagoyAction の runner 参照エネルギー推定と実機電力を混同しない。

実験は既存 `comparePrecision()` と Yourself の隔離子孫RSS観測を再利用する。1024/2048と中間の
未学習条件で校正を検証する。4GB搭載を通常動作、2GB相当を短縮動作の検証目標とし、iPhone 12以降は暫定の実機検証目安である。機種・ヒントだけで拒否せず、物理端末の動作確認とは区別する。

### 同日追試：固定モデルの実ロードと観測残差

上記「未測定」とした項目のうち、クラウドの隔離実行に限って追加観測した。物理 Android/iOS と実消費エネルギーは引き続き未測定である。

- Qwen3.5-0.8B-Q4_0 GGUF を実取得し、563,036,064 B と上記 SHA-256 の一致を確認した。Wllama 4.0.0、Linux x86_64 Chromium 158.0.8127.0、PSWB `local-model.js` SHA-256 `83cebe06c6e7a9b12ec78aa28f3873d8982c0a6cfb24a37f82eefde2fe8f0236` を使用。
- Portfolio #950 の実 `ask_messages()`（空索引、同じ質問）を、GGUF のチャットテンプレート SHA-256 `273d8e0e683b885071fb17e08d71e5f2a5ddfb5309756181681de4f5a1822d80` と固定 Qwen ソースのトークナイザー SHA-256 `5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42` で別途計数した。通常（3道具）は 3,233 B、1,164トークン＋生成予約256＝1,420。短縮（道具なし）は260 B、46＋128＝174。これはソースのテンプレート計数であり Worker の実使用量ではない。
- 同じ短縮メッセージ、生成上限128指定、道具なし、NLI・Pyodideなしの隔離モデル起動で、`createLocalModel(...,{nCtx,leanGb:3})` を既存 BTK 経由で1024・2048・1536の順に各1回実行。端末ヒントは deviceMemory=8、JS heap上限3,760,000,000 B、計画3.5 GiB、実ロードの n_ctx は指定と一致した。各回で別ブラウザを起動し最後にモデルを解放した。マルチスレッド false、WebGPU サポート true（GPU実演算の証明ではない）。

| 実確保長 | 観測子孫RSS合計の標本最大 B | 標本数 / 欠測 | モデルロード・生成の壁時間 s |
|---:|---:|---:|---:|
| 1024 | 1,279,950,848 | 136 / 1 | 33.148 |
| 2048 | 1,353,449,472 | 102 / 1 | 24.972 |
| 1536（留保条件） | 1,338,978,304 | 125 / 2 | 30.368 |

既存 `observed_chromium_call()` と Yourself `process_rss_snapshot()` が0.25秒間隔で可視子孫のRSS合計を標本化した。共有ページは重複計上し、厳密なピーク・端末の使用可能RAM・GPUメモリではない。各1回なので時間の差を速度改善とみなさない。

`context_overhead_profile()` に1024と2048の2観測、ファイル容量を重みの代理値、FP16全注意KVの仮定12,288 B/tokenを渡すと、残差は704,331,872～765,247,584 Bとなった。最大残差を使った未使用1536の推定は1,347,158,016 B、観測は1,338,978,304 Bで、差は＋8,179,712 B（推定－観測）。単一留保例で合うことは保証上限ではない。ここから実機の2GB/4GBの適否を結論しない。

全3回ともジュールのSI基本単位への回答は誤りを含み、正解は `kg·m²·s⁻²` である。推論が完了したことと正答を分ける。実RAM予算の適応は入力拒否ではなく動作モード選択に利用し、既存の厳密な単位算出APIで答えられる質問は生成への依存を避ける候補とする。実消費Jは観測していない。

## 2026-12-31: Wllama 起動段階の証跡（Aoi #740、実Safari未測定）

`comparePrecision()` の `runtime_evidence` に、実環境（Chromium / WebKit / iPhone Safari）を
後から切り分けるための観測だけを追加した。ガードや同意の迂回、UA による RAM 推定、
独自ランタイム・新規画面は無い。

- `environment`: `user_agent` 原文、`userAgentData` の platform/mobile/brands（無い環境は null）、
  `device_memory_gb` と `device_memory_observed`（ヒント欠測を null と false で明示）、
  `hardware_concurrency`。識別用であり、モデル許可判定には使わない（判定は PSWB ガードのみ）。
- `lite_specified`（runtime に lite が明示されたか）と `nli_combined`、既存の `plan` を併記し、
  通常/明示 lite・NLI 併用の条件を分ける。
- 証跡条件（`evidenceOnly`、`evidence_conditions()`）は benchmark の full 限定と違い、
  PSWB ガードの許可そのもの（`plan.model` 非 null）に従う。ヒント欠測時の明示 lite
  （`level: "none"`）と lean も記録でき、許可モデルは `admitted_model` に残る。
  `nli: false` では judge を作らず、judge 系段階は `skipped` として残る。
  証跡条件は精度比較から除外し、精度集計を作らない（`workshop-runtime-evidence/1`）。
  CLI では `--compare-precision --runtime-json <json> --evidence-only` で明示選択する
  （既定の精度マトリクスは不変、`--all-precisions` とは併用不可）。
  `--run-model` を明示しない場合は計画のみ（`not_measured`）で、モデルの取得・実行は行わない。
  この CLI の実行先は BTK の Chromium であり、Safari 実機の代わりにはならない。
- `stages`: `memory_guard`（モデル DL 前拒否は `blocked`）→ `llm_warm`（WASM/Worker/CDN 初期化と
  GGUF 読み込み。内部の切り分けは PSWB の `last_warm_status` 原文）→ `judge_warm` → `judge_score` →
  `first_inference`（初回推論、出力文字数のみ）→ `selective_release` の各段階で
  `ok`/`failed`/`blocked` と原文エラーを残す。最後に到達した `phase` だけでは失敗段階が分からないため。
- `recorded_at` / `finished_at`（ISO 8601 UTC、blocked 時も記録）と `time_zone`:
  手記録の機種・iOS/Safari 版メモを対象の実行へ対応付けるための壁時計記録。
  取得に失敗しても実行自体は止めず null を残す。
- `page_wasm_resources[].variant`: ページから観測できた取得を `compat`/`normal`/`unknown` に分類。
  `page_resource_is_execution_evidence: false` のとおり、取得観測は実行成功の証拠ではなく、
  Worker 内で未観測でも「未取得」とは判定しない。

未検証: 実 Safari/WebKit・iPhone 実機での compat WASM 起動可否とメモリ上限での失敗段階。
Chromium 計測とモック回帰は Safari 動作証拠ではない。実機で同じ条件を回し、
機種・iOS/Safari 版（日時は `recorded_at` が自動記録）・通常/lite・NLI 併用と `stages` の原文エラーを #740 に記録して初めて
修正要否（PSWB 正本か上流か）を判断できる。
