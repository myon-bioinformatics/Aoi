# unitcalc: 単位付き計算（第2弾の道具）

任意の単位で計算し、次元の違反を止め、丸めで消えた分（余り・誤差 δ）を厳密な値のまま出す。標準ライブラリのみ・実装は 1 ファイル。

主な使い方は**係数探し**: 気体定数 `R_gas`・アボガドロ定数 `N_A` のような係数を、別の単位系（L·atm、cal、Torr…）で書き直したり、測定値から作った係数の次元と値が既知の定数と噛み合うかを見たりする。為替・株価は扱わない。

ここでいう「単位」は計測単位（m、J、W、円、個…）で、`docs/data-policy.md` の観測単位（チームなど）とは別のもの。結論は書かない。道具の仕様と確かめたことだけを書く。

| ファイル | 役割 |
|---|---|
| [`../unitcalc.py`](../unitcalc.py) | 実装（次元・量・単位表・構文・表示・CLI）。⏱ `--benchmark` で速さの目安（生サンプルの JSON）。標準ライブラリのみ |
| [`units-in-use.toon`](units-in-use.toon) | 🔎 SSIS・FFSS・Aoi の名前から数えた、使われている単位の一覧（192 種。数えた commit つき） |
| `tests/test_unitcalc.py` | 契約と反例（452 件。うち 2 件は兄弟リポジトリが手元にあるときだけ走る） |

```bash
python research/unitcalc.py "3 kW * 2 h -> kWh"      # 式は引用符で囲む
python research/unitcalc.py --steps "sqrt(2 m^2) -> m"  # 近似の途中式つき
printf '1 kWh -> J\n7 h // 2 h\n' | python research/unitcalc.py   # 式が無ければ 1 行 1 式
python research/unitcalc.py "R_gas -> L*atm/(mol*K)"   # 気体定数を別の単位系で
python research/unitcalc.py "1 kWh = 3.6e6 J"           # 左辺 = 右辺: 両辺の次元と値の確認
python research/unitcalc.py --dim JPY --dim item -D 'pack=12 item' '2 pack -> item'
python -m pytest tests/test_unitcalc.py -q
```

## 🧰 単位付き算出工房の入口（SSIS・FFSS の関数を単位つきで呼ぶ）

一般の名前入力 `--names` では、固定単位フィールドを完全英語単位名（`length_meters`、`specific_heat_capacity_joules_per_kilogram_per_kelvin`）で書く。旧略記は受理しない。SciSeqInfSuites（SSIS）と FluidFullSpeedSimulation（FFSS）の現役関数を直接呼ぶ `--call` は、提供元の実際の引数名（例: 音響管の `length_m`、`sound_speed_mps`）を使う別の境界である。単位付き引数を**その単位へ厳密に換算してから**関数に渡し、戻り値に単位と SI 基本単位での次元を付ける。式の計算と同じ単位表を使い、別の表は持たない。提供元の移行後は実際の完全名で呼ぶ。

```bash
python research/unitcalc.py --names length_meters specific_heat_capacity_joules_per_kilogram_per_kelvin  # 🏷 名前 → 単位（0）
python research/unitcalc.py --names spring_k  # 規則外の名前は拒否（65）
python research/unitcalc.py --path ../SciSeqInfSuites \
  --call ssislib.acoustic_pipe_reference:acoustic_pipe_harmonics 'length_m=50 cm' 'radius_m=20 mm' 'sound_speed_mps=1224 km/h'
python research/unitcalc.py --survey SSIS=../SciSeqInfSuites FFSS=../FluidFullSpeedSimulation Aoi=.   # 🔎 JSON（表は stderr）
python research/unitcalc.py --path ../SciSeqInfSuites --sweep ssislib                 # 🧹 総当たりの実測（JSON）
```

```text
$ unitcalc --names length_meters specific_heat_capacity_joules_per_kilogram_per_kelvin
🏷 length_meters → m  🧭 m
🏷 specific_heat_capacity_joules_per_kilogram_per_kelvin → J/(kg*K)  🧭 m²·s⁻²·K⁻¹
$ unitcalc --names spring_k
❌ 🏷 spring_k: 末尾に規則どおりの完全英語単位名がない
$ unitcalc --path ../SciSeqInfSuites --call ssislib.acoustic_pipe_reference:acoustic_pipe_harmonics 'length_m=50 cm' 'radius_m=20 mm' 'sound_speed_mps=1224 km/h'
▸ acoustic_pipe_harmonics(length_m=0.5, radius_m=0.02, sound_speed_mps=340.0)
  effective_length_m ≈ 0.524 m  🧭 m
  fundamental_hz ≈ 324.427480916 Hz  🧭 s⁻¹
  frequencies_hz ≈ 324.427480916, 648.854961832, 973.282442748 Hz  🧭 s⁻¹
$ unitcalc --path ../SciSeqInfSuites --call ssislib.acoustic_pipe_reference:acoustic_pipe_harmonics 'length_m=3 s'
❌ 🧭 length_m: s ≠ m（m）                                     （終了コード 65）
```

Python や Pyodide からは `unitcalc.answer("3 kW * 2 h -> kWh")` の 1 回で、名前なら単位、式なら計算結果が JSON にできる辞書で返る（`lines` が表示の行。誤りは例外でなく `ok: false`）。 引数は `text`（文字列）、`digits`（整数。1..1000 桁）、`steps`（真偽値）、`unit`（見せる単位だけを替える文字列）で、型違いも `ok: false`。

文や表で単位を見せる側には 2 つの入口があります。`unitcalc.is_unit("mL/kg")` は書かれた文字が単位かを答え、`unitcalc.si_base("km/h", "60")` は SI 基本単位で書いた文字（`≈ 16.667 m·s⁻¹`。数値がなければ `m·s⁻¹`）を返します。もう基本単位だけで書いてある単位（`kg`・`m/s²`）、数え方（`円`・`回/min`・`%`）、無次元には何も添えないので `None` です。綴りが同じで意味が複数あるもの（`pt`・`M`・`a`・`C`・`F`）にも添えません（`mol/L`・`℃` と書けば添えます）。書き手が何の量かを言えば添えます: 3 つ目の引数 `kind` に分野・量の名前（`長さ`・`印刷`・`濃度`・`時間`・`面積`・`温度`・`電気`）か、SI 基本単位での形（`m`・`s`・`K`・`mol/m³`）を渡すと、`unitcalc.si_base("pt", "12", "長さ")` は `≈ 0.0042333 m`、`unitcalc.si_base("a", "3", "m²")` は `300 m²` です。

