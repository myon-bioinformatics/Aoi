# ブラウザ Python 実行環境の選択実験（2027-01-02）

既存の JavaScript、Pyodide、共有 Worker を維持し、実際に動く範囲で他の処理系を選択するための Aoi の比較実験である。実験は製品の実行環境を変更しない。配布済みバイナリや実験用 HTML をリポジトリへ追加しない。

## 条件と実測

同一 Linux x86_64 環境の Chromium 161.0.8219.4、Playwright 1.66.1、ローカル同一オリジンの gzip 付き no-store HTTP で、各処理系につき新しいブラウザコンテキスト 3 回、同一コンテキストで全7分類を 3 回ずつ実行した。独立したネイティブ CPython 3.12.16 の結果を正解とした。別途等価な単純数値処理を各コンテキストで 5 回実行し、全 60 回の結果が一致した。

| 処理系 | 冷起動中央値 ms | runtime 圧縮応答 B | 展開応答 B | 単純数値 warm 中央値 ms | 全7分類一致（各9回） |
|---|---:|---:|---:|---:|---:|
| Pyodide 314.0.8 | 2908.960 | 6386524 | 13533194 | 8.918 | 7 |
| MicroPython WASM 1.29.0-6 | 93.652 | 230048 | 562331 | 8.274 | 1 |
| Brython 3.15.1 main | 247.423 | 1358355 | 6119294 | 10.470 | 3 |
| RustPython 現行 demo、commit ccbfe81 | 799.433 | 29826637 | 61047879 | 11.317 | 3 |

冷起動の個別値（ms）は Pyodide 2887.84/3237.79/2908.96、MicroPython 93.65/75.35/137.28、Brython 326.49/222.58/247.42、RustPython 799.43/758.19/865.27 である。

単純数値処理の呼出時間には制御・FFI 等のオーバーヘッドを含む。部分的に失敗した全7分類の所要時間は比較対象にしない。応答容量はローカル HTTP の encodedBodySize であり、通信ヘッダーや TLS、実際の CDN 配信量ではない。RustPython は公式 demo の UI を含むため純粋な処理系の比較ではない。ソースの別配信は Pyodide/MicroPython が 184459 B、Brython は追加遅延読込 2279461 B、RustPython は 120730 B（7ファイルの読み込み試行）。各処理系の失敗や遅延読込が異なるため、この容量を同機能の配信量として比較しない。

プロセス群の RSS 差の中央値は Pyodide 181440512 B、MicroPython 65179648 B、Brython 346517504 B、RustPython 282488832 B。Chromium/制御プロセスを含むローカル近似であり共有ページの重複計上を含み得る。WebAssembly ヒープや端末ピーク RAM、CPU エネルギー、Android/iOS実機とは別である。Pyodide で観測できた線形ヒープは 37748736 B（ピークではない）。

## 正規提供元の互換性

7分類は `numeric_builtin`、`json_hooks`、`unicode_nfkc`、`canonical_json_toon`、`canonical_numeric`、`canonical_compression`、`canonical_discovery` とした。先頭3分類は標準機能、後半4分類は正規原本の実際の import と呼出である。

- Ironmate の厳格 JSON：重複キー・非有限数・整数 9007199254740993・十進数表記 1.2300e-2 を検査する。基本 JSON hooks のみで正規 codec の成功とはみなさない。
- Ironmate のネイティブ TOON、Aoi の epicycle Fourier 64点復元と不正標本数、CCCC の可逆圧縮（15872 B→105 B、余分な末尾・誤ったサイズを拒否）、Portfolio/ONTO/xprobe の Discovery（日本語の結果と順序・NFKC・未知 scope の拒否・未登録参照）を同一の既存原本から実行した。
- Pyodide は全7分類で一致。MicroPython は標準 JSON に必要なキーワード引数が無く、unicodedata、_imp、__future__ の不足と構文エラーが確認された。Brython は厳格 JSON 単独の正規 Ironmate codec を通過したが、既存 TOON/epicycle の Path.resolve、CCCC の zlib、Discovery の xml で失敗。RustPython は基本 JSON/NFKC を通過したが、既存モジュールの import が no os specific module found で失敗した。これらを回避するために提供元の安全検査を取り除いたり書き換えたりしていない。

## 既存共有 Worker と限定的な実用範囲

