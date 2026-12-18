# 三角関数の汎用命題束（事前登録）

命題が個別に来る前に、平面・複素・球面の**機械的に再利用できる恒等式**を
stdlib だけで固定する。テーマ固有の物理閉形式や離散シミュは置かない。

- ここ（Aoi research）は命題の事前登録と数値判定だけ
- `euler-formula` の E1–E5（単位円投影）と `hamilton-algebra` の H1–H4
  （四元数）は複製しない；本束は半角〜n倍角・変換・微積・±複素・ω・球面へ延ばす
- 物理閉形式 → SSIS、離散保存 → FFSS

結果を見て基準を動かさない。アニメーションは書かない。

## 命題

| id | 主張 |
|---|---|
| G1 | 半角・二倍角・三倍角 |
| G2 | n倍角（de Moivre / Chebyshev / 1τ の n 乗根） |
| G3 | 加法定理 |
| G4 | 角 ↔ 三角関数の往復（含 atan2） |
| G5 | n 階導関数サイクルと定積分の閉形式 |
| G6 | ±複素（虚引数 ↔ 双曲、一般 z） |
| G7 | ±ω（根の和・共役、SO(2)≅U(1)） |
| G8 | 球面三角（正弦・余弦・Napier） |
| G9 | 既知周波数の波の可逆往復（`triglib.wave_roundtrip`） |

math-buff 能力: `trig.angle_to_trig` / `trig.trig_to_angle` /
`trig.angle_roundtrip` / `trig.nfold` / `trig.phasor_roundtrip` /
`trig.wave_roundtrip`（提供元 Aoi / `triglib`）。

## 再現

```sh
python3 -S research/trig-core/trig_core_math.py --check
```

終了コード 0 = 事前登録の命題がすべて通った。1 = どれかが外れた。
