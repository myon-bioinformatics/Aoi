# リーマン計量の線素（事前登録）

[Riemannian metric tensor](https://x.com/matheorems/status/2135367860570775847) から、**式として検査できる主張だけ**を取る。

動画が印刷する式は `ds² = g_uu du² + 2 g_uv du dv + g_vv dv²`、平坦面 `g_ij = δ_ij` と `ds² = dx² + dy²`、半径 R の球面 `ds² = R² dθ² + R² sin²θ dφ²`。うねる曲面の方程式は印刷されないので、復元しない。

読めたコマの係数と角:

| g_uu | du dv の係数 | g_vv | α |
|---:|---:|---:|---:|
| 1.00 | 0.00 | 1.01 | 89.9° |
| 1.55 | −0.24 | 1.03 | 95.4° |
| 1.15 | 0.29 | 1.14 | 82.7° |

記号の式は `2 g_uv du dv` なので、印刷された du dv の係数の半分が `g_uv`。この読みでは α が計量角と一致する。字幕の「36 percent」は画面に出ない。読めたコマの `g_uu = 1.55` は長さ倍率 `√1.55` であり、36% ではない。

球面の面積要素は [`research/sphere-surface-element`](../sphere-surface-element/README.md) と SSIS の面積閉形式が既に持つ。ここでは計量と、極へ向かう `dφ` の短縮だけを見る。

## 命題

| id | 主張 |
|---|---|
| R1 | 平坦面では `ds² = dx² + dy²` |
| R2 | 計量の二次形式 |
| R3 | 球面の線素と、`dφ` 歩幅の `sin θ` 短縮 |
| R4 | 印刷 α は印刷係数の計量角 |
| R5 | 字幕 36% は印刷でも `√1.55` でもない |
| R6 | 平坦計量の座標円は円のまま |

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 計量テンソルの線素 | **Aoi** `research/riemannian-metric/` | この判定器 |
| 球面の面積要素 | Aoi sphere-surface-element、面積の閉形式は SSIS | 複製しない |
| 曲面の離散シミュレーション | FluidFullSpeedSimulation | 曲面の式が無いので、ここでは始めない |

## 再現

```sh
python3 -S research/riemannian-metric/riemannian_metric_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