**OLNM から**（`olnm aoi research.unitcalc …`、Aoi の中なら `python aoi.py research.unitcalc …`）: `OLNM_CHECKOUTS` に Aoi・SciSeqInfSuites・FluidFullSpeedSimulation の checkout が並んでいれば、`--path` なしで呼べる（そのパッケージを持つ checkout を探す）。

```bash
export OLNM_CHECKOUTS=/work/repos
olnm aoi research.unitcalc "3 kW * 2 h -> kWh"
olnm aoi research.unitcalc --call ssislib.acoustic_pipe_reference:acoustic_pipe_harmonics 'length_m=50 cm'
olnm aoi research.unitcalc --call fluidlib.heat_pump:simulate_heat_pump
olnm aoi research.unitcalc --sweep ssislib
```

| 引数の書き方 | 読み方 |
|---|---|
| `length_m=50 cm` | 単位つきの式。名前の単位（m）と次元が合えば厳密に換算して 0.5 を渡す。合わなければ 65 |
| `length_m=0.5` | 数だけなら、名前の単位での値（`angle_deg=30` は 30°） |
| `temp_c=300 K` | `_c` の温度は K で書いた値から 273.15 K（`T_0`）を引く。数だけなら °C の値 |
| `open_ends=2` `mode=open` `flag=true` | 単位のない引数。整数・小数・真偽・文字をそのまま渡す |
| 既定値が整数の引数 | 換算後も整数なら int のまま渡す（整数で数えるモデルを float にしない） |

戻り値は辞書のキー（入れ子は `親.子`。子に単位がなければ親の名前の単位）ごとに 1 行。SI 以外の単位は SI での値も添える（`pressure_mmhg ≈ 760 mmHg  = 101325.014435 SI  🧭 kg·m⁻¹·s⁻²`）。数を返す関数は docstring 1 行目の `[J/mol]` を単位として読む。**関数の中は float の計算なので、結果は `≈` で出し、δ は出さない**（引数の換算までが厳密）。

### 現行提供元の旧名の読み方（`--call`・`--survey`・`--sweep` の移行境界のみ）

一般入力の `--names` の規則は後述の完全英語単位名であり、以下は移行前の実在する提供元名についての説明である。

| 並び | 読み方 | 例 |
|---|---|---|
| `per` あり | 前が分子、後ろが分母（複数なら積） | `j_per_kg_k` → J/(kg·K) |
| `per` なし | 先頭が分子、残りが分母 | `j_mol_k` → J/(mol·K)、`kg_m3` → kg/m³、`l_min` → L/min |
| 積など別の読み（表 `_PRODUCT`） | 表のとおり | `kg_m2` → kg·m²、`pa_s` → Pa·s、`j_s` → J·s、`ohm_m` → Ω·m |
| 数字つき | 冪 | `m2` `m3` `s2` `cm2` `m6` |
| 1 文字（`k` `a` `c` `v` `n` `t` `h` `l` `g` `w` `f`） | 語幹に合う語があるときだけ単位 | `temperature_k` → K、`spring_k` → 読まない、`current_a` → A、`k_a` → 読まない |
| 語幹で読み替える | 濃度・モーメント・コンダクタンス・摂氏 | `acid_conc_m` → M、`ic50_nm` → nM、`bending_moment_nm` → N·m、`g_m_s` → S、`temp_c` → °C |

現行提供元で読めない名前は単位なしとして扱う（黙って当てはめない）。実量の名前が未解決なら提供元で完全名に直す。読み違いに気づいたら `tests/test_unitcalc.py` の表（読む名前 / 読まない名前）に 1 行足して直す。

### 🔎 使われている単位（2026-12-25 に数えた）

`--survey` は Python ソースを AST で読み（import しない。`vendor`・`tests` は数えない）、関数の引数名と戻り値の辞書のキーから単位を数える。結果は [`units-in-use.toon`](units-in-use.toon)（並びは SI 基本単位 → 数えた全部で使われている単位 → 名前の数の多い順）。

| | ファイル | 関数 | 名前 | 単位つきの名前 |
|---|---:|---:|---:|---:|
| SSIS `a48f8ce6` | 301 | 1499 | 3837 | 1491 |
| FFSS `cf20465a` | 284 | 1770 | 3794 | 959 |
| Aoi `3f558064` | 282 | 4567 | 5843 | 202 |

SI 基本単位そのものが付いた名前の数（SSIS / FFSS / Aoi）: m 232 / 156 / 25、kg 32 / 29 / 10、s 91 / 62 / 17、A 18 / 12 / 1、K 47 / 25 / 8、mol 9 / 3 / 1。**cd（カンデラ）は 0**（`Cd`・`cd` の名前は流量係数）。3 つとも使う単位は 40 種（SSIS と FFSS の両方が使う単位は 92 種）で、基本単位の次は m/s、J、rad/s、V、rad、Pa、Hz、1/s、W、N、Ω の順。SI に対する倍率が 1（SI 基本単位の組み合わせそのもの）の単位は 110 種。

192 種のうち unitcalc の表で次元まで読めないのは `u`（統一原子質量単位。`mass1_amu` `mass2_amu` の 2 つ）だけ。測定値の定数なので入れていない（下の「定数と係数探し」の方針）。`deg` は π の誤差球、`degC` は差としては K で、原点のずれは `--call` の換算が引く。

### 🧹 総当たりの実測（2026-12-25）

