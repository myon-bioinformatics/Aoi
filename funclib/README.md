# funclib

関数名、式、区間、刻みから点列を作り、描画は DRAgoWing に渡す。

- 汎用の実関数と式の値はここ（Aoi）が計算する。`sin` と `cos` は `triglib.angle_to_trig` を使う
- 物理の閉形式は SciSeqInfSuites `ssislib.closed_form_samples` が標本する
- 図は標本済みの点だけを DRAgoWing の `series` または `gif-series` に渡す
- TOON の読み取りは Ironmate `parse_toon`

`steps` は区間の数で、点は両端を含む `steps + 1` 個。定義できない数学の点は `null` のまま残す。`gif-series` は欠けた点を受け付けないので、その場合は `trace: series` を使う。

変数名は英字、または `θ` や `α` のようなギリシャ文字で始められる。続きには数字も使える。`pi` は円周率の定数のままで、変数名の `π` とは別である。

```toon
function-plot:
  function: sin
  variable: x
  from: 0
  to: 6.283185307179586
  steps: 32
  trace: gif-series
```

```sh
python -m funclib request.toon --format html
```

物理の閉形式は `closed-form` と固定パラメータを書く。PySaiyanWeBoo の TOON `kinds` には `plot_html` / `plot_text` を渡せる。
