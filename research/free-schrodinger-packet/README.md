# 自由 Schrödinger 波束の数学命題（事前登録）

X [@anish2good](https://x.com/anish2good/status/2134203152065081700) の動画から取り出した**自由粒子の波束の印刷式**を命題として固定する。

画面の印刷:

\[
i\hbar\frac{\partial\Psi}{\partial t}=-\frac{\hbar^2}{2m}\frac{\partial^2\Psi}{\partial x^2},
\qquad
\rho=|\Psi|^2,
\qquad
\int\rho\,dx=1,
\qquad
\hbar=m=1,
\]

\[
\sigma(t)=\sigma_0\sqrt{1+\bigl(t/(2\sigma_0^2)\bigr)^2}.
\]

表示幅は開始時 \(\sigma=0.80\)、終わり近く \(\sigma=1.38\)。キャプションは *Phase rotates. Probability spreads. Total probability stays one.* ポリリズムは *THREE AGAINST TWO*、ハープ 3 音対ピアノ 2 和音。\(3:2\) は提示比として登録する。音声は合成しない。

\(\hbar=m=1\) の最小不確定ガウス波束で、印刷の幅公式を二次モーメントと照合する。Klein–Gordon は別の方程式であり、[`research/klein-gordon-dispersion`](../klein-gordon-dispersion/README.md) も SSIS `klein_gordon_reference` もこの波束ではない。熱拡散や弦の波束とも別物。

閉形式の所有者は SSIS [`schrodinger_free_packet_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/625c6a571906aee7a0db29b49afedb09fdc6d7cf/ssislib/schrodinger_free_packet_reference.py) @ [`625c6a57`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/625c6a571906aee7a0db29b49afedb09fdc6d7cf)（[PR #319](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/319) merge）。同じ幅公式の SI 版は `gaussian_wavepacket_spread` にあり、Planck 単位の兄弟であってこの \(\hbar=m=1\) 波束そのものではない。Aoi は命題と stdlib `--check` の所有者のまま。`--ssis` は交差検証であり、`--check` を置き換えない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 印刷 Schrödinger 式・幅公式・表示幅・キャプション・\(3:2\) | **Aoi** `research/free-schrodinger-packet/` | このパッケージ（stdlib 閉形式と求積 `--check`） |
| \(\hbar=m=1\) の自由ガウス波束 \(\Psi,\rho,\sigma(t)\) | SSIS [`schrodinger_free_packet_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/625c6a571906aee7a0db29b49afedb09fdc6d7cf/ssislib/schrodinger_free_packet_reference.py) @ [`625c6a57`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/625c6a571906aee7a0db29b49afedb09fdc6d7cf) | 任意の `--ssis`。ノルムは `calculus.integrate_simpson` |
| SI の自由ガウス幅 | SSIS `gaussian_wavepacket_spread` | Planck 単位。この波束の専用 API ではない |
| Klein–Gordon 分散 | Aoi [`research/klein-gordon-dispersion`](../klein-gordon-dispersion/README.md)、SSIS `klein_gordon_reference` | **この波束ではない** |
| 正弦重ね合わせの標本 | SSIS `wave.sample_wave` | 音声標本。Schrödinger ではない |
| 1 次元熱拡散 | SSIS `heat_diffusion_1d_reference` | 別方程式 |
| 音声合成・再生 | しない | MAKIMONO 等の範囲。ここでは触らない |

- ここ（Aoi research）は命題の事前登録と、stdlib による判定 + 任意の SSIS 交差検証
- `--ssis` で `ssislib/schrodinger_free_packet_reference.py` があるときだけ SPX1–SPX4 を判定する。モジュールが無ければスキップして局所命題のみ判定する
- 結果を見て基準を動かさない。アニメーション再生は書かない

初期波束は \(\langle x\rangle=0\)、\(\langle p\rangle=0\) のガウス。動画の波束は右へ動くが、群速度は画面に式が無いので登録しない。

## 命題

| id | 主張 |
|---|---|
| SP1 | \(i\hbar\partial\Psi/\partial t=-(\hbar^2/2m)\partial^2\Psi/\partial x^2\) |
| SP2 | \(\rho=|\Psi|^2\)、\(\int\rho\,dx=1\) |
| SP3 | \(\hbar=m=1\) |
| SP4 | \(\sigma(t)=\sigma_0\sqrt{1+(t/(2\sigma_0^2))^2}\) は自由波束の幅 |
| SP5 | 表示 \(\sigma=0.80\) と終わり近くの \(1.38\) |
| SP6 | 位相が回り、確率が広がり、全確率は 1 |
| SP7 | 印刷比 \(3:2\)。音声合成なし |

`--ssis` で SSIS があるときだけ SPX1–SPX4 交差検証（幅、\(\Psi/\rho\)、ノルム、表示値）。Klein–Gordon は照合しない。

## 再現

```sh
python3 -S research/free-schrodinger-packet/schrodinger_packet_math.py --check
```

Sibling SciSeqInfSuites at preferred SHA `625c6a571906aee7a0db29b49afedb09fdc6d7cf` (PR #319 merge):

```sh
python3 -S research/free-schrodinger-packet/schrodinger_packet_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
