# 物理の根の恒等式、第四群（事前登録）

SciSeqInfSuites に載った七つの物理閉形式について、**数学の恒等式**を命題として固定する。測定実験ではない。

Aoi は恒等式と stdlib `--check` の所有者。閉形式の所有者は SSIS。局所関数は同じ恒等式を stdlib 判定のために計算する。`--ssis` は兄弟の値との交差検証であり、SSIS の公開 API を Aoi の閉形式として出さない。機能ヘッド `f133e4ec` は引用しない。

定数（SSIS と同じ SI 値）:

- \(G = 6.67430\times 10^{-11}\,\mathrm{m^3\,kg^{-1}\,s^{-2}}\)
- \(Ry = 13.605693122994\,\mathrm{eV}\)、\(e = 1.602176634\times 10^{-19}\,\mathrm{C}\)
- \(m_e = 9.1093837015\times 10^{-31}\,\mathrm{kg}\)
- \(h = 6.62607015\times 10^{-34}\,\mathrm{J\,s}\)、\(c = 299792458\,\mathrm{m/s}\)
- \(\varepsilon_0 = 8.8541878128\times 10^{-12}\,\mathrm{F/m}\)
- \(\sigma = 5.670374419\times 10^{-8}\,\mathrm{W\,m^{-2}\,K^{-4}}\)、ヴィーン \(b = 2.897771955\times 10^{-3}\,\mathrm{m\,K}\)
- 標準重力 \(g = 9.80665\,\mathrm{m/s^2}\)（小角振り子）

第一〜三群は [`research/physics-root-identities`](../physics-root-identities/README.md)、[`physics-root-identities-2`](../physics-root-identities-2/README.md)、[`physics-root-identities-3`](../physics-root-identities-3/README.md) のまま。

閉形式の所有者は SSIS（[PR #325](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/325) merge）@ [`d371fc5a`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/d371fc5ae5229922124267ee5baefc3548a5e785)。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 七つの物理の根の恒等式と stdlib `--check` | **Aoi** `research/physics-root-identities-4/` | このパッケージ |
| 円軌道・脱出速度 | SSIS [`orbital_speed_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/d371fc5ae5229922124267ee5baefc3548a5e785/ssislib/orbital_speed_reference.py) @ [`d371fc5a`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/d371fc5ae5229922124267ee5baefc3548a5e785) | ケプラー束縛は別 |
| ボール水素準位・遷移 | SSIS [`bohr_hydrogen_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/d371fc5ae5229922124267ee5baefc3548a5e785/ssislib/bohr_hydrogen_reference.py) @ [`d371fc5a`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/d371fc5ae5229922124267ee5baefc3548a5e785) | 光子 \(E=hf\) は第三群 |
| コンプトン散乱 | SSIS [`compton_scattering_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/d371fc5ae5229922124267ee5baefc3548a5e785/ssislib/compton_scattering_reference.py) @ [`d371fc5a`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/d371fc5ae5229922124267ee5baefc3548a5e785) | Klein–Gordon は別 |
| 薄レンズ像 | SSIS [`thin_lens_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/d371fc5ae5229922124267ee5baefc3548a5e785/ssislib/thin_lens_reference.py) @ [`d371fc5a`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/d371fc5ae5229922124267ee5baefc3548a5e785) | レンズメーカーは第二群 |
| 一様帯電球 | SSIS [`charged_sphere_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/d371fc5ae5229922124267ee5baefc3548a5e785/ssislib/charged_sphere_reference.py) @ [`d371fc5a`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/d371fc5ae5229922124267ee5baefc3548a5e785) | 点電荷は第一群 |
| 黒体放射 | SSIS [`blackbody_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/d371fc5ae5229922124267ee5baefc3548a5e785/ssislib/blackbody_reference.py) @ [`d371fc5a`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/d371fc5ae5229922124267ee5baefc3548a5e785) | 線形冷却は別 |
| 小角振り子周期 | SSIS [`nonlinear_pendulum_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/d371fc5ae5229922124267ee5baefc3548a5e785/ssislib/nonlinear_pendulum_reference.py) @ [`d371fc5a`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/d371fc5ae5229922124267ee5baefc3548a5e785) | 大振幅 AGM 周期は SSIS 内の別 API |
| 第一〜三群 | Aoi [`physics-root-identities{,-2,-3}`](../physics-root-identities/README.md) | **書き換えない** |
| 離散 still / アニメーション | 置かない | FFSS は触らない |

- ここ（Aoi research）は命題の事前登録と、stdlib `--check` + 任意の SSIS 交差検証
- `--ssis` で七つの `ssislib/*_reference.py` が揃っているときだけ PR4X1–PR4X7 を判定する
- 兄弟モジュールは静的な `import ssislib.*_reference` で読む（アルファベット順）
- 第三者依存は足さない

## 命題

| id | 主張 |
|---|---|
| PR4I1 | 円軌道速度と脱出速度の \(\sqrt{2}\) 比、\(G\) |
| PR4I2 | \(E_n=-Ry/n^2\)、遷移と波長 |
| PR4I3 | コンプトン波長と散乱角でのずれ |
| PR4I4 | 薄レンズ式と \(a=0.3\,\mathrm{m}, f=0.1\,\mathrm{m}\) |
| PR4I5 | 帯電球の内側・外側、外側は点電荷一致 |
| PR4I6 | ステファン・ヴィーン・プランク、\(T=T_\mathrm{env}\) で純電力 0 W |
| PR4I7 | \(T=2\pi\sqrt{L/g}\) |

`--ssis` で SSIS があるときだけ PR4X1–PR4X7 交差検証。

## 再現

```sh
python3 -S research/physics_root_identities_4_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `d371fc5ae5229922124267ee5baefc3548a5e785` (PR #325 merge):

```sh
python3 -S research/physics_root_identities_4_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（PR4I6 の純電力 0 に W）。値・命題・判定の基準は変えていない。
