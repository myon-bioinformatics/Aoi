# 積分の種類の数学命題（事前登録）

X [@solvingforz](https://x.com/solvingforz) の Types of Integrals 図解から取り出した**数学的恒等式**を、物理エンジンや離散シミュレーションの前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ
- Maxwell / EM の流束解釈は置かない（物理閉形式が要るなら SSIS）
- 測度空間の API は複製しない（関連: `research/measure-space`）

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| I1 | 一変数 $\int_0^1 x^2\,dx=1/3$ |
| I2 | 線積分：単位円上 $f=1$ → $2\pi$ |
| I3 | ルベーグ風：単純関数と水平積み上げが一致 |
| I4 | 二重 $\iint_{[0,1]^2} xy\,dx\,dy=1/4$ |
| I5 | 流束：単位球面で $F\cdot\hat n=1$ → $4\pi$ |
| I6 | 三重 $\iiint_{[0,1]^3} xyz\,dV=1/8$ |

## 再現

```sh
python3 -S research/integral-types/integral_types_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
