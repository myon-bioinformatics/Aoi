# 留数定理の数学命題（FFSS から譲渡）

円周積分の恒等式（Cauchy・単純極・複数極・ローラン n=−1）を Aoi research に事前登録する。

- 数学命題の正本: ここ（Aoi）
- 静止投影の名残: [FFSS residue docs](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/main/docs/residue-theorem.md)（拡大しない）
- 物理閉形式は不要（複素解析の恒等式）

## 再現

```sh
python3 -S research/residue-theorem/residue_math.py --check
```

回帰比較（SSIS calculus を正本として使い、FFSS の静止図は変更しない）:

```sh
python3 -S research/residue-theorem/residue_math.py --check --ssis ../SciSeqInfSuites
```

近接極の角度付近へ標本を寄せる。二つの Simpson 格子で同じ標本を再利用し、
円周積分自体を数値計算する。留数の和は検算にのみ使用する。表示される誤差は
絶対誤差であり、評価回数に上限を設けるが、任意の入力で精度を保証するものではない。
比較用計測時間は各手法の単発実行時間である。
