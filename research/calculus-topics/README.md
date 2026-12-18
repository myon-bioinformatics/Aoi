# 微積分トピックマップの数学命題（事前登録）

X [@mathemetica](https://x.com/mathemetica) の Topics of Calculus 図から取り出した**八つの題材族**を、具体的な数値・恒等チェックで命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ
- 物理閉形式は置かない（SSIS）、離散保存シミュレーションは置かない（FFSS）
- 内部ヘルパの共有は可；SSIS/FFSS への依存はしない

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| T1 | 極限と連続 |
| T2 | 導関数 |
| T3 | 導関数の応用（極値・関連変化率） |
| T4 | 積分 |
| T5 | 積分の応用（面積・累積） |
| T6 | 数列と級数 |
| T7 | 多変数の偏微分 |
| T8 | ベクトル解析（発散・線積分） |

## 再現

```sh
python3 -S research/calculus-topics/calculus_topics_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
