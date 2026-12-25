# 中心性の上位と最短経路（事前登録）

既存の実験とシミュレーションからグラフを拾い、模型の順位を現場の重要度とは呼ばない。

- `bridge`: 以前の橋の模型
- `aoi-cube`: 入試研究の立方体の面。向かい合う面は辺にしない
- `aoi-music`: ミュージックネットワークの `demo_graph`。端点を経路で結ぶ
- `aoi-kirchhoff-ladder` / `aoi-kirchhoff-wheatstone` / `aoi-kirchhoff-opamp`: Kirchhoff 実験の梯子、Wheatstone、反転増幅。節点名は実験の注記どおり
- `aoi-food-11288` / `aoi-food-01088` / `aoi-food-18050`: 食品栄養グラフの近傍。examples の鶏むね、米、ハンバーグ
- `aoi-food`: 食品栄養グラフの全件。観測キャッシュは使わない
- `aoi-music-ontology`: ミュージックネットワークの種類と関係
- `aoi-akita-fixture`: 秋田図書館の試験用の合成観測。実資料の観測キャッシュは使わない
- `aoi-tetromino-O` から `aoi-tetromino-L`: テトロミノ実験の 7 形。辺を共有するセル同士を結ぶ
- `aoi-walk`: ランダムウォークの整数格子。原点のまわり半径 1
- `aoi-mlp`: 神経回路の判定と同じ層の大きさ。入力 3、隠れ 2、出力 1
- `aoi-red-blue`: 赤青マッチングのショーケースと同じ 6 対。赤はどの青とも結べる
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
- `ffss-willans-coal` / `ffss-willans-lng`: Willans の直線を足した火力。燃料から海への辺が増える
- `ffss-predator` / `ffss-compete` / `ffss-toggle`: 捕食、競争、相互抑制
- `ffss-pk` / `ffss-bateman` / `ffss-consecutive` / `ffss-reversible`: 二区画、崩壊連鎖、逐次反応、可逆反応
- `ffss-thermal2` / `ffss-gene` / `ffss-nephron` / `ffss-chemostat` / `ffss-brusselator`: 二物体の熱、遺伝子発現、ネフロン、ケモスタット、ブリュッセル振動子
- `ffss-facilitated` / `ffss-henry` / `ffss-donnan` / `ffss-immune`: 促進拡散、ヘンリー分配、ドナン、免疫
- `ffss-wheatstone-bridge`: Famous Circuits の橋。中点同士も結ぶ
- `ffss-fill` / `ffss-drain` / `ffss-orifice` / `ffss-delay` / `ffss-weir` / `ffss-valve` / `ffss-loop` / `ffss-hammer`: 水槽の積分、排水、オリフィス、輸送遅れ、堰、浮き弁、連結の環、水撃
- `ffss-energy-coal` / `ffss-energy-lng` / `ffss-blood-links`: 燃料の行き先と心拍出量の行き先
- `ffss-heat` / `ffss-acoustic` / `ffss-shallow` / `ffss-poiseuille` / `ffss-string`: 熱拡散、音響管、浅水、ポアズイユの殻、弦の質点
- `ffss-link-chain` / `ffss-cockcroft` / `ffss-lead` / `ffss-neutron` / `ffss-gait`: リンク鎖、コッククロフト・ウォルトン、鉛の層、中性子の散乱、歩行の骨格
- `ffss-governor` / `ffss-rack` / `ffss-treadle` / `ffss-balance` / `ffss-five-bar` / `ffss-pendulum2` / `ffss-rail`: 調速機、ラック、踏み板、天秤、五節、二重振り子、導体レール
- `ffss-mm` / `ffss-hill` / `ffss-substrate-inhibition` / `ffss-competitive` / `ffss-second-order` / `ffss-autocatalytic` / `ffss-weak-acid`: 酵素反応と弱酸の電離
- `ffss-nernst` / `ffss-cytokine` / `ffss-nephron-urea` / `ffss-langmuir` / `ffss-harvest`: 濃淡電池、サイトカイン、尿素の再循環、吸着、収穫
- `ffss-mutual` / `ffss-coupled` / `ffss-spring2` / `ffss-rlc` / `ffss-rl` / `ffss-lorenz` / `ffss-fitzhugh`: 相互誘導、連成振動、二体ばね、RLC、RL、ローレンツ、フィッツヒュー・南雲
- `ffss-hemoglobin` / `ffss-rabi` / `ffss-vacuum` / `ffss-joule` / `ffss-radiative` / `ffss-planet` / `ffss-runaway` / `ffss-titration`: ヘモグロビン、ラビ、真空充填、ジュール発熱、放射冷却、惑星の収支、熱暴走、滴定
- `ffss-oldham` / `ffss-hoeken` / `ffss-cardan` / `ffss-scissor`: オルダム継手、ホーケンの四節、カルダン、二段のシザーリフト
- `ffss-allele` / `ffss-belt` / `ffss-typewriter` / `ffss-lif` / `ffss-chain` / `ffss-rectifier` / `ffss-lattice`: 対立遺伝子、ベルト射出、タイプライタの送り、LIF、落下鎖、全波整流、格子歩行の窓
- 残りのシミュレーション模型: 断熱ピストン、大気、回折、振り子、波動、軌道、神経、機構など、各 `*_sim` の名前付きの部分と結合

媒介中心性と最短経路は ONTO。打ち切り位置の同点は残す。上位の読む順は辺ではない。届く二点だけ最短経路を取る。図は DRAgoWing。

## 命題

| id | 主張 |
|---|---|
| CS0 | FFSS を渡すとグラフは 252、渡さないと Aoi 側の 22 |
| CS1 | 各グラフの上位と、上位のあいだでいちばん長い最短経路が記録と一致する |
| CS7 | 各グラフの読む順の図を書ける |

## 再現

```sh
python3 -S research/centrality-spine/centrality_spine_math.py --onto /path/to/ONTO --ffss /path/to/FluidFullSpeedSimulation --check --figures /tmp/centrality-spine
```