- 実際の Portfolio 固定 PSWB `faf72b2f2b8bf893637bc21de2fe5989d9f4b1ff` の既存 python_room_source、workerClient、pythonRoom、invoke_json を使った Pyodide Worker は、crossOriginIsolated=false の条件でも全9回7/7一致。冷起動中央値 3175 ms（3043/3175/3754）、runtime 6343086 B、別ソース束185376 B（展開679203 B）、warm 全7分類中央値33.625 ms。ソース取得は起動後半に開始するので、未計測の個別初期化部分を推測値として分離しない。
- Brython の公式 create_worker は 3 冷起動（339/389/657 ms）、9回同一3/7一致、runtime圧縮 2771362 B。公式 main/worker が別のライブラリを読み込む。初回 workload 5.03/5.98/8.35秒、main 20msタイマー251/299/414回。初回推測 import の404が105件、warm 54件。厳格 JSON 単独成功は main 側での測定であり Worker では同じ単独測定をしていない。
- MicroPython では変更していない SSIS spatial_paths.py（769869c3a7b3c8e50fc5d1a3065cad1e315c6a31、SHA256 153c2a6dd9d7cad4433c8c0c1436e77fe39b6633977e83f5bc0372511cff8b40）を DRAgoWing の実 alias で読み込ませた別実験が成功した。Pyodide・MicroPython 各3冷起動×3回で、7正常＋10異常条件が独立ネイティブ正解にすべて一致。冷起動 MicroPython 94/107/113ms、Pyodide 2854/3160/3173ms。runtime230048/6344145B、同一ソース束104037B。しかし実際の DRAgoWing renderer import は MicroPython で705行目の辞書展開内包表記により失敗する。現工房には独立数値カーネルだけで成立する入口が無いため、追加処理系を現時点で導入する根拠にはしない。

## 直接 CPython / Emscripten の別実験

公式 CPython 3.15.3（source SHA256 56662f9aa410e0477977b21dcda5f81884e5e0083c915e7259d2f4ccde4fb1a8）を公式 Emscripten SDK 4.0.19（archive 354201528 B、SHA256 f83aa5ee648a4591ddbfcbd19a3040056c9c5a846adb2b9c342b37f2dd557f82）で Linux x86_64 上で cross build した。公式 configure の unthreaded、dynamic linking、test modules 無効、有効化された既存 libffi/mpdecimal を使用し、独自の CPython パッチは無い。実際に Chromium の same-origin module Worker が `callMain` で6回の Python exec を1回の CLI 呼び出し内で実行した。

- 通常静的 page（COOP/COEP 無し、crossOriginIsolated=false、SharedArrayBuffer 無し）：3新規 Worker×6回×7分類 =126/126一致。runtime ready中央値453.3 ms、初回 Python workload613 ms、warm中央値18 ms（15回）、原本 install167.1 ms、ページから結果まで1660.34 ms。
- PSWBの既存同等 page meta CSP（script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'）：同じ126/126一致、runtime ready298.8 ms、初回995.9 ms、warm17.1 ms、原本 install317.4 ms、ページから結果2069.39 ms。元の Playwright 文字列 eval 待機は CSP に拒否されたため locator 表示待機へ修正した。CSP や runtime を緩和した結果ではない。ただし Worker 自身に HTTP response CSP を付けた試験ではなく、既存の blob Worker と同等とはみなさない。
- raw runtime 14381624 B、gzip 7698552 B（JS・WASM・stdlib の合計）。同条件で測った Pyodide 固定5資産の raw13530536 B/gzip6343086 B に対し、それぞれ6.29%/21.37%増える。bootstrap main/worker 3295 B（gzip1434 B）は別。python.mjs 572374 B/SHA256 3a2b211893344586967b0cf41d39775bd59ac51fb13c77087683177666b4692a、python.wasm 9694195 B/baf122a8bb49b377847d228692b337f7000cce2f9fe340a37531c13b8d56ecce、python3.15.zip 4115055 B/8893ced220038564fde78a7cacb18e32ba7d72aaf2ed575d69e09bc8d2fba824。
- runtime の heap allocation は boot20971520 B、final30212096 B、プロセスRSS差の中央値151670784 B（通常）/152920064 B（meta CSP、共有ページ重複の近似）。sys._emscripten_info の pthreads/shared_memory は false。`_Py_Initialize`、`_PyRun_SimpleStringFlags`、`_Py_FinalizeEx`、`_malloc`、`_free`、`ccall` は実際の JS Module で undefined。Pyodide 型の常駐 JavaScript 呼出・DOM bridge は実装していないため、warm を他候補の各 JS 呼出時間と直接比較しない。

別の一回限りの strict page Worker で、既存 MAKIMONO `makimono_pyodide.py`（7970 B、SHA256 5f02a1b8228198f863bc6b211acfd05cc5991f4b8ddccb4d8f9f52d37704ec72）の純 Python `invoke_json` を実行した。整数・十進表記、TOON、JSON重複・NaN・TOON重複、private module/function、不正・余分な field の9条件は全てネイティブと一致。3新規 strict page Worker で JSON invoke_json を一度だけ実行する別測定では全3一致、runtime ready367.3 ms、原本 install158.9 ms、callMain（interpreter初期化・初回 import込み）267.8 ms、内側invoke63 ms、Worker750 ms、page result949.2 ms が中央値。こちらは非圧縮HTTPであり先の gzip 計測とは異なる。既存 provider dispatch は利用可能だが、JS の常駐 workerClient とその取消・時間制限・再開を置換できる証明ではない。

公式 source build の明示的な手順（SDK/source は上記 SHA256 を先に確認）。ビルドバイナリは研究リポジトリに置かない。別ビルドは実測 SHA と異なり得るため、再実行時に出力する実体の SHA/容量を比較し、異なるものを同一バイナリと扱わない。

