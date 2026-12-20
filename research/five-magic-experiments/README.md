# 魔法のように見える五つの実験（事前登録）

X [@RWPhysics](https://x.com/rwphysics/status/2134352289829937424) が引用した [@PhilosophyOfPhy](https://x.com/PhilosophyOfPhy/status/2134144407477932335) の動画から、**印刷された数学的主張だけ**を命題として固定する。

画面の脚注: *Illustrative models · Time scales vary by experiment*（課題文のハイフン表記と同じ模型・時間尺度の断り）。

## 落下する鎖 — 印刷された式

- 落下中: \(F=3Mg\cdot x/L\)
- 静止後: \(F=Mg\)
- 抜き取りコマの秤: 落下中 \(1.59\,\mathrm{Mg}\)、静止後 \(1.00\,\mathrm{Mg}\)

ほかの秤読みは動画に出るが、未検証の一覧としては登録しない。鎖の積分器は書かない。

閉形式 \(3M(y/L)\) の所有者は SSIS [`falling_chain_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/1052e927e05673267926009ef0f9a5c4d8c62f3a/ssislib/falling_chain_reference.py) @ [`1052e927`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/1052e927e05673267926009ef0f9a5c4d8c62f3a)（導入は [PR #220](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/220)、commit [`19306820`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/19306820ea2ce1aac98b2892462768034c728159)）。SSIS は秤の質量を返す。動画の \(F/(Mg)\) はその質量を \(M\) で割った値と一致する。動画の \(x\) と SSIS の \(y\) は、どちらも落下した長さ。Aoi は命題と stdlib `--check` の所有者のまま。`--ssis` は交差検証であり、`--check` を置き換えない。

## 残る四実験 — 数式は無い

動画はキャプションだけを印刷し、波長・成長速度・裂け目の振幅・ゴムの遅れ時間は出さない。既存の AFIR と同じく、表示文だけを登録する。数学命題は無いので、数値模型は作らない。

- 戻る波: *A vertical jolt sends part of the wave back toward its source.*
- 持ち上がる結晶: *As brine evaporates, tiny salt crystals grow underneath and lift the cube.* 表示は NaCl
- 波打つ裂け目: *The tool moves straight ahead. The crack swerves from side to side.*
- 遅れて弾けるゴム: *The rubber shell slowly relaxes, then suddenly springs back.*

現行 SSIS main [`1052e927`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/1052e927e05673267926009ef0f9a5c4d8c62f3a) を検索した。これら四実験の閉形式は無い。浅水や弦の既存モジュールは、この動画の印刷主張ではない。未マージの模型名は可用性の証拠にしない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 印刷式 \(F=3Mg\cdot x/L\)、\(F=Mg\)、表示 \(1.59\) / \(1.00\)、キャプション | **Aoi** `research/five-magic-experiments/` | このパッケージ。積分器なし |
| 閉形式 \(3M(y/L)\) と静止後の \(M\) | SSIS [`falling_chain_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/1052e927e05673267926009ef0f9a5c4d8c62f3a/ssislib/falling_chain_reference.py) @ [`1052e927`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/1052e927e05673267926009ef0f9a5c4d8c62f3a) | 任意の `--ssis`。再実装しない |
| 戻る波・NaCl・裂け目・ゴム殻 | 動画のキャプション | 数式が無い。発明しない |
| 浅水・弦・Klein–Gordon | SSIS / Aoi の既存パッケージ | この動画の命題ではない |

- `--ssis` で `ssislib/falling_chain_reference.py` があるときだけ FMX1–FMX2 を判定する。モジュールが無ければスキップして局所命題のみ判定する
- 結果を見て基準を動かさない。アニメーション再生は書かない

## 命題

| id | 主張 |
|---|---|
| FM1 | 落下中 \(F=3Mg\cdot x/L\)、静止後 \(F=Mg\) |
| FM2 | 抜き取りコマ \(1.59\,\mathrm{Mg}\)（落下中）と \(1.00\,\mathrm{Mg}\)（静止） |
| FM3 | 残る四実験はキャプションのみ。脚注は illustrative models |

`--ssis` で SSIS があるときだけ FMX1–FMX2 交差検証（落下中の \(3M(y/L)\)、静止後の \(M\)）。

## 再現

```sh
python3 -S research/five-magic-experiments/five_magic_math.py --check
```

Sibling SciSeqInfSuites at current main `1052e927e05673267926009ef0f9a5c4d8c62f3a`:

```sh
python3 -S research/five-magic-experiments/five_magic_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
