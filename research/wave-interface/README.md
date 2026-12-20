# 垂直入射の波動境界面と、面積・てこの恒等式（事前登録）

依頼は耳の説明から来た。測定実験ではない。登録する式は媒質や器官に依存しない。

\[
Z=\rho c,
\qquad
R=\frac{Z_2-Z_1}{Z_2+Z_1},
\qquad
T=\frac{2Z_2}{Z_2+Z_1}=1+R,
\qquad
\tau=\frac{4Z_1 Z_2}{(Z_1+Z_2)^2},
\qquad
R^2+\tau=1.
\]

二つの媒質を入れ替えても \(\tau\) は変わらない。インピーダンスが等しければ \(\tau=1\)。

面積とてこの理想変換は

\[
\frac{p_{\mathrm{out}}}{p_{\mathrm{in}}}=\frac{A_{\mathrm{in}}}{A_{\mathrm{out}}}\frac{a_{\mathrm{in}}}{a_{\mathrm{out}}},
\qquad
(p_{\mathrm{out}} A_{\mathrm{out}})a_{\mathrm{out}}=(p_{\mathrm{in}} A_{\mathrm{in}})a_{\mathrm{in}}.
\]

空気と水の数値は、この恒等式を一度通すための標本である。蝸牛の帯域フィルタは SciSeqInfSuites の `cochlear_bands` に既にあるので、ここでは書き換えない。

閉形式の所有者は SSIS [`wave_interface_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/8dab807d828e2c1776526c03f3321c9da9b3ed59/ssislib/wave_interface_reference.py) と [`ideal_area_lever_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/8dab807d828e2c1776526c03f3321c9da9b3ed59/ssislib/ideal_area_lever_reference.py) @ [`8dab807d`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/8dab807d828e2c1776526c03f3321c9da9b3ed59)。Aoi は命題と stdlib `--check` の所有者のまま。`--ssis` はその閉形式との交差検証であり、Aoi の恒等式判定を置き換えない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 垂直入射の反射・透過・強度保存・入れ替え、面積とてこの恒等式 | **Aoi** `research/wave-interface/` | このパッケージ（stdlib `--check`） |
| 同じ閉形式 | SSIS `wave_interface_reference` と `ideal_area_lever_reference` @ `8dab807d` | 任意の `--ssis` |
| 蝸牛の ERB 帯域 | SSIS `ssislib/signal.py` の `cochlear_bands` | ここでは触らない |
| 離散 still / アニメーション | 置かない | FFSS は触らない。再生は書かない |

## 命題

| id | 主張 |
|---|---|
| WI1 | \(Z=\rho c\)。\(R=(Z_2-Z_1)/(Z_2+Z_1)\) |
| WI2 | \(T=2Z_2/(Z_2+Z_1)=1+R\) |
| WI3 | \(\tau=4Z_1 Z_2/(Z_1+Z_2)^2\)。\(R^2+\tau=1\)。\(\tau=(Z_1/Z_2)T^2\) |
| WI4 | 媒質を入れ替えても \(\tau\) は同じ |
| WI5 | \(Z_1=Z_2\) なら \(R=0\)、\(T=1\)、\(\tau=1\) |
| WI6 | \(p_{\mathrm{out}}/p_{\mathrm{in}}=(A_{\mathrm{in}}/A_{\mathrm{out}})(a_{\mathrm{in}}/a_{\mathrm{out}})\)。モーメントの恒等式 |

`--ssis` で SSIS があるときだけ WIX1–WIX4 交差検証。

## 再現

```sh
python3 -S research/wave-interface/wave_interface_math.py --check
```

```sh
python3 -S research/wave-interface/wave_interface_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
