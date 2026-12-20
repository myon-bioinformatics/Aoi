# ヤコビ行列とヘッセ行列の数学命題（事前登録）

二つの投稿が同じ一次・二次微分の数学を述べるので、ここへ一度だけ登録する。

- [A](https://x.com/codek_tv/status/2134125322476077114) が再投稿した [Jacobian vs Hessian](https://x.com/mathemetica/status/2132065314087326108)
- [B](https://x.com/matheorems/status/2134314486756728968) “The Hessian is just the Jacobian of the gradient.”

動画 A は代数曲面の名前を出していない。模型写像や模型スカラーを動画 A の曲面として書かない。

## 取り出した数学

\(F:\mathbb{R}^n\to\mathbb{R}^m\) のヤコビ行列は一次偏微分。小さな胞は平行四辺形へ写り、\(\lvert\det J\rvert\) が局所面積倍率。スカラー \(f\) のヘッセ行列は二次偏微分。固有値が曲率で、両方正なら碗、両方負なら帽子、異符号なら鞍。\(f\in C^2\) なら \(H_f=J_{\nabla f}\)。

動画 A の読めるコマ:

- \(J=\begin{pmatrix}1.00&-0.34\\0.74&1.00\end{pmatrix}\)。印刷された成分の行列式は \(1.2516\)。画面の \(\det J\) は \(1.25\)、有限胞比 \(A'/A\) は \(1.23\)。点の行列式が局所面積倍率、というのが命題。描画された有限比が \(\det J\) と厳密に等しいとは言わない。
- \(H=\begin{pmatrix}2.37&-1.17\\-1.17&-0.62\end{pmatrix}\)、\(\lambda\approx -1.03\) と \(2.78\)、鞍。

動画 B の碗（自分で微分して登録）:

\[
f(x,y)=\frac{x^4}{24}+x^2-2xy+\frac52 y^2,
\quad
\nabla f=\Bigl(\frac{x^3}{6}+2x-2y,\,-2x+5y\Bigr),
\quad
H_f=\begin{pmatrix}x^2/2+2&-2\\-2&5\end{pmatrix}.
\]

勾配は上り方向で等高線に直交する。\(\nabla f\) のヤコビが小さな円を楕円へ曲げる。臨界点は \((0,0)\) のみ。そこでのヘッセ \(\begin{pmatrix}2&-2\\-2&5\end{pmatrix}\) は正定値なので極小。非対角は \(-2\)、\(H_{yy}=5\) のまま、\(H_{xx}\) だけが変わる（画面の \(2.06\) と \(4.00\) は \(H_{xx}=x^2/2+2\) と整合）。

直線 \(x=0\) では \(x^4\) 項が消え、ニュートン更新 \(x\leftarrow x-H_f^{-1}\nabla f\) は 1 歩で原点へ着く。字幕の「3 steps」は開始点が特定されていない主張であり、事前登録の真ではない。模型開始点 \((2,1)\)（動画から読んだ座標ではない）では

| 歩 | \(x\) | \(y\) |
|---|---|---|
| 0 | \(2\) | \(1\) |
| 1 | \(5/6\) | \(1/3\) |
| 2 | \(0.1246758428086973\) | \(0.04987033712347888\) |
| 3 | \(0.0005348607322761822\) | \(0.0002139442929104604\) |

3 歩後は原点近傍だが、原点そのものではない。勾配降下 \(x\leftarrow x-\alpha\nabla f\) との比較用に [PythDRagoras `minimize_gradient`](https://github.com/myon-bioinformatics/PythDRagoras/blob/541bd55bbf160a6eebe127fa660f1cfd44448d32/pythlib/gradient_optimization.py) はあるが、それは Armijo 付き最急降下であり、ニュートン法でもヘッセ固有値ソルバでもない。ここでは呼ばない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| Jacobian / Hessian / eigenvalue classification / this bowl | **Aoi** `research/jacobian-hessian/` | This package (stdlib checker) |
| Grad / div / curl / Laplacian identities V1–V5 | Aoi [`research/vector-derivatives`](../vector-derivatives/README.md) | **Not duplicated** |
| Multivariable partials / Clairaut | Aoi [`research/calculus-topics`](../calculus-topics/README.md) | T7 remains there |
| \(2\times2\) inverse / det / eigenvalues as ML identities | Aoi [`research/linear-algebra-ml`](../linear-algebra-ml/README.md) | Checker helpers, not a library API; local 2×2 arithmetic lives here |
| Armijo gradient descent | PythDRagoras `minimize_gradient` @ [`541bd55b`](https://github.com/myon-bioinformatics/PythDRagoras/commit/541bd55bbf160a6eebe127fa660f1cfd44448d32) | Not Newton; not reused |
| Physics closed forms | SciSeqInfSuites | Not this package |

- ここ（Aoi research）は命題の事前登録と、stdlib による判定だけ
- 結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| JH1 | 模型写像のヤコビは一次偏微分 |
| JH2 | 小胞 → 平行四辺形。\(\lvert\det J\rvert\) は局所面積倍率。有限胞は一致しなくてよい |
| JH3 | 印刷 \(J\) の \(\det=1.2516\)。表示 \(1.25\)。有限比 \(1.23\) は近いが同一ではない |
| JH4 | 模型スカラーのヘッセは二次偏微分 |
| JH5 | 固有値符号で碗 / 帽子 / 鞍 |
| JH6 | \(H_f=J_{\nabla f}\) |
| JH7 | 印刷 \(H\) の固有値は約 \(-1.03,\,2.78\)、鞍 |
| JH8 | 碗の勾配公式、上り、等高線直交 |
| JH9 | 臨界点は \((0,0)\) のみ、正定値で極小 |
| JH10 | \(H_{xx}=x^2/2+2\)、非対角 \(-2\)、\(H_{yy}=5\)。印刷 \(2.06,\,4.00\) と整合 |
| JH11 | ヘッセは小さな円を楕円へ写す |
| JH12 | \(x=0\) 上のニュートンは 1 歩で原点 |
| JH13 | 模型開始点 \((2,1)\) のニュートン反復。3 歩後は近傍だが原点ではない |

## 再現

```sh
python3 -S research/jacobian-hessian/jacobian_hessian_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
