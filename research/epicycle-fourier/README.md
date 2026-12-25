# 周転円とフーリエ級数（事前登録）

ショート [天動説の"理にかなっている"点](https://youtube.com/shorts/Rk6ZtzFEV0g) から、検査できる恒等式だけを取る。動画は星形を等速円運動の和で描き、円を足すほど再現が上がる。再生はしない。

一つの項 `r exp(i (ω t + φ))` は等速円運動である。有限個の和は有限フーリエ和であり、同じ和が周転円の鎖になる。円は調和が 1 つで戻る。連続な折れ線の星は、円を足すと二乗平均平方根誤差（RMS）が小さくなる。滑らかな三角多項式は、自分の調和だけで戻る。パーセバルの等式は、半径の二乗平均と係数の二乗和を結ぶ。

火星の地心位置を二つの円運動の差として書く閉形式は SciSeqInfSuites。星の離散再構成と逆行標本は FluidFullSpeedSimulation。ここは恒等式の判定だけを置き、アニメーションは書かない。

結果を見て基準は動かさない。256 標本の星で、係数の大きい順に円を足す。

## 命題

| id | 主張 |
|---|---|
| EF1 | 一つの項の半径は一定で、偏角の進みは `ω Δt` |
| EF2 | 同じ項は `cos + i sin` に等しい |
| EF3 | 中心差分の速度は `i ω z` に近い |
| EF4 | 星の標本でパーセバルの等式が成り立つ |
| EF5 | 円は調和 1 つで二乗平均平方根誤差（RMS）が消える |
| EF6 | `exp(3 i θ) + 0.4 exp(-5 i θ)` は調和 2 つで戻る |
| EF7 | 星の二乗平均平方根誤差（RMS）は円 2、8、32 の順に減る |
| EF8 | 円 32 個の星の二乗平均平方根誤差（RMS）は 0.002 未満 |
| EF9 | 整数比の二つの円は共通周期のあと元の位置に戻る |
| EF10 | 標本が 8 未満なら拒否する |

## 再現

```sh
python3 -S research/epicycle-fourier/epicycle_fourier_math.py --check
```

終了コード 0 は事前登録の命題がすべて通ったこと、1 はどれかが外れたこと。

### 実提供元の照合（任意）

統合時の FFSS と SSIS のチェックアウトを明示して、模型の地球年あたりの角速度を照合する。衝と合の符号、および180・360・720標本で二次精度の収束を検査する。暦の予測ではない。

```sh
AOI_EPICYCLE_REAL=1 AOI_EPICYCLE_FFSS_ROOT="$FFSS" AOI_EPICYCLE_SSIS_ROOT="$SSIS" PYTHONPATH="$FFSS:$SSIS" python3 -m unittest discover -s tests -p test_epicycle_fourier.py
```

`$FFSS` と `$SSIS` は実際の提供元チェックアウトの絶対パス。検証した版は [FFSS #266](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/commit/415b7dd5276c3dca6380260ee2bd383a868db2c0) と [SSIS #353](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9c9a61fff6996e577ee17c230ee471fc9c3e98fa)。
