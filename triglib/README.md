# triglib — Aoi trigonometry primitives

math-buff の提供元 `Aoi` として使う、stdlib のみの三角関数 API。

| 関数 | 内容 |
|---|---|
| `angle_to_trig` / `trig_to_angle` | 角 ↔ cos/sin |
| `angle_roundtrip` | 角の往復誤差 |
| `nfold` | de Moivre による n 倍角 |
| `phasor_roundtrip` | `e^{iθ}` 往復 |
| `wave_roundtrip` | 既知周波数の正弦和の合成→最小二乗復元 |
| `periodic_trace` / `polar_trace` | 周期曲線を標本し、形 `(x, y)` とほどいた波を返す |

波の復元には異なる正の周波数と、成分数の2倍＋1以上の標本が必要。直流成分は `offset` に指定する。負の振幅は正の振幅と位相の π シフトに正規化して比較する。

SSIS `sample_wave` が物理・標本化契約の正規提供元である。現状の内部合成は往復検査のためだけに使い、標本化 API の移管はこの変更に含めない。命題側は
`research/trig-core`。
