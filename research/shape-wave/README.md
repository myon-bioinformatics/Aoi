# 閉じた形をほどくと波になる（事前登録）

Math Pulse の「Every Shape Hides A Wave」から取り出した変換。測定実験ではない。

周期 `period` の曲線 `(x(θ), y(θ))` を整数回まわし、形と、ほどいた波を同時に返す。円の半径は一定なので、円が隠している波は半径ではなく高さ `sin θ` である。

| id | 主張 |
|---|---|
| SW1 | 単位円は閉じ、周期ごとに重なり、波は `sin θ` |
| SW2 | アステロイドの波は `sin³ θ` |
| SW3 | 半径を波にすると単位円では定数 1 |
| SW4 | 高さの波の幅は 2。半径の波とは別 |

計算の所有者は Aoi `triglib.periodic_trace` / `polar_trace`。形は DragoWing の `spatial_figure` が等尺で描き、波は `series_figure` が描く。どちらも渡された標本を描くだけで、曲線を計算し直さない。`series_figure` だけで形を描くと、軸の比が揃わず円が楕円になる。

```sh
python3 -S research/shape-wave/shape_wave_math.py --check
python3 -S research/shape-wave/shape_wave_math.py --check --draw /tmp/shape-wave
```
