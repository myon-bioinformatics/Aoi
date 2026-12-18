# 矩形ビリヤードの展開（N 回反射 → X 通り）

角からの射影を格子点 `(m, n)`（`gcd=1`）に写す。反射回数は `N = m + n − 2`。ポケットは奇偶で決まる（NE: 両奇数）。入射角・反射角・経路凡例は持たず、組合せ `(m, n)` と個数 `X` だけを返す。

- 数学命題の正本: ここ（Aoi）
- 関連: 無理数傾きの非閉軌道は [`research/pi-irrational-orbit`](../pi-irrational-orbit/)（複製しない）
- 物理閉形式・静止アニメは不要（組合せ幾何の恒等式）

## API

```text
count_ways(N, pocket="NE") → X
lattice_ways(N, pocket="NE") → [(m, n), ...]
```

教科書例: `N=10`, `pocket=NE` → `X=4`（`(1,11), (5,7), (7,5), (11,1)`）。

## 再現

```sh
python3 -S research/billiard-unfolding/billiard_unfolding_math.py --check
python3 -S research/billiard-unfolding/billiard_unfolding_math.py --n 10
python3 -S research/billiard-unfolding/billiard_unfolding_math.py --table
```
