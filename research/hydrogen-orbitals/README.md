# 水素軌道の節（事前登録）

mathemetica の水素波動関数から取り出した恒等式。測定実験ではない。

図の 20 状態は `m >= 0` の実軌道で、`n = 1..4`。動径の節は `n - l - 1`。赤道面では `l - m` が奇数の状態が消える。

| id | 主張 |
|---|---|
| HO1 | 図の状態は 20 |
| HO2 | 動径節は `n - l - 1` |
| HO3 | 赤道で消えるのは `l - m` が奇数のとき |

閉形式の所有者は SciSeqInfSuites `ssislib/hydrogen_orbital_reference.py`。ここは恒等式の判定。体積レンダラも切断平面の動画も書かない。

```sh
python3 -S research/hydrogen-orbitals/hydrogen_orbitals_math.py --check
python3 -S research/hydrogen-orbitals/hydrogen_orbitals_math.py --check --ssis /path/to/SciSeqInfSuites
```