```sh
# Official emsdk 4.0.19 checkout
EMSDK_KEEP_DOWNLOADS=1 EMSDK_NUM_CORES=2 ./emsdk install 4.0.19
./emsdk activate 4.0.19
# In extracted CPython 3.15.3 source
python3 Platforms/emscripten configure-build-python -- --config-cache --disable-test-modules
make -C cross-build/build -j2 all
source ../emsdk-4.0.19/emsdk_env.sh
export SOURCE_DATE_EPOCH=1796688000
python3 Platforms/emscripten make-dependencies
python3 Platforms/emscripten configure-host --host-runner "$(command -v node)" -- --config-cache --disable-test-modules
make -C cross-build/wasm32-emscripten/build/python -j2 build_wasm web_example
```

`web_example` 出力の python.mjs/python.wasm/python3.15.zip を明示的に指定する。ネイティブ build の一致だけでブラウザ成功とはみなしていない。公式 build の ssl 等未搭載モジュールや、現在の全工房、実機、継続セッション用 API、ロード中断・再開、実際の HTTP CSP は別途検証である。

## 由来と再現

実行時取得は以下の公式配布物・公式ソースに限定した。npm tarball は SHA256 と SHA512、個別ファイルと15提供元原本は SHA256 を検査する。RustPython は公式 demo が自己申告した commit ccbfe81bac64c134afa36c25449d512cbf2667b6（2026-12-28-main-114）と公式 upstream の対応を確認したが、demo bundle の再配布条件は未確認である。再配布や製品導入は行わない。旧 npm RustPython 0.1.0-pre-alpha.2 は容量確認のみ、現在の実測には混ぜない。

- [Pyodide](https://pyodide.org/en/stable/)（npm MPL-2.0）
- [MicroPython WebAssembly](https://github.com/micropython/micropython/blob/v1.29.0/ports/webassembly/README.md)（公式 PyScript 向け MIT 配布物 1.29.0-6）
- [Brython](https://www.brython.info/static_doc/3.15/en/install.html)（BSD-3-Clause）、[公式 Worker](https://www.brython.info/static_doc/3.15/en/browser.worker.html)
- [RustPython 公式 demo](https://rustpython.github.io/demo/)、[WASM source](https://github.com/RustPython/RustPython/blob/main/wasm/README.md)
- [CPython 公式 Emscripten build](https://github.com/python/cpython/blob/main/Platforms/emscripten/README.md)

```sh
python research/browser_runtime_benchmark.py prepare /tmp/aoi-runtime
python research/browser_runtime_benchmark.py native /tmp/aoi-runtime
python research/browser_runtime_benchmark.py run /tmp/aoi-runtime --chrome /path/to/chromium --runtime all --cycles 3
python research/browser_runtime_benchmark.py run /tmp/aoi-runtime --chrome /path/to/chromium --pswb-worker
python research/browser_runtime_benchmark.py run /tmp/aoi-runtime --chrome /path/to/chromium --brython-worker
python research/browser_runtime_benchmark.py run /tmp/aoi-runtime --chrome /path/to/chromium --cpython-assets /path/to/web_example
```

既に検証済みのローカル取得物を使う場合は prepare の `--from-cache` を指定できる。既存の Playwright とブラウザを明示的に使用し、追加依存の自動インストールはしない。JSON の部分一致を全分類成功と扱わない。上記入口は4配布処理系＋2種類の Worker 実験と明示的な直接 CPython 実験を対象とする。

## 現時点の選択

一般 UI、手入力、描画、単純算術は既存 JavaScript を維持する。厳格な形式・変換・圧縮・検索・既存の複数提供元を動かす箇所では固定 Pyodide Worker を維持し、必要になった時だけロードする。MicroPython の極小独立数値計算は候補として残すが既存 renderer の置換はしない。Brython の DOM/Worker は成立しても正規処理が部分的なため新規導入しない。RustPython demo の成立した範囲と容量を記録し、正式配布可能な用途が確認できるまで導入しない。直接 CPython は正規原本の実行に成功した有力な別候補であるが、既存常駐呼出・HTTP CSP・対象端末と再利用経路を確認するまでは製品切替を行わない。

```toon
schema: browser-runtime-comparison/1
observed_date: 2027-01-02
cold_contexts: 3
workloads_per_context: 3
numeric_cases_per_context: 5
runtime_rows[4]{runtime,cold_median_ms,encoded_body_bytes,decoded_body_bytes,numeric_warm_median_ms,matched_categories,total_categories}:
  pyodide,2908.960,6386524,13533194,8.918,7,7
  micropython,93.652,230048,562331,8.274,1,7
  brython,247.423,1358355,6119294,10.470,3,7
  rustpython,799.433,29826637,61047879,11.317,3,7
direct_cpython:
  ordinary_categories_exact: 126
  page_meta_csp_categories_exact: 126
  runtime_gzip_bytes: 7698552
  runtime_raw_bytes: 14381624
  ordinary_runtime_ready_median_ms: 453.3
  page_meta_csp_runtime_ready_median_ms: 298.8
  persistent_js_bridge_verified: false
  worker_response_csp_verified: false
mobile_physical_verified: false
production_modified: false
```
