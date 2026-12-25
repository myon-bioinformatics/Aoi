# 状況遷移の順序と遅れ（事前登録）

三本のショートから、再現に必要な**汎用の恒等式**だけを取る。

- [PC起動](https://youtube.com/shorts/3lE61XPC81w)
- [LINE](https://youtube.com/shorts/BijD7oEl7HM)
- [ICカード](https://youtube.com/shorts/ASaiFZ4LE6U)

字幕が言う順序は、状態の宣言列として固定する。次の状態は宣言された後継で、飛ばしは後継ではない。ホップの遅れは足し算で、後の到着は前より早くない。媒質中の遅れは `L / v` で、`v = c / n` なら `n L / c` と同じ。量が 2 倍なら転送時間も 2 倍。UTF-8 は往復する。模型の可逆封印は往復するが、LINE の Letter Sealing ではない。字幕の運賃は `1000 − 220 = 780` で、足すと元の残高に戻る。動画はタイムラインを印刷していないので、遷移の横軸はステップ番号で、進捗 `step / 最終ステップ` は無次元。正の所要時間があるホップだけ、縦軸に `1/t` を置く。`t = 0` のホップはステップだけで進む。

動画は光ファイバーの長さも屈折率も印刷していない。`L = 8000 m`、`n = 1.468` は模型の数。真空の光速の閉形式は SciSeqInfSuites。三つの状況を時刻付きで進めるのは FluidFullSpeedSimulation。ここは命題と stdlib 判定だけを持つ。アニメーションはしない。汎用のグラフ経路は ONTO の役割で、ここでは宣言列の後継だけを見る。

## 命題

| id | 主張 |
|---|---|
| T1 | 三つの宣言順は後継歩行と一致する |
| T2 | 飛ばした状態は後継ではない |
| T3 | 到着時刻は遅れの部分和で、単調 |
| T4 | `L / (c / n) = n L / c` |
| T5 | 転送時間は量に比例する |
| T6 | 「おはよう」の UTF-8 往復 |
| T7 | 模型封印の往復。Letter Sealing ではない |
| T8 | `1000 − 220 = 780` で和が保存する |
| T9 | タイムラインが無い横軸はステップ番号で、進捗は 0 から 1 |
| T10 | 正の `t` では `1/t` を縦軸にし、`(1/t) t = 1` |

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 宣言順の後継、遅れの和、`L / v`、転送時間、UTF-8 往復、模型封印、運賃の保存 | **Aoi** `research/situation-transition/` | この判定器 |
| 真空光速と光ファイバーの速さ・遅れ | SciSeqInfSuites `fiber_propagation_reference` | ここには置かない |
| ファラデーの `ε = −N dΦ/dt` | SciSeqInfSuites `faraday_induction_reference` | 複製しない |
| 三状況の離散再現 | FluidFullSpeedSimulation | ここには置かない |
| 一般の有向グラフ経路 | ONTO | 宣言列の後継以上は持たない |

## 再現

```sh
python3 -S research/situation-transition/situation_transition_math.py --check
# 命題ファイル: research/situation-transition/propositions.toon
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
