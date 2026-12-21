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
