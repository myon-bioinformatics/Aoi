# ニューラルアーキテクチャ公式の数学命題（事前登録）

X [@bamitav](https://x.com/bamitav/status/2133819792561971488) の 8 アーキテクチャ図解から取り出した**数式だけの恒等式**を、学習ループやポスターの前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ
- 学習ループ・保存則シミュレーションは置かない（FFSS の役割）
- ロジスティック $\sigma$・ReLU・Adam は [research/sigmoid-neuron](../sigmoid-neuron/) と [research/deep-learning-formulas](../deep-learning-formulas/) が所有する（重複しない；交差リンクのみ）

アーキテクチャ図・学習曲線ポスター・ハイパーパラメータチェックリストは命題に含めない（非数学）。

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| N1 | MLP 積み上げアフィン $z=Wx+b$（$\sigma$ なし） |
| N2 | 離散 1D 畳み込みトイ |
| N3 | LSTM セル／ゲート更新恒等 |
| N4 | Attention $\mathrm{softmax}(QK^{\mathsf T}/\sqrt d)$ 行和 $=1$ |
| N5 | オートエンコーダ再構成 MSE（固定トイ） |
| N6 | GAN 価値トイ $V=\log D(x)+\log(1-D(G(z)))$ |
| N7 | 拡散 $\bar\alpha_t=\prod\alpha_s$ 積恒等 |
| N8 | GNN 平均プール集約恒等 |

## 再現

```sh
python3 -S research/neural-architectures/neural_architectures_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

関連: [research/deep-learning-formulas](../deep-learning-formulas/)、[research/sigmoid-neuron](../sigmoid-neuron/)。
