# ジュールとエネルギー地形の恒等式、第五群（事前登録）

SciSeqInfSuites に載ったジュール閉形式について、**数学の恒等式**を命題として固定する。測定実験ではない。

Aoi は恒等式と stdlib `--check` の所有者。閉形式の所有者は SSIS。局所関数は同じ恒等式を stdlib 判定のために計算する。`--ssis` は兄弟の値との交差検証であり、SSIS の公開 API を Aoi の閉形式として出さない。機能ヘッド `c7b2e817` は引用しない。

第一〜四群は [`research/physics-root-identities`](../physics-root-identities/README.md)、[`physics-root-identities-2`](../physics-root-identities-2/README.md)、[`physics-root-identities-3`](../physics-root-identities-3/README.md)、[`physics-root-identities-4`](../physics-root-identities-4/README.md) のまま。

閉形式の所有者は SSIS（[PR #327](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/327) merge）@ [`fb07af89`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/fb07af893dc9c10acc26ef1520672cf3c736e21b)。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| ジュールとエネルギー地形の恒等式と stdlib `--check` | **Aoi** `research/physics-root-identities-5/` | このパッケージ |
| 重力・静電・場・ひずみ・気体・ジュール熱 | SSIS の各 `*_reference` @ [`fb07af89`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/fb07af893dc9c10acc26ef1520672cf3c736e21b) | 既存所有者の拡張 |
| 井戸・振動子・相対論・地形・正準集団・デバイ・イジング | SSIS の新規 `*_reference` @ [`fb07af89`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/fb07af893dc9c10acc26ef1520672cf3c736e21b) | 分子 LJ は `vacuum_model` の kJ/mol |
| 第一〜四群 | Aoi [`physics-root-identities{,-2,-3,-4}`](../physics-root-identities/README.md) | **書き換えない** |
| 離散 still / アニメーション | 置かない | FFSS は触らない |

- `--ssis` で対象の `ssislib/*_reference.py` が揃っているときだけ PR5X1–PR5X12 を判定する
- 兄弟モジュールは静的な `import ssislib.*_reference` で読む（アルファベット順）
- 第三者依存は足さない

## 命題

| id | 主張 |
|---|---|
| PR5I1 | 重力対エネルギーと円軌道エネルギー |
| PR5I2 | 静電対エネルギーと \(qV\) |
| PR5I3 | コイルエネルギーと場のエネルギー密度 |
| PR5I4 | ひずみエネルギーと密度 |
| PR5I5 | 定積・定圧の熱 |
| PR5I6 | ジュール熱 |
| PR5I7 | 無限井戸と調和振動子 |
| PR5I8 | 相対論運動エネルギーのニュートン極限 |
| PR5I9 | レナード・ジョーンズ極小と二重井戸障壁 |
| PR5I10 | 正準確率、二準位、ギブス自由エネルギー |
| PR5I11 | 低温デバイと高温アインシュタイン |
| PR5I12 | イジング自由エネルギーの偶関数性 |

`--ssis` で SSIS があるときだけ PR5X1–PR5X12 交差検証。

## 再現

```sh
python3 -S research/physics-root-identities-5/physics_root_identities_5_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `fb07af893dc9c10acc26ef1520672cf3c736e21b` (PR #327 merge):

```sh
python3 -S research/physics-root-identities-5/physics_root_identities_5_math.py \
  --ssis ../SciSeqInfSuites --check
```

誤差は非ゼロ同士なら相対誤差。両方 0 のときだけ 0。`1e-12` 未満の絶対差では、`1e-21` 級の値を判定しない。正準確率は要素数、非 bool の有限実数、区間 `[0, 1]`、独立期待値との要素比較で判定する。

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
