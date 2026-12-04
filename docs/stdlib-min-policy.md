# min 系の使い分けと CI の保証

[Aoi #284](https://github.com/myon-bioinformatics/Aoi/issues/284) の判断記録。min を一律に廃止も採用もしない。実行する側が必要な機能と復元条件を先に決める。

## 実行経路と配布

| 経路 | 用途と判断 |
| --- | --- |
| 本家 NumPy / Polars | native の解析。NumPy は min の数値比較にも使う。Polars の汎用式・型・集計は限定的な min で置き換えない。 |
| `shrink/numpy_min.py` | 現役。親の `tools/stdlib_min/numpy_min.py` を [Aoi が lock で受け取る](../vendor.lock.json)。[配布設定](../pyproject.toml) の同梱対象。[QueRyu の suggest](https://github.com/myon-bioinformatics/QueRyu/blob/bd18f2e91f1e03e0dfdba9774aa1628334c7e7c6/ask/suggest.py) は vendored min を読み、NumPy を要求しない。[DRAgoWing の比較](https://github.com/myon-bioinformatics/DRAgoWing/blob/a210f661a5e38a056f8178ccc98de20a97b96751/.github/workflows/stdlib-substitute.yml) にも使う。 |
| `shrink/numpy_linalg_min.py` | 親を原本とする実験。[linalg チェック](../.github/workflows/stdlib-min.yml) の littlebit・ビット行列で本家を基準に比較する。QueRyu の通常経路はこのファイルではなく `numpy_min.py`。 |
| `shrink/polars_min.py` | 親を原本とする限定実験。c001 の `load_overlap` で差し替えて比較する。対応機能と未対応例は [Polars feasibility](../shrink/polars_feasibility.md)。DRAgoWing の通常の単一ファイルや QueRyu の依存には加えない。 |
| stdlib 直接実装 | [DRAgoWing の overlap](https://github.com/myon-bioinformatics/DRAgoWing/blob/a210f661a5e38a056f8178ccc98de20a97b96751/overlap.py) は対応範囲で `backend="stdlib"` を選べる。numpy/polars の API を模倣しない選択肢。native との適用範囲を分ける。 |
| CCCC 保管 | 稼働中のコードやテストの代用ではない。通常 CI 外にある旧 v1 比較を、再取得できる状態で保存する。 |

親での配布元と Aoi の配置先は [親の登録](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/390717dbff9e05e66ddf38aab0e898f66e1516d8/vendor-consumers.json) を参照。対象を増やすときは生成・更新方法、受け取り側の pin、実際に通る単一ファイル経路を先に確かめる。

## 自動検査の分担

- **対象変更の PR と毎日の定期実行:** NumPy を数値の基準に使い、`numpy_min` の LAPACK / 純 stdlib の両レーンで同じテストを実行する。stdlib レーンの BLAS/LAPACK 不在確認、LAPACK レーンの固定ライブラリー、pytest の件数確認と LAPACK エラー検出を残す。棚卸しは毎日と対象 main push / 手動のみ。
- **対象パスの main push / 手動実行:** 追加の c001 比較、linalg の基準比較、Polars/NumPy 両方がない環境の比較、他の代替実験を残す。c001 の native と min の overlap は JSON のバイト一致、linalg は既存許容値で判定し、比較ファイルを保持する。通常の PR と日次には追加しない。単一ファイル契約と通常の CI は変更しない。
- **旧 v1 手順:** [旧スクリプトの固定原本](https://github.com/myon-bioinformatics/Aoi/blob/db1eba3f26a126703d3336784834edb7f962e817/scripts/legacy_numpy_min_parity.py) は既に通常検査対象ではない。アーカイブが同じ bytes を戻せることは検証済みだが、歴史的計算の再実行と v2 の受け入れは同じではない。現行ツリーから旧スクリプトを撤去し、固定 Git 原本と CCCC の復元元だけを保持する。

## 一次証跡と比較の読み方

- [変更前の日次](https://github.com/myon-bioinformatics/Aoi/actions/runs/46180742198) は 13 ジョブ（うち backend の 2 ジョブが Git 不在で失敗）、ジョブ時間の合計 516 秒・経過 146 秒。[変更後の日次](https://github.com/myon-bioinformatics/Aoi/actions/runs/46300439939) は 3 ジョブ成功・合計 199 秒・経過 141 秒。各 1 回であり、請求時間でも、両時点で同じ 13 ジョブを成功させた比較でもない。
- 上記変更後の日次の [LAPACK](https://github.com/myon-bioinformatics/Aoi/actions/runs/46300439939/job/141463860517) は 224 件成功、[stdlib](https://github.com/myon-bioinformatics/Aoi/actions/runs/46300439939/job/141463860451) は 152 件成功・72 件スキップ。LAPACK の setup は PySaiyanWeBoo を外しても 17 Python パッケージを導入し、ログに `polars-runtime-32` 52.0 MiB のダウンロードがある。本変更の専用グループは同じ lock の NumPy と pytest だけを直接選び、不要パッケージの不在を両レーンで検査する。[専用グループの PR 検査](https://github.com/myon-bioinformatics/Aoi/actions/runs/46424862749) は両レーン 6 パッケージで、上記と同じ成功・スキップ件数。LAPACK の uv インストール工程は 1.63 秒から 0.148 秒になった（各 1 回、キャッシュ条件は統制していない）。
- 既存の c001 の数値保証は [NumPy 単体差し替えの JSON 一致](https://github.com/myon-bioinformatics/Aoi/actions/runs/46180742198/job/141089596839)、[Polars/NumPy 両差し替えの一致](https://github.com/myon-bioinformatics/Aoi/actions/runs/46180742198/job/141089472016)、[linalg の許容値比較](https://github.com/myon-bioinformatics/Aoi/actions/runs/46180742198/job/141089631107) を参照。実験コード・入力・比較閾値を変更する場合はこの検査を新しい版で走らせる。
- 復元元: [CaChereCyCle #33](https://github.com/myon-bioinformatics/CaChereCyCle/pull/33)。[マージ後 CI](https://github.com/myon-bioinformatics/CaChereCyCle/actions/runs/46424339613) 成功。Git 原本と同じ 4,416 bytes、SHA-256 `2d3eb35bde86a49acd967718c12fc2a31bf1406ff5a4fd23c97d6de75e32bc9a`。

```sh
# CaChereCyCle のチェックアウトから。既存ファイルを上書きしない出力先を使う。
python cacherecycle.py get \
  Aoi.archive.scripts.legacy_numpy_min_parity.db1eba3f26a126703d3336784834edb7f962e817 \
  --out /path/to/new/recovered.py
python -c 'import hashlib,pathlib,sys; print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())' /path/to/new/recovered.py
```

横展開する際は、現役契約と重い比較を先に分け、重い比較を外す前に (1) 対象変更時に比較する入口、(2) 同じ許容値または期待出力、(3) 必要な入力と再現手順を残す。実ファイルを退避する場合は復元とハッシュ一致を先に確認する。実測比較にはジョブ数、成功・失敗、Python/OS、cold/warm、依存数、ダウンロード量を添える。
