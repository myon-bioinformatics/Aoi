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

SciSeqInfSuites の現行 main [`1052e927`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/1052e927e05673267926009ef0f9a5c4d8c62f3a) の `ssislib/` を検索した。同じ幅公式の SI 版は [`gaussian_wavepacket_spread`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/1052e927e05673267926009ef0f9a5c4d8c62f3a/ssislib/exam_science_wave_induced_loop_jeans.py) にある。Planck の \(\hbar\) と kg の質量を使う。`mass_kg` をその \(\hbar\) にすると広がり時間は \(2\sigma_0^2\) になり、印刷の \(\hbar=m=1\) 公式と一致する。\(\Psi\) や \(\rho\) の専用モジュールは現行 main に無い。未マージの名前や PR は可用性の証拠にしない。専用閉形式が main に載れば実 SHA を引用して交差検証を足し、Aoi の `--check` は置き換えない。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 印刷 Schrödinger 式・幅公式・表示幅・キャプション・\(3:2\) | **Aoi** `research/free-schrodinger-packet/` | このパッケージ（stdlib 閉形式と求積 `--check`） |
| SI の自由ガウス幅 \(\sigma_x=\sigma_0\sqrt{1+(t/\tau)^2}\) | SSIS [`gaussian_wavepacket_spread`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/1052e927e05673267926009ef0f9a5c4d8c62f3a/ssislib/exam_science_wave_induced_loop_jeans.py) @ [`1052e927`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/1052e927e05673267926009ef0f9a5c4d8c62f3a) | 任意の `--ssis`。Planck 単位。\(\hbar=m=1\) へ写して幅だけ照合 |
| Klein–Gordon 分散 | Aoi [`research/klein-gordon-dispersion`](../klein-gordon-dispersion/README.md)、SSIS `klein_gordon_reference` | **この波束ではない** |
| 正弦重ね合わせの標本 | SSIS `wave.sample_wave` @ [`1052e927`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/1052e927e05673267926009ef0f9a5c4d8c62f3a) | 音声標本。Schrödinger ではない |
| 1 次元熱拡散 | SSIS `heat_diffusion_1d_reference` | 別方程式 |
| 音声合成・再生 | しない | MAKIMONO 等の範囲。ここでは触らない |

- ここ（Aoi research）は命題の事前登録と、stdlib による判定 + 任意の SI 幅の交差検証
- `--ssis` で `gaussian_wavepacket_spread` があるときだけ SPX1 を判定する。モジュールが無ければスキップして局所命題のみ判定する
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

`--ssis` で SSIS があるときだけ SPX1 交差検証（SI 幅を \(\hbar=m=1\) に写す）。Klein–Gordon は照合しない。

## 再現

```sh
python3 -S research/free-schrodinger-packet/schrodinger_packet_math.py --check
```

Sibling SciSeqInfSuites at current main `1052e927e05673267926009ef0f9a5c4d8c62f3a` (SI width only):

```sh
python3 -S research/free-schrodinger-packet/schrodinger_packet_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
