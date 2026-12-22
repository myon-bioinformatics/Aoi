# 方形波のフーリエ級数と熱のモード（事前登録）

Rainmaker のフーリエ記念の投稿から取り出した恒等式。動画は方形波を奇数次の回転で足す。キャプションは熱伝導の覚書。

方形波の部分和は `(4/π) Σ sin((2k+1) θ) / (2k+1)`。偶数次は入らない。`θ = π/2` では部分和が 1 に近づく。同じ正弦モードが棒の熱方程式を解き、モード `n` は `exp(-α (n π / L)^2 t)` で減る。モード 2 の指数はモード 1 の 4 倍速い。

| id | 主張 |
|---|---|
| FS1 | 第 1 項の係数は `4/π` |
| FS2 | 偶数次は入らない |
| FS3 | 40 項の `θ = π/2` の部分和は 1 に近い |
| FS4 | 熱モード 2 の指数減衰はモード 1 の 4 倍 |

熱の閉形式は SciSeqInfSuites `ssislib/heat_diffusion_1d_reference.py`。方形波の係数判定はここ。アニメーションは書かない。

```sh
python3 -S research/fourier-square/fourier_square_math.py --check
python3 -S research/fourier-square/fourier_square_math.py --check --ssis /path/to/SciSeqInfSuites
```
