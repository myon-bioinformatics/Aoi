# 終わりが見えない判定の繰り返し（事前登録）

X の動画 [Best gender reveal ever](https://x.com/Ade_no7/status/2133784605727572480)（172.849 秒）を観測の入口にする。ケーキから白い帯を引き、`IT'S A BOY` のあと `OR` が続き、青とピンクが入れ替わり、最後に `IT'S A GIRL` が出る。終わりの枚数は、引いている途中には帯に書かれていない。

依頼の仮説は二つある。判定と推測を何度も挟むと推論側の負荷が上がる。判定が想定と何度かずれると、無意味に見えて諦める。付け足された待ち時間の話は、残りが分からないあいだ作業記憶を確保し続ける、という同じ形の不確実性として扱う。

ここは Aoi の研究ノートである。人間の脳のジュールは測らない。同じ判定規則を計算機に載せ、作業単位と、CPU 秒から出した推定ジュールを出す。

- 命題の判定とこの模型は Aoi
- ジュールの見積もりは NagoyAction の `ci_energy_estimate`。式はここに複製しない
- 物理の閉形式でも、流体の離散保存でもない
- 動画ファイルは置かない。取得した 480x776 の SHA-256 は `observed.toon`

結果を見て基準は動かさない。アニメーションは書かない。

## 観測と解釈を分ける

フレームで読めたこと、取得できた返信、取れなかった返信は 📜 [`observed.toon`](observed.toon) に分けて書いた。

- 読めた: カウントダウンの数字、`IT'S`、`BOY` の `Y`、そのあとの `OR A GIRL?`、`YOU`、二つ目のカウントの `5`、青とピンクの入れ替わり、ピンク地の `IT'S A`、`GIRL`、そのあとの抱擁
- 色の列 `BLUE, PINK, BLUE, PINK` は静止画で先頭色が入れ替わったことの下限であり、ブロックの総数ではない
- この投稿への返信として取れた文は `Is there even any cake in there?` だけだった。返信一覧はログイン壁の向こうで、「長い」というコメント本文はここには写していない
- 2026 年 5 月の Reddit にある似た長いケーキ引きへの「長すぎる」「途中でやめた」は、尺が 160 秒でこのファイルの 172.849 秒と一致しない。この投稿の返信としては数えない

解釈（模型の外）: 残り枚数が分からない判定は、毎回「今のが答えか」をやり直す。残りが分かれば、最後の 1 枚までその判定を止められる。依頼文の「あと 15 分」と同じく、不確実性が消えると監視を止められる、という対応である。これは人の測定ではない。

## 模型

トークンは `observed.toon` の 24 個。候補の答えは、帯の末尾が `IT'S A BOY` / `BLUE` / `PINK` / `IT'S A GIRL` のときだけ立つ。ストリームの終わりを知らないあいだ、その候補は仮の判定である。次のトークンが候補を崩すと、不一致が 1 増える。

| 方針 | 規則 |
|---|---|
| unknown | 毎トークンで接頭辞を判定し、boy と girl の両方を推論し直す。作業単位は深さ `d` に対して `d + 2d` |
| announced | 枚数を先に知る。最後以外は残り枚数の確認だけ（1 単位）。推論は最後の 1 回 |
| eta | 最初の不一致までは unknown。その次のトークンから、残りの枚数を知らされた announced |
| give_up | unknown と同じ。不一致が N 回に達したら止め、答えを出さない。N は `--give-up-n`。この列の事前登録の例は N=3 |

エントロピーは、boy と girl が同じ重さで開いているとき 1 bit、一方に潰れたとき 0 bit。`H = -Σ p log2 p`。仮の判定で 0 に落ちても、終わりが未知なら次のトークンで 1 に戻りうる。

`--measure` は作業単位に比例して整数の混合を回し、その CPU 秒を `ci_energy_estimate("ubuntu-24.04", cpu_seconds=...)` に渡す。`ubuntu-24.04` は係数表を選ぶラベルで、このプロセスがその GitHub ランナーだという意味ではない。CPU 基準の推定ジュールは `cpu_seconds × 4.26`。パッケージのエネルギーカウンタが読めなければ `measured_joules` は null のままにする。

## 命題

| id | 主張 |
|---|---|
| U1 | 凍結した列は `IT'S A BOY` の次が `OR` で、末尾が `IT'S A GIRL`。unknown と announced はどちらも girl に至る |
| U2 | unknown の推論回数はトークン数に等しく、announced の推論は 1 回 |
| U3 | unknown の作業単位は announced より大きい |
| U4 | 不一致 3 回で諦める方針は、`GIRL` の前に止まり、答えを出さない |
| U5 | 最初の不一致のあと、残りを知らされた費用は、不確実なまま続ける費用より小さい |
| U6 | `OR` のあとエントロピーは 1 bit に戻り、終わりが確定すると 0 bit |
| U7 | 推定ジュールは CPU 秒と NagoyAction のワット係数の積。カウンタが無ければ測定ジュールは null |
| U8 | 空の列、未知の方針、打ち切り 0、非正のジュール単価は拒否する |
| U9 | N は一般の打ち切り。この列の不一致は 4 回なので、N≤4 は `GIRL` に届かず、N≥5 は girl に至る。N を増やすと見るトークンは減らない |
| U10 | 1 作業単位を 1 J としたとき、announced の作業単位を予算にすると unknown の判定・推論は全部は買えず、unknown の作業単位を予算にすると 24 回とも買える |

## 再現

```sh
python3 -S research/uncertain-reveal/uncertain_reveal_math.py --check
python3 -S research/uncertain-reveal/uncertain_reveal_math.py --give-up-n 2 --joules 49
python3 -S research/uncertain-reveal/uncertain_reveal_math.py --measure
python3 -S research/uncertain-reveal/uncertain_reveal_math.py --measure --joules 10
python3 -S -m unittest tests.test_uncertain_reveal -q
```

`--joules` は基準のジュール。1 作業単位あたりのジュールを `--joules-per-work-unit` で渡さなければ、`--check` と `--joules` 単独では 1 J とする。`--measure` は unknown 方針の推定ジュールを作業単位で割り、その単価で予算内に入る判定回数と推論回数を出す。`--measure` で `--joules` を省略したときの基準値は、同じ実行の announced の推定ジュール。

`--check` の終了コード 0 は、上の命題がすべて通ったこと。作業単位の比較は決定的で、機械の速さに依らない。

## この機械での --measure（2026-12-20 13:08 JST）

1 回の実行。作業単位あたり 250000 ステップ。推定ジュールは測定値ではない。同じ命令でも秒とジュールは揺れる。大小関係の根拠は作業単位のほうである。

| 方針 | 作業単位 | 推論 | 不一致 | 解決 | CPU 秒 | 推定 J |
|---|---:|---:|---:|---|---:|---:|
| announced | 49 | 1 | 0 | girl | 1.146 | 4.883 |
| eta | 271 | 13 | 1 | girl | 5.309 | 22.617 |
| give_up | 759 | 22 | 3 | しない | 14.784 | 62.980 |
| unknown | 900 | 24 | 4 | girl | 18.298 | 77.950 |

この実行では `/sys/class/powercap` のカウンタが無く、`measured_joules` は null だった。unknown は announced の約 16 倍の推定ジュールになった。give_up は unknown より少ないジュールで止まり、答えには届かなかった。eta は最初の `OR` のあと判定を畳むので、unknown より小さい。

## 打ち切り N とジュール予算

この列の unknown は不一致が 4 回ある。`--check` の表:

| N | 見たトークン | 不一致 | girl に届く |
|---:|---:|---:|---|
| 1 | 12 | 1 | いいえ |
| 2 | 21 | 2 | いいえ |
| 3 | 22 | 3 | いいえ |
| 4 | 23 | 4 | いいえ |
| 5 | 24 | 4 | はい |

1 作業単位 = 1 J、基準 49 J（announced の作業単位）のとき、announced は判定 24 回と推論 1 回を使い切る。unknown は判定 5 回、推論 5 回で予算が尽きる。次の 1 回は深さ 6 で 18 単位かかり、残り 4 J では入らない。

2026-12-20 13:15 JST の短い `--measure`（作業単位あたり 20000 ステップ）では、unknown の推定 6.058 J を 900 単位で割り、1 単位あたり約 0.00673 J だった。基準を同じ実行の announced 推定 0.323 J にすると、unknown は判定 5 回・推論 5 回までだった。単価と秒は揺れる。回数の比較は、単価を固定した作業単位の側で見る。

## RFP

- 欲しい能力: 不確実な終わりのもとで判定と推論を繰り返し、打ち切り N とジュール基準値から、何回まで判定・推論できるかを出す
- ジュール: [NagoyAction `ci_energy_estimate`](https://github.com/myon-bioinformatics/NagoyAction/blob/3cd2ae1aa2ecf75cf384f27114cde5160e8cc5ae/nagoyaction.py)。Aoi 内の subtree blob `8bd05aec019e548ffc7f6831491c4fc39d7a1174`。係数 `CI_ENERGY_WATTS_PER_VCPU` は 4.26
- 数学の判定とエントロピー: この観測専用の小さな模型。一般の含意判定は OnTautoLogy の担当だが、このチェックアウトには無く、24 トークンの候補判定のために依存は足していない
- 統計の一般 API: SakAnalytics にエントロピー関数は見当たらなかった。2 状態の Shannon 和だけをここに置いた
- 退役させた重複: なし
- 確かめたこと: `--check` と `tests/test_uncertain_reveal.py`
- 未検証: 人のコメント全件、色ブロックの総数、壁コンセントの実測ジュール、人の脳の消費
