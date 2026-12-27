# 連載の隠れた終わりを章の観測から推定する（事前登録）

YouTube のショート [ジャンプ作品の作り方](https://youtube.com/shorts/Qo1vDoJbxxo)（1:26）を観測の入口にする。字幕は、毎回勝つ話は3話でやめ、1話目で遠い目標を置き、力の代償と決まりを見せ、秘密の存在だけを出し、なろう系では読者だけが強さを知り、出来事は昔話と同じ順に並ぶ、と述べる。最後は世界史を1000年分作って1ページ目が白紙、印税は0、で終わる。

依頼の仮説は、この作り方を統計物理の推定に落とせる、である。読者を物語世界の完成形の事後分布を章ごとに更新する側に置き、各技法をその分布が早く潰れない操作として書く。

ここは Aoi の研究ノートである。人間の読者も印税も測らない。同じ更新規則を計算機に載せ、エントロピー、正準確率、KL、情報利得を出す。

- 命題の判定とこの模型は Aoi
- 正準集団の SI 閉形式は SciSeqInfSuites の `canonical_ensemble_reference`。式はここに複製しない
- 宣言順の後継は [`research/situation-transition`](../situation-transition/README.md)
- 二状態の Shannon エントロピーは [`research/uncertain-reveal`](../uncertain-reveal/README.md)
- 動画ファイルは置かない。題名、説明、字幕は `observed.toon`

結果を見て基準は動かさない。アニメーションは書かない。

## 観測と解釈を分ける

字幕で取れた主張と、字幕の誤変換は 📜 [`observed.toon`](observed.toon) に分けて書いた。

- 取れた: 3話でやめる、セントラルクエスチョン、代償と決まり、サンダーソンの第1法則、地下室と21巻、情報ギャップ、劇的アイロニー、31種類で順番が同じ、1000年分の世界史と白紙
- 字幕の字面は `caption_claims`。読みの訂正は `caption_repairs`（印税、呪術廻戦、進撃の巨人、なろう系、白紙）
- 印刷されていない: 各話の本文、地下室の中身、31機能の名前、読者の実測離脱

解釈（模型の外）: ジャンプ連載は、決まりは先に見せて勝ち方を説明可能にし、目標と秘密だけを未知のまま残す、という推定の組み合わせとして読める。これは人の測定ではない。

## 模型

完成形の確率は無次元の正準分布 `P_i ∝ exp(−β E_i)`。`β = 1`、秘密のミクロ状態数 `W = 4`、隠した勝ち方の数 4、代償なしの罰則 2 は模型の数で、ショートの印刷ではない。3 は字幕の「3話」を、同じ勝利が続いたとロックする長さに使った。21巻は観測の巻数であり、模型の開示話には使わない。

| 方針 | 規則 |
|---|---|
| always_win | 同じ `easy_win` が3話続いたら次話エントロピーは 0 bit。続ける条件はエントロピーが正であること |
| central | `declare_goal` で目標を 1 bit 開き、`finale_goal` で 0 bit にする |
| jump | 1話で目標・秘密の存在・決まりを出す。秘密の中身は開示話まで `log2 W` bit。目標は終局まで 1 bit |
| narou | 読者は強さを知り、周囲は `others_notice` まで半々。続ける条件は KL が正であること |
| prior_only | 観測0話。事後は事前 `(1/2, 1/2)` のまま |

ベイズ更新 `P(x|y) ∝ P(y|x) P(x)` は、エネルギー `E = −ln P(x) − ln P(y|x)` の正準更新と同じ形である。

## 命題

事前登録は [`propositions.toon`](propositions.toon)。`--check` の列は次のとおり。

| id | 主張 |
|---|---|
| P1 | 毎回勝つ列は3話のあと次話エントロピー 0 bit で、続けない |
| P2 | 目標を開いた列は3話のあと 1 bit のまま続き、終局で 0 bit |
| P3 | 秘密の存在を出したあと中身は `log2 W` bit のまま、開示で 0 bit |
| P4 | 決まりを開示した勝利は、隠した勝利より勝ち方のエントロピーもサプライズも小さい |
| P5 | 代償なしは代償ありよりエネルギーが高く、正準確率は代償ありが大きい |
| P6 | 読者だけが知るあいだ KL は正で、周囲が知ったあと 0 bit |
| P7 | 宣言順は後継歩行と一致し、飛ばしは後継ではない |
| P8 | 観測0話では目標の事後は事前のまま |
| P9 | 二準位の正準確率は和が 1。ギャップ 0 なら各 1/2。ギャップが正なら低いエネルギー側が大きい |
| P10 | 空の多重度、非正の逆温度、未知の方針は拒否する |
| P11 | ベイズ事後は対応する正準確率と一致する |
| P12 | 目標を明かす観測の情報利得は 1 bit。確定した次観測の利得は 0 bit |

`--ssis` で兄弟があるときだけ PX1 を足す。無次元の二準位確率が、`T = 1 / (k_B β)` とした SI の `canonical_probabilities` と一致すること。

## 再現

```sh
python3 -S research/serial_posterior_math.py --check
python3 -S -m unittest tests.test_serial_posterior -q
```

兄弟 SciSeqInfSuites を記録した SHA `9ddc3cac` で見るとき:

```sh
python3 -S research/serial_posterior_math.py --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。

## RFP / responsibility placement

| Capability | Canonical owner | Notes |
|---|---|---|
| 連載の事後更新、打ち切り、情報ギャップ、劇的アイロニー、事前だけの識別 | **Aoi** `research/serial-posterior/` | この判定器 |
| 正準確率 `p_i = g_i exp(−E_i / k_B T) / Z` | SciSeqInfSuites `canonical_ensemble_reference` @ [`9ddc3cac`](https://github.com/myon-bioinformatics/SciSeqInfSuites/commit/9ddc3cac887bdf247ac2d7546717577e311f215e) | `--ssis` の交差検証。stdlib `--check` は無次元の同じ恒等式 |
| 宣言順の後継 | Aoi [`situation-transition`](../situation-transition/README.md) | 複製しない |
| 二状態 Shannon エントロピー | Aoi [`uncertain-reveal`](../uncertain-reveal/README.md) | 複製しない |
| 作品本文の取得、読者調査、離散シミュレーションの still | 置かない | QueRyu / FFSS は今回の範囲外 |

- 欲しい能力: ショートの連載技法を、隠れた終わりの推定として判定する
- 再利用: 上記の後継歩行とエントロピー、SSIS の正準確率
- 足りなかったもの: この観測専用の章更新。一般の物語生成器は足していない
- 退役させた重複: なし
- 確かめたこと: `--check` と `tests/test_serial_posterior.py`。`--ssis` はローカルの SSIS チェックアウトがあるとき
- 未検証: 実在作品の本文、読者の離脱、印税、31機能の固有名

追記（2026-12-27）: 単位が抜けていた数字に、単位だけを足した（P6 の KL の 0 に bit）。値・命題・判定の基準は変えていない。
