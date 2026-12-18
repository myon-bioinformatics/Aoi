# Cardan / Tusi ハイポサイクロイドの数学命題（事前登録）

X [@axonosensei](https://x.com/axonosensei) の「純回転から直線」解説から取り出した**転がり円の三角恒等式**を、機構の物理幾何の前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ
- Oldham / Hoeken / はさみリンクなど機構定数が要る運動学は置かない（SSIS）
- 離散機構シミュレーションは FFSS の役割ではない（本要素は純数学）

結果を見て基準を動かさない。機構 CAD やアニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| H1 | 半径 $R/2$ が $R$ の内側を転がるとき、ピッチ円上の点は水平直径（$\lvert y\rvert=0$） |
| H2 | パラメトリックは $(R\cos\theta,\ 0)$ と一致 |
| H3 | 水平直径上で $dy/d\theta\approx 0$（速度は直径方向） |
| H4 | 直交直径では $\lvert x\rvert=0$、$y=R\sin\theta$ |

## 再現

```sh
python3 -S research/cardan-hypocycloid/cardan_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
