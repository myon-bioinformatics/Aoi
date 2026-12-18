# Bernoulli 流線の数学命題（事前登録）

X の Bernoulli / 翼型対比動画から取り出した**数学的恒等式**を、物理エンジンや離散シミュレーションの前に命題として固定する。

- 物理の閉じた式・円柱ポテンシャルの数値は [SciSeqInfSuites `bernoulli_potential_flow_reference`](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/main/ssislib/bernoulli_potential_flow_reference.py)
- 保存則・バイパスの離散受入と静止投影は [FluidFullSpeedSimulation E38](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation)
- ここ（Aoi research）は命題の事前登録と、SSIS 数値に対する判定だけ

結果を見て基準を動かさない。粘性伴流の抗力は命題に含めない（ダランベールは非粘性の主張）。

## 命題

| id | 主張 |
|---|---|
| B1 | 同じ流線上の 2 点で $H=p+\tfrac12\rho v^2+\rho g h$ は一致する |
| B2 | 同じ高さなら $C_p=1-(v/U)^2$ |
| B3 | 非循環円柱のよどみ点で $C_p=1$、赤道で $C_p=-3$ |
| B4 | 非循環円柱の $C_d=0$（ダランベール） |
| B5 | 循環 $\Gamma$ のとき揚力（単位スパン）は $\rho U\Gamma$ |
| B6 | Bernoulli グリッパの隙間で $v_r=Q/(2\pi r h)$、$\Delta p=\tfrac12\rho v_r^2$ |
| B7 | パッド吸引力 $F=(\rho Q^2/(4\pi h^2))\ln(R/r_0)$（非粘性放射流） |

機械式チャック（平行・磁気・針など）は命題に含めない。流体の閉じた式だけを SSIS に委ねる。

## 再現

Sibling checkout of SciSeqInfSuites on a revision that contains
`ssislib/bernoulli_potential_flow_reference.py`（PR #296 以降の main）。

```sh
python3 -S research/bernoulli-streamline/bernoulli_math.py \
  --ssis ../SciSeqInfSuites --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
