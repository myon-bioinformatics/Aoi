# 歯車付き 5 バー機構の幾何命題（事前登録）

X [@anish2good](https://x.com/anish2good/status/2133596834085917002) の geared five-bar 解説から取り出した**幾何代数**を、アニメーションの前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ
- アニメーション再生・機構ダイナミクスエンジンは書かない
- 関連の転がり円幾何は [research/cardan-hypocycloid](../cardan-hypocycloid/)（複製しない）

結果を見て基準を動かさない。

## 命題

| id | 主張 |
|---|---|
| G1 | 位相ずれ $\Delta\varphi=2\pi\cdot\mathrm{slipped}/N$ |
| G2 | 滑り 0 でペン $x\approx0$（直線） |
| G3 | 半回転（$N/2$）で $x(t)+x(t+\pi)\approx0$ |
| G4 | 半回転で鏡映 $P(t+\pi)\approx(-x(t),\,y(t))$ |

## 再現

```sh
python3 -S research/geared-five-bar/geared_five_bar_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
