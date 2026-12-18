# 測度空間・外測度は上から（FFSS から譲渡）

測度空間レッスンの数学命題。外測度 μ* は被覆和の inf で**上から**評価する（「下から」ではない）。
有限個の実区間については被覆長の合併（`outer_measure_intervals`）で数値確認する。

- 数学命題の正本: ここ（Aoi）
- 静止ガイドの名残: [FFSS measure-space-guide](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/main/docs/measure-space-guide.md)

## 再現

```sh
python3 -S research/measure-space/measure_space_math.py --check
```
