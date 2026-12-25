# 中心性の上位と最短経路（事前登録）

既存の実験とシミュレーションからグラフを拾い、模型の順位を現場の重要度とは呼ばない。

- `bridge`: 以前の橋の模型
- `aoi-cube`: 入試研究の立方体の面。向かい合う面は辺にしない
- `aoi-music`: ミュージックネットワークの `demo_graph`。端点を経路で結ぶ
- `aoi-kirchhoff-ladder` / `aoi-kirchhoff-wheatstone` / `aoi-kirchhoff-opamp`: Kirchhoff 実験の梯子、Wheatstone、反転増幅。節点名は実験の注記どおり
- `aoi-food-11288`: 食品栄養グラフの近傍。README の鶏むね 11288 と上位 5
- `aoi-tetromino-O` から `aoi-tetromino-L`: テトロミノ実験の 7 形。辺を共有するセル同士を結ぶ
- `ffss-money` / `ffss-gold` / `ffss-rare-metal`: `hub_spec` の槽と管
- `ffss-circulation`: 血液循環の槽と管
- `ffss-still`: 蒸留の釜と受け器
- `ffss-thermal-coal` / `ffss-thermal-lng`: 石炭と LNG の火力の槽と管
- `ffss-metal`: 厚い金属の槽。LNG 側も同じ形なので石炭側だけ取る
- `ffss-steam` / `ffss-r32`: 水の輪と冷媒の輪
- `ffss-house` / `ffss-heat-pump`: 部屋の熱とヒートポンプ
- `ffss-csf`: 脳脊髄液の槽と管
- `ffss-outlets`: 出口の数の実験と同じ等分の槽。上位の槽同士は届かないので経路は取らない
- `ffss-moniac`: MONIAC 試験台の槽と管
- `ffss-cask`: 天使の取り分の気候ごとの樽と空
- `ffss-still-cuts` / `ffss-still-bonne`: 初留と本留。切り分けの行き先も釜からの辺にする
- `ffss-shishi` / `ffss-cup` / `ffss-utube` / `ffss-bottle`: ししおどし、ピタゴラスの杯、U 字管、マリオットびん
- `ffss-organ`: 血漿と腎臓・肝臓・肺・皮膚。排除は cleared へ
- `ffss-somen` / `ffss-bamboo` / `ffss-drape`: そうめん、竹の摩耗、垂らしの水路。セルも節点
- `ffss-steam-lng`: LNG の水の輪。石炭の輪とは槽が違う
- `ffss-clock`: 水時計と受け皿。形が違っても槽は同じ
- `ffss-rain`: 雨の流出。実験の基準 20 区間
- `ffss-csf-blocked`: 吸収が止まった脳脊髄液。血液へ戻る辺がない
- `ffss-csf-paired`: 脳脊髄液の実験と同じ、開いた経路と止まった経路の対。同点の上位は残す
- `ffss-cask-soak`: 木が中身を吸うスコットランドの樽
- `ffss-dam`: ダム決壊の樋。セルも節点
- `ffss-rna-turnover` / `ffss-rna-competition`: RNA の合成と、共有・非共有の分解
- `ffss-coupling-filled` / `ffss-coupling-locked` / `ffss-coupling-empty`: 流体継手。磁気みなしはロックと同じ drive→load なのでロックだけ取る
- `ffss-daniell-none` / `ffss-daniell-porous` / `ffss-daniell-wall`: ダニエル電池。辺はイオンの移動だけ
- `ffss-atom`: 自由電子と K・L・M 殻
- `ffss-sir`: S→I→R
- `ffss-rc2`: 二段 RC
- `ffss-traffic` / `ffss-packet` / `ffss-supply`: 待ち行列の三領域
- `ffss-settlement`: 銀行 a と b の決済
- `ffss-speed`: 作動流体の速さの実験と同じ、海と二つの槽
- `ffss-flume` / `ffss-flume-hopper`: 傾いた樋と、じょうごを足した断面図の回路。セルも節点
- `ffss-clock-shapes`: 水時計の断面図と同じ、放物面・筒・円錐と受け皿
- `ffss-bernoulli`: ベルヌーイの物体。上流から上下の迂回を経て下流へ
- `ffss-gripper`: ベルヌーイのつかみ。供給、隙間、周囲

媒介中心性と最短経路は ONTO。打ち切り位置の同点は残す。上位の読む順は辺ではない。届く二点だけ最短経路を取る。図は DRAgoWing。

## 命題

| id | 主張 |
|---|---|
| CS0 | FFSS を渡すとグラフは 68、渡さないと Aoi 側の 14 |
| CS1 | 各グラフの上位と、上位のあいだでいちばん長い最短経路が記録と一致する |
| CS7 | 各グラフの読む順の図を書ける |

## 再現

```sh
python3 -S research/centrality-spine/centrality_spine_math.py --onto /path/to/ONTO --ffss /path/to/FluidFullSpeedSimulation --check --figures /tmp/centrality-spine
```
