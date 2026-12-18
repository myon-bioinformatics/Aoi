# Klein–Gordon 分散関係の数学命題（事前登録）

X [@matheorems](https://x.com/matheorems/status/2133697245862088904) の Klein–Gordon / 分散解説から取り出した**数学的恒等式**を、物理エンジンや離散シミュレーションの前に命題として固定する。

- 物理の閉じた式・分散参照モジュールは [SciSeqInfSuites](https://github.com/myon-bioinformatics/SciSeqInfSuites) の役割（本 PR は stdlib 恒等式のみ；任意の `--ssis` は後続）
- 波束の静止投影・離散シミュレーションは [FluidFullSpeedSimulation](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation) の役割
- ここ（Aoi research）は命題の事前登録と、stdlib `math` による判定だけ

結果を見て基準を動かさない。アニメーション再生は書かない。

## 命題

| id | 主張 |
|---|---|
| K1 | $\omega(k)=\sqrt{c^2 k^2+\mu^2}$（$\mu=mc^2/\hbar$、自然単位では $\mu=m$） |
| K2 | $v_g=d\omega/dk$ は閉形式 $c^2 k/\omega$ と中心差分で一致 |
| K3 | 質量ありで $v_p\cdot v_g=c^2$（表示 $\approx 1.41c$ / $\approx 0.71c$） |
| K4 | $m=0$ なら $v_p=v_g=c$（非分散） |
| K5 | $E=\hbar\omega$、$p=\hbar k$ のもと $E^2-p^2 c^2-m^2 c^4=0$ |

物理の閉形式でも微分が要るときは入試範囲に縛らず、中心差分をそのまま使う。

## 再現

```sh
python3 -S research/klein-gordon-dispersion/klein_gordon_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
