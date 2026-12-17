# 数学バイキルト (math-buff/1)

この文書は /1 の実験記録である。現在の命題付き契約・利用方法は
[数学バイキルト /2](math-propositions.md)を参照。

モデルを再学習したり、命題を重みへ注入したりする機構ではない。Aoi が
既存の数学関数への短い能力マニフェストを発行し、要求された能力だけを
テンション上限・呼出上限・マニフェスト容量上限の範囲で利用する。
命題の計算・判定は正規提供元に委譲する。LLM は任意のクライアントであり、
この入口の計算自体に推論、MiniLM、ネットワーク、新規依存は不要である。

## 責務

| テンション（最低値） | 能力 | 正規提供元 |
| --- | --- | --- |
| 0 | 同一スコープの既知観測の返却（0、false も有効） | 呼出なし |
| 5 | scalar.condition | PythDRagoras |
| 20 | collection.condition / logic.facts / statistics.proportion | PythDRagoras / OnTautoLogy / SakAnalytics |
| 50 | logic.entailment / graph.order / statistics.conditional / geometry.coordinate_error / partition.signatures | OnTautoLogy / ONTO / SakAnalytics / PythDRagoras |
| 100 | matrix.approximation / physics.harmonic_state / topology.homology / collection.cover | PythDRagoras / SciSeqInfSuites / TopOntoLogy |

親リポジトリの fleet-records.md の責務表に従い、30リポジトリ全部を
無条件に導入せず、今回の13能力に合う6提供元を選定した。
既存のQueRyu/CCCCで可搬呪文を生成・完全復元検証する。
MAKIMONOの汎用巻物入口は今回の数学関数には必要ない。
環境証跡は既存のyourselfを使用した。関数の再実装は行わない。

有限命題の entailment と有限領域分割には、提供元のLean命題への参照を
含めた。ただし形式モデルに対する定理の参照であり、Python実装の形式的
同値や全問題に対する正しさを保証しない。今回Leanは再実行していない。

## 呼出方法

Aoiのチェックアウトルートから起動する。JSONLの一行ごとに独立した要求。
テンションは最大許可レベルであり、100を指定しても他の機能は連鎖起動しない。
外部提供元を利用する場合、信頼できる既存チェックアウトのルートを
PYTHONPATHに加える。Aoiに既に含まれるPythDRagoras・SakAnalytics・QueRyuは
既存のaoi.activateで解決する。未取得の提供元は自動取得せず unavailable を返す。

```sh
python -S -m scripts.math_buff
```

```json
{"action":"catalog","tension":50}
{"action":"prepare","tension":100,"portable":true,"requests":[{"id":"a","scope":"run/1","capability":"scalar.condition","arguments":{"facts":{"x":3},"condition":{"col":"x","op":"==","value":3}}}]}
{"action":"run","tension":5,"requests":[{"id":"a","scope":"run/1","capability":"scalar.condition","arguments":{"facts":{"x":3},"condition":{"col":"x","op":"==","value":3}}}]}
```

prepareは実関数を起動せず、選択能力だけの正準JSON（実引数・観測データを
含まない）を返す。portable=trueでCCCC呪文を発行する。runのspellにその
呪文を渡す場合、同じ要求・上限に対して期待マニフェストが一致したときだけ
実行する。呪文がない場合はローカルの固定登録表から実行し圧縮器も呼ばない。
テンション0、既知観測のみなど選択能力が空なら、呪文を解凍しない。

呼出上限の既定は8（最大64）、非圧縮マニフェスト容量は既定4096 bytes
（最大16384）。要求は順番に採用し、予算内の同一スコープ・同一能力・同一
引数だけを一回のrun内で再利用する。後続要求への永続キャッシュはない。
観測を渡す場合は observation: {scope, source, value} とし、同一scope・
null以外の値のみ受理する。観測の出所と真実性の検証は呼出元の責務である。
任意のモジュール名・関数・式・コードは実行できない。
JSONL/formal contract は入力境界であり、実行時間・RAMのサンドボックスでは
ないので、信頼できるローカル提供元と管理された入力で利用する。

未知、欠測、予算不足、提供元なし、入力不正、計算失敗は区別する。
computedは関数の返却完了を意味し、反例、矛盾、閉路も含まれる。
不明はfalseや真に置き換えない。機能選択・実行はLLMを呼ばない。
自由文からの命題抽出、LLMによる能力選択の品質、学習への効果は別の検証課題。

## 2026-12-17 ローカル実行

13の固定サンプルを同じ入力で実行。全能力を比較するため max_calls=64,
max_pack_bytes=16384 とした。冷・温は新規Pythonプロセスでの1回目と
同一プロセスの2回目のrun内部wall time（準備・検証込み）。単回観測で、
起動後のキャッシュやOSキャッシュが異なるため、統計的な性能差ではない。

| テンション | 実関数呼出 | 計算済み | 不明 | 上限で未実行 | マニフェスト B | 呪文 B | 冷 ms | 温 ms |
| --: | --: | --: | --: | --: | --: | --: | --: | --: |
| 0 | 0 | 0 | 0 | 13 | 0 | 0 | 0.347 | 0.226 |
| 5 | 1 | 1 | 0 | 12 | 369 | 388 | 180.865 | 1.274 |
| 20 | 4 | 3 | 1 | 9 | 1403 | 863 | 124.656 | 1.246 |
| 50 | 9 | 8 | 1 | 4 | 3483 | 1727 | 179.853 | 2.602 |
| 100 | 13 | 12 | 1 | 0 | 4769 | 2263 | 146.459 | 4.131 |

全段階のLLM呼出数は実装が記録した0。実LLMトークン数、自由文判定精度、
RAM、Jは本実験では未計測。バイト数からトークン削減や消費エネルギー削減を
推定しない。テンション5の呪文は非圧縮マニフェストより大きいので、
可搬性が不要であれば直接実行する方が妥当である。

証跡: [math-buff-20261217.jsonl](../evidence/math-buff-20261217.jsonl)。
提供元SHA・Aoiの基底SHAと変更ソースハッシュ、環境、実入力、実出力、計測値を
保存した。Aoiの測定時ワークツリーは変更中。モジュールファイルSHAは個々の
関数の出所目印であり、推移依存全体の署名ではない。

## 回帰試験

```sh
python -S -m unittest discover -s tests -p 'test_math_buff.py'
# 外部4提供元の既存チェックアウトをPYTHONPATHへ加えた環境で実行
AOI_MATH_BUFF_EXTERNAL=1 python -S -m unittest discover -s tests -p 'test_math_buff.py'
```

通常CIでは同梱提供元と負例を試験する。外部4リポジトリを自動取得する
新規ワークフローは設けない。外部機能は上記明示環境で実行・検証した。
