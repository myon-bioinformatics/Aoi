# Deep Learning 公式チートシートの数学命題（事前登録）

X [@gudanglifehack](https://x.com/gudanglifehack/status/2133374011082166705) の Deep Learning Cheat Sheet から取り出した**数式だけの恒等式**を、物理エンジンや離散学習ランの前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ
- leaky integrate-and-fire の ODE 閉形式は置かない（SSIS の役割）
- 離散学習ループ・保存則シミュレーションは置かない（FFSS の役割）
- ロジスティック $\sigma$ の S1–S4 は [research/sigmoid-neuron](../sigmoid-neuron/) が所有する（重複しない；交差リンクのみ）

アーキテクチャ図・学習曲線ポスター・ハイパーパラメータチェックリストは命題に含めない（非数学）。

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| D1 | 人工ニューロンの線形形 $z=\sum w_i x_i+b$（恒等；$\sigma$ は sigmoid-neuron） |
| D2 | ReLU / tanh / leaky ReLU の点値、および $\tanh'=1-\tanh^2$（中心差分） |
| D3 | 固定標本で $\mathrm{MSE}=\frac1n\sum(\hat y-y)^2=0.5$ |
| D4 | Softmax 和 $=1$・CE 安定化一致・二値 CE 恒等 |
| D5 | 1 隠れ層トイで鎖則 $\partial L/\partial w$ が中心差分と一致 |
| D6 | Adam バイアス補正 $\hat m=m/(1-\beta_1^t)$ などと更新恒等 |
| D7 | 固定 TP/FP/FN/TN で Accuracy / Precision / Recall / F1 |

## 再現

```sh
python3 -S research/deep-learning-formulas/dl_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

関連: [research/sigmoid-neuron](../sigmoid-neuron/)（$\sigma$ のみ）。
