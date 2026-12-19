# 糸が張った瞬間の二球（事前登録）

YouTube Short [糸がピンと張った瞬間、2つの球はどう動く？【2016年・東大物理】](https://www.youtube.com/shorts/RuNayGfQ698) から取り出した**衝撃前後の代数と微積分**を、物理閉形式や離散スチルの前に命題として固定する。

質量 \(m\) と \(3m\) の二球が糸でつながる。糸が張る直前、速度は \(v_1\) と \(0\)（上向き正）。張力の力積は内力なので運動量は保存し、問題の仮定で力学的エネルギーも保存する。

\[
v_1 = u_1 + 3 u_2, \qquad v_1^2 = u_1^2 + 3 u_2^2.
\]

重心速度 \(V=v_1/4\) は変わらない。連立の根は衝撃前 \((v_1,0)\) と衝撃後 \(u_1=-v_1/2\), \(u_2=v_1/2\)。糸方向の相対速度は反転し、反発係数 \(e=1\) の弾性衝突と同じ一次写像になる（コメントの模式化）。衝撃後は相対速度の符号が変わるので、分離距離は減り、糸はたるむ。

ユーザコメント: 模式的に反発係数 1 の弾性衝突として扱ってよい。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| Math proposition / identity checks | **Aoi** `research/taut-string/` | This package (always-runnable stdlib) |
| Physics closed forms (taut-string impulse) | [SciSeqInfSuites `taut_string_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fe098bd4845e419a2ccf3f1e601d03ff82522d22/ssislib/taut_string_reference.py) | Pin `fe098bd4` ([PR #312](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/312)); optional `--ssis` cross-check. After #312 lands, use the merge SHA if the module is unchanged. |
| Discrete still sims | FluidFullSpeedSimulation | Not here |
| Belt-launcher counting / rate integral | Aoi `research/belt-launcher/` | **Not duplicated** |
| Geared five-bar phase / gear geometry | Aoi `research/geared-five-bar/` | **Not duplicated** |
| Catalog L/H identities | Aoi `research/symbolic-syntax/` | **Not duplicated** |

- ここ（Aoi research）は stdlib による保存則・相対速度・たるみ判定 + 任意の SSIS 交差検証
- 一般の球衝突プリミティブは SSIS `collision_primitives` にある。糸の閉形式は `center_of_mass_velocity` / `taut_impulse_elastic` / `taut_impulse_via_collision` / `string_slacks_after` を `--ssis` のときだけ読む
- 結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| T1 | 運動量保存 \(v_1=u_1+3u_2\) |
| T2 | エネルギー保存 \(v_1^2=u_1^2+3u_2^2\) |
| T3 | 重心速度 \(V=v_1/4\) は不変。\(V=\mathrm{d}y_G/\mathrm{d}t\) |
| T4 | 解 \(u_1=-v_1/2\), \(u_2=v_1/2\)。他根は衝撃前 |
| T5 | 相対速度が反転し \(e=1\) |
| T6 | 衝撃後に相対速度の符号が変わり糸がたるむ |
| T7 | 力積は等大逆向き \(J_1+J_2=0\) |

`--ssis` で `ssislib/taut_string_reference.py` があるときだけ TX1–TX11 交差検証（`taut_impulse_elastic` / `taut_impulse_via_collision` / `center_of_mass_velocity` / `string_slacks_after`）。モジュールが無ければスキップして局所命題のみ判定する。

## 再現

```sh
python3 -S research/taut-string/taut_string_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `fe098bd4845e419a2ccf3f1e601d03ff82522d22` (PR #312 head; merge SHA after landing if the module is unchanged):

```sh
python3 -S research/taut-string/taut_string_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
