# 円柱座標の体積要素と線素（事前登録）

[The geometry of cylindrical coordinates](https://x.com/matheorems/status/2135438195605299411) から、**式として検査できる主張だけ**を取る。

動画が印刷する式は `ℓ = ρ dφ`、`dV = ρ dρ dφ dz`、`ds² = dρ² + ρ² dφ² + dz²`、`ρ = √(x²+y²)`、`ê_ρ = (cos φ, sin φ, 0)`、`ê_φ = (−sin φ, cos φ, 0)`。半径 1, 2, 3, 4 の弧が描かれる。円柱の半径 R と高さ h は印刷されない。曲線は式で与えられていないので、経路長は再計算しない。

スケール因子 `h_ρ = 1`、`h_φ = ρ`、`h_z = 1` は [`research/vector-derivatives`](../vector-derivatives/README.md) の V1 が既に持つ。ここでは体積要素と線素だけを足す。

遅いコマの印刷は `ρ = 1.63`、`φ = 1.64`（判定コードでは rad）、`z = 0.75`、`s = 17.93`。字幕の 18.40 はこの印刷ではない。

模型円柱は R = 3、h = 2。R = 2 だと `2 π R h` と `π R² h` が同じ数になるので、省略の判定には使わない。動画の測定ではない。

## 命題

| id | 主張 |
|---|---|
| C1 | 弧長 `ℓ = ρ dφ` は半径 1, 2, 3, 4 で ρ に比例する |
| C2 | 模型円柱で `∭ ρ dρ dφ dz = π R² h` |
| C3 | ρ を外すと `2 π R h` になり、体積ではない |
| C4 | 円柱の線素は同じ変位のデカルト距離と一致する |
| C5 | 印刷された単位ベクトルは正規直交 |
| C6 | 字幕 18.40 と印刷 s = 17.93 は同一ではない |

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 円柱の弧長・体積要素・線素 | **Aoi** `research/cylindrical-coordinates/` | この判定器 |
| 曲線座標のスケール因子と ∇, div, curl | Aoi [`research/vector-derivatives`](../vector-derivatives/README.md) | 複製しない |
| 物理の閉形式 | SciSeqInfSuites | ここには置かない |

## 再現

```sh
python3 -S research/cylindrical_coordinates_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（`φ` に、判定コードで使う rad）。値・命題・判定の基準は変えていない。
