# 球面の面積素の数学命題（事前登録）

X [@mathemetica](https://x.com/mathemetica/status/2133830257669246995) の図から取り出した**球面の面積素**を、物理エンジンの前に命題として固定する。投稿は静止画であり、動画ではない。

画面の印刷:

- 題は Differential Area of a Sphere
- 子午線方向の辺 \(r\,d\theta\)、緯線方向の辺 \(r\sin\theta\,d\phi\)
- \(dA=(r\,d\theta)(r\sin\theta\,d\phi)=r^2\sin\theta\,d\theta\,d\phi\)
- \(\iint_S f(\theta,\phi)\,dA=\int_0^{2\pi}\int_0^\pi f(\theta,\phi)\,r^2\sin\theta\,d\theta\,d\phi\)

検査として \(f=1\) なら面積は \(4\pi r^2\)。図そのものは \(4\pi r^2\) を印刷していない。単位球面の \(4\pi\) は既存の [`research/integral-types`](../integral-types/README.md) I5 が既に持っているので、書き換えずに再利用する。球面座標の勾配・発散は [`research/vector-derivatives`](../vector-derivatives/README.md) にあり、ここへ複製しない。

閉形式の所有者は SSIS [`sphere_surface_element_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/625c6a571906aee7a0db29b49afedb09fdc6d7cf/ssislib/sphere_surface_element_reference.py) @ [`625c6a57`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/625c6a571906aee7a0db29b49afedb09fdc6d7cf)（[PR #319](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/319) merge）。Aoi は命題と stdlib `--check` の所有者のまま。`--ssis` はその閉形式との交差検証であり、Aoi の恒等式判定を置き換えない。`math_primitives.spherical_normal_rate` は回転球の法線角速度であり、この面積素ではない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 球面面積素・印刷積分・ \(f=1\) の \(4\pi r^2\) | **Aoi** `research/sphere-surface-element/` | このパッケージ（stdlib 微分と中点和 `--check`） |
| 単位球面の流束／面積 \(4\pi\) | Aoi [`research/integral-types`](../integral-types/README.md) I5 | **書き換えない**。SE4 が I5 の判定を再利用する |
| 球面座標の \(\nabla,\mathrm{div},\Delta\) | Aoi [`research/vector-derivatives`](../vector-derivatives/README.md) | **複製しない** |
| 球面三角 | Aoi [`research/trig-core`](../trig-core/README.md) G8 | 別恒等式 |
| 面積素・ \(4\pi r^2\) の閉形式 | SSIS [`sphere_surface_element_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/625c6a571906aee7a0db29b49afedb09fdc6d7cf/ssislib/sphere_surface_element_reference.py) @ [`625c6a57`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/625c6a571906aee7a0db29b49afedb09fdc6d7cf) | 任意の `--ssis`。極積分は `calculus.integrate_simpson` |
| 回転球の \(\omega\sin(\mathrm{lat})\) | SSIS `math_primitives.spherical_normal_rate` | 面積素ではない |

- ここ（Aoi research）は命題の事前登録と、有界な stdlib 微積分による判定 + 任意の SSIS 交差検証
- `--ssis` で `ssislib/sphere_surface_element_reference.py` があるときだけ SEX1–SEX3 を判定する。モジュールが無ければスキップして局所命題のみ判定する
- 第三者依存は足さない。結果を見て基準を動かさない。アニメーション再生は書かない

求積は \(\theta\in[0,\pi]\)、\(\phi\in[0,2\pi]\) の中点則。辺の長さは球面パラメータの中心差分。

## 命題

| id | 主張 |
|---|---|
| SE1 | 子午線の辺 \(r\,d\theta\)、緯線の辺 \(r\sin\theta\,d\phi\) |
| SE2 | \(dA=(r\,d\theta)(r\sin\theta\,d\phi)=r^2\sin\theta\,d\theta\,d\phi\) |
| SE3 | \(\iint_S f\,dA=\int_0^{2\pi}\int_0^\pi f\,r^2\sin\theta\,d\theta\,d\phi\) |
| SE4 | \(f=1\) なら面積 \(4\pi r^2\)。単位球面は I5 を再利用 |

`--ssis` で SSIS があるときだけ SEX1–SEX3 交差検証（辺、面積素、球面面積）。

## 再現

```sh
python3 -S research/sphere-surface-element/sphere_surface_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `625c6a571906aee7a0db29b49afedb09fdc6d7cf` (PR #319 merge):

```sh
python3 -S research/sphere-surface-element/sphere_surface_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
