# ベルト発射機の計数・微積分命題（事前登録）

YouTube Short [発射機を繋げて夢の無限連射マシンを作ってみた！](https://www.youtube.com/shorts/iNmowwAD5oY) から取り出した**ベルト周期と有限弾倉の数学**を、物理閉形式や離散スチルの前に命題として固定する。

モータ駆動の発射機列が一定ピッチで横送りされる。字幕は手回し不要。傾斜マガジンと逆勾配トリガがあり、弾は有限。巻き戻しでジャムが見える。題は無限連射だが、マガジンを先に装填する必要があり、矢は増えない。

一定ベルト速度 \(v\)、ピッチ \(p\) なら周期 \(T=p/v\)、発射率 \(r=v/p\)。発射中の発射数は \(N(t)=\min(M,\,1+\lfloor(t-t_0)/T\rfloor)\)、残弾 \(R=M-N\)、空になる時刻は \(t_{\mathrm{empty}}=t_0+(M-1)T\)。発射窓の長さは \((M-1)T\) なので、一定率の積分は \(\int_{t_0}^{t_{\mathrm{empty}}} r\,dt=M-1\)。最初の一発（左端）を足すと \(1+\int r\,dt=M\)。空倉後は \(r_{\mathrm{eff}}=0\) なので無限時間積分は有限であり、有限 \(M\) で「無限」は偽。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| Math proposition / identity checks | **Aoi** `research/belt-launcher/` | This package (always-runnable stdlib) |
| Physics closed forms (belt / magazine / jam) | [SciSeqInfSuites `belt_launcher_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/84971f497ffcc17c95dc4a72c5346911ea6c41f8/ssislib/belt_launcher_reference.py) | Pin `84971f49` ([PR #311](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/311)); optional `--ssis` cross-check. After #311 lands, use the merge SHA if the module is unchanged. |
| Discrete still sims | FluidFullSpeedSimulation | Not here |
| Geared five-bar phase / gear geometry | Aoi `research/geared-five-bar/` | **Not duplicated** |
| Stationary-action path variation | Aoi `research/action-principle/` | **Not duplicated** |
| Catalog L/H identities | Aoi `research/symbolic-syntax/` | **Not duplicated** |

- ここ（Aoi research）は stdlib による計数・求積判定 + 任意の SSIS 交差検証
- ジャムは送り角が閾値を超えるかの**幾何ブール**であり、確率過程ではない。接触シミュレーションは書かない
- 結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| B1 | \(T\cdot r=1\) |
| B2 | 発射時刻は等差数列 \(t_n=t_0+nT\) |
| B3 | 残弾 + 発射数 = 弾倉容量 |
| B4 | 有限弾倉では空倉後に残弾 0・\(N\) 停止（無限連射は偽） |
| B5 | \(\int_{t_0}^{t_{\mathrm{empty}}} r\,dt=M-1\)、\(1+\int r\,dt=M\)（Simpson は定数で厳密一致） |
| B6 | 送り角が閾値超は幾何の真偽ゲート（確率ではない） |
| B7 | 空倉後は率が 0 なので \(\int r_{\mathrm{eff}}\,dt\) は無限時間でも有限 |

`--ssis` で `ssislib/belt_launcher_reference.py` があるときだけ BX1–BX8 交差検証（`shot_period_s` / `rate_of_fire_hz` / `empty_time_s` / `shot_time_s` / `remaining_loaded` / `feed_jam` / `belt_cycle_state`）。モジュールが無ければスキップして局所命題のみ判定する。

## 再現

```sh
python3 -S research/belt-launcher/belt_launcher_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `84971f497ffcc17c95dc4a72c5346911ea6c41f8` (PR #311 head; merge SHA after landing if the module is unchanged):

```sh
python3 -S research/belt-launcher/belt_launcher_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
