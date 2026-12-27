# AFIR の微積分命題（事前登録）

X [@gijutsu_himitsu](https://x.com/gijutsu_himitsu/status/2134487437699396013) の動画から取り出した**人工バイアスが模型ポテンシャルを傾ける微積分**を命題として固定する。画面に式は印刷されていない。DFT の再現は主張しない。

画面の印刷:

- 人工の力で押しつける。地形を傾けるのと同じ
- 山が消えて下り坂に（※反復の順に早送り）
- 向きを変えて \(96\) 回
- 水1個：炭酸になった試行 \(0/96\)。峠の高さ \(2.1\,\mathrm{eV}\)
- 水2個：\(67/96\)。峠の高さ \(1.2\,\mathrm{eV}\)
- 水素のリレー
- だれも指示していない道
- 力を外して道と峠を求め直す
- もう1個の水が峠を下げる

キャプションは AFIR 法、行き先を決めずに反応の道を探す、分子どうしを人工の力で押しつけてエネルギーの山を越えさせる、と書く。動画本文に NEB との対比はキャプション側。

文書化した模型は \(V(x)=(x^2-1)^2\)。線形バイアス \(F(x;\alpha)=V(x)-\alpha x\) は地形を傾ける。\(\nabla F=\nabla V-\alpha\)。線形なので \(F''=V''\)。\(\alpha>8/(3\sqrt{3})\) では \(F\) の峠が消え、下りになる。力を外すと \(V\) の臨界点 \(\{-1,0,1\}\) が戻る。押しつけた道は \(V\) の真の停留路ではない。

印刷 \(0/96\)、\(67/96\)、\(2.1\,\mathrm{eV}\)、\(1.2\,\mathrm{eV}\) は表示値として記録する。模型の高さ \(1\) とは別物。

1 次元線形バイアス模型の閉形式は SSIS [`afir_linear_bias_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/1052e927e05673267926009ef0f9a5c4d8c62f3a/ssislib/afir_linear_bias_reference.py) @ [`1052e927`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/1052e927e05673267926009ef0f9a5c4d8c62f3a)（[PR #318](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/318) merge）。SSIS は \(F=E+\alpha x\) で \(+1\) から \(-1\) へ歩く。Aoi の \(F=V-\alpha x\) とは偶関数の井戸で \(x\to -x\) により同じ模型。Aoi は命題と stdlib `--check` の所有者のまま。DFT 再現ではない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 人工バイアスが模型ポテンシャルを傾ける微積分 | **Aoi** `research/afir/` | このパッケージ（stdlib 微分 `--check`） |
| 表示値 \(0/96\)、\(67/96\)、\(2.1\,\mathrm{eV}\)、\(1.2\,\mathrm{eV}\) | 動画の印刷 | DFT 再現ではない |
| 1 次元線形バイアス模型 | SSIS [`afir_linear_bias_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/1052e927e05673267926009ef0f9a5c4d8c62f3a/ssislib/afir_linear_bias_reference.py) @ [`1052e927`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/1052e927e05673267926009ef0f9a5c4d8c62f3a) | 任意の `--ssis`。動画 DFT ではない |
| 勾配・ヘッセ | Aoi [`research/jacobian-hessian`](../jacobian-hessian/README.md)、[`research/vector-derivatives`](../vector-derivatives/README.md) | 一般のヤコビ・発散は **複製しない**。ここは 1 次元模型 |
| 離散の分子動力学 | ここでは触らない | FFSS も編集しない |

- ここ（Aoi research）は命題の事前登録と、stdlib による判定 + 任意の SSIS 交差検証
- `--ssis` で `ssislib/afir_linear_bias_reference.py` があるときだけ AFX1–AFX3 を判定する。モジュールが無ければスキップして局所命題のみ判定する
- 結果を見て基準を動かさない。アニメーション再生は書かない

## 命題

| id | 主張 |
|---|---|
| AF1 | \(F=V-\alpha x\)。\(\nabla F=\nabla V-\alpha\)。人工の力は地形を傾ける |
| AF2 | 線形バイアスでは \(F''=V''\)。曲率は変わらない |
| AF3 | 模型 \(V=(x^2-1)^2\) で、十分な \(\alpha\) は \(F\) の山を消して下りにする |
| AF4 | 力を外すと \(V\) の道と峠を求め直す。押しつけた道は真の停留路ではない |
| AF5 | 表示値 \(0/96\)、\(2.1\,\mathrm{eV}\)、\(67/96\)、\(1.2\,\mathrm{eV}\)。水素のリレー。DFT 再現ではない |

`--ssis` で SSIS があるときだけ AFX1–AFX3 交差検証（模型エネルギー、線形バイアス、表示値）。

## 再現

```sh
python3 -S research/afir_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `1052e927e05673267926009ef0f9a5c4d8c62f3a` (PR #318 merge):

```sh
python3 -S research/afir_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（表示値 2.1 に eV）。値・命題・判定の基準は変えていない。
