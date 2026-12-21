# ケルビン伴流の閉形式（事前登録）

matharium の Kelvin wake から取り出した恒等式。測定実験ではない。

深水の横波が速さ `U` に追いつくとき、波長は `λ = 2π U² / g`。速さを 2 倍にすると波長は 4 倍になる。理想の伴流の半角は `arcsin(1/3)` で、速さによらない。表示の 23.1 m、41.0 m、64.0 m は `g = 9.81 m/s²` に合う。

| id | 主張 |
|---|---|
| KW1 | 表示の三つの波長 |
| KW2 | 速さ 2 倍で波長 4 倍 |
| KW3 | 半角 `arcsin(1/3)` |

閉形式の所有者は SciSeqInfSuites `ssislib/kelvin_wake_reference.py`（`439131dbf29d87e750ada9cb76e51ba813c69ea8`）。ここは恒等式の判定。自由表面は解かない。アニメーションは書かない。

```sh
python3 -S research/kelvin-wake/kelvin_wake_math.py --check
python3 -S research/kelvin-wake/kelvin_wake_math.py --check --ssis /path/to/SciSeqInfSuites
```
