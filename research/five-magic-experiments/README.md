# 魔法のように見える五つの実験（事前登録）

X [@RWPhysics](https://x.com/rwphysics/status/2134352289829937424) が引用した [@PhilosophyOfPhy](https://x.com/PhilosophyOfPhy/status/2134144407477932335) の動画から、**印刷された数学的主張だけ**を命題として固定する。

画面の脚注: *Illustrative models · Time scales vary by experiment*（課題文のハイフン表記と同じ模型・時間尺度の断り）。

## 落下する鎖 — 印刷された式

- 落下中: \(F=3Mg\cdot x/L\)
- 静止後: \(F=Mg\)
- 抜き取りコマの秤: 落下中 \(1.59\,\mathrm{Mg}\)、静止後 \(1.00\,\mathrm{Mg}\)

ほかの秤読みは動画に出るが、未検証の一覧としては登録しない。鎖の積分器は書かない。

閉形式 \(3M(y/L)\) の所有者は SSIS [`falling_chain_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/625c6a571906aee7a0db29b49afedb09fdc6d7cf/ssislib/falling_chain_reference.py) @ [`625c6a57`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/625c6a571906aee7a0db29b49afedb09fdc6d7cf)（導入は [PR #220](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/220)、commit [`19306820`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/19306820ea2ce1aac98b2892462768034c728159)）。表示事実と動画の \(x\) をモジュールの \(y\) と同一視する記録は [`illustrative_experiments_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/625c6a571906aee7a0db29b49afedb09fdc6d7cf/ssislib/illustrative_experiments_reference.py) @ [`625c6a57`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/625c6a571906aee7a0db29b49afedb09fdc6d7cf)（[PR #319](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/319) merge）。SSIS は秤の質量を返す。動画の \(F/(Mg)\) はその質量を \(M\) で割った値と一致する。動画の \(x\) と SSIS の \(y\) は、どちらも落下した長さ。Aoi は命題と stdlib `--check` の所有者のまま。`--ssis` は交差検証であり、`--check` を置き換えない。

## 残る四実験 — 数式は無い

動画はキャプションだけを印刷し、波長・成長速度・裂け目の振幅・ゴムの遅れ時間は出さない。既存の AFIR と同じく、表示文だけを登録する。数学命題は無いので、数値模型は作らない。

- 戻る波: *A vertical jolt sends part of the wave back toward its source.*
- 持ち上がる結晶: *As brine evaporates, tiny salt crystals grow underneath and lift the cube.* 表示は NaCl
- 波打つ裂け目: *The tool moves straight ahead. The crack swerves from side to side.*
- 遅れて弾けるゴム: *The rubber shell slowly relaxes, then suddenly springs back.*

SSIS `illustrative_experiments_reference` は同じキャプションを表示事実として記録する。`returning_wave_split_model` と `delayed_snap_bistable_model` はラベル付き模型であり、動画の測定ではない。Aoi はそれらを印刷命題にしない。浅水や弦の既存モジュールも、この動画の印刷主張ではない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 印刷式 \(F=3Mg\cdot x/L\)、\(F=Mg\)、表示 \(1.59\,\mathrm{Mg}\) / \(1.00\,\mathrm{Mg}\)、キャプション | **Aoi** `research/five-magic-experiments/` | このパッケージ。積分器なし |
| 閉形式 \(3M(y/L)\) と静止後の \(M\) | SSIS [`falling_chain_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/625c6a571906aee7a0db29b49afedb09fdc6d7cf/ssislib/falling_chain_reference.py) @ [`625c6a57`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/625c6a571906aee7a0db29b49afedb09fdc6d7cf) | 任意の `--ssis`。再実装しない |
| 表示事実と \(x\equiv y\) | SSIS [`illustrative_experiments_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/625c6a571906aee7a0db29b49afedb09fdc6d7cf/ssislib/illustrative_experiments_reference.py) @ [`625c6a57`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/625c6a571906aee7a0db29b49afedb09fdc6d7cf) | 任意の `--ssis`。ラベル付き波・ snap 模型は測定にしない |
| 戻る波・NaCl・裂け目・ゴム殻 | 動画のキャプション | 数式が無い。発明しない |
| 浅水・弦・Klein–Gordon | SSIS / Aoi の既存パッケージ | この動画の命題ではない |

- `--ssis` で対応モジュールがあるときだけ FMX1–FMX4 を判定する。モジュールが無ければスキップして局所命題のみ判定する
- 結果を見て基準を動かさない。アニメーション再生は書かない

## 命題

| id | 主張 |
|---|---|
| FM1 | 落下中 \(F=3Mg\cdot x/L\)、静止後 \(F=Mg\) |
| FM2 | 抜き取りコマ \(1.59\,\mathrm{Mg}\)（落下中）と \(1.00\,\mathrm{Mg}\)（静止） |
| FM3 | 残る四実験はキャプションのみ。脚注は illustrative models |

`--ssis` で SSIS があるときだけ FMX1–FMX4 交差検証（落下中の \(3M(y/L)\)、静止後の \(M\)、表示事実、動画の力）。

## 再現

```sh
python3 -S research/five_magic_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `625c6a571906aee7a0db29b49afedb09fdc6d7cf` (PR #319 merge):

```sh
python3 -S research/five_magic_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（表示 1.59 と 1.00 に Mg）。値・命題・判定の基準は変えていない。
