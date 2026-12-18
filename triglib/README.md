# triglib — Aoi trigonometry primitives

math-buff の提供元 `Aoi` として使う、stdlib のみの三角関数 API。

| 関数 | 内容 |
|---|---|
| `angle_to_trig` / `trig_to_angle` | 角 ↔ cos/sin |
| `angle_roundtrip` | 角の往復誤差 |
| `nfold` | de Moivre による n 倍角 |
| `phasor_roundtrip` | `e^{iθ}` 往復 |
| `wave_roundtrip` | 既知周波数の正弦和の合成→最小二乗復元 |

SSIS `sample_wave`（物理・標本化契約）は複製しない。命題側は
`research/trig-core`。
