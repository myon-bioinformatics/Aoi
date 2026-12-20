# フレネル積分とオイラー螺旋の数学命題（事前登録）

X [@matheorems](https://x.com/matheorems/status/2134241447981527490) の動画から取り出した**数学的恒等式**を、物理エンジンや離散シミュレーションの前に命題として固定する。

画面の印刷:

\[
C(t)+iS(t)=\int_0^t\exp\bigl(i\pi u^2/2\bigr)\,du\to\frac{1+i}{2},
\qquad
\kappa=\pi t,
\qquad
I=\tfrac12\lvert\text{chord}\rvert^2.
\]

螺旋の眼は \(\pm(1+i)/2\)。明るさの最初の山は \(1.37\)。のちのコマは弧長 \(s\) で \(\kappa=\pi s\) と書き、

\[
\int_0^\infty\sin(x^2)\,dx=\sqrt{\pi/8}\approx 0.6267
\]

も印刷する。

キャプションは「影の縁のすぐ先の光は開いた光より 37 percent brighter」と書く。画面の山のラベルは \(1.37\)。\(1.37\) は開いた光 \(1\) に対する相対強度であり、キャプションの \(37\%\) と同じ重ね合わせ主張として扱う。\(37\) という整数は画面に無い。

下の眼 \(-(1+i)/2\) からの弦で、\(t=0\)（幾何学的な影の縁）では \(I=1/4\)。\(t\to\infty\) では \(I\to 1\)。最初の山が \(1.37\) 付近であることは有界求積で判定する。

既存の [`research/euler-formula`](../euler-formula/README.md) は \(e^{i\theta}\) の単位円であり、この螺旋ではない。[`research/integral-types`](../integral-types/README.md) と [`research/gamma-function`](../gamma-function/README.md) は別の積分。書き換えない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| フレネル積分・オイラー螺旋・印刷強度の判定 | **Aoi** `research/fresnel-spiral/` | このパッケージ（stdlib 複素 Simpson `--check`） |
| \(e^{i\theta}\) | Aoi [`research/euler-formula`](../euler-formula/README.md) | **書き換えない** |
| 積分恒等式 I1–I6 | Aoi [`research/integral-types`](../integral-types/README.md) | **書き換えない** |
| Gamma 積分 | Aoi [`research/gamma-function`](../gamma-function/README.md) | **書き換えない** |
| 界面反射の Fresnel / Brewster | SSIS [`brewster_fresnel_optics`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/6c779478ede2e193354f17b6e0252b6fe9f60f27/ssislib/exam_science_catalog.py) @ [`6c779478`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/6c779478ede2e193354f17b6e0252b6fe9f60f27) | 界面の反射率。螺旋積分ではない |
| 実数値の Simpson | SSIS [`calculus.integrate_simpson`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/6c779478ede2e193354f17b6e0252b6fe9f60f27/ssislib/calculus.py) @ [`6c779478`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/6c779478ede2e193354f17b6e0252b6fe9f60f27) | `_finite` は実数専用。複素被積分はここへ載せない |
| 直線縁回折の閉形式 API | 調査した兄弟リポジトリに無し | SSIS `6c779478`、PythDRagoras `c3d7c879`、FFSS `ac35a4b3` を検索。未実装。`--ssis` は置かない |

- ここ（Aoi research）は命題の事前登録と、有界な stdlib 求積による判定だけ
- 第三者依存は足さない。結果を見て基準を動かさない。アニメーション再生は書かない

求積は \([0,\lvert t\rvert]\) の合成 Simpson。格子は \(\lvert t\rvert\) の振動数に合わせて偶数歩。\(\int_0^\infty\sin(x^2)\,dx\) は \(x=u\sqrt{\pi/2}\) で正規化フレネル \(S\) に直し、有限区間の求積と漸近剰余でも見る。

## 命題

| id | 主張 |
|---|---|
| FS1 | \(C(t)+iS(t)=\int_0^t\exp(i\pi u^2/2)\,du\)。\(C(0)=S(0)=0\)。奇関数 |
| FS2 | \(t\to\infty\) で \((1+i)/2\)。\(t\to-\infty\) で下の眼 \(-(1+i)/2\) |
| FS3 | \(\lvert dz/dt\rvert=1\) なので弧長 \(s=\lvert t\rvert\)。\(\kappa=\pi t=\pi s\) |
| FS4 | \(I=\tfrac12\lvert\text{chord}\rvert^2\)。縁で \(1/4\)、開いた光で \(1\) |
| FS5 | 最初の山は \(1.37\) 付近。キャプションの \(37\%\) は同じ重ね合わせ |
| FS6 | \(\int_0^\infty\sin(x^2)\,dx=\sqrt{\pi/8}\approx 0.6267\) |

## 再現

```sh
python3 -S research/fresnel-spiral/fresnel_spiral_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
