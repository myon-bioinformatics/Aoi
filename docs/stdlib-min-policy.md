# min 系の使い分けと CI の保証

[Aoi #284](https://github.com/myon-bioinformatics/Aoi/issues/284) の判断記録。min を一律に廃止も採用もしない。実行する側が必要な機能と復元条件を先に決める。

## 実行経路と配布

| 経路 | 用途と判断 |
| --- | --- |
| 本家 NumPy / Polars | native の解析。NumPy はどこでも本物を使う（ブラウザは Pyodide 公式の ESM）。Polars の汎用式・型・集計は限定的な min で置き換えない。 |
| `mindeps/polars_min.py` | 旧 c001 比較の限定実験。NagoyAction 向けの共通部品は維持する。対応機能と未対応例は [Polars feasibility](../docs/experiments/polars-feasibility.md)。DRAgoWing の通常の単一ファイルや QueRyu の依存には加えない。 |
| stdlib 直接実装 | [DRAgoWing の overlap](https://github.com/myon-bioinformatics/DRAgoWing/blob/a210f661a5e38a056f8178ccc98de20a97b96751/overlap.py) は対応範囲で `backend="stdlib"` を選べる。numpy/polars の API を模倣しない選択肢。native との適用範囲を分ける。 |

親での配布元と Aoi の配置先は [親の登録](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/390717dbff9e05e66ddf38aab0e898f66e1516d8/vendor-consumers.json) を参照。対象を増やすときは生成・更新方法、受け取り側の pin、実際に通る単一ファイル経路を先に確かめる。

## 自動検査の分担

- **毎日の定期実行:** 棚卸し（survey と trace surface）。
- **対象パスの main push:** c001 は DRAgoWing の正規 `load_overlap` を `python -I -S` で実行し、保存済み入力・出力の SHA-256 と比較する。他の代替実験も残す。

## 横展開

横展開する際は、現役契約と重い比較を先に分け、重い比較を外す前に (1) 対象変更時に比較する入口、(2) 同じ許容値または期待出力、(3) 必要な入力と再現手順を残す。実ファイルを退避する場合は復元とハッシュ一致を先に確認する。実測比較にはジョブ数、成功・失敗、Python/OS、cold/warm、依存数、ダウンロード量を添える。

旧 native overlap の Polars/NumPy トレース4件は[移行前の記録](https://github.com/myon-bioinformatics/Aoi/blob/c46c45296c9424bf20fac7c374b51be0244f76bc/docs/evidence/trace-surfaces.json)のまま引き継ぐ。現行の実測には数えず、他のトレースは引き続き再計測する。