`--sweep` は、パッケージの公開関数のうち全引数に既定値があるものを 2 回ずつ呼ぶ。1 回目は既定値のまま。2 回目は単位つきの数の引数をすべて **SI 基本単位の式**（既定値 × 倍率の厳密な分数。`100 mmHg` なら `(…) kg·m⁻¹·s⁻²`）に書き直して `--call` と同じ換算を通す。戻り値の `repr` が 1 回目と違えば `different` に残し、終了コード 70。

| | 関数 | 呼べた | 単位つきの戻り値 | SI で呼び比べた関数 | 書き直した引数 | 同じ結果 | 違い |
|---|---:|---:|---:|---:|---:|---:|---:|
| SSIS `ssislib` | 273 | 272 | 216 | 216 | 742 | 216 | 0 |
| FFSS `fluidlib` | 320 | 319 | 121 | 123 | 456 | 123 | 0 |

呼べなかった 2 つ: `spatial_paths.spatial_paths`（既定値のままでは入力不足で ValueError）と、`joint_step_sim.simulate_joint_step`（`vendor/saka_metrics.py` を実行時のフォルダから探すので、FFSS の外から呼ぶと FileNotFoundError。FFSS のフォルダで呼べば通る）。Linux x86_64・CPython 3.13.18。1 回の呼び出しは 10 秒まで、標準入力は空。必須の引数がある関数は総当たりの対象外で、`--call` で引数を書いて呼ぶ。

```text
$ unitcalc "R_gas -> L*atm/(mol*K)"
≈ 0.0820573660809596 L·atm/(mol·K)
δ +3412/4053×10⁻¹⁶  (≈8.42×10⁻¹⁷) L·atm/(mol·K)
🔒 = 8.31446261815324 kg·m²·s⁻²·K⁻¹·mol⁻¹
🧭 kg·m²·s⁻²·K⁻¹·mol⁻¹ ✅
$ unitcalc "10 J / 3 s -> W"
≈ 3.33333333333333 W
δ +1/3×10⁻¹⁴  (≈3.34×10⁻¹⁵) W          ← 真の値 − 表示 = 厳密に (1/3)×10⁻¹⁴
🟰 (10/3) W                             ← 小数より短く書けるときは、丸めない分数も
🧭 kg·m²·s⁻³ ✅
$ unitcalc "6 kWh -> W"
❌ 🧭 出力の次元が合わない: 結果 kg·m²·s⁻² ≠ 単位 kg·m²·s⁻³        (終了コード 65)
```

オプション: `--digits N`（表示の有効桁、既定 15 桁）、`--bits N`（根の有効ビット、既定 64 ビット）、`--steps`（途中式）、`--json`（1 式 1 行）、`--dim NAME`（基本次元を足す）、`-D NAME=式`（単位を足す）。

## 🔒 内部の値と 👀 見せる値（接頭語の付け替え）

電卓のメモリと画面のように、計算に使う値と、見せる値を分ける。

- **🔒 内部**: SI 基本単位での厳密な分数（`si`）。接頭語はここに入らない。
- **👀 見せる値**: 内部の値 ÷ 見せる単位。`k`・`m` などの接頭語は 10 の整数乗の指数で持ち、単位を替えるたびに内部の値から割り直す。だから kg → g → mg → kg と何度替えても元の数字に戻る（`mg/mL` や `mmol^-1` の中の接頭語も同じ。乱数の値で往復をテストしている）。`kg` も `g` に接頭語が付いた単位の 1 つとして扱う。

`answer("5 mg/mL", unit="kg/L")` のように `unit` を渡すと、見せる単位だけが替わり、`si` は動かない。`parts` は見せる単位を `[{"name": "mg", "choices": ["kg", "g", "mg", …]}, "/", {"name": "mL", …}]` に分けたもので、選んだ綴りをつなぐとそのまま `unit` になる。見せる単位は、`unit` → 式の `->` → 数と単位だけの入力ならその単位 → 固有名の単位（J、W …）→ SI 基本単位の形、の順に決まる。

```text
$ unitcalc "22.4 L×mol^-1"
= 22.4 L·mol⁻¹
🔒 = 0.0224 m³·mol⁻¹
🧭 m³·mol⁻¹ ✅
```

## 🧮 原稿の部品 `calculation`（TOON）

計算を画面の部品としてではなく、表として書く。単位付き算出工房の見本も、ほかの原稿の計算も、同じ書き方を使う。

```toon
calculation:
  title: 理想気体の体積
  condition: 理想気体とみなす。
  digits: 6
  symbols[3]{symbol,label,value,unit}:
    n,物質量,2,mol
    T,温度,25,°C
    p,圧力,101325,Pa
  results[2]{symbol,label,expression,unit}:
    V,体積,n * R_gas * T / p,L
    m,モル体積,V / n,L/mol
```

| 項目 | 書くこと |
|---|---|
| `results`（必須、1〜32 行） | 上から順に計算する式。列は `expression`（必須）と、省ける `symbol`・`label`・`premise`・`unit`（見せる単位。`1` は無次元）・`expect` |
| `symbols`（32 行まで） | 値の決まった記号。列は `symbol`・`value`（数か `1/3` のような分数。16 桁以上は引用符で囲む）と、省ける `label`・`unit` |
| `title` `condition` `digits` | 題、成り立つ条件、見せる有効桁（既定 15、100 まで） |
| `counts` | 円・個のように、数えるだけの単位（`counts[2]: 円,個`） |

- 表に書いた記号は、同じ綴りの単位より優先する（`T` は温度で、テスラではない）。取り違えないよう、記号の前後の掛け算は `*` で書く。`unit` の列はいつも単位。
- 前の行の `symbol` は、丸める前の厳密な値のまま次の行で使える。
- 計算できない行は止めずに ❌ と理由を出す。`expect` に見込み（`exact` 厳密・`rounded` 表示で切った・`interval` 誤差の範囲つき・`equality` 等しい・`unequal`・`rejected` 計算できない・`name` 変数名の単位）を書くと、違ったときに ⚠️ が付き、`ok` が偽になる。

