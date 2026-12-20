# ファラデー誘導の微積分命題（事前登録）

ファラデー誘導の動画から取り出した**磁束と時間微分の恒等式**を、物理の閉形式の前に命題として固定する。動画 URL は課題文に無く、ここでも捏造しない。

- \(\Phi=BA\cos\theta\)
- 発電機磁束 \(BA\cos(\omega t)\) の時間微分と、ファラデーの法則の負号のあとに出る \(NBA\omega\sin(\omega t)\) は微分恒等式
- 運動磁束 \(BLx\) で \(\mathrm{d}x/\mathrm{d}t=v\) なら \(\mathrm{d}\Phi/\mathrm{d}t=BLv\)
- 磁石が静止なら \(\mathrm{d}\Phi/\mathrm{d}t=0\)

\(\varepsilon=-N\,\mathrm{d}\Phi/\mathrm{d}t\)、\(BLv\) 起電力、ソレノイド \(L\)、発電機起電力の閉形式は SciSeqInfSuites の役割。main `54c300e7282e02adf8fb5c93a94719b7ec34e91d` に発電機・運動棒・静止磁石の誘導モジュールは無いので、`--ssis` 交差検証は置かない。推測した式を Aoi の公開 API にしない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| Flux and \(\mathrm{d}\Phi/\mathrm{d}t\) identities | **Aoi** `research/faraday-induction/` | This package |
| Physics closed forms \(\varepsilon=-N\mathrm{d}\Phi/\mathrm{d}t\), \(BLv\), solenoid \(L\), generator emf | SciSeqInfSuites | Not on main yet for this video; skip cross-check |
| Induced-loop entry braking (different model) | SSIS `induced_loop_entry` in `exam_science_wave_induced_loop_jeans.py` @ [`54c300e7`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/54c300e7282e02adf8fb5c93a94719b7ec34e91d) | **Not duplicated** |
| Grad / curl / flux-as-surface-integral | Aoi [`research/vector-derivatives`](../vector-derivatives/README.md), [`research/integral-types`](../integral-types/README.md) | **Not duplicated** |

- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ
- 結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| FI1 | \(\Phi=BA\cos\theta\) |
| FI2 | \(\mathrm{d}/\mathrm{d}t\,[BA\cos(\omega t)]=-BA\omega\sin(\omega t)\) |
| FI3 | \(-N\,\mathrm{d}\Phi/\mathrm{d}t=NBA\omega\sin(\omega t)\)（微分恒等式） |
| FI4 | \(\Phi=BLx\)、\(\mathrm{d}x/\mathrm{d}t=v\) ⇒ \(\mathrm{d}\Phi/\mathrm{d}t=BLv\) |
| FI5 | 静止磁石では \(\mathrm{d}\Phi/\mathrm{d}t=0\) |

## 再現

```sh
python3 -S research/faraday-induction/faraday_induction_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
