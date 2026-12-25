# 中心性の上位と最短経路（事前登録）

既存の実験とシミュレーションからグラフを拾い、模型の順位を現場の重要度とは呼ばない。

- `bridge`: 以前の橋の模型
- `aoi-cube`: 入試研究の立方体の面。向かい合う面は辺にしない
- `aoi-music`: ミュージックネットワークの `demo_graph`。端点を経路で結ぶ
- `ffss-money` / `ffss-gold` / `ffss-rare-metal`: `hub_spec` の槽と管
- `ffss-circulation`: 血液循環の槽と管
- `ffss-still`: 蒸留の釜と受け器
- `ffss-thermal-coal` / `ffss-thermal-lng`: 石炭と LNG の火力の槽と管
- `ffss-metal`: 厚い金属の槽。LNG 側も同じ形なので石炭側だけ取る
- `ffss-steam` / `ffss-r32`: 水の輪と冷媒の輪
- `ffss-house` / `ffss-heat-pump`: 部屋の熱とヒートポンプ
- `ffss-csf`: 脳脊髄液の槽と管
- `ffss-outlets`: 出口の数の実験と同じ等分の槽。上位の槽同士は届かないので経路は取らない

媒介中心性と最短経路は ONTO。打ち切り位置の同点は残す。上位の読む順は辺ではない。届く二点だけ最短経路を取る。図は DRAgoWing。

## 命題

| id | 主張 |
|---|---|
| CS0 | FFSS を渡すとグラフは 17、渡さないと Aoi 側の 3 |
| CS1 | 各グラフの上位と、上位のあいだでいちばん長い最短経路が記録と一致する |
| CS7 | 各グラフの読む順の図を書ける |

## 再現

```sh
python3 -S research/centrality-spine/centrality_spine_math.py --onto /path/to/ONTO --ffss /path/to/FluidFullSpeedSimulation --check --figures /tmp/centrality-spine
```
