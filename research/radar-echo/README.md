# レーダーの反響距離（事前登録）

matheorems の radar から取り出した恒等式。測定実験ではない。

パルスは往復するので、距離は `R = c Δt / 2`。図は `c = 2.998×10^8 m/s` を書く。100 µs から 300 µs までの表示は、この速さと SI の光速のどちらでも同じキロメートルに丸まる。200 µs は 29.98 km。1 µs の 3 GHz パルスは 3000 周期。繰り返しは 1 kHz で、搬送波とは独立。`c / (2 PRF)` は約 150 km。

| id | 主張 |
|---|---|
| RE1 | 図の光速で、表示の距離 |
| RE2 | SI の光速でも、同じ表示 |
| RE3 | 1 µs・3 GHz は 3000 周期 |
| RE4 | 1 ms の間隔は 1 kHz |
| RE5 | 繰り返し周波数は搬送波と別 |
| RE6 | 曖昧さのない距離は約 150 km |

閉形式の所有者は SciSeqInfSuites `ssislib/radar_echo_reference.py`。ここは恒等式の判定。受信機は解かない。アニメーションは書かない。

```sh
python3 -S research/radar-echo/radar_echo_math.py --check
python3 -S research/radar-echo/radar_echo_math.py --check --ssis /path/to/SciSeqInfSuites
```
