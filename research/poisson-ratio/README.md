# ポアソン比の数学命題（事前登録）

X [@gijutsu_himitsu](https://x.com/gijutsu_himitsu/status/2134481749577249249) の動画から取り出した**比の定義と印刷された数値**を命題として固定する。格子の有限要素も生成模型も実装しない。論文の最適化トラス幾何は作らない。

画面の印刷:

- ポアソン比 \(=\) 横の変化 \(\div\) 縦の変化
- マイナス \(=\) 押すと細くなる
- \(965{,}736\) 個。絵は模式図
- 新しい設計 \(-2.711\)
- 手本の最小 \(-1.897\)
- 実物を作って測った結果はこの論文に出てこない
- 2023年に発表された研究

動画は論文名・DOI・著者を出さない。一致する論文は Zheng, Karapiperis, Kumar, Kochmann, *Nature Communications* **14**, 7563 (2023), DOI [10.1038/s41467-023-42068-x](https://doi.org/10.1038/s41467-023-42068-x)。論文は \(965{,}736\) 個の一意なトラス、逆設計 \(\nu_{21}=-2.711\)、訓練集合の最小 \(\nu_{21,\min}=-1.897\) を書く。

キャプションの「今なら3Dプリンターで計算したものを作って遊べそう」は動画に無い。動画事実として登録しない。動画は製作測定が論文に無い、と印刷する。

印刷式は符号付きひずみの \(\varepsilon_\text{横}/\varepsilon_\text{縦}\) そのままだと、圧縮（縦が負）で広がる普通の材料が負になる。画面の「マイナス＝押すと細くなる」と印刷値 \(-2.711\)、\(-1.897\) は、力学の慣用 \(\nu=-\varepsilon_\text{横}/\varepsilon_\text{縦}\) と整合する。ここでは両方を分けて登録し、格子から \(\nu\) を再計算しない。

閉形式と表示値の記録は SSIS [`poisson_ratio_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/1052e927e05673267926009ef0f9a5c4d8c62f3a/ssislib/poisson_ratio_reference.py) @ [`1052e927`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/1052e927e05673267926009ef0f9a5c4d8c62f3a)（[PR #318](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/318) merge）。Aoi は命題と stdlib `--check` の所有者のまま。SSIS の再入ハニカム模型は論文格子ではない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 印刷定義・印刷値・論文値の判定 | **Aoi** `research/poisson-ratio/` | このパッケージ。格子再計算なし |
| ひずみの慣用 \(\nu=-\varepsilon_\text{横}/\varepsilon_\text{縦}\) と表示値の記録 | SSIS [`poisson_ratio_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/1052e927e05673267926009ef0f9a5c4d8c62f3a/ssislib/poisson_ratio_reference.py) @ [`1052e927`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/1052e927e05673267926009ef0f9a5c4d8c62f3a) | 任意の `--ssis`。論文幾何は作らない |
| 生成模型・VAE・逆設計 | この動画の範囲外 | **実装しない** |
| 6DOF / 弾性の別恒等式 | Aoi [`research/six-dof-rigid-body`](../six-dof-rigid-body/README.md) | **複製しない** |

- ここ（Aoi research）は命題の事前登録と、印刷値の算術判定 + 任意の SSIS 交差検証
- `--ssis` で `ssislib/poisson_ratio_reference.py` があるときだけ PRX1–PRX3 を判定する。モジュールが無ければスキップして局所命題のみ判定する
- 結果を見て基準を動かさない。アニメーション再生は書かない

## 命題

| id | 主張 |
|---|---|
| PR1 | 画面の定義は「横の変化 \(\div\) 縦の変化」。慣用の \(\nu=-\varepsilon_\text{横}/\varepsilon_\text{縦}\) と、マイナス＝押すと細くなる、を分けて見る |
| PR2 | 印刷 \(965{,}736\) は論文の一意トラス数と一致する |
| PR3 | 印刷 \(-2.711\) と \(-1.897\) は論文の \(\nu_{21}\) と \(\nu_{21,\min}\)。改善率は論文の \(42.9\%\) |
| PR4 | 動画は論文を名指さない。製作測定は論文に無い。キャプションの 3D 印刷は動画に無い |

`--ssis` で SSIS があるときだけ PRX1–PRX3 交差検証（定義、論文値、出典フラグ）。再入ハニカムは論文格子として扱わない。

## 再現

```sh
python3 -S research/poisson-ratio/poisson_ratio_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `1052e927e05673267926009ef0f9a5c4d8c62f3a` (PR #318 merge):

```sh
python3 -S research/poisson-ratio/poisson_ratio_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
