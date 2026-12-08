# Aoi の子リポジトリ

Aoi のサブプロジェクトを独立させたリポジトリの登録です。親 myon-bioinformatics の `child-heads.json` と同じ `child-heads/1` の形から、手で書く `sha` を除いたものを Aoi 直下に置きます。BlueProbe・PythDRagoras・QueRyu・NagoyAction・SakAnalytics・DRAgoWing の親は Aoi です（myon-bioinformatics からは孫）。

| 子 | prefix | 同期した子の commit |
|---|---|---|
| [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) | [`blueprobe/`](../blueprobe/) | `child-heads.json` の `sha` |
| [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) | [`pythdragoras/`](../pythdragoras/) | `child-heads.json` の `sha` |
| [QueRyu](https://github.com/myon-bioinformatics/QueRyu) | [`queryu/`](../queryu/) | `child-heads.json` の `sha` |
| [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) | [`nagoyaction/`](../nagoyaction/) | `child-heads.json` の `sha` |
| [SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics) | [`sakanalytics/`](../sakanalytics/) | `child-heads.json` の `sha` |
| [DRAgoWing](https://github.com/myon-bioinformatics/DRAgoWing) | [`dragowing/`](../dragowing/) | `child-heads.json` の `sha` |

- `child-heads.json`: 子ごとに `repository_id` と `optional` を書く。`sha` は書かない（書くと検証が拒否する）。同期した子の commit は、Aoi の prefix の tree と同じ tree を持つ子 main の第一親コミットを履歴から導く（`python -S scripts/check_child_heads.py --print-synced OWNER/REPO`）。子は prefix の純粋な subtree で、除外するファイルはない（`not_in_parent` / `child_preamble` は受け付けない）。子の `.github/`、`pyproject.toml`、`uv.lock`、`conftest.py`、`.gitignore`、README も Aoi の prefix の下に置く。Aoi では `pythdragoras/.github/` は動かず、`pythdragoras/conftest.py` は Aoi の pytest でも同じように `AOI_ROOT` を確かめる。
  - `subtree_prefix`: Aoi の中の場所。
  - `mirrored_from_parent`: checker が対応する任意の mirror 宣言。現在は登録していない。Aoi 固有の配置設定は親だけが持ち、子へ引数で渡す。
- Aoi と subtree 子の間では `vendor-consumers.json` を置かない。共有の道具は各子が原本のリポジトリから直接 `vendor.lock.json` で取り込む（親の `py_launch.cjs`・`tools/stdlib_min/*_min.py`・`tools/uv_tool_build.py` は親から、Aoi が原本の `scripts/shrink_module.py`・`scripts/shrink_polars.py` は Aoi から）。2026-12-06 に「親 → Aoi → 子」の中継と `shared-tools.lock.json` をやめた。
- `scripts/check_child_heads.py`: 形の確認、`mirrored_from_parent`、子の main と、履歴から導いた同期済み commit のずれ（drift: 同期済み commit が子の main の先頭より古い）、同期済み commit の子の tree と Aoi の prefix の tree の差分（blob と mode、除外なし）。同じ tree の commit が子の履歴にない間（Aoi が先行している、子の PR が未マージなど）は同期済み commit が無く、drift ではなく子の先頭の tree との差分として出る。子ごとの取得の失敗（リポジトリがない、タイムアウトなど）はその子の `error` にして続ける。書き込みはしない。`--offline` で形と Aoi 側だけ。

```bash
python -S scripts/check_child_heads.py --fail-on-diff
```

同期した commit は `child-heads.json` に残らないので、`sha` を更新する PR はない。

### 自動同期（2026-12-04）

既存の Shared tool lock の schedule（毎時17分、全監査は04:17 UTC / 13:17 JST）で、登録済みの6子を
`scripts/sync_child_heads.py` が取得し、GitHub repository ID と公開・非アーカイブ・main を確認する。
取得した完全 SHA の native `git subtree merge`（squash なし）を用い、子の第一親履歴にない
Aoi 固有の変更は上書きしない。過去の byte-identical snapshot に起因する競合に限り、
第一親履歴の一致 commit が親の祖先にないこと、実際の MERGE_HEAD、第2親、競合と変更の範囲を確認し、
正規 prefix の tree を Git の index に復元して実行中の native merge を完了する。
不明な競合や prefix 外の変更は停止する。第2親と prefix の tree を検証してから、親の既存 vendor 同期を行う。
`follow-main-before.json` の完全な取得 SHA・tree と最終候補を照合し、既存の共有ツール検査・凍結来歴監査・pytest が
成功した場合だけ親の共通 follow-main gate が main に fast-forward push する。
同時更新・不一致・テスト失敗では push せず、既存の定期実行と失敗証跡へ委ねる。
凍結研究結果・来歴を自動で書き換えず、Aoi から子の main への逆方向 push は行わない。
SakAnalytics の2実験と LittleBit holdout は `EXPERIMENT_REF` / `HOLDOUT_REF`、既存レビューは `REVIEW_REF` の固定 Git 履歴で検証する。現行コードには同一ソースSHAを要求せず、取り込み候補の再現テストで科学的な結果を確認する。候補ハッシュの昇格や来歴の自動更新は行わない。LittleBit の完全再生成は元のBLAS/CPU構成が不明なため任意のままとする。
手動同期は新規経路として追加しない。同期関連の同一リポジトリ内 PR は、既存の読み取り専用監査で
変更された範囲を判別し、使い捨て checkout で実際の非 squash merge と照合を試す。
その JSON を `subtree-preview` 成果物として保存する（公開・push はしない）。
例外的な履歴修復や Aoi 側の移行が必要な場合は既存 PR で検証する。

2026-12-03: SakAnalytics main `a4f9d17ae5cce38e297abd54b29b47d7769b8c64` の全 58 ファイルを取り込み、`sakanalytics/` の Git tree を `bc7868a9869e6cba011321cc103b9db34101d87d` と完全一致させた。Git 接続の DNS 制約により GitHub API で blob と tree を同一 SHA で再構築したスナップショット上書きであり、子コミットを第2親にする非 squash merge は API が拒否したため実施していない。正規の `check_child_heads.py` は tree の一致から同期済み SHA を導く。分析の移動・import 変更を記録する来歴 sidecar を追加し、凍結結果・入力・generator bytes は変更しない。

2026-12-07: BlueProbe の main `220fe59a88c539653c9ba43038fdad2080d9a08a`（#124: mcp-toolcall-lab の MAKIMONO への改名への追従）を、履歴を保持した非 squash の subtree merge で取り込みました（第2親はこの SHA、`blueprobe/` の tree はその SHA の tree と同一）。BlueProbe の任意のデフォルト抽出器は `makimono` を import するようになり、固定スナップショット（LAB_SHA）を読むテストだけが `blueprobe/conftest.py` で `makimono.*` の別名を付けます。

### 子の共通検査の正規提供元

2026-12-04: 配布先がない旧 child_checks.py と採用前の比較テストを撤去した。共通の親ワークフロー参照・Node 実行・Python との一致は親リポジトリの fleet_check.py、Aoi の環境・経路解決は aoi.py、子固有の兄弟 import 制約は各子の現行回帰テストが担う。既存の子 subtree・共有ツールの採用済みロック・研究来歴は変更しない。

2026-12-02（パッケージ再編）: QueRyu `8363a539353b45e0134e44ccbf771d2f494624de`、BlueProbe `61d858f0a64ee9928b57c928f5f50f38d81f1e32`、DRAgoWing `1d88417ac5d8aecd17027932cf2c4d3833d0003c`、NagoyAction `3d303a1e8b3e24dfa4c03240976ab6562d062eeb` を非 squash の git subtree merge で取り込む。4 prefix の tree と子の原本を一致させ、古い import 名の登録・内部ディレクトリの PYTHONPATH 追加を廃止。生成器から NumPy・Polars 最小版と調査証跡を再生成し、固定研究入力・過去の結果 SHA は変更しない。

2026-12-02（続き）: SakAnalytics の main `19366f606278bc62cf035e686034825c96303744` を、履歴を保持した `git subtree pull`（squash なし）で取り込みました（第2親はこの SHA、`sakanalytics/` の tree はその tree と同一）。生成器 `npb/synthetic_league.py` の変更（a406c71、11-28）に合わせ、凍結した 2 つの実験（league-laboratory の `results.json`、proposition-evaluation の `seed-evaluation.json`）を同じ設定で作り直しました。生成物はすべてバイト単位で同一で、動いたのは出どころのハッシュ（生成器・解析）だけです。古くなった `source-divergence.json` は消し、`scripts/research_inputs.py` の `EXPERIMENT_REF` を作り直した commit `bcad62202dd25f7e34e6d12b77ab0c8a4044b6c1` に移しました（記録の取り直しは myon さんの承認による）。

2026-12-02: 4つの子の main を、履歴を保持した `git subtree pull`（squash なし）で取り込みました（DRAgoWing `214f1eca8cbb8ae18dde6f373de7bf886f5dba02`、NagoyAction `5c9b53f68e3eb4eca0c1108246d7d0412aa3756e`、PythDRagoras `7373ac899ed96413e7a708109743f8a0aa539f75`、QueRyu `57ad8af4d3b318c2bc6e4d5fa29ee084b8311ad2`）。各第2親はこの SHA で、各フォルダの tree はその SHA の tree と同一です。CI のランナーを Ubuntu 26.04 にしたこと、NagoyAction の `vendor/aoi/scripts/shrink_module.py` が Aoi の原本に追いついたこと（NagoyAction#98）などが入ります。`pythdragoras/pythdragoras.py` のバイトは変わっていません。`docs/evidence/third-party-survey.json` を取り直しました。SakAnalytics は 12-01 と同じく、league-laboratory の記録の取り直しを決めるまで取り込みません。

2026-12-02（続き）: 子の CI のピンを最新にしたあと（setup-node v7.2.0・setup-uv v10.4.1）、4つの子の main を同じく `git subtree merge`（squash なし）で取り込み直しました（BlueProbe `aa53735bccf9…`、DRAgoWing `bc4b18b0cb27…`、PythDRagoras `c5b32eebc2a7…`、QueRyu `6756706642a6…`）。各フォルダの tree はその SHA の tree と同一です。Aoi 自身のピンも同じ版にし、BLAS/LAPACK を決まった版で試すジョブは Ubuntu 26.04（resolute の 3.12.1-7ubuntu1）に移しました。`docs/evidence/third-party-survey.json` を取り直しました。SakAnalytics は引き続き取り込みません。

2026-12-01: 5つの子の main を、履歴を保持した `git subtree pull`（squash なし）で取り込みました（BlueProbe `f709bb09cefc8edf2ed05bbc7ea1a1baf7c7d13b`、DRAgoWing `a210f661a5e38a056f8178ccc98de20a97b96751`、NagoyAction `8677b387af54c2646e0dc04a9aebe45df010f70b`、PythDRagoras `6a09f318d39a394ccdf8252348c43214014c11ed`、QueRyu `4e019613acc67ea0b4e5c40d717209f1fd4cdffc`）。各第2親はこの SHA で、各フォルダの tree はその SHA の tree と同一です。写しに残っていた旧スキーマ名 `web-ui-page/1` はこれで消えます。QueRyu は親の参照を確認済みの 3 commit から `main` にそろえた（QueRyu#92）ので、PIN も `main` です。子が呼ぶ親の共通 action `classify-changes` を `scripts/repo_checks.py` の許可に足し、`docs/evidence/third-party-survey.json` を取り直しました。SakAnalytics の main `62ad4383b14016af3bf03c1c083be1e6b359af00` は生成器 `npb/synthetic_league.py` を変えた（a406c71）ため、Aoi の league-laboratory の記録（`generator_sha256`）と合わなくなります。記録の取り直しを決めるまで取り込みません。

2026-11-28（続き）: BlueProbe の main `db35be801bca3b829cb4c11d00a65d167b961e25`（#87: ローカル HTTP テストの shutdown 待ちを短くする）を、履歴を保持した `git subtree pull`（squash なし）で取り込みました。第2親はこの SHA で、`blueprobe/` の tree はこの SHA の tree と同一です。親ワークフローの PIN は変わらず `main` です。

2026-11-28: 6つの子の main を、履歴を保持した `git subtree pull`（squash なし）で取り込みました（BlueProbe `6f07fef892d6833abe3c58839d03a50b90dee975`、DRAgoWing `3c90132c8363d5e05c87050372ce3251e8bcad61`、NagoyAction `c4a80ffa55afe95bb64a51c491aefba00fc1d340`、PythDRagoras `50113050cfd5a211a904d2444c3aae14f474b86e`、QueRyu `162d32f627aed8e1f2331a5eae9263d42351db2e`、SakAnalytics `0980735d110db77214fe3480a42cc71d58c50e36`）。各取り込み commit の第2親はこの SHA で、各 prefix の tree はこの SHA の tree と同一です。5つの子は親の再利用ワークフローを `main` で呼び、QueRyu は `27dedd9651efc816fa88d8922adb5f242725df69` で呼びます。`tests/test_child_checks.py` の PIN もそれに合わせました。

2026-11-24（続き）: 6つの子の main をもう一度 `git subtree pull`（squash なし）で取り込みました。どの子も親の再利用ワークフローを `1368174821fb03be258ecf3312ce0ea809f6ea22`（📲 利用ガイドにホーム画面用の icon-180/192/512・manifest・Base64 キャッシュ、親 #362）で呼びます。`tests/test_child_checks.py` の PIN も同じ commit にし、Aoi 自身の利用ガイドも PySaiyanWeBoo `a955daa` の `--home-screen` で組みます。

2026-11-24: 6つの子の main を、履歴を保持した `git subtree pull`（squash なし）で取り込みました（BlueProbe `d3f21a0f148b`、DRAgoWing `acc254362457`、NagoyAction `fb58f6d5c1d6`、PythDRagoras `2ed458d13331`、QueRyu `cffcb51144c3`、SakAnalytics `3dd9d5c3b3bb`）。どの子も親の再利用ワークフローを `dbe7e16be53f9e5b8c9ba29ff6ed8be0899a35ff`（利用ガイドの描画器を tabs 対応の PySaiyanWeBoo `05e5961` にした親 #359）で呼び、利用ガイドは 🎞 GIF デモ / 🧩 機能一覧 のタブになりました（DRAgoWing は Pages を利用ガイドにし、ヒートマップはポートフォリオの `/tools/heatmap/` へ）。`tests/test_child_checks.py` の PIN も同じ commit にしました。

2026-11-23（続き 4）: 6つの子の main を、履歴を保持した `git subtree pull`（squash なし）で取り込みました。どの子も `vendor/fleet_check.py` を親の `bc57f08a590ee1cb33a8bb37c1bb3b8f28a2f3c9`（`check_imports` を足し、minpy をやめた親 #355）に更新し、親の再利用ワークフローを `fbf433b296ec047f1c9acdf4d5d12c81ff7f59e8` で呼ぶようになったので、`tests/test_child_checks.py` の `PIN` を `98a0e61` から上げました。BlueProbe `6517bd1e42bbd7abd03d393b450bffae788a1f93`（pin・`vendor/cli_args.py` の更新・#71 ヘルプ文の 📤 を戻す・#73 fleet_check）、DRAgoWing `c7c5da06f788fb3ed4195806362ae223530a8827`（#71 pin・#72 fleet_check）、NagoyAction `ef60ae6b72987f07f66024efd57447737f52da3d`（pin・CLI テストを `cli_args.run_cli` に・#73 fleet_check）、PythDRagoras `15db75251806f144a1aa5001412405113ff0b0da`（pin・`vendor/cli_args.py`・#66 fleet_check。`pythdragoras.py` のバイトは変わらず、LittleBit holdout の来歴はそのまま）、QueRyu `c4038bcbe2298e07271f07d71f19c1a752d4885d`（#59 pin・#60 README の `queryu_min.py` の記載・#61 fleet_check）、SakAnalytics `5045f908815ee108a380b77090ce7f11e11b8e65`（pin・`vendor/cli_args.py`・#62 fleet_check）。各取り込み commit の第2親はこの SHA で、各 prefix の tree はこの SHA の tree と同一です。Aoi 自身の `vendor/fleet_check.py` も `bc57f08` に更新しました。

2026-11-23（続き 3）: 5つの子の main を、履歴を保持した `git subtree pull`（squash なし）で取り込みました。BlueProbe `556e3eae0ef01b1209f074a8f91e7a53209dcdb1`（#69 ガイドからポートフォリオへのリンク）、NagoyAction `fc8e749ab0e70c1433e4cb563f9263efc0d06292`（#69 終了コード 64 を `EX_USAGE` 定数に・#70 ガイドのリンク）、PythDRagoras `7fbf1391fbc0d9520db27e2d50e3fd5209ccfec7`（#63 ガイドのリンク。`pythdragoras.py` のバイトは変わらず）、QueRyu `c5620531722d14af4c54ecfb9f8b2c63e3760eb2`（#58 ガイドのリンク）、SakAnalytics `b481156b73af3fdaf73764d9db6a6235eb8b09d3`（#59 ガイドのリンク）。DRAgoWing は前回のまま。各取り込み commit の第2親はこの SHA で、各 prefix の tree はこの SHA の tree と同一です。`dist/`（blueprobe・pythdragoras・sakanalytics の見出しだけ）は取り込み後の source で作り直しました。NagoyAction #69 は #246 のブランチにも入っていましたが、#246 はその部分が main に入る前に閉じたので、ここで入れます。

2026-11-23（続き 2）: 6つの子の main を、履歴を保持した `git subtree pull`（squash なし）で取り込みました。どの子も親の再利用ワークフローを `98a0e611cc879fde2d047da806de5a2121a65524`（Pages ガイドの描画を PySaiyanWeBoo `3403f2f` にした親の main）で呼ぶようになったので、`tests/test_child_checks.py` の `PIN` を `a816ff4` から上げました。BlueProbe `a9f8e787c35812e32fb2a3c4d59abb620d8c0aa2`（#65 `--format json`・#66 pin・#67 README から Pages へのリンク・#68 ヘルプ文の絵文字 📤 を外す。承認済みの minpy は U+FFFF より上の文字を束ねられず、`dist/blueprobe_min.py` の import が `UnicodeEncodeError` で落ちていた）、DRAgoWing `a0a9d1358660fcf7f9d118a44f2d7febe6e79f93`（#70 pin）、NagoyAction `427295842ea0f172b912add9385aaab60c2d2cf2`（#67 `--format json`・#68 pin）、PythDRagoras `999f98c61be6ecd9781b010461685da41c8f1246`（#61 pin・#62 README。`pythdragoras.py` のバイトは変わらず、LittleBit holdout の来歴はそのまま）、QueRyu `8ffc4a3702868ffb36d2b9aae08648f7d048905d`（#55 `--format json`・#56 pin・#57 README）、SakAnalytics `44e5bfdeca49184c21b1f7c3713ea1cd35f83958`（#57 pin・#58 README）。各取り込み commit の第2親はこの SHA で、各 prefix の tree はこの SHA の tree と同一です。`docs/evidence/third-party-survey.json` と `dist/`（blueprobe・pythdragoras・sakanalytics）は取り込み後の source で作り直しました（QueRyu の dist は引き続き `2cba007` から）。同じ子の取り込みを先に進めていた #245（NagoyAction #67）と #246（BlueProbe #65・#68、QueRyu #55）は、このブランチへマージしました。

2026-11-23（続き）: 6つの子の main を、履歴を保持した `git subtree pull`（squash なし）で取り込みました。どの子も親の再利用ワークフローを `a816ff489a7d4fdf59ee6890c84b0aca4bc9015c` で呼ぶようになったので、`tests/test_child_checks.py` の `PIN` を `9e3da7a` から上げました。BlueProbe `3b14d27d049c969ac9158fb2caf136ec43d286f3`（#64 Pages ガイドを親の再利用ワークフローで出し、stdlib-test 依存グループを外す）、DRAgoWing `29260a9ad152b1f0ad284c53a2841b9699fb863e`（#67 stdlib-test を外す・#68 手動実行トリガーを外す・#69 pin を a816ff4 へ）、NagoyAction `643aa491915d17ab7ed322cbeb3041c044b6cbbf`（#66 Pages ガイドを親の再利用ワークフローで出す）、PythDRagoras `31d00b02c0d53a4f549b5fc36676af2c0ca4721f`（#58 と #60。#60 は #59 で取り消した #57 の引数のヘルプ文9件の再適用。前回 read-tree で `fbd948c` に止めていた #58 の3ファイルもここで入れた）、QueRyu `15ba4e73b3323289cc67e4c08a8228a2cfbad0f0`（#54 BlueProbe #64 と同じ）、SakAnalytics `0f72367129ddff82c4bfd9ee144a04a56b6c5326`（#56 BlueProbe #64 と同じ）。各取り込み commit の第2親はこの SHA で、各 prefix の tree はこの SHA の tree と同一です。`pythdragoras.py` のバイトが変わったので、LittleBit holdout の来歴 `holdout.provenance.json` の `source_divergence` で `pythdragoras/pythdragoras.py` の `current_sha256` を `e9070752…` から `9fcafe4a…` に記録し直しました（2026-11-23 に myon が承認。`evidence_sha256`・`source_sha256`・入力・成果物は変えず、`holdout.json` と `holdout.md` は作り直していない）。`docs/evidence/third-party-survey.json` と `dist/`（blueprobe・pythdragoras・sakanalytics の見出しだけ）は取り込み後の source で作り直しました（QueRyu の dist は引き続き `2cba007` から）。


2026-11-23: 6つの子の main を、履歴を保持した `git subtree pull`（squash なし）で取り込みました。BlueProbe `16fa5d0fb69b06659926570dbd9b73c46961c2b9`（#61 check-scripts・#62 利用ガイド・#63 引数のヘルプ文）、DRAgoWing `5ec1b607f72c21283017b1da2697db33951f9afe`（#59〜#66。共有の plotly 実行・構造グラフ・ヒートマップ PNG・Action の SHA 固定・引数のヘルプ文）、NagoyAction `d5ddd14a1ae8019be838c7a01d9c6906b3e8a29a`（#60〜#64。#63 は引数のヘルプ文と、Aoi #234 以降 `nagoyaction/tests/test_c001_replay_annotations.py` が `scripts/` の兄弟 import で収集に失敗していた修正、#64 は OneLaunchNumerousModules への改名）、PythDRagoras `fbd948c0a4780612c5feb8565fee320e9e182b96`（#59 の merge。#55 check-scripts・#56 利用ガイド。#57 の引数のヘルプ文は `pythdragoras.py` のバイトを変え、LittleBit holdout の来歴 `holdout.provenance.json` の SHA-256 とずれたため #59 で取り消した。来歴は書き換えていない。その次の #58 は子の中で PythDRagoras だけ親のワークフローの pin を `9e3da7a` から `a816ff4` に上げるので、ほかの子の同じ切り替え（BlueProbe #64・QueRyu #54・SakAnalytics #56 など）がそろってから、`tests/test_child_checks.py` の `PIN` と一緒に取り込む。それまで PythDRagoras は drift として出る）、QueRyu `fbfdb7bcb578a7b3ea59d9b857cc787a4333bf91`（#50 check-scripts・#52 `registration_code`・#51 利用ガイド・#53 引数のヘルプ文）、SakAnalytics `83b2740b7705ada16060cd6604c7250715c6f441`（#52 CSV の列指定・#53・#54・#55 引数のヘルプ文）。各取り込み commit の第2親はこの SHA で、各 prefix の tree はこの SHA の tree と同一です。同じバイトを先に写していた #239（QueRyu #52）と #240（NagoyAction #64）は、このブランチへマージしました。`docs/evidence/third-party-survey.json`・`pkgmin/evidence/used-surface.json`（`dragowing.py` の行）・`dist/` は取り込み後の source で作り直しました（QueRyu の dist は引き続き `2cba007` から）。

2026-11-20: どの子もルートの `pyproject.toml` が uv tool になった子の main を、履歴を保持した `git subtree merge`（squash なし）で取り込みました。PythDRagoras `0effb65a3c132b876336cc249bca5cb42d99159d`（#53・#54 の merge。ルートの pyproject をそのまま uv tool にし、テストは Aoi の環境で動かす。ビルダーの写しを外す）、SakAnalytics `3362691a13408f8580d4175fced52b83bf209e8f`（#51）、DRAgoWing `4dbfb902e07c83555346497762c77f5c6e656a2b`（#58）、BlueProbe `c96670ca96f17ded7f060d05181aafb13f65528a`（#59）（この 3 つは build-system・`[project.scripts]`・`py-modules` を足し、依存グループ・pytest 設定・`uv.lock` は残す）、QueRyu `2cba00797e0a564489c4dcc98859051cad678519`（#48 の merge。#45 も含む。テストを目的別にまとめ、親の `fleet_check.py` を vendor）。各取り込み commit の第2親はこの SHA で、各 prefix の tree はこの SHA の tree と同一です。`shared-tools.lock.json` の `vendor/uv_tool_build.py` の consumer は空になりました（Aoi の写しは Aoi 自身のビルドと dist に使う）。`dist/` は取り込み後の source で作り直し、QueRyu の dist は `2cba007` から作りました。

2026-11-17（続き 5）: 共通の uv tool ビルダーの置き場所を揃えた子の main を、履歴を保持した `git subtree merge`（squash なし）で取り込みました。DRAgoWing `bbe117b5bcc645c93edf269e9855cbce7e0e0145`（#57 の merge。写しを `vendor/aoi/vendor/uv_tool_build.py` から兄弟と同じ `vendor/uv_tool_build.py` へ）、BlueProbe `3b08df76ae429511922ba45fb509319e9c7d3cd0`（#58 の merge。Aoi #181 のマージ `3d8dcc7` の `vendor/uv_tool_build.py` を写し、単独の clone でも uv tool にできる）。各取り込み commit の第2親はこの SHA で、各 prefix の tree はこの SHA の tree と同一です。`shared-tools.lock.json` の `vendor/uv_tool_build.py` の consumer に BlueProbe を足しました。ビルダーの写しを持つのは BlueProbe・DRAgoWing・PythDRagoras・SakAnalytics（どれも `vendor/uv_tool_build.py`、同じバイト）で、NagoyAction はルートの `pyproject.toml`、QueRyu は dist で配ります。

2026-11-17（続き 4）: NagoyAction の main `951a63211c2327b53dccb8bf9fb9df534934bf3f`（#59 の merge）を、履歴を保持した `git subtree merge`（squash なし）で取り込みました。第2親はこの SHA で、`nagoyaction/` の tree はこの SHA の tree と同一です。NagoyAction はルートの `pyproject.toml` がそのまま uv tool になる（`uv tool install .`）ので、`vendor/uv_tool_build.py` の写しを外しました。これに合わせて `shared-tools.lock.json` の `vendor/uv_tool_build.py` の consumer から NagoyAction を外しました（DRAgoWing・PythDRagoras・SakAnalytics は引き続きビルダーで uv tool を作ります）。

2026-11-17（続き 3）: NagoyAction の main `7b7af54dd147211da1544d3991d437b9afd13aab`（#58 の merge。#53〜#57 も含む）を、履歴を保持した `git subtree merge`（squash なし）で取り込みました。第2親はこの SHA で、`nagoyaction/` の tree はこの SHA の tree と同一です。NagoyAction は DRAgoWing に倣って `nagoyaction.py`（標準ライブラリだけの 1 ファイル）になり、`localci.py`・`localci_pytest.py`・`local_forge.py`・`publication_gate.py`・`ghi_execution.py` はその節になりました（`nagoyaction.py localci` / `hub` / `publication-gate` / `ghi-execution`、pytest プラグインは `-p nagoyaction`）。α の `research_digest.py`（polars）と `annual_history_report.py` は `npb/` に移りました。Aoi 側は `ci.yml`・`cycles/c001-chunichi/pipeline.toml` を `nagoyaction/npb/research_digest.py` に、`c001-replay-audit.yml` を `from nagoyaction import load_ghi` と `nagoyaction.py ghi-execution` に直し、#226 で置いた `c001_publication_policy.py` の両対応を外して `import nagoyaction as gate` にしました。`tests/test_vendor_tools.py` は `--module` なしで `nagoyaction.py` 1 本を束ね、survey の記録を作り直しました。

2026-11-17（続き 2）: 子の main を、履歴を保持した `git subtree merge`（squash なし）で取り込みました。SakAnalytics `a33a7e11e151464e6d473df85be48749704aab51`（#50 の merge。実行時の依存を 0 にし、polars は dev グループ。季節シミュレーターの資料は `docs/season-simulator*.md`、入力・検証の JSON と `season-requirements.txt` は `npb/`）、PythDRagoras `c17b8f7a87583cf65b8eba8a38adb416498c6875`（#52 の merge。実行時の依存を 0 にし、polars・numpy は dev グループ）、DRAgoWing `38c5e507b64c7d4ecd503d6a362368259e4ccebb`（#56 の merge。テストの一時的な別名を外す）。各取り込み commit の第2親はこの SHA で、各 prefix の tree はこの SHA の tree と同一です。Aoi 側は `season-simulator.yml` と `docs/ecosystem.md` のパスを新しい置き場所に合わせ、dist の source を取り込み後の commit に更新し、survey の記録を作り直しました。Aoi は自分の pyproject で polars・numpy を持つので、子の dev グループ化は Aoi の lock を変えません。次の NagoyAction の 1 ファイル化に備えて、pytest の `pythonpath` に `nagoyaction/npb` を足しました。

2026-11-17（続き）: DRAgoWing の main `ebdf8345bef24c37c525aad46255e8fa111e8758`（#55 の merge）を、履歴を保持した `git subtree merge`（squash なし）で取り込みました。第2親はこの SHA で、`dragowing/` の tree はこの SHA の tree と同一です。DRAgoWing は `dragowing.py`（標準ライブラリだけの 1 ファイル）と `overlap.py`（α、native の重なり）になり、records・plotly_cdn・forms・figures・venn・htmlout・research_report・cli は `dragowing.py` に入りました。Aoi 側は `dragowing.dragowing` を読むように直し（`dragowing.overlap` はそのまま）、minpy の束ね `dist/dragowing_min.py` と `distributions/entries/dragowing_api.py`・`plot_specs.py` を外しました（`series_figure`・`matrix_figure` は `dragowing.py` に移りました）。

2026-11-17: DRAgoWing の main `0e6fb5eff6451227b6261bd92ff3aea2ae28843d`（#53 の merge。#52 も含む）を、履歴を保持した `git subtree merge`（squash なし）で取り込みました。取り込み commit の第2親はこの SHA で、`dragowing/` の tree はこの SHA の tree と同一です。DRAgoWing は SVG を親の `plotly_min`（#308 の merge `3dbb1c6`）で描き、PNG は書かず、Chrome を使いません。ページの文章は自作の `markdown.py`（markdown#157 の merge `733ff26`）で、実行時の依存はありません（polars・numpy は native の重なり用に dev グループ）。続けて DRAgoWing の main `4a0789442de5ae68c0dee3725c92891dd8d5383e`（#54 の merge。native の重なりで numpy・polars が無いときは、名前つきの `ModuleNotFoundError`）も同じ方法で取り込み、第2親はこの SHA、`dragowing/` の tree はこの SHA の tree と同一です。Aoi は Python-Markdown を宣言しなくなりました。これに合わせて、Aoi 側の Chrome 起動の検査（`browser-startup-validation.yml`、`scripts/dragowing_browser.py`、`scripts/observe_dragowing_startup.py`、ci.yml の Chromium 取得と `chrome-export` ジョブ）と、その検査だけが使っていたテスト・fixture・docs を外しました。

2026-11-15: 子の main を、履歴を保持した `git subtree merge`（squash なし）で取り込みました。DRAgoWing `4d6c55d1f97f9b3ea47801b9981412249e7c3860`（#48。兄弟を自分で探さない）、NagoyAction `8546d873d4531e9358c3dbd560fc224948dec170`（#38〜#51。兄弟を sys.path に足さない）、PythDRagoras `f6c0fb72741ff7c2c9a448326485788df70cb9de`（#37〜#46。`pythdragoras.py` は汎用の単一ファイル、残りは `core/` と `npb/`）、SakAnalytics `bd6598a07adb792270a915840151a773ad329008`（#44・#45。`sakanalytics.py` は汎用の単一ファイル、シーズンの計算は `npb/`、`neighbors`・`proposition_seed_audit` は `core/`）。各取り込み commit の第2親はこの SHA で、各 prefix の tree はこの SHA の tree と同一です。QueRyu `d0ccbd909eef9de3d0e8ad86266981d238061299` は #215 で取り込み済みで、この PR では同じ tree のまま main をマージしました。`aoi.py` の兄弟一覧に `queryu/core`・`pythdragoras/core`・`sakanalytics/npb` を足し、PythDRagoras の `core/*.py` が `pythdragoras` を読めるよう `pythdragoras` 自身も渡します。pytest の `pythonpath` にも同じ場所を足しました。研究の pipeline は `python aoi.py pythdragoras/core/…` で起動します。BlueProbe #53 の取り込み（#211）で置いた conftest の互換の写し（`npb_calendar.py` など）と `pattern_postprocess` の橋渡しは、QueRyu と NagoyAction が新しい場所を使うようになったので外しました。NagoyAction・PythDRagoras・SakAnalytics の `vendor/uv_tool_build.py` は Aoi の正本と同じバイトなので、`shared-tools.lock.json` の consumer に足しました。そのあと、Aoi の新しい配置に合わせた子の修正を同じ方法で取り込みました。PythDRagoras `f072be44f3c0dbe28e9af2faf0f616aeacdb4a88`（#47。test_propositions が SakAnalytics の `npb/team_season.py` を読む、docs のリンクを `core/` に）、NagoyAction `317e4d13b10991de0e99b1ceab285c11ab0a676e`（#52。worker が `pythdragoras/core` も見る、annual_history_report のパス）。

2026-11-14: BlueProbe の main `fb3c0048636f5ffef8d5a0e28c01536c19419ad1`（#53 の merge。NPB の取得元を `npb/` に移し、QueRyu は自分で探さない。場所は Aoi の `aoi.py` が渡す）を、履歴を保持した `git subtree pull`（squash なし）で取り込みました。merge commit の第2親はこの SHA で、`blueprobe/` の tree はこの SHA の tree と同一です。`child-heads.json` には sha を書きません。

2026-11-14: BlueProbe の main `e71bbdb33bb8cb3569e3b7a62e4b8394b2e88ed1`（#52 の squash。#47〜#51 も含む。#52 は AOI_ROOT から QueRyu を探す）と、DRAgoWing の main `454dee1bf98846b4ef7d5a2a2879d9391f5ed0f8`（#47 の merge。#40〜#46 も含む。#45 は AOI_ROOT から兄弟を探す、#46 は CLI、#47 は共有ビルダー）を、履歴を保持した `git subtree merge`（squash なし）で取り込みました。各 prefix の tree は子の main と一致します。BlueProbe の pin は main 先頭の squash コミット（第一親）、DRAgoWing の pin は #47 の merge コミットです。

2026-11-13: SakAnalytics の main `05e24256cc06042949de40a8397790333310db5e`（#36〜#43。#43 は 8 回までの得点で作り直す `wl_*8` の列）を、履歴を保持した `git subtree merge`（squash なし）で取り込みました。prefix の tree は子の main と一致します。`dist/sakanalytics_min.py` と `distributions.json` の source は、親の `tools/minpy.py` が要るので、この取り込みでは作り直していません。

2026-11-02（#152）: 残る BlueProbe `2ea993aaa1416ff9006eba4ebe2fed6d0b49668e` と QueRyu `4c59cb00ca2ba898573e4af95bc4a63492aa5eb9` を、子の main の第一親の最新コミットに squash なしの `git subtree pull` で同期しました。DRAgoWing・NagoyAction・PythDRagoras・SakAnalytics は上記と同じ登録（`434fd137`・`da68f374`・`9fb998c6`・`95cfacd4`）です。QueRyu #32 で同梱の `numpy_min` を `_load_numpy_min()` で読むようになったため、`scripts/stdlib_min.py linalg-feasibility` と `scripts/shrink_module.py` はこれを numpy として扱います。各 prefix の tree は登録 SHA の tree と同一です。この PR は squash せず merge commit で入れます。

2026-11-02 追補: 子側で採用された provenance 更新 SakAnalytics #35 `95cfacd4f8aeb29eda0696a61f503e25a8789fce`、PythDRagoras #36 `9fb998c6db1be112cacda5d5963b9b751fd3c4e4`、NagoyAction #37 `da68f374ad1ae7c786f926190b98c94920d91420` も、履歴を保持した `git subtree merge`（squash なし）で取り込みました。各子側の採用 commit は下記の旧登録 commit を第一親に持つ squash commit で、Aoi 側の取り込み commit は新しい採用 commit を第2親に保持します。現在の登録と prefix tree は新しい採用 commit に一致します。ランチャーのバイトは変わらず、固定参照は Aoi #150 `9e0147a17695ce63fa73daf75d8195a4f49095bb` へ進み、NagoyAction の LICENSE も同じ参照です。子の README・テスト・lock は採用済みの内容をそのまま保持しています。DRAgoWing の登録は `434fd1376454fbe537e7a22ca4552302d9cd2d73` のままです。

2026-11-02: Node 26 対応の子 PR を通常マージし、main CI の成功を確認した4つの merge を、fetch 後の `git subtree merge`（squash なし）で取り込みました。DRAgoWing `434fd1376454fbe537e7a22ca4552302d9cd2d73`、NagoyAction `9df163e502c4fd3cc7e3f35fab276cfb1d0db8b4`、PythDRagoras `e6e6036eb9ae52bdd738b10f644c13edfe31e0f3`、SakAnalytics `f3edc2707a87009912fbc01ef6c83259bd637669` をそれぞれ取り込み commit の第2親として保持し、prefix の tree は登録 SHA と完全一致しています。CI の Python provider の衝突は採用済みの子側（setup-uv / Python 3.15）へ揃え、子の過去の変更・履歴を保持しました。ランチャーは Aoi #149 の merge `827387a2c9339edd45b3ee2fc9d18120695166a0` から配布し、NagoyAction の launcher と LICENSE は同じ Aoi commit に固定しています。

2026-10-31: SakAnalytics の登録 SHA は、子の main の第一親の最新のコミット `1c10c7f622dec31be74327cd800dd59ee32bae3b`（#29: moshimo のテストで aoi_root フィクスチャを使う）です。`sakanalytics/` の tree はこの SHA の tree と同一で、取り込み commit の第2親もこの SHA です。登録する `sha` は子の main の第一親にある merge だけです。

2026-10-25: SakAnalytics #23 の merge `1609008d13a1627a583d7ad06d4e5bcee649b5c9`（ゼロ割りを空にする・許容値に名前をつける・NaN/inf の記録。値は変えない）を、squash なしの `git subtree pull --prefix=sakanalytics` で取り込みました。登録した `61ee074` から 12 コミット進んでいたので、子の #18〜#21（アイコン、vendor-dispatch の検証、英語の残り、`vendor/py_launch.cjs` 経由の Node 24 エントリ）も同時に入ります。`sakanalytics/` の tree は登録した SHA の tree と同一で、merge commit の第2親は子の main の head です。Aoi の clone が浅い（shallow）と「unrelated histories」で止まるので、先に `git fetch --unshallow` します。

2026-10-20: BlueProbe #30 の merge `50a2846d68fcba4acbe7e4abf7fb0130de07de89`（標準ライブラリの html.parser）と QueRyu #16 の merge `fcadaa9aaab30292703459758eae481d0f018f2d` を、squash なしの `git subtree pull --prefix=blueprobe` と `git subtree pull --prefix=queryu` で取り込みました。`blueprobe/` と `queryu/` の tree は登録した SHA の tree と同一です。各 merge commit の第2親は子の main の head です。

2026-10-20: 各子の open PR を子ごとの統合 PR（BlueProbe #29、QueRyu #15、PythDRagoras #15、DRAgoWing #8、SakAnalytics #9、NagoyAction #10）にまとめて merge し、6つの子すべてを `git subtree pull`（`--squash` なし）で取り込みました（BlueProbe `27f61b3b10c629ace49ad6c8a2dc9f09ad5e31f3`、QueRyu `0a83400f3a718901815e1d07d2e2d990976839b3`、PythDRagoras `b0f9c3a1ef255f7c0bc38bc7eeff86360403e69f`、DRAgoWing `cd8140ce695ede6add6817cced2ea5c8ee2e161f`、SakAnalytics `3cd2349b8a5d49f4e0de187aac2741566b3d731c`、NagoyAction `a1ee275410f49f7d0ce95c6ff4f16ae5bbc39028`）。各 merge commit の第2親は子の main の head です。

2026-10-19（2回目）: PythDRagoras・DRAgoWing・SakAnalytics の squash の join を、BlueProbe・QueRyu・NagoyAction と同じく、prefix を消してから `git subtree add`（`--squash` なし）で入れ直しました（PythDRagoras `cd21d7e295facfbc8101ea2d89f715da27fbd80a`、DRAgoWing `8d6163989fc2f4843412a03b465fee1cf9b3ac3c`、SakAnalytics `9a5bc4a048edfdaefbbe514fdde94eb0df4f2065`）。これで6つの子はすべて squash なしの subtree で、同期は `git subtree pull`（`--squash` なし）です。

2026-10-19: SakAnalytics へのリポジトリ名の変更に合わせて、6つの子の README を各子の main で直し、`git subtree pull` で Aoi に取り込みました（BlueProbe・QueRyu・NagoyAction は squash なし、PythDRagoras・DRAgoWing・SakAnalytics は join に合わせて `--squash`）。2026-10-18 に README を直接コピーしていたため、squash の3つは README が衝突し、子の版を採って解決しました（解決後の prefix の tree は子の main と同一）。`child-heads.json` の SakAnalytics のキーも新しい名前にしました。

2026-10-18: 子の README（各子の main）を Aoi の prefix にそのままコピーし、`pythdragoras/`・`sakanalytics/` に子と同じ `LICENSE` を置いて、5つの子の `sha` を各子の main（DRAgoWing `a060e79`、NagoyAction `9ee99dc`、PythDRagoras `7ea1438`、QueRyu `096bef9`、sakanalytics `887444d`）に更新しました。README と LICENSE だけの差分なので `git subtree pull` はしていません（tree は一致）。次の `git subtree pull --squash` は同じ変更を両側に持つ状態からの取り込みになります。

## subtree の同期（決定）

同期の方法は決まりました。Aoi 側で子ごとに一度だけ subtree add（join）をして履歴をつなぎ、そのあとは `git subtree pull` / `split` で同期します。Aoi と子の間では `vendor-consumers.json` を使いません。共有する stdlib-shrink の道具と `vendor/py_launch.cjs` は `shared-tools.lock.json` で配ります。`aoi_paths.py` と `aoi_npb.py` は Aoi だけに置き、解決したパス・設定を子へ引数で渡します（[親のNPBコマンド](../cycles/c001-chunichi/npb-configuration.md)）。子のtreeは登録SHAと完全一致させます。手順は PythDRagoras のものを子ごとに読み替えます。

PythDRagoras の main は `git filter-branch --subdirectory-filter pythdragoras` で切り出したので（git 2.47.3 の `git subtree split --prefix=pythdragoras` は Aoi の 585 コミット中 506 で止まり、10/4 の古い先頭 `f599f60d419f15cd5e9ff386d92b77b3f6467b4e` を返す。join 前は split が古い tree で止まる（[gh_identity#74](https://github.com/myon-bioinformatics/gh_identity/issues/74)））、Aoi の履歴とつながっていません。そのため Aoi に一度だけ join を入れます。

- 2026-10-19 に、旧 `pythdragoras/` を消してから `git subtree add --prefix=pythdragoras https://github.com/myon-bioinformatics/PythDRagoras.git main`（`--squash` なし）で join を入れ直しました。merge commit の第2親は PythDRagoras main の head で、PythDRagoras の全履歴が Aoi につながります（BlueProbe #64・QueRyu #68・NagoyAction #69 と同じ。手組みの2親マージや squash 由来の join は使いません。以前の squash の join と `Squashed 'pythdragoras/' changes` のコミットは履歴に残りますが、起点にはしません）。
- 同期した commit は、PythDRagoras の main の第一親にあるコミットとして導きます。子の PR も squash せず merge commit で入れます。
- join は2つ目の親として残す必要があります。**join を含む Aoi の PR は squash せず、merge commit で入れます**。squash すると2つ目の親が消え、`git subtree pull` と `split` が止まります。
- join 以降は `git subtree` が join を起点にするので、join 以前に split が古く止まっていた範囲をたどりません。

子 → Aoi（Aoi の main から作ったブランチで）:

```bash
git subtree pull --prefix=pythdragoras https://github.com/myon-bioinformatics/PythDRagoras.git main
test "$(git rev-parse HEAD:pythdragoras)" = "$(git rev-parse FETCH_HEAD^{tree})"   # Aoi 側に未同期の変更がないとき
```

Aoi → 子（Aoi の main で）:

```bash
git fetch https://github.com/myon-bioinformatics/PythDRagoras.git main   # split の起点のコミットを手元に置く
git subtree split --prefix=pythdragoras -b sync/pythdragoras
test "$(git rev-parse sync/pythdragoras^{tree})" = "$(git rev-parse HEAD:pythdragoras)"
git push https://github.com/myon-bioinformatics/PythDRagoras.git sync/pythdragoras:refs/heads/<新しいブランチ>
```

- push したブランチから PythDRagoras に PR を作ります。マージしたら、Aoi で「子 → Aoi」の pull をして、起点を PythDRagoras の main に付け直します（squash マージでは split のコミットが main に残らないため）。
- **Aoi → 子への push（同期）は、親リポジトリ myon-bioinformatics の `gh_ops.py` `subtree-push` で行います**（[myon-bioinformatics#98](https://github.com/myon-bioinformatics/myon-bioinformatics/pull/98)）。gh_identity は検索・存在確認・fetch など書き込みをしない操作に限定し、add/commit/push など重い書き込みは親の gh_ops が担います。tree の一致は上の `test` と `check_child_heads.py` で確かめます。
- `check_child_heads.py --fail-on-diff` は、履歴から導いた同期済み commit の tree と Aoi の `pythdragoras/` を比べます。
- Aoi の直下から `pytest pythdragoras/tests` のようにパスだけ渡すと、pytest は `pythdragoras/pyproject.toml` を設定ファイルに選びます（rootdir が `pythdragoras/`）。Aoi の設定で動かすときは `pytest -c pyproject.toml pythdragoras/tests`。引数なしの `pytest`（CI）は Aoi の設定のままです。

## QueRyu

2026-10-22: main `a0fd3aa9d8891ad6ab543d30a6287a6c6dd09b07` (English README tagline and "Role in Aoi" section, plus pending parent-pin and CI changes) was brought in with a non-squash `git subtree pull --prefix=queryu`. The merge commit's second parent is this SHA, and the subtree's tree is identical to the registered SHA's tree.

2026-10-20: Aoi の配置と NPB 固有の表・規則を子から外しました（案A）。QueRyu #17 `079d502`、DRAgoWing #9 `8eb7d9c`、PythDRagoras #16 `bd5690f`、SakAnalytics #10 `44f95f6`、NagoyAction #11 `1181e43` を、それぞれ squash なしの `git subtree pull` で取り込みました。子の `aoi_paths.py` の写しはなくなり、`child-heads.json` の `mirrored_from_parent` も外しました。Aoi の配置は直下の `aoi_paths.py`、NPB の設定（球団表・並び順・月の key・年間表の前提・CS 規則のプリセット）は直下の `aoi_npb.py` だけが持ち、子へ引数で渡します。`annual_scope.py` は Aoi の直下、`season_verify_2022.py` は `scripts/` に移しました。続けて QueRyu #18 `f1a91e5`、DRAgoWing #10 `360afbd`、PythDRagoras #17 `5fa7935`、SakAnalytics #11 `1630c83`（Aoi に埋め込まれたときは `AOI_ROOT` がなくても親の Aoi を使う conftest）も同じ方法で取り込みました。`pythdragoras/aoi_layout.py`・`sakanalytics/aoi_layout.py` は、ソースの SHA-256 を証跡で固定した CLI（littlebit、proposition_seed_audit）のためだけに残っています。

2026-10-20: QueRyu #16 の merge `fcadaa9aaab30292703459758eae481d0f018f2d` を、squash なしの `git subtree pull --prefix=queryu` で取り込みました。`pattern_postprocess` は `from blueprobe import detect_pattern, get_pattern` でパターンを読みます。`queryu/` の tree は登録した SHA の tree と同一です。

2026-10-20: QueRyu #14 の merge `b8b2983edde039f010be75e40944f750ccfd9ce7` を、squash なしの `git subtree pull --prefix=queryu` で取り込みました。`queryu/` の tree は登録した SHA の tree と同一です。この版は import 時に BlueProbe の `dom_patterns` を読むため、BlueProbe main `563d84488a57efd3bca2d89c97c0a72759ab8ee5` も同じ方法で `blueprobe/` に取り込みました。DRAgoWing・PythDRagoras・SakAnalytics は drift のみなので登録 SHA は変えていません。

- QueRyu の main `35a08024dc0040566068ba513074e3d8326897d4`（21 コミット）は、Aoi `85243d6d1285e3bf4667e1447308543c7d648ab7` から `git filter-branch --subdirectory-filter queryu` で切り出しました。tree `c995b928f46b297025d9cddaeee3df04b322405b` が Aoi の `queryu/` と一致することを確かめています。`git subtree split --prefix=queryu` は 3 コミットで止まり、tree `f5e3d18463fb7f4c431ee796d79d7a42ff1c772a`（10/3 時点）を返しました（PythDRagoras と同じ split の止まり（[gh_identity#74](https://github.com/myon-bioinformatics/gh_identity/issues/74)））。
- QueRyu の main `5ce256d77d64b33d4c71c2cbb84fe201f9637567`（#5–#8: 埋込み aoi_layout 出自ガード、stdlib cache core、README、emoji_data、cache_share）に対し、一度だけ `git subtree add` で join を入れました。merge commit の第2親は QueRyu main の head です（手組みの2親マージや squash 由来の join は使いません）。PR は squash/rebase せず merge commit で入れてください。
- `queryu/` 全体（足場・CI・テスト・cache_core も含む）は登録した QueRyu tree と同一です。`mirrored_from_parent: {"aoi_paths.py": "aoi_paths.py"}` により原本との blob/mode 一致も検査します。
- 単独 QueRyu では Aoi 配下の BlueProbe を拒否します。物理的に `AOI_ROOT/queryu` にある subtree のテストだけは、逆に `AOI_ROOT/blueprobe` の正確な場所を要求します。埋込み共有 `aoi_layout` は単独運用の出自制限を保ち、Aoi 内では正確な PythDRagoras ミラーのバイト一致を実行時に確認します。Aoi 直下から対象を絞る場合は `pytest -c pyproject.toml queryu/tests` を使います。

## NagoyAction

2026-10-22: main `dbd7bab6cf6ae2be60806898f5a9236439553d4b` (English README tagline and "Role in Aoi" section, plus pending parent-pin and CI changes) was brought in with a non-squash `git subtree pull --prefix=nagoyaction`. The merge commit's second parent is this SHA, and the subtree's tree is identical to the registered SHA's tree.

2026-10-21: main `6fcd420b79f0e0a8fd1034b306fd99baebb05917`（#20: `.localci/refs.env` を追記せず、キーごとに1行へ原子的に書き換える。同じキーは後の値を残し、並びは最初に出た順）を squash なしの `git subtree pull --prefix=nagoyaction` で取り込みました。merge commit の第2親はこの SHA で、`nagoyaction/` の tree は登録した SHA の tree と同一です。

2026-10-21: main `d74fb647eb58b375221f5fb6648ca364f6826a62`（#19: `uses:` を親の書き方に合わせる。setup は 40 桁 SHA と `# vX.Y.Z`、それ以外の actions/* は `@vN`。localci の `--strict` は setup 以外のメジャータグを失敗にしない）を squash なしの `git subtree pull --prefix=nagoyaction` で取り込みました。merge commit の第2親はこの SHA で、`nagoyaction/` の tree は登録した SHA の tree と同一です。

2026-10-20: main `c3889f69f59d46286c974164cf3e6e6d55d3796c`（#18: ルートの `scripts/shrink_module.py`・`scripts/shrink_polars.py`・`shrink/polars_min.py` の fork を消し、共有ツールは `vendor/aoi/` だけ）を、直前の subtree merge を残したまま squash なしの `git subtree pull --prefix=nagoyaction` で取り込みました。merge commit の第2親はこの SHA で、`nagoyaction/` の tree は登録した SHA の tree と同一です。

2026-10-20: main `60e301b8bbd43ec5b682397f8ff1d6be887b1596`（#17: `vendor-aoi` の `uses:` を full SHA に固定し、`localci.py --strict` で可変ピンを失敗にする）を、直前の subtree merge を残したまま squash なしの `git subtree pull --prefix=nagoyaction` で取り込みました。merge commit の第2親はこの SHA で、`nagoyaction/` の tree は登録した SHA の tree と同一です。

2026-10-20: main `c4cdf0d7d17a15380dac89fdd21f147efcef3be5`（#12: CI が Aoi main を実行時に解決する、#15: Aoi の polars shrink 道具を vendor、#16: ローカル CI のシャードと `polars_min` の collect 検査）を squash なしの `git subtree pull --prefix=nagoyaction` で取り込みました。merge commit の第2親はこの SHA で、`nagoyaction/` の tree は登録した SHA の tree と同一です。

2026-10-20: Aoi #77 の `show` を子の正本 NagoyAction #7 へ反映し、main `4ad09fdd7b3c1a69e103772b3a5dbf4ea4b28df8` を squash なしの subtree pull で取り込みました。子 #6 の共通 `.gitignore` も含め、prefix 全体の tree と登録 SHA を一致させています。Aoi #78 の3子の join 修復も保持しています。研究workerの自動実行は有効化していません。

- NagoyAction の最初の 49 コミットは、Aoi `0a1751a60ac64708d679f22950aa2b14cf688efd` から `git filter-branch --subdirectory-filter nagoyaction` で切り出しました（先頭 `b35707b877a92fd088db06f15b87d0e72158fc27`、tree `1537879773093a5350a17ca657fbdf89f6a57e72` が Aoi の `nagoyaction/` と一致）。そのうえに子の足場（LICENSE・`.gitignore`・README の節、CI）を足し、NagoyAction #1（README）と #2（Aoi #67 の fetch-guard の同期）を merge commit で取り込んだ main `a53df3f0fd9780ab55626e489ebb12851724731c` に対し、旧 `nagoyaction/` を消してから一度だけ `git subtree add`（`--squash` なし）で join を入れ直しました。merge commit の第2親は NagoyAction main の head で、NagoyAction の全履歴が Aoi につながります（手組みの2親マージや squash 由来の join は使いません。最初の squash の join `f575167` は履歴に残りますが、起点にはしません）。PR は squash/rebase せず merge commit で入れてください。
- `nagoyaction/` 全体（子の CI・LICENSE・`.gitignore` も含む）は登録した NagoyAction の tree と同一です。Aoi の原本を写したファイルはないので `mirrored_from_parent` は書きません。`min.py` は Aoi が提供し、子には置きません。
- NagoyAction の手順とテストは Aoi の直下（`cycles/`・`queryu/`・`sakanalytics/`・`blueprobe/`・`vendor/`・`scripts/`・`docs/`）を相対パスで使います。子の CI は Aoi の past-pattern snapshot を SHA で取得して検証データに使い、その `nagoyaction/` を子の tree に置き換えて（index の tree が子の tree と一致することを確かめて）、Aoi の設定で `pytest -c pyproject.toml nagoyaction/tests` を動かします。Aoi の中では `nagoyaction/.github/` は動きません。
- 同期は PythDRagoras の手順の `pythdragoras` を `nagoyaction`、リポジトリを NagoyAction に読み替えます。

## SakAnalytics

2026-10-22: main `61ee0749f8fbe86ae2aa02afcef49ff31d291e51` (English README tagline and "Role in Aoi" section, plus pending parent-pin and CI changes) was brought in with a non-squash `git subtree pull --prefix=sakanalytics`. The merge commit's second parent is this SHA, and the subtree's tree is identical to the registered SHA's tree.

- リポジトリ名は 2026-10-19 に sakanalytics から SakAnalytics に変えました（旧 URL は GitHub がリダイレクト）。Aoi の prefix `sakanalytics/` と Python のモジュール名 `sakanalytics` は変えません。
- SakAnalytics の最初の 71 コミットは、Aoi `0a1751a60ac64708d679f22950aa2b14cf688efd` から `git filter-branch --subdirectory-filter sakanalytics` で切り出しました（先頭 `67c8781b0e606ab41f56f717c2a84efa67b98533`、tree `a54fc414f1959f7619619c0ae9398ff2fe8fbcbb` が Aoi の `sakanalytics/` と一致）。そのうえに子の足場（CI・`.gitignore`・`pyproject.toml`・`uv.lock`・`conftest.py`・`aoi_paths.py`・README の節・兄弟 import のテスト）を足しました。最初は `0bb7177ac0ec5240c468b6d2c58ca52e116c6d03` に対する手組みの squash の join（#59）でしたが、2026-10-19 に、旧 `sakanalytics/` を消してから main `9a5bc4a048edfdaefbbe514fdde94eb0df4f2065`（#4 の expected_total_games、#5 の README、#6 の依存の下限）に対して `git subtree add`（`--squash` なし）で join を入れ直しました。merge commit の第2親は SakAnalytics main の head です。PR は squash/rebase せず merge commit で入れてください。
- `sakanalytics/` 全体（子の CI・`.gitignore`・`pyproject.toml`・`uv.lock`・`conftest.py` も含む）は登録した SakAnalytics の tree と同一です。`mirrored_from_parent: {"aoi_paths.py": "aoi_paths.py"}` により原本との blob/mode 一致も検査します。`min.py` は Aoi が提供し、子には置きません。
- サイクルデータ（`cycles/`）と PythDRagoras（`propositions`）は Aoi に残します。子の CI は Aoi の past-pattern snapshot を SHA で取得して検証データに使い、`AOI_ROOT` と `PYTHONPATH` の `pythdragoras` を渡して pytest を動かします。Aoi の中では `sakanalytics/.github/` は動きません。`sakanalytics/conftest.py` は Aoi の pytest でも同じように `AOI_ROOT` を確かめます。
- 同期は PythDRagoras の手順の `pythdragoras` を `sakanalytics`、リポジトリを SakAnalytics に読み替えます（`--squash` なし）。

## DRAgoWing

2026-10-22: main `beaf7cd5e5800ca3a52d6cb2ed6b66aa8897c7d2` (English README tagline and "Role in Aoi" section, re-vendored fetch_module.py (#20), plus pending parent-pin and CI changes) was brought in with a non-squash `git subtree pull --prefix=dragowing`. The merge commit's second parent is this SHA, and the subtree's tree is identical to the registered SHA's tree.

2026-10-21: main `e88aa5bcea5315fd0cc7e9b236c3c715ff989621`（#18: libdbus が `disabled:` を拒んでも Chrome の起動が黙って上限まで待たない。子の D-Bus アドレスは作らない unix ソケットへの `unix:path=` で、`connect` は `ENOENT` ですぐ戻る）を squash なしの `git subtree pull --prefix=dragowing` で取り込みました。merge commit の第2親はこの SHA で、`dragowing/` の tree は登録した SHA の tree と同一です。

2026-10-21: main `9201b0221e99cdfbe29506f92768a0f056e2343b`（#17: `uses:` を親の書き方に合わせる。setup は 40 桁 SHA と `# vX.Y.Z`、それ以外の actions/* は `@vN`）を squash なしの `git subtree pull --prefix=dragowing` で取り込みました。merge commit の第2親はこの SHA で、`dragowing/` の tree は登録した SHA の tree と同一です。

2026-10-21: main `9e9376f1b7c0ec1dfbafd020a50769c8dc3d82cf`（#16: headless Chrome が D-Bus の応答待ちで `Browser.getVersion` に届かないのを止める）を squash なしの `git subtree pull --prefix=dragowing` で取り込みました。merge commit の第2親はこの SHA で、`dragowing/` の tree は登録した SHA の tree と同一です。

2026-10-21: DRAgoWing #15 の main `5487e25add5ec084c16d4a4e4ac8a734da2ba695` を squash なしの `git subtree pull` で取り込みました。`load_overlap(..., backend="stdlib")` の明示選択・一致検証・測定を含み、既定は native のままです。prefix tree と登録SHAは一致し、研究入力・holdout履歴・研究結果は変更していません。

2026-10-20: main `e7734b3d538ff49c00a0295d21553a160ff67467`（#13: Aoi の `fetch_module.py` と `numpy_min.py` を `vendor/aoi/` に置く。#14: `dragowing/.github/workflows/` の `uses:` を full SHA に固定）を、直前の subtree merge を残したまま squash なしの `git subtree pull --prefix=dragowing` で取り込みました。merge commit の第2親はこの SHA で、`dragowing/` の tree は登録した SHA の tree と同一です。

2026-10-20: main `ec0280afb8dfdfe9ae486a4337aa736e08ff9de8`（#12: Markdown を pure-Python wheel として取得し、`shrink/numpy_min.py` で `render_md` と `load_overlap` をインストール済みの markdown / numpy なしで動かす）を squash なしの `git subtree pull --prefix=dragowing` で取り込みました。merge commit の第2親はこの SHA で、`dragowing/` の tree は登録した SHA の tree と同一です。

- DRAgoWing の最初の 28 コミットは、Aoi `a8dc4997f43236b24a23df56e21f143fa0e233d8` から `git filter-branch --subdirectory-filter dragowing` で切り出しました（先頭 `c789da2e30b33144f3110506f90f91ea579b9a6b`、tree `70424b5a2768f43633766435cc9552f77c1b2ba7` が Aoi の `dragowing/` と一致）。そのうえに子の足場（CI・LICENSE・`.gitignore`・`pyproject.toml`・`uv.lock`・`conftest.py`・`aoi_paths.py`・README の節・兄弟 import のテスト、および単独実行のためのテスト修正）を足しました。最初は `4d798e1405e14d5cdd33e0c3f8fa87b29789b9cc` に対する手組みの squash の join（#61）でしたが、2026-10-19 に、旧 `dragowing/` を消してから main `8d6163989fc2f4843412a03b465fee1cf9b3ac3c`（#3 の `--svg`、#4 の README、#5 の依存の下限）に対して `git subtree add`（`--squash` なし）で join を入れ直しました。merge commit の第2親は DRAgoWing main の head です。PR は squash/rebase せず merge commit で入れてください。
- `dragowing/` 全体（子の CI・LICENSE・`.gitignore`・`pyproject.toml`・`uv.lock`・`conftest.py` も含む）は登録した DRAgoWing の tree と同一です。`mirrored_from_parent: {"aoi_paths.py": "aoi_paths.py"}` により原本との blob/mode 一致も検査します。`min.py` は Aoi が提供し、子には置きません。
- サイクルデータ（`cycles/`）、PythDRagoras（`propositions`・`rule_search`）、QueRyu（`ask`）は Aoi に残します。子の CI は Aoi の past-pattern snapshot を SHA で取得して検証データに使い、`AOI_ROOT` と `PYTHONPATH` の `pythdragoras` と `queryu/ask` を渡して pytest を動かします。子の CI に Chrome のジョブはなく、Aoi の CI の Chrome ジョブと DRAgoWing reports ワークフローが `dragowing/` のパスを使います。Aoi の中では `dragowing/.github/` は動きません。`dragowing/conftest.py` は Aoi の pytest でも同じように `AOI_ROOT` を確かめ、パッケージ登録は何もしません。`dragowing/tests/conftest.py` と共存します。
- 同期は PythDRagoras の手順の `pythdragoras` を `dragowing`、リポジトリを DRAgoWing に読み替えます（`--squash` なし）。

## BlueProbe

2026-10-31: main `0d202048cc820d5c237023109c38a51ec4771fd6`（#41: 空の vendor lock と vendor-dispatch ジョブの削除。#40: setup-uv v10.3.3 固定などを含む）を squash なしの `git subtree pull --prefix=blueprobe` で取り込みました。merge commit の第2親はこの SHA で、subtree の tree はこの SHA の tree と同一です。

2026-10-22: main `0fb5b53160b421463bbc385fc705594472347dcc` (English README tagline and "Role in Aoi" section, plus pending parent-pin and CI changes) was brought in with a non-squash `git subtree pull --prefix=blueprobe`. The merge commit's second parent is this SHA, and the subtree's tree is identical to the registered SHA's tree.

2026-10-20: main `f0763c4de0a2976bb243cd7d780c8b5ae0c22ba4`（#32: `social_timeline`・`ecommerce_product`・`forum_qa`・`dashboard_grid` のプリセットと `classify_document` / `--classify`。観測のみで変換はしない）を squash なしの `git subtree pull --prefix=blueprobe` で取り込みました。実行時の依存はありません。

2026-10-20: main `af8552e869491aa900ad1010330955fd6652d766`（#31: 再エクスポートの `dom_patterns.py` を削除し、DOM パターン API は `blueprobe.py` のみ）を squash なしの `git subtree pull --prefix=blueprobe` で取り込みました。実行時の依存はありません。

2026-10-20: main `50a2846d68fcba4acbe7e4abf7fb0130de07de89`（#30: 標準ライブラリの html.parser。DOM パターン表は `blueprobe.py` にあり、`dom_patterns.py` は再エクスポート）を squash なしの `git subtree pull --prefix=blueprobe` で取り込みました。実行時の依存はありません。

2026-10-20: main `563d84488a57efd3bca2d89c97c0a72759ab8ee5`（#26 の DOM パターン）を squash なしの `git subtree pull --prefix=blueprobe` で取り込みました。QueRyu の新しい `pattern_postprocess` が `load_source("dom_patterns")` を import 時に呼ぶためです。

- BlueProbe は Aoi の [`blueprobe/`](../blueprobe/) から独立したリポジトリです。親 myon-bioinformatics の `child-heads.json` への登録は廃止し、Aoi の `child-heads.json` に移しました。子の `vendor.lock.json` は親の `fleet_check.py` と Aoi の `vendor/uv_tool_build.py`（共通の uv tool ビルダー）だけを持ちます（2026-11-17 の BlueProbe #58 から。それまでは vendor lock を使いませんでした）。main `596f334198b669546a32c432422acc2eb37afeee`（#21: Aoi 側にだけあった NPB 取得元の移植と vendor カタログの除去）に対し、一度だけの join を入れました。merge commit は第2親として join を残します。PR は squash/rebase せず merge commit で入れてください。
- `blueprobe/` 全体（子の CI・LICENSE・`.gitignore`・`pyproject.toml`・`uv.lock`・`conftest.py` も含む）は登録した BlueProbe の tree と同一です。Aoi の原本を写したファイルはないので `mirrored_from_parent` は書きません。`min.py` は Aoi が提供し、子には置きません。
- サイクルデータ（`cycles/`）の fixture と QueRyu 連携は Aoi に残します。子の CI は Aoi の past-pattern snapshot を SHA で取得して検証データに使い、`PYTHONPATH` の `queryu` を渡して pytest を動かします。Aoi の中では `blueprobe/.github/` は動きません。
- 同期は PythDRagoras の手順の `pythdragoras` を `blueprobe`、リポジトリを BlueProbe に読み替えます。

## PythDRagoras

2026-10-22: main `fddfa16091ee5b12b4b75f616229d368451f09aa` (English README tagline and "Role in Aoi" section, plus pending parent-pin and CI changes) was brought in with a non-squash `git subtree pull --prefix=pythdragoras`. The merge commit's second parent is this SHA, and the subtree's tree is identical to the registered SHA's tree.
