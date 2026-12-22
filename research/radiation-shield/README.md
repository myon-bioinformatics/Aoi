# 放射線の遮蔽（事前登録）

Cosmos Archive の放射線の図から取り出した恒等式。測定実験でも原子炉の模型でもない。

アルファ崩壊は質量数を 4、原子番号を 2 減らす。ガンマ線は `I = I0 exp(-μ x)`。鉛の半価層 1 cm を 5 枚通すと `2^{-5} = 3.125%` が残る。図の 3.3% はその丸めではなく表示ラベル。水素との弾性散乱では平均エネルギーの半分が残る。

| id | 主張 |
|---|---|
| RS1 | 241-Am のアルファ崩壊で娘核は質量数 237、原子番号 93 |
| RS2 | 半価層 5 枚で透過は `1/32` |
| RS3 | 表示の 3.3% と `3.125%` は別 |
| RS4 | 水素散乱で平均エネルギーは半分。鉛ではほとんど減らない |

閉形式の所有者は SciSeqInfSuites `ssislib/radiation_shield_reference.py`。

```sh
python3 -S research/radiation-shield/radiation_shield_math.py --check
python3 -S research/radiation-shield/radiation_shield_math.py --check --ssis /path/to/SciSeqInfSuites
```
