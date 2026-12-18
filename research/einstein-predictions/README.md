# Einstein 予測の数学命題（事前登録）

X の Einstein 一般相対論予測まとめから取り出した**数学的恒等式**を、物理エンジンや離散シミュレーションの前に命題として固定する。

- 物理の閉じた式は [SciSeqInfSuites `einstein_gr_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/main/ssislib/einstein_gr_reference.py)
- 離散受入と静止投影は [FluidFullSpeedSimulation](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation)
- ここ（Aoi research）は命題の事前登録と、SSIS 数値に対する判定だけ

観測の有無（レンズ・重力波など）は命題に含めない。白ホール／ワームホールはカタログ上の未確認フラグのみ。

## 命題

| id | 主張 |
|---|---|
| E1 | $d\tau/dt=\sqrt{1-\beta^2}$（$\lvert\beta\rvert<1$） |
| E2 | $r_s=2GM/c^2$ |
| E3 | 影／地平線比 $=\sqrt{27}/2$ |
| E4 | 白ホール・ワームホールは unconfirmed が 2 件 |
| E5 | 一定 $\beta$ で $\tau=\int\sqrt{1-\beta^2}\,dt$（SSIS Simpson） |
| E6 | $d/d\beta\,\sqrt{1-\beta^2}=-\beta/\sqrt{1-\beta^2}$（SSIS 中心差分） |

物理の閉形式でも微分・積分が要るときは入試範囲に縛らず、SSIS `calculus` をそのまま使う。

## 再現

Sibling checkout of SciSeqInfSuites that contains `ssislib/einstein_gr_reference.py`.

```sh
python3 -S research/einstein-predictions/einstein_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
