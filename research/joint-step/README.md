# 関節の二次ステップ（事前登録）

ahm3dhub の関節の図から取り出した恒等式。測定実験ではない。

自然振動数 10 rad/s、目標 90 度、許容 ±2 度。不足減衰 `ζ = 0.3` の最初の山は 123.5 度に丸まる。不足減衰は臨界減衰より先に帯へ入るが、整定は遅い。臨界減衰に行き過ぎはない。

| id | 主張 |
|---|---|
| JS1 | 不足減衰の山は 123.5 度に丸まる |
| JS2 | 表示の時刻は 0.19 s < 0.57 s < 1.12 s |
| JS3 | 不足減衰の山は目標より高い |

閉形式の所有者は SciSeqInfSuites `ssislib/joint_step_reference.py`。腕の動画は書かない。

```sh
python3 -S research/joint-step/joint_step_math.py --check
python3 -S research/joint-step/joint_step_math.py --check --ssis /path/to/SciSeqInfSuites
```
