# ガンマ関数の数学命題（事前登録）

X [@mathemetica](https://x.com/mathemetica/status/2134091357312709026) のガンマ関数図から取り出した**数学的恒等式**を、物理エンジンや離散シミュレーションの前に命題として固定する。

キャプション:

\[
\Gamma(z)=\int_0^\infty t^{z-1}e^{-t}\,dt,\qquad
\Gamma(n+1)=n!,\qquad
\Gamma(\tfrac12)=\sqrt{\pi}.
\]

複素 \(z\) では \(0,-1,-2,\ldots\) を除いて定義され、そこが \(\lvert\Gamma(x+iy)\rvert\) のスパイクになる。図は積分を正の \(n\) について \(\Gamma(n)=\int_0^\infty e^{-x}x^{n-1}\,dx\) と書き、\(t^{z-1}e^{-t}\) の下の面積、階乗の滑らかな延長、鍵の例 \(\Gamma(1/2)=\sqrt{\pi}\) を示す。肖像のラベルは Leonhard Euler。肖像は数学命題ではない。

図の \(\Gamma(n)\)（\(n>0\)）は積分の変数名が違うだけで、キャプションの \(\Gamma(z)\)（\(\mathrm{Re}(z)>0\)）と同じ定義。\(\Gamma(n)=n!\) とは読まない。正整数では \(\Gamma(n)=(n-1)!\)。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| Gamma 命題・積分求積・複素接続の判定 | **Aoi** `research/gamma-function/` | このパッケージ（stdlib `--check`） |
| 正の実数の \(\Gamma(x)\) | Python stdlib `math.gamma` | 再利用。再実装しない |
| 正整数の階乗 | Python stdlib `math.factorial` | 再利用 |
| 積分恒等式 I1–I6 | Aoi [`research/integral-types`](../integral-types/README.md) | **書き換えない** |
| \(e^{i\theta}\) の単位円 | Aoi [`research/euler-formula`](../euler-formula/README.md) | **ここに Gamma を置かない** |
| 実数値の Simpson / 台形 | SSIS [`calculus.integrate_simpson`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/c85112f08787e801503bde4afd5485b506240596/ssislib/calculus.py) @ [`c85112f0`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/c85112f08787e801503bde4afd5485b506240596) | `_finite` は実数専用。複素被積分はここでは載せない |
| Gamma の閉形式 API | 調査した兄弟リポジトリに無し | PythDRagoras `c3d7c879`、SSIS `c85112f0` を検索。未実装 |

- ここ（Aoi research）は命題の事前登録と、有界な stdlib 求積・漸化式による判定だけ
- 第三者依存は足さない。結果を見て基準を動かさない。アニメーション再生は書かない

求積は \(\mathrm{Re}(z)>0\) で \(t=e^u\) に置換し、被積分を \(\exp(z u-e^u)\) にした合成 Simpson（格子 16000）。左半平面は極を除き \(\Gamma(z)=\Gamma(z+1)/z\) で接続する。GM2 の階乗一致は \(\lvert\Gamma(n+1)-n!\rvert/\max(1,n!)\) で見る。

## 命題

| id | 主張 |
|---|---|
| GM1 | \(\mathrm{Re}(z)>0\) で積分定義。図の \(n>0\) の書き方は同じ積分 |
| GM2 | \(\Gamma(1)=1\)。小さな正整数で \(\Gamma(n+1)=n!\) |
| GM3 | \(\Gamma(1/2)=\sqrt{\pi}\) |
| GM4 | 定義される点で \(\Gamma(z+1)=z\Gamma(z)\) |
| GM5 | 非正整数に極。近傍で \(\lvert\Gamma\rvert\) が跳ねる |

## 再現

```sh
python3 -S research/gamma-function/gamma_function_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
