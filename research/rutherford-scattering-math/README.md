# ラザフォード散乱の三角命題（事前登録）

ラザフォード散乱の**三角／代数恒等式**を、モンテカルロ軌道の前に命題として固定する。

- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ
- モンテカルロ・粒子追跡シミュレーションは置かない
- $\tan(\theta/2)=\kappa/(2b\cdot\mathrm{KE})$ の変形と $N\propto 1/\sin^4(\theta/2)$ の正値・単調のみ

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| R1 | $\tan(\theta/2)=\kappa/(2b\cdot\mathrm{KE})$ の固定値と往復 |
| R2 | $b=\kappa/(2\mathrm{KE}\tan(\theta/2))$ が衝突パラメータを復元 |
| R3 | 複数標本で変形がインボリューション |
| R4 | $1/\sin^4(\theta/2)$ は $(0,\pi)$ で正 |
| R5 | $1/\sin^4(\theta/2)$ は $(0,\pi)$ で厳密減少 |
| R6 | 固定角の閉形式検算 |

## 再現

```sh
python3 -S research/rutherford-scattering-math/rutherford_scattering_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
