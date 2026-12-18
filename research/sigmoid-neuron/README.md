# シグモイド人工ニューロンの数学命題（事前登録）

X [@bamitav](https://x.com/bamitav) の生物ニューロン対人工ニューロン解説から取り出した**数学的恒等式**を、物理エンジンや離散シミュレーションの前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ
- leaky integrate-and-fire の ODE 閉形式は置かない（SSIS の役割）
- 離散ネットワークの学習ランは FFSS の役割ではない（本要素は純数学）

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| S1 | $\sigma(0)=1/2$ |
| S2 | $\sigma'(z)=\sigma(z)(1-\sigma(z))$（中心差分 vs 閉形式） |
| S3 | $\lim_{z\to+\infty}\sigma(z)=1$、$\lim_{z\to-\infty}\sigma(z)=0$ |
| S4 | 固定標本で $z=\sum w_i x_i+b\approx 1.35$、$y=\sigma(z)\approx 0.793$ |

## 再現

```sh
python3 -S research/sigmoid-neuron/sigmoid_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