`calculate(value)` は読んだ TOON（辞書）を計算した辞書を、`calculation_markdown(value)` は Markdown の表 1 つを返す。描画はしないので、使う側の Markdown がそのまま HTML にもターミナルにも出せる。PySaiyanWeBoo の RenderMarket なら `kinds` に 1 行足す。

```python
render_market.fence_renderers(markdown=md, toon=toon, kinds={"calculation": lambda v: md.markdown_to_html(unitcalc.calculation_markdown(v), table_alignment=True)})
render_market.terminal_fence_renderers(markdown=md, toon=toon, kinds={"calculation": lambda v: md.markdown_to_terminal(unitcalc.calculation_markdown(v))})
```

### 記号と識別名を分ける

物理量の記号は式の中の短い名前であり、単位やデータの識別名とは別である。同じ P でも仕事率 W と圧力 Pa、同じ Q でも熱量 J と電荷 C がある。単位を推測して違う量に置き換えない。η・λ・ρ にも量の種類に応じた意味がある。

意味と命名を明示する原稿は、既存の `calculation` に次の列を足す。すべての行の `id` はその計算内で一意な英小文字 snake_case（数値は先頭不可、複数語はアンダースコア区切り）。`symbol` は式の中で使う記号、`label` は人が読む意味、`unit` は単位。変数の記号は物理・数学の慣例に従い、必要ならギリシャ文字（η、ρ、λ、ΔT など）を用いる。符号・大文字小文字は意味を保つ。単位の J や W を量の名前にしない。TOON では単位を別列に持つので識別名に単位を埋め込まない。固定単位を持つ新しい Python/JSON フィールドには下の完全な単位名を用いる。実行 ID や記録 ID は別の属性。

```toon
calculation:
  title: 電力量と有効なエネルギー
  condition: 一定の仕事率と一定の効率を仮定する。
  symbols[3]{id,symbol,role,label,value,unit,minimum,maximum}:
    input_power,P,variable,入力電力,100,W,0,
    duration,t,variable,使用時間,2,h,0,
    efficiency,η,constant,このモデルの効率,0.8,1,0,1
  results[3]{id,symbol,label,expression,unit}:
    input_energy,E,入力エネルギー,P*t,J
    useful_energy,E_u,有効エネルギー,η*E,J
    energy_loss,E_l,損失エネルギー,E-E_u,J
```

- `role: variable` は入力変数、`role: constant` は選んだ条件内で固定する値（この例の効率など、普遍的な物理定数とは限らない）。結果の区分は表から自動で決まる。
- `symbol` は計算のスコープ内の束縛、`id` はグラフの行識別子。記号を変え、式も同時に変えれば、同じ `id` と値・依存関係を保つ。別の文書は別のスコープであり、同じ文字だけで量を同一視しない。
- 既存の短い原稿はそのまま読める。新しい列を使うときは全行に `id`・`label` を書き、入力行に `role` を書く。必要なら `minimum`・`maximum` に同じ単位での数値の上下限（端を含む）を書き、入力を検査する。未定義・重複した名前は拒否する。`id` は式中の代入名ではない。
- SI の定義定数（`k_B` など）や標準重力 `g_n`、円周率は既存の定数表から参照する。原稿で値をコピーせず、参照した定数を別列に出す。π は近似範囲を保つ。

### 英語名とアンダースコアの命名規則

| 場所 | 規則 | 例 |
| --- | --- | --- |
| `id`・データの意味 | 小文字の英単語を単一アンダースコアでつなぐ。大文字・先頭末尾のアンダースコア・連続アンダースコアを認めない。数字は先頭に置かない。単語の意味の適否は書き手が確認し、検査は綴りの形と一意性を確認する。 | `estimated_energy` |
| `symbol` | その計算内で意味を定義した数学・物理の記号。大文字・小文字・ギリシャ文字・添字を使い分ける。アンダースコアは数学的な添字の表記であり、英語名や単位の区切りではない。 | E, Q, η, E_u |
| `unit` | SI 記号または式。大文字・小文字を保つ。 | J, W, s, J/(kg*K) |
| 固定単位の新しいフィールド（別の unit 列がない場合） | 量の名前の末尾に、省略しない英語の単位名を単一アンダースコアで付ける。分子は複数形、分母は単数形（hertz・siemens・percent は同形）。 | `estimated_energy_joules`、`measured_energy_joules`、`power_watts`、`duration_seconds` |

- 単位の積は `_times_`、分母の各因子は `_per_`、直前の単位の2乗・3乗は `_squared`・`_cubed`。語を並べるだけで積・商を推定しない。積は分子で、分母はそれぞれ `_per_` で示す。これらの語は固定単位フィールドの単位式で予約する。
- `torque_newtons_times_meters` → N·m、`specific_heat_capacity_joules_per_kilogram_per_kelvin` → J/(kg·K)、`acceleration_meters_per_second_squared` → m/s²。`energy_joules_per_kg` の混在や `energy_joules_seconds` の暗黙の積は拒否する。
- 推定と実測は別の意味で命名する。未観測を 0 にしない。単位の欄を持つ TOON では id に単位名を足さず、量の意味と単位を別に置く。
- 一般の電卓入力と `--names` では省略フィールド名（`energy_j` 等）を受理しない。過去のログ原本を改名することとは別である。新しい名前と古い省略名を混在させて単位を推定しない。
- SSIS・FFSS 等の現役の関数の引数・戻り値を直接呼ぶ `--call`、実リポジトリを調査する `--survey`、検査する `--sweep` はまだ実際の提供元のフィールド名を参照している。この提供元境界は段階的に完全名へ移行する対象であり、一般の名前入力に旧略記を再公開しない。

### エネルギー・電力の換算で分けるべき定義

