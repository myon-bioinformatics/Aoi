# 黄金螺旋の自己相似の数学命題（事前登録）

依頼は黄金回転についての議論から来た。測定実験ではない。JoJo の「黄金の回転」は動機にすぎず、フィクションを測定として扱わない。

登録する数学:

\[
\varphi=\frac{1+\sqrt{5}}{2}\approx 1.6180339887,
\qquad
r(\theta)=a\exp(k\theta),
\qquad
k=\frac{\ln\varphi}{\pi/2}=\frac{2\ln\varphi}{\pi}.
\]

黄金螺旋では半径が四分の一回転ごとに \(\varphi\) 倍になる。その \(k\) では \(r(\theta+\pi/2)=\varphi\,r(\theta)\) なので、半径を \(\varphi\) 倍することは \(\pi/2\) 回転と同じ形である。

この曲線は既存の [`research/fresnel-spiral`](../fresnel-spiral/README.md) にあるオイラー螺旋（\(\kappa=\pi t\)）ではない。フレネル側は書き換えない。GS5 は FS3 の曲率判定を再利用し、対数螺旋の \(\kappa=1/(r\sqrt{1+k^2})\) と区別する。

閉形式の所有者は SSIS [`golden_spiral_geometry_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/150f9a99b869350e08ce93e37301a242d812e8d4/ssislib/golden_spiral_geometry_reference.py) @ [`150f9a99`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/150f9a99b869350e08ce93e37301a242d812e8d4)（[PR #320](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/320) merge）。Aoi は命題と stdlib `--check` の所有者のまま。`--ssis` はその閉形式との交差検証であり、Aoi の恒等式判定を置き換えない。機能ヘッド `d10db7f4` は引用しない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 黄金比・対数螺旋・四分の一回転の \(\varphi\) 倍・自己相似の判定 | **Aoi** `research/golden-spiral/` | このパッケージ（stdlib 微分 `--check`） |
| オイラー螺旋 \(\kappa=\pi t\) | Aoi [`research/fresnel-spiral`](../fresnel-spiral/README.md) FS3 | **書き換えない**。GS5 が FS3 を再利用する |
| \(e^{i\theta}\) の単位円 | Aoi [`research/euler-formula`](../euler-formula/README.md) | 対数螺旋ではない |
| 黄金螺旋の閉形式 | SSIS [`golden_spiral_geometry_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/150f9a99b869350e08ce93e37301a242d812e8d4/ssislib/golden_spiral_geometry_reference.py) @ [`150f9a99`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/150f9a99b869350e08ce93e37301a242d812e8d4) | 任意の `--ssis`。直交座標は `math_primitives.from_polar` |
| 離散 still / アニメーション | 置かない | FFSS は触らない。再生は書かない |

- ここ（Aoi research）は命題の事前登録と、有界な stdlib 微分による判定 + 任意の SSIS 交差検証
- `--ssis` で `ssislib/golden_spiral_geometry_reference.py` があるときだけ GSX1–GSX5 を判定する。モジュールが無ければスキップして局所命題のみ判定する
- 第三者依存は足さない。結果を見て基準を動かさない。アニメーション再生は書かない

## 命題

| id | 主張 |
|---|---|
| GS1 | \(\varphi=(1+\sqrt{5})/2\approx 1.6180339887\)。\(\varphi^2=\varphi+1\) |
| GS2 | 対数螺旋 \(r(\theta)=a\exp(k\theta)\)。\(r'=k r\) |
| GS3 | 半径は四分の一回転ごとに \(\varphi\) 倍。\(k=\ln\varphi/(\pi/2)=2\ln\varphi/\pi\) |
| GS4 | 半径を \(\varphi\) 倍することは \(\pi/2\) 回転と同じ形。\(r(\theta+\pi/2)=\varphi\,r(\theta)\) |
| GS5 | オイラー螺旋 \(\kappa=\pi t\) ではない。対数螺旋の \(\kappa=1/(r\sqrt{1+k^2})\) |

`--ssis` で SSIS があるときだけ GSX1–GSX5 交差検証（\(\varphi\)、成長率、半径、四分の一回転倍率、幾何ラベル）。

## 再現

```sh
python3 -S research/golden-spiral/golden_spiral_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `150f9a99b869350e08ce93e37301a242d812e8d4` (PR #320 merge):

```sh
python3 -S research/golden-spiral/golden_spiral_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
