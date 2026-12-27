# 開票で赤がリードし続ける確率（事前登録）

YouTube Short [赤が最初から最後までリードする確率は？](https://youtube.com/shorts/y_1YYhqWSi8) から取り出した**開票の組合せ**を、物理閉形式や離散シミュレーションの前に命題として固定する。動画は再生しない。

赤が 51 票、青が 49 票。100 票を無作為な順で開票する。最初の一票から最後まで、一度も同点にならずに赤がリードし続ける確率を数える。最初が赤である確率は `51/100`。青が先ならリードは負から始まり、終わりは `+2` 票なので途中で同点になる。赤始まりで後から同点になる並びは、最初の同点までの赤と青を入れ替えると青始まりの並びに一対一で対応する。したがって常時リードの確率は `(51-49)/100 = 1/50` で、動画の 2% と一致する。

- ここ（Aoi research）は命題の事前登録と stdlib 判定だけ
- 吸収壁のブラウン生存確率と初到達密度の閉形式は SciSeqInfSuites [`lattice_brownian_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/11d1bfa151f3b537014eebed0308ca2bf95d41f1/ssislib/lattice_brownian_reference.py) @ [`11d1bfa1`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/11d1bfa151f3b537014eebed0308ca2bf95d41f1)
- 票を戻さずに数える離散受入と静止投影は FluidFullSpeedSimulation
- 既存の格子回帰 `research/random-walk-recurrence/` は複製しない
- アニメーション再生は書かない

結果を見て基準を動かさない。

## 命題

| id | 主張 |
|---|---|
| BL1 | 最初の一票が赤である確率は `51/100` |
| BL2 | 51 対 49 の常時リード確率は `1/50` |
| BL3 | その値は最初が赤の確率から青始まりの確率を引いた値と一致する |
| BL4 | 小さい赤青では全列挙の割合が `(赤-青)/(赤+青)` と一致する |
| BL5 | 青始まりの順序数は、赤始まりのあと同点になる順序数と一致する |
| BL6 | 赤が青より多いとき、青始まりで同点にならない並びは無い |
| BL7 | 最終リードは常に `赤-青` |
| BL8 | 赤が青より 1 票多いとき、確率は `1/(2 青 + 1)` |
| BL9 | 赤が青以下なら常時リード確率は 0 |
| BL10 | 最初の同点までの入れ替えは対合で、青始まりの並びを返す |
| BL11 | `C(100, 51)` は `98913082887808032681188722800` |
| BL12 | 正でない票数は拒否する |

`--ssis` で障壁の閉形式があるときだけ BX1–BX8 交差検証（生存と到達の和、時刻 0 の生存、初到達密度の符号、生存確率の微分、初到達密度の積分、1 次元の対応拡散係数、反射密度）。閉形式が無ければ局所命題だけを判定する。

## 再現

```sh
python3 -S research/ballot_lead_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `11d1bfa151f3b537014eebed0308ca2bf95d41f1`:

```sh
python3 -S research/ballot_lead_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| Ballot identities and reflection count | **Aoi** `research/ballot-lead/` | This package |
| Lattice recurrence identities | Aoi `research/random-walk-recurrence/` | Not duplicated |
| Brownian MSD, return asymptotic, barrier reflection | SciSeqInfSuites `ssislib/lattice_brownian_reference.py` @ `11d1bfa1` | Optional `--ssis` |
| Discrete vote shuffle and stills | FluidFullSpeedSimulation `fluidlib/ballot_lead_sim.py` @ `1ba9d4bf` | Not here |

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（リードの差 `+2` と 1 に票）。値・命題・判定の基準は変えていない。