[keisan のエネルギー換算](https://keisan.site/ja/exec/system/1236239547)・[電力換算](https://keisan.site/ja/exec/system/1305510551)を参考に、換算値を [NIST SP 811 表 B.8](https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors/nist-guide-si-appendix-b8) と [BIPM の SI 定義](https://www.bipm.org/en/measurement-units/si-defining-constants) に照合した。keisan の数式・表示をそのまま転載しない。

| 式 | 照合値・条件 |
| --- | --- |
| `1 kcal_th -> J` | 4184 J（熱化学カロリー。従来の kcal と同じ） |
| `1 kcal_IT -> J` | 4186.8 J（国際蒸気表カロリー） |
| `1 kWh -> J` | 3600000 J |
| `1 eV -> J` | SI 定義の厳密値 1.602176634×10⁻¹⁹ J |
| `1 atm*1 L -> J` | 101.325 J（圧力×体積）。atm だけから J は求めない。 |
| `10*log10(1 W/(1 mW))` | 30（1 mW を基準とした dBm の数値。正の電力比） |
| `75 kgf*m/s -> W` | 735.49875 W（仏馬力）。hp を一意な単位にしない。 |

表示桁は実際の厳密な値・包含範囲と区別する。単位（J と N·m は同次元）だけでは物理量の意味（例：エネルギーとトルク）は決まらない。記号と識別名・前提を明示する。

### 🕸️ 同じ原稿をグラフとして読む

`calculate(value)` の答えには、どの列が何かを書いた `graph` と、行ごとの `uses`（式に出た表の記号）・`constants`（物理定数）・`shown_unit`（見せる単位）が付く。ONTO の [`knowledgegraph.table_graph`](https://github.com/myon-bioinformatics/ONTO/blob/main/ontolib/knowledgegraph.py) に渡すと、量・定数・単位がノード、「この量はこの量から求まる」（`uses`）と「この単位で見せる」（`measuredIn`）が辺になる。原稿に書き足すものはない。

```python
graph = knowledgegraph.table_graph(unitcalc.calculate(value), scope="ac-transmission")   # ac-transmission/V のように、原稿ごとに別のノード
print(ontology.turtle(graph))
```

## ✍️ 書き方

同じ意味の書き方は `plain()` が 1 つにそろえてから読む。

| 書き方 | 読み方 |
|---|---|
| `L*mol^-1` `L×mol⁻¹` `L✖️mol^-1` `L·mol^-1` `L・mol^-1` `L mol^-1` `L.mol^-1` | 積（SI の書き方では空白も積） |
| `L/mol` `L÷mol` `L➗mol` `Ｌ／ｍｏｌ` | 商 |
| `^-1` `⁻¹` `^(-1)` `^{-1}` `**-1` | 負の指数（`2¹⁻³` は 2^(1-3)、値を決めた記号なら `10^-n`） |
| `㎏` `㎡` `㎎/㎖` `ml` `m3` `kΩ` `5 [m/s]` `5 分` `5 kilograms` `3 ミリリットル` | 単位の別の綴り |
| `1.5×10^3 s` `1.5×10³ s` | 1 つの数（`6 m / 2×10^3 s` は 6 m ÷ 2000 s）。`1.5*10^3 s` は掛け算 |
| `1,000 m` `50%` `5 ‰` `30°` `30′` `√2 m` `½ m` `2½ m` `¹²/₉₇ m` `2¹/₇ m` | 数と記号の書き方 |
| `5 kg in g` `5 kg to g` `5 kg → g` | 換算（`5 in` はインチ） |
| `I = 2 A; R = 3 ohm; V = I*R` | 値に名前を付けて続ける。`m` `V` `T` のような単位の綴りは、値の名前にはできない（最後の式の左辺は、答えの名前として書ける） |
| `25 °C -> °F` `25 °C + 5 K` `30 °C - 20 °C` | 温度。内部は K（`25 °C` は 298.15 K）。差は K で出る |

2 通りに読めるもの（`J/mol K`、`L mol-1`、`2 * 20 °C`）と、値が決まらないもの（`gal` `hp` `rpm` `dB`）は計算しないで止め、`try` に計算できる書き直しを出す（`I` のような量の記号や、`kol` のような打ち間違いも同じ）。読み替えて答えることはしない。

SI の基本単位 7・固有名の組立単位 22・接頭語 24（2022 年の Q R r q を含む）をすべて読む。Q R r q は、`RT` や `qt` と紛れないよう m g s J W Hz Pa eV mol にだけ付く。

## 🐺 ほかの計算サービスへ

測定値（電子の質量など）や、国で値の違う単位は表に入れない。`ask` に、unitcalc の記号を知らないサービスへ渡せる英語の綴り（`R_gas` → `molar gas constant`、`->` → `to`）が付く。渡し方は MAKIMONO の `wolfram` が持つ。

## 量と計算の規則

量は 中心 `m` ± 半径 `r`（どちらも厳密な有理数 `Fraction`）と次元からなる。`r = 0` が厳密な値。

| 操作 | 規則 |
|---|---|
| `+` `-` | 次元が同じものだけ。違えば 65（`🧭 m ≠ s`）。半径は足す |
| `左辺 = 右辺` | 次元が違えば 65。一致すれば、両辺とも無次元かを知らせ、値が等しいか（厳密 / 異なる / 範囲が重なって判定できない）、異なるときはどちらが大きいか（JSON の `order`: 0 等しい、1 左辺 > 右辺、-1 左辺 < 右辺）と差（厳密）を出す |
| `*` `/` | 厳密。次元は積・商。半径は `|a|·rb + |b|·ra + ra·rb`。0 を含む範囲では割らない |
| `//` `%` | 厳密な量だけ（近似値は切り捨ての境が決まらず拒否）。`a % b = a − (a // b)·b`。次元は `//` が a/b、`%` が a のまま（b が単価 `円/個` でもよい） |
| `^` | 指数は厳密な無次元の数。`^(p/q)` は根。次元の指数が整数にならなければ拒否（`√m`）。完全冪（`√(4 m²)`）は厳密 |
| 根 | 完全冪でなければ **誤差球**（真の値を必ず含む `m ± r`）。`⌊x·2^(q·k)⌋` の整数 q 乗根（`math.isqrt` / 整数 Newton）で下限・上限を取り、途中式を量に残す |
| `exp` `ln` `log10` `log2` `sin` `cos` `tan` `asin` `acos` `atan` | 無次元の数だけ。級数の打ち切りと丸めをすべて半径に数えた誤差球（`log10(1e-7)` のような整数乗は厳密）。角は rad（`sin(30°)` と書ける）。`log` は底が決まらないので断る |
| `-> 単位` | 次元が一致するときだけ換算。一致しなければ 65 |
| float | 受け付けない（`0.1 m + 0.2 m` はちょうど `0.3 m`） |

構文の注意: 数と単位は一体で、`1/3 m` は 1 ÷ (3 m)。`(1/3) m` と書く（無次元の括弧・関数の直後なら単位を続けられる）。1 文字の分数は 1 つの数で、`⅓ m` は (1/3) m、整数をつけた `2½` は帯分数の 2.5。上付き/下付きの分数（`¹²/₉₇`、桁数は問わない）も 1 つの数で、`2¹/₇` は 15/7（2¹ ÷ 7 ではない）。帯分数は分子が分母より小さいものだけで、`10²¹/₇` は 10 + ²¹/₇ とも 10²¹ ÷ 7 とも読めるので拒否し、💡 で両方を出す。分母 0 は割り算と同じ「0 で割る」。`2 ½`・`½2`・`2.5½` のように 1 つに決まらない書き方は拒否（`2 ½` には 💡 で `2½` を出す）、`T½` は今までどおり記号の名前。`10 m / 2 s` は `10 m` ÷ `2 s`、`3 m/s` は 3 (m/s)（演算子の次が単位名のときだけ単位の連なりが続く）。`J/kg*K` は左から順に (J/kg)·K、`1/mol*K` も (1/mol)·K。`2^3^2` は拒否（括弧で書く）。同じ書き方を数式として描く Ironmate の `formula_line` も同じまとまりで読む（ポートフォリオの結合テストが、描いた式を 1 行に戻して計算し直し、値を比べる）。`×` `·` `÷` `−` `→` と上付き指数（`m²` `s⁻¹`）も読める。

## δ（余りと誤差）の出し方

近似が入るのは「根・指数・対数・三角関数・π」と「有限桁での表示」だけで、どちらも黙って丸めない。

- **表示で落とした分**: 値を有効桁 `sig` で 0 方向へ切り捨て、`値 = (q + frac)×10^-s`、表示 = `q×10^-s`、**δ = frac×10^-s**（`frac` は余りの分数）。`--steps` で `(10/3)×10^14 = 333333333333333 + 1/3` の形の途中式が出る。`frac = 0` なら `=`、そうでなければ `≈` と δ の行。JSON の `mid` が厳密な値、`shown + delta = mid` がテストで厳密に成り立つ。
- **根**: 誤差球の `mid ± rad` を厳密な分数で保持し、表示は誤差半径で保証できる桁までに丸めて（中心を四捨五入） `δ ∈ [下限, 上限]` を出す（A×10^-N の形で、外向きに丸めた 3 桁）。後続の計算（掛け算・割り算・引き算）にも球のまま伝わり、`√2 − √2` は 0 と言い切らず `0 ± 2r` になる。
- **ゼロ**: 0 での割り算（0 を含む範囲での割り算も）は止めて 65 を返す。ε への置き換えはしない（置き方は別に決める。docs の方針どおり黙って埋めない）。NaN・∞ は有理数に存在しない。

## ビットに倒した所・倒さなかった所

- **次元**（倒した）: 8bit × 32 スロットを 1 つの `int` に詰め、指数 −32..31 を `e+32` で持つ。積 = `((a+b) | GUARD) − BIAS`、商 = `((a | GUARD) − b) + BIAS`。ガードビットでスロット間の桁上がり・借りを防ぎ、`& RANGE` 1 回で全スロットの範囲外（上溢れ・下溢れ）を検出する。一致判定は `int` の比較。テストは乱数のスロット単位の計算と全一致を確かめる（`test_dim_swar_matches_per_slot_arithmetic`）。
- **根・桁**（倒した）: ずらし幅はビット長から決め、`x·2^k` はシフト、10 の桁の見当は `bit_length` から（`_e10`）。
- **有理数の足し引き・掛け算**（倒さなかった）: `Fraction` に任せた。倍率がほぼ 2 の冪・10 の冪の単位でも、約分の `gcd` を自前で置き換える利得より、読みやすさと厳密さを取った。

## 定数と係数探し

SI 2019 の**定義値**から厳密に決まる定数を単位表に持つ（誤差のある測定値の定数 G、m_e、M_u などは入れていない。±σ は厳密な包含ではなく、同じ誤差球に載せると意味が変わるため）。

| 名前 | 値 |
|---|---|
| `c_0` `h_P` `k_B` `N_A` `q_e` | 299792458 m/s、6.62607015e-34 J·s、1.380649e-23 J/K、6.02214076e23 mol⁻¹、1.602176634e-19 C（すべて定義値） |
| `R_gas` `F_Far` | `N_A·k_B` = 8.31446261815324 J/(mol·K)、`N_A·q_e` = 96485.3321233100184 C/mol（定義値の積なので厳密） |
| `g_n` `T_0` | 9.80665 m/s²、273.15 K（0 °C の定義。温度の値で、差ではない） |

SI 以外の単位は表に厳密な定義値があるものを入れた（`L` `atm` `bar` `Torr` `mmHg` `cal` `eV` `Wh` `min` `h` `d` `t` `in` `ft` `yd` `mi` `lb` `pct` `ppm`、SSIS・FFSS が使う `angstrom`（`Å`）`M`（mol/L）`Eq`（電荷の当量 = mol。価数は式で掛ける）`yr`（ユリウス年 365.25 d。SSIS・FFSS と同じ））。

**π と `deg`**: `pi`（`π`）は Machin の式を整数の割り算だけで足した誤差球（既定 80 ビット刻み、`--bits` に従う）。`deg` = π/180 rad も同じ球に載るので、`180 deg -> rad` は `≈ 3.14159265358979 rad` と `δ ∈ […]` で出る。`90 deg -> deg` も「厳密に 90」とは言わない（`≈ 90.0000000000000 °`、δ は 10⁻²⁰ deg の桁）。π が入る係数は定義値から作れる: `2 * pi^5 * k_B^4 / (15 * h_P^3 * c_0^2) -> W/(m^2*K^4)` → 5.67037441918442×10⁻⁸ W/(m²·K⁴)（σ）、`h_P / (2 * pi) -> J*s` → 1.05457181764615×10⁻³⁴ J·s（ħ）。足りなければ `-D 'furlong=201.168 m'` で足す。例:

```bash
unitcalc "R_gas -> cal/(mol*K)"                       # 1.98720425864083 cal/(mol*K)
unitcalc "R_gas * T_0 / 1 atm -> L/mol"               # 標準モル体積 22.4139695450141 L/mol（δ つき）
unitcalc "(101325 Pa * 22.414 L) / (1 mol * 273.15 K) / R_gas"   # 測定値の係数 ÷ R。🧭 無次元 なら噛み合っている（≈1.0000014）
unitcalc "(101325 Pa * 22.414 L) / R_gas"             # 無次元にならない（🧭 K·mol が残る）= 係数として合っていない
unitcalc "R_gas = 8.314462618 J/(mol*K)"                # 修正前の SSIS・FFSS の R との差: Δ +1.5324×10⁻¹⁰ J/(mol·K)（10 桁で切った分）
unitcalc "F_Far = 96485.33212 C/mol"                    # 同じく F: Δ +3.3100184×10⁻⁶ C/mol
```

SSIS #360・FFSS #287 より前の float の経路では、この切った分が結果に出ていた: `--call ssislib.ideal_gas_thermo_reference:ideal_gas_pressure 'n_mol=1 mol' 'temperature_k=T_0' 'volume_m3=22.414 L'` は 101324.862323 Pa、`unitcalc "R_gas * 1 mol * T_0 / 22.414 L -> Pa"` は 101324.862324821 Pa（δ つき）。現在の SSIS・FFSS は SI 定義値の積に揃っており、前者も約 101324.862324821 Pa となる。

係数 `k`（`PV = k·nT` の `k` など）は `k = 左辺 / 右辺` で作る。次元は自動で出るので、既知の定数と同じ次元か、比が無次元かで見分けられる。値の比較は厳密な分数で行い、測定値の丸めは差として残る。

## 次元の知らせ（無次元・左辺 = 右辺）

- 結果に単位がなければ、`🧭 無次元 ✅（単位なし）` と明示する（JSON は `dimensionless: true`）。出力の単位を指定しなくても、一致する名前付きの単位（J、W …）か SI 基本単位の形で次元を出す。
- `左辺 = 右辺` は両辺の次元を並べ、一致すれば ✅、違えば 65。**両辺とも無次元**ならそう知らせる（`7 h // 2 h = 3` など）。片方だけ無次元なら次元違反。値は厳密に等しいか、異なるか（差を厳密に出す）、誤差球が重なって**判定できないか**を分けて返し、判定できないものを「等しい」とは言わない。

## SI 以外・個数・金額（買い物の例。為替は扱わない）

SI の単位も、後から足す単位も同じ仕組み（`Reg`）。`--dim` で基本次元を足し、`-D` で単位を足す。金額と個数は別の次元なので足せず、`//` と `%` で「何個買えるか・あまりいくらか」を厳密に出せる。

```bash
unitcalc --dim JPY --dim item "1000 JPY // 300 JPY/item"   # 3 item（買える個数）
unitcalc --dim JPY --dim item "1000 JPY % 300 JPY/item"    # 100 JPY（あまり）
```

割引は率（無次元）と値（金額）を**次元で区別する**。率を値として引く・値を率として掛けるのは 65 で止まる。

| やりたいこと | 式（`--dim JPY`） |
|---|---|
| 率で引く | `1000 JPY * (1 - 20 pct)` → 800 JPY |
| 値で引く | `1000 JPY - 300 JPY` → 700 JPY |
| 値 → 率 | `300 JPY / 1000 JPY -> pct` → 30 pct |
| 率 → 値 | `1000 JPY * 30 pct` → 300 JPY |
| 支払ったあとの割引値 | `1000 JPY - 700 JPY` → 300 JPY（率は上の「値 → 率」） |
| 精算済み | `1000 JPY * (1 - 20 pct) = 800 JPY` → `左辺 = 右辺（厳密） ✅`（`order` 0） |
| まだ払う分（残） | `1000 JPY * (1 - 20 pct) = 700 JPY` → `≠ 左辺 > 右辺`、`Δ +100 JPY`（`order` 1） |
| 払いすぎた分（余剰） | `1000 JPY * (1 - 20 pct) = 1000 JPY` → `≠ 左辺 < 右辺`、`Δ -200 JPY`（`order` -1） |
| 個数と率 | `3 * 298 JPY * (1 - 10 pct)` → 804.6 JPY（厳密） |

左辺を支払うべき額、右辺を支払額に置くと、差 `Δ = 左辺 − 右辺` の符号が **＋ なら残、− なら余剰**（`order` 1 / -1。精算済みは 0）になる。符号は表示で必ず付ける（金額は厳密な分数。`test_surplus_and_remaining_payment_are_recognized` と乱数の `test_settlement_state_is_consistent_for_random_payments` で確認）。通貨ごとの次元・レート・株価は入れない。`kg` や `mm` のように接頭辞つきで読める名前は、`--dim` / `-D` で上書きできない。`shrink-index`（総量 = 枚数 × 1枚の重さ）や `bigmac-ruler`（kg あたり、換算なし）への採用は別の変更で、この変更は既存コードを触らない。

## 実測

2026-11-07、Linux x86_64・CPython 3.13.18。各時間はウォームアップ後 7 回の中央値（1 回あたり）。生サンプルは `python research/unitcalc.py --benchmark` が JSON で出す。

| 項目 | 中央値 |
|---|---:|
| 次元の積（ビット詰め `d_mul`） | 0.19 µs |
| 次元の積（スロットごとに取り出して足して詰め直す素直な書き方） | 8.9 µs |
| 量 + 量 / 量 * 量 / 量 / 量（厳密、次元つき） | 約 1.0 µs |
| √2（64 ビットの誤差球） | 16 µs |
| `3 kW * 2 h -> kWh`（構文・計算・表示まで） | 53 µs（2026-12-27 の書き直し後は約 370 µs。接頭語の一覧と書き方の統一の分） |
| `10 J / 3 s -> W`（余りの δ つき） | 64 µs（同 約 390 µs） |

小規模な測定で、機械の負荷や実行順序で変わる。一般的な速さを示すものではなく、閾値も置かない。次元の積は素直な書き方の約 50 倍だが、全体の時間は量の `Fraction` 演算と表示が占める。この規模では Rust を足す理由は測れていない（足す場合の入口は、熱い所の `Q` の演算と `_cut` を 2〜3 ファイルの拡張に置き換える形で、別の変更として測ってから決める）。

## 保証範囲・できないこと

- 厳密なのは + − × ÷ // % と整数・有理数の冪まで。√・`exp`・対数・三角関数は誤差球（`--bits` で精度を変える）。`exp` の中は ±2000、`sin`・`cos`・`tan` の中は ±10⁶ rad まで。
- `Hz` と `s⁻¹`、`rad`・`sr` と無次元は同じ次元（区別しない）。`J` と `N·m` も同じ。
- 原点がずれる単位（`°C` `°F`）は、1 つの温度・温度 ± 差・温度 − 温度だけを読む。係数を掛けた °C や `J/(kg·°C)` は止めて、K での書き直しを出す。
- 単位の倍率は定義値が厳密なものだけ（SI 接頭辞と上の一覧。`cal` は熱化学カロリー、`mmHg` は 13595.1 kg/m³ × g_n × 1 mm の慣習値、`yr` はユリウス年）。`ha`・`au`・`nmi`・`kgf`・`psi`・`Ah` なども定義値。月・ガロン・馬力など定義が複数あるものは入れていない（`-D` で足せる）。π を含む `deg` だけは誤差球で、`-D` の定義には使えない。
- 名前の単位は SSIS・FFSS の命名を数えて決めた読み方で、ほかのコードの名前まで保証しない。`m_f_j_mol_m`（変性剤の m 値、J/(mol·M)）は J/(mol·m) と読み、`t_h_per_mw` は 1/MW と読む（どちらも名前だけでは決まらない）。`_c` の温度の差（`delta_temp_c`）を K で書くと 273.15 K を引いてしまうので、差は数だけで書く。
- `--call`・`--sweep` は指定した関数を実行する（`--path` のコードがそのまま動く）。信頼できる checkout にだけ使う。
- 比較演算子（`<` `>`）は未実装。誤差球どうしの比較は、重なるときに「判定できない」を返す設計が必要で、別の変更にする。
- 次元スロットは 32（SI 7 + 追加 25）。指数は −32..31。超えると 65。
- 検証した環境: Linux・CPython 3.11 と 3.13（`tests/test_unitcalc.py` 164 件）。他の版・OS は未確認。2026-12-25 の追加分（名前の単位・`--call`・`--survey`・`--sweep`・π）は Linux・CPython 3.13.18 で 321 件（兄弟リポジトリの 2 件も実行）。2026-12-27 の書き直しは同じ環境で 438 件と、SSIS の総当たり（220 関数、違い 0）。

## 終了コード

`docs/propositions.md` の 64 以上（システム側の失敗）に合わせる。判定側は数を比べ、表示の文字列を比べない。

| コード | 意味 |
|---|---|
| 0 | 計算できた（δ や誤差球が出ていても 0。値は JSON の `exact` / `delta` / `rad` で区別する） |
| 65 | 入力の誤り（構文・未知の単位・次元違反・0 での割り算・厳密でない定義など）。標準入力の複数式では、誤りの式があっても残りを計算し、最後に 65 を返す |
| 66 | 式がない |
| 70 | 内部の不変条件が破れた |

## 継続時の入口

`unitcalc.py` が実装、`tests/test_unitcalc.py` が契約と反例、`unitcalc.py --benchmark` が測定。依存を足さずに再開できる。次は、不確かさつきの測定値の定数（G、m_e など。厳密な包含とは別の意味づけが要る）、誤差球どうしの大小比較、`shrink-index` / `bigmac-ruler` での採用を、それぞれ別の変更として検討する。

2026-11-10 の main 取り込み後の確認: Linux・CPython 3.11.17 で現在の `tests/test_unitcalc.py` 185 件が通る。上記の 164 件は 2026-11-07 時点の記録。

### 入力サイズと精度の上限

CLI の `--digits` は 1..1000 桁、`--bits` は 1..4096 ビット。式は 16384 文字、数値リテラルは 3500 文字、括弧は 128 段まで。量の分子・分母と根のシフト後の中間値は 12000 ビットまでとし、巨大な冪は計算前にも検査する。超過は入力エラー 65 で、JSON バッチの後続式は継続する。高い bits と高次の根を組み合わせると中間値上限に先に達する場合がある。

通常の厳密算術は変更しないが、これらは新しい資源上限であり、以前処理できた極端な入力を制限する。CPU 時間や標準入力全体のメモリ使用量の厳密な上限、敵対的入力へのサービス隔離を保証するものではない。Python のプロセス全体の整数文字列安全制限は変更しない。

`-D` の定義中に `->` を書く場合も次元一致を検証する。定義値は SI の量として保持し、出力単位の倍率を二重に適用しない。

### 学習用の式・例の審査

`review_equation(record)` は、単一等式と記号の意味・単位・成立条件・HTTPS参照先を受け取る。記号付きの式の例は2件以上、全記号の厳密な数値リテラルを明示する。任意の下限・排他条件を検査し、すべての代入で左右の値・次元が厳密に一致する場合のみ記号と検算結果を返す。数値例の有限個の一致は一般証明ではない。HTMLやMathMLはここで生成しない。

