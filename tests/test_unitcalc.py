"""research/unitcalc: 単位付き計算。次元のビット詰め、厳密な計算、δ の厳密さ、近似の包含、次元違反の拒否。

乱数はすべて seed 固定（パラメータの seed を増やせば別の組が試せる）。係数・ε のような「試す値」は
1e-3 の刻みで決め打ちせず、A x 10^-N の A と N を乱数で選んだ複数の値で確かめる（rand_an）。
判定は数（終了コード・厳密な分数）で比べ、表示の文字列そのものは比べない。
"""
import io
import json
import random
import sys
from fractions import Fraction as F
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))
import unitcalc as u  # noqa: E402

SEEDS = range(5)
SUPD = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


@pytest.fixture
def reg(monkeypatch):
    monkeypatch.setattr(u, "PREC", 64)   # CLI の --bits がモジュールに書いた桁を、次のテストへ持ち越さない
    return u.Reg()


def ev(text, reg):
    return u.evaluate(text, reg)[0]


def same(a, b):
    """厳密に同じ量か（中心・半径・次元）。"""
    return a.m == b.m and a.r == b.r and a.d == b.d


def rand_an(rng):
    """A x 10^-N（A は 1.00..9.99、N は 1..40）。決め打ちの刻みを避けるための乱数。"""
    return F(rng.randint(100, 999), 100) * F(10) ** -rng.randint(1, 40)


def shown_value(text):
    return F(text.translate(SUPD).replace("×10", "e"))


# ---- 次元のビット詰め ----------------------------------------------------------------------------------
@pytest.mark.parametrize("seed", SEEDS)
def test_dim_swar_matches_per_slot_arithmetic(seed):
    rng = random.Random(seed)
    for _ in range(2000):
        # 端（-32, 31）も出やすいようにする
        a = [rng.choice((-32, -1, 0, 1, 31, rng.randint(-32, 31))) for _ in range(u.SLOTS)]
        b = [rng.choice((-32, -1, 0, 1, 31, rng.randint(-32, 31))) for _ in range(u.SLOTS)]
        pa, pb = u.d_pack(a), u.d_pack(b)
        for op, f in ((u.d_mul, lambda x, y: x + y), (u.d_div, lambda x, y: x - y)):
            want = [f(x, y) for x, y in zip(a, b)]
            if all(-32 <= w <= 31 for w in want):
                assert u.d_unpack(op(pa, pb)) == want          # スロット間の桁上がり・借りが無い
            else:
                with pytest.raises(u.DimRange):
                    op(pa, pb)


def test_dim_edges_and_scale():
    top, bot = u.d_pack([31] + [0] * 31), u.d_pack([-32] + [0] * 31)
    one = u.d_pack([1] + [0] * 31)
    with pytest.raises(u.DimRange):
        u.d_mul(top, one)
    with pytest.raises(u.DimRange):
        u.d_div(bot, one)
    assert u.d_unpack(u.d_mul(bot, u.d_pack([31] + [0] * 31)))[0] == -1
    two = u.d_pack([2, -4] + [0] * 30)
    assert u.d_unpack(u.d_scale(two, 1, 2))[:2] == [1, -2]
    assert u.d_unpack(u.d_scale(two, 3, 2))[:2] == [3, -6]
    with pytest.raises(u.DimFrac):
        u.d_scale(one, 1, 2)
    assert u.DIM0 == u.d_pack([0] * u.SLOTS)


# ---- SI の恒等式（すべて厳密一致） ---------------------------------------------------------------------
@pytest.mark.parametrize("lhs,rhs", [
    ("1 W*s", "1 J"), ("1 kWh", "3.6e6 J"), ("1 N*m", "1 J"), ("1 V*A", "1 W"), ("1 Pa*m^2", "1 N"),
    ("1 Hz*s", "1"), ("1 C*V", "1 J"), ("1 ohm*A", "1 V"), ("1 T*m^2", "1 Wb"), ("1 H*A", "1 Wb"),
    ("1 F*V", "1 C"), ("1 S*V", "1 A"), ("1 L", "1 dm^3"), ("1 mi", "1609.344 m"),
    ("1 eV", "1.602176634e-19 J"), ("1 cal", "4.184 J"), ("1 atm", "101325 Pa"), ("60 min", "1 h"),
    ("1 Wh", "3600 J"), ("1 t", "1000 kg"), ("1 lb", "0.45359237 kg"), ("1 µm", "1e-6 m"),
    ("1 μm", "1e-6 m"), ("1 Ω", "1 ohm"), ("1 GW*h", "3.6e12 J"), ("1 hPa", "100 Pa"),
    ("1 dam", "10 m"), ("1 kg", "1000 g"), ("1 kg*m/s^2", "1 N"), ("1 kg*m^2/s^2", "1 J"),
    ("3 m² / 3 m", "1 m"), ("2 m⁻¹ * 1 m", "2"), ("1 mi/h", "0.44704 m/s"), ("1 yd", "3 ft"),
])
def test_si_identities_are_exact(lhs, rhs, reg):
    a, b = ev(lhs, reg), ev(rhs, reg)
    assert same(a, b), (a, b)
    assert a.r == 0


def test_no_float_in_arithmetic(reg):
    assert same(ev("0.1 m + 0.2 m", reg), ev("0.3 m", reg))       # float なら 0.30000000000000004
    with pytest.raises(TypeError):
        ev("1 m", reg) + 0.5


@pytest.mark.parametrize("seed", SEEDS)
def test_tiny_increments_are_kept(seed, reg):
    rng = random.Random(seed)
    one = ev("1 m", reg)
    for _ in range(100):
        eps = rand_an(rng)                                         # A x 10^-N
        e = u.Q(eps, u.Z, one.d)
        assert same((one + e) - one, e)                            # 1 に足した微小量が消えない
        assert same((one + e) - e, one)


@pytest.mark.parametrize("seed", SEEDS)
def test_arithmetic_laws_hold_exactly(seed, reg):
    rng = random.Random(seed)

    def r():
        return u.Q(F(rng.randint(-10 ** 9, 10 ** 9), rng.randint(1, 10 ** 6)), u.Z, ev("1 m", reg).d)

    for _ in range(200):
        a, b, c = r(), r(), r()
        assert same((a + b) + c, a + (b + c))
        assert same(a + b, b + a)
        assert same((a * b) * c, a * (b * c))
        assert same(a * (b + c), a * b + a * c)


# ---- 次元違反は入力でも出力でも拒否する ------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "3 m + 2 s", "1 J - 1 W", "sqrt(1 m)", "2 m ^ (1/2)", "1 m ^ (2 s)", "5 degC * 2", "1 foo", "5 / 0",
    "1 m // 0 m", "(-4 m^2)^(1/2)", "1 m ^ 40", "3 m +", "3 m )", "J/mol K", "2^100000", "1e5000 m",
    "1 m // sqrt(2 m^2)", "", "3 $ m",
])
def test_bad_input_is_rejected(text, reg):
    with pytest.raises(u.CalcError):
        u.run(text, reg)


def test_output_dimension_is_enforced(reg):
    with pytest.raises(u.CalcError):
        u.run("6 kWh -> W", reg)
    assert u.run("6 kWh -> MJ", reg)[1]["mid"] == "108/5"        # 21.6 MJ
    assert u.run("6 kW * 1 h -> kWh", reg)[1]["shown"] == "6"
    # 出力の単位が無いときは、次元が一致する名前付きの単位（なければ SI 基本単位の形）で返す
    assert u.run("6 kW * 1 h", reg)[1]["unit"] == "J"
    assert u.run("3 m * 2 kg", reg)[1]["unit"] == "kg·m"


# ---- δ: 表示で落とした分を厳密に出す ----------------------------------------------------------------------
@pytest.mark.parametrize("seed", SEEDS)
def test_delta_reconstructs_the_exact_value(seed, reg):
    rng = random.Random(seed)
    for _ in range(300):
        n, d = rng.randint(1, 10 ** rng.randint(1, 30)) * rng.choice((1, -1)), rng.randint(1, 10 ** rng.randint(1, 20))
        sig = rng.randint(3, 20)
        _, rec = u.run("%d m / %d m" % (n, d), reg, sig)
        mid, shown, delta = F(rec["mid"]), shown_value(rec["shown"]), F(rec["delta"])
        assert mid == F(n, d)
        assert shown + delta == mid                                # 表示 + δ = 真の値（厳密）
        assert delta * mid >= 0                                    # 0 方向へ切り捨てなので δ は同符号
        assert abs(delta) < abs(mid) * F(10) ** -(sig - 1)         # 最後の桁の 1 つ分より小さい
        if delta == 0:
            assert shown == mid


def test_exact_decimals_show_no_delta(reg):
    for text in ("1 eV -> J", "1 m / 8 m", "123456789 m -> m", "1 kWh -> J"):
        lines, rec = u.run(text, reg)
        assert rec["delta"] == "0" and lines[0].startswith("="), text


def test_division_remainder_is_shown(reg):
    lines, rec = u.run("10 J / 3 s -> W", reg, 15)
    assert F(rec["delta"]) == F(1, 3) * F(10) ** -14             # 10/3 = 3.33333333333333 + (1/3)x10^-14
    assert lines[0].startswith("≈") and lines[1].startswith("δ +1/3×10")
    assert F(rec["mid"]) == F(10, 3)
    _, rec = u.run("-10 J / 3 s -> W", reg, 15)
    assert F(rec["delta"]) == -F(1, 3) * F(10) ** -14


@pytest.mark.parametrize("seed", SEEDS)
def test_e10_matches_definition(seed):
    rng = random.Random(seed)
    for _ in range(1000):
        a = F(rng.randint(1, 10 ** rng.randint(1, 60)), rng.randint(1, 10 ** rng.randint(1, 60)))
        e = u._e10(a)
        assert F(10) ** e <= a < F(10) ** (e + 1)
        q, s, frac = u._cut(a, 7)
        assert 10 ** 6 <= q < 10 ** 7 and 0 <= frac < 1 and (q + frac) * F(10) ** -s == a


# ---- 根: 完全冪は厳密、そうでなければ真の値を必ず含む誤差球 ----------------------------------------------------
def test_perfect_powers_are_exact(reg):
    for text, want in (("sqrt(4 m^2)", "2 m"), ("sqrt(9/4)", "3/2"), ("cbrt(-8 m^3)", "-2 m"),
                       ("(27 m^3)^(2/3)", "9 m^2"), ("sqrt(0 m^2)", "0 m"), ("(1/4)^(1/2)", "1/2"), ("4 m^2 ^ 0", "1")):
        got = ev(text, reg)
        assert got.r == 0 and got.n == (), text
        assert same(got, ev(want, reg)), text


def test_irrational_root_is_enclosed_with_derivation(reg):
    x = ev("sqrt(2 m^2)", reg)
    assert x.r > 0 and x.d == ev("1 m", reg).d
    assert (x.m - x.r) ** 2 <= 2 <= (x.m + x.r) ** 2              # 真の √2 を含む
    assert x.r < F(1, 2 ** 62)                                    # 既定 64 ビットの精度
    assert len(x.n) == 1 and "√" in x.n[0]
    lines, rec = u.run("sqrt(2 m^2) -> m", reg)
    assert lines[0].startswith("≈") and lines[1].startswith("δ ∈ [") and not rec["exact"]
    assert F(rec["delta_lo"]) < F(rec["delta_hi"])               # 表示は四捨五入なので、δ は負の側にもなる


@pytest.mark.parametrize("seed", SEEDS)
def test_roots_always_contain_the_true_value(seed, reg):
    rng = random.Random(seed)
    for _ in range(150):
        x = F(rng.randint(1, 10 ** rng.randint(1, 40)), rng.randint(1, 10 ** rng.randint(1, 40)))
        q = rng.choice((2, 3, 5, 7))
        y = u._root(u.Q(x), q)
        assert (y.m - y.r) ** q <= x <= (y.m + y.r) ** q
        assert y.r <= y.m * F(1, 2 ** (u.PREC - 3))               # 相対精度が約 PREC ビット
        n = rng.randint(0, 10 ** rng.randint(1, 60))
        r = u._iroot(n, q)
        assert r ** q <= n < (r + 1) ** q                         # ⌊n^(1/q)⌋


def test_enclosures_propagate(reg):
    r2 = ev("sqrt(2)", reg)
    sq = r2 * r2
    assert (sq.m - sq.r) <= 2 <= (sq.m + sq.r) and sq.r > 0       # 2 を含むが、厳密な 2 にはならない
    inv = 1 / r2
    assert (inv.m - inv.r) ** 2 <= F(1, 2) <= (inv.m + inv.r) ** 2
    zero = r2 - r2
    assert zero.m == 0 and zero.r > 0                             # 0 と言い切らず、範囲として残す
    with pytest.raises(ZeroDivisionError):
        1 / zero                                                  # 0 を含む範囲では割らない
    with pytest.raises(u.DomainError):
        ev("sqrt(2 m^2) // 1 m", reg)


def test_precision_follows_bits(reg, monkeypatch):
    for bits in (16, 64, 200):
        monkeypatch.setattr(u, "PREC", bits)
        x = ev("sqrt(3)", reg)
        assert (x.m - x.r) ** 2 <= 3 <= (x.m + x.r) ** 2
        assert x.r < F(1, 2 ** (bits - 2))


# ---- // と %（個数販売のあまり） ---------------------------------------------------------------------------
def test_floor_division_and_remainder(reg):
    assert same(ev("7 h // 2 h", reg), ev("3", reg))
    assert same(ev("7 h % 2 h", reg), ev("1 h", reg))
    assert same(ev("-7 h // 2 h", reg), ev("-4", reg))
    assert same(ev("-7 h % 2 h", reg), ev("1 h", reg))
    assert same(ev("100 min % 1 h", reg), ev("40 min", reg))


@pytest.mark.parametrize("seed", SEEDS)
def test_divmod_identity(seed, reg):
    rng = random.Random(seed)
    for _ in range(300):
        a = u.Q(F(rng.randint(-10 ** 6, 10 ** 6), rng.randint(1, 100)), u.Z, ev("1 s", reg).d)
        b = u.Q(F(rng.randint(1, 10 ** 4), rng.randint(1, 100)), u.Z, ev("1 s", reg).d)
        assert same((a // b) * b + a % b, a)
        assert 0 <= (a % b).m < b.m


# ---- 係数探し: SI の定義値から厳密に決まる定数と、SI 以外の単位への換算 ----------------------------------------
def test_defined_constants_and_their_products_are_exact(reg):
    assert ev("R_gas", reg).m == F("8.31446261815324")             # N_A x k_B。定義値の積なので厳密
    assert ev("R_gas", reg).r == 0
    assert same(ev("R_gas", reg), ev("N_A * k_B", reg))
    assert same(ev("F_Far", reg), ev("N_A * q_e", reg))
    assert same(ev("R_gas", reg), ev("1 J/(mol*K)", reg) * F("8.31446261815324"))
    assert ev("F_Far", reg).m == F("6.02214076e23") * F("1.602176634e-19")
    assert ev("c_0", reg).m == 299792458 and ev("g_n", reg).m == F("9.80665")
    assert same(ev("k_B * T_0", reg), ev("1.380649e-23 J/K * 273.15 K", reg))   # 温度の値としての 0 °C
    with pytest.raises(u.CalcError):
        reg.define("R_gas", ev("1 m", reg))                        # 定数の名前は上書きしない
    with pytest.raises(u.CalcError):
        u.run("R_gas + 1 J", reg)                                  # 次元が違う（J/(mol·K) と J）


@pytest.mark.parametrize("target,lo,hi", [
    ("J/(mol*K)", "8.31446261815324", "8.31446261815324"),
    ("L*atm/(mol*K)", "0.082057366080959", "0.082057366080961"),    # 知られている値 0.082057366080960
    ("cal/(mol*K)", "1.98720425864082", "1.98720425864084"),
    ("L*Torr/(mol*K)", "62.36359822152", "62.36359822153"),
    ("L*mmHg/(mol*K)", "62.36358933681", "62.36358933682"),
])
def test_gas_constant_in_other_unit_systems(target, lo, hi, reg):
    _, rec = u.run("R_gas -> " + target, reg, 15)
    assert F(lo) <= F(rec["mid"]) <= F(hi)
    assert rec["exact"]                                            # 値は厳密な分数。表示だけが有限桁（δ が出る）
    assert F(rec["shown"].translate(SUPD).replace("×10", "e")) + F(rec["delta"]) == F(rec["mid"])


def test_molar_volume_and_coefficient_search(reg):
    _, rec = u.run("R_gas * T_0 / 1 atm -> L/mol", reg)             # 標準モル体積（0 °C, 1 atm）
    assert F("22.41396954") < F(rec["mid"]) < F("22.41396955")
    # 係数探し: PV = k nT の k を測定値から作ると、次元は R と一致し、値の比は 1 に近い
    k = ev("(101325 Pa * 22.414 L) / (1 mol * 273.15 K)", reg)
    assert k.d == ev("R_gas", reg).d
    ratio = k / ev("R_gas", reg)
    assert ratio.d == u.DIM0 and abs(ratio.m - 1) < F(1, 10 ** 5)
    # 定数との比が無次元なら係数として噛み合う。無次元でなければ、残った次元を知らせる
    assert u.run("(101325 Pa * 22.414 L) / (1 mol * 273.15 K) / R_gas", reg)[1]["dimensionless"] is True
    rec = u.run("(101325 Pa * 22.414 L) / R_gas", reg)[1]
    assert rec["dimensionless"] is False and rec["dim"] == "K·mol"


def test_unit_groups_in_parentheses(reg):
    assert same(ev("3 W/(m^2*K) * 2 m^2 * 5 K", reg), ev("30 W", reg))
    assert same(ev("10 m / (2 s)", reg), ev("5 m/s", reg))        # 数で始まる括弧は単位の連なりではない
    assert same(ev("2 m / (sqrt(4) s)", reg), ev("1 m/s", reg))
    assert same(ev("1 J/(kg*K)", reg), ev("1 m^2/(s^2*K)", reg))
    assert u.run("1 J/(kg*K) -> cal/(g*K)", reg)[1]["unit"] == "cal/(g*K)"
    with pytest.raises(u.CalcError):
        ev("1 J/(kg*K", reg)


# ---- SI 以外・個数・金額（買い物の例）。為替は扱わない -------------------------------------------------------
def test_added_dimensions_follow_the_same_rules(reg):
    for name in ("JPY", "item"):
        reg.add_dim(name)
    reg.define("dozen", ev("12 item", reg))
    assert same(ev("3 dozen", reg), ev("36 item", reg))
    assert same(ev("3 item * 298 JPY/item", reg), ev("894 JPY", reg))
    assert same(ev("1000 JPY // 300 JPY/item", reg), ev("3 item", reg))   # 買える個数
    assert same(ev("1000 JPY % 300 JPY/item", reg), ev("100 JPY", reg))   # あまり
    assert u.run("1000 JPY // 300 JPY/item -> dozen", reg)[1]["mid"] == "1/4"
    with pytest.raises(u.CalcError):
        u.run("1 JPY + 1 item", reg)                               # 金額と個数は足せない
    with pytest.raises(u.CalcError):
        reg.add_dim("JPY")                                         # 重複
    with pytest.raises(u.CalcError):
        reg.add_dim("m")
    with pytest.raises(u.CalcError):
        reg.add_dim("kg")                                          # 接頭辞つきで読める名前も使用済み
    with pytest.raises(u.CalcError):
        u.run("1 kJPY", reg)                                       # 追加した名前に接頭辞は付かない


def test_discount_rate_or_value_is_told_apart_by_dimension(reg):
    reg.add_dim("JPY")
    price = "1000 JPY"
    assert same(ev(price + " * (1 - 20 pct)", reg), ev("800 JPY", reg))      # 割引率（無次元）
    assert same(ev(price + " - 300 JPY", reg), ev("700 JPY", reg))           # 割引値（金額）
    assert u.run("300 JPY / " + price + " -> pct", reg)[1]["mid"] == "30"    # 値 → 率
    assert same(ev(price + " * 30 pct", reg), ev("300 JPY", reg))            # 率 → 値
    with pytest.raises(u.CalcError):
        u.run(price + " - 20 pct", reg)                            # 率を値として引かない
    with pytest.raises(u.CalcError):
        u.run(price + " * (1 - 300 JPY)", reg)                     # 値を率として掛けない
    # 支払ったあとから割引値が出る: 定価 − 支払額。率も同時に出る
    paid = ev("700 JPY", reg)
    assert same(ev(price, reg) - paid, ev("300 JPY", reg))
    rate = (ev(price, reg) - paid) / ev(price, reg)
    assert rate.d == u.DIM0 and rate.m == F(3, 10) and rate.r == 0
    # 個数と率: 3 個 x 298 円 から 10 % 引き = 804.6 円（厳密）
    assert same(ev("3 * 298 JPY * (1 - 10 pct)", reg), u.Q(F("804.6"), u.Z, ev("1 JPY", reg).d))


def test_dimension_slots_run_out(reg):
    for i in range(u.SLOTS - len(u.BASE)):
        reg.add_dim("x%d" % i)
    with pytest.raises(u.CalcError):
        reg.add_dim("one_too_many")


def test_define_must_be_exact(reg):
    with pytest.raises(u.CalcError):
        reg.define("bad", ev("sqrt(2 m^2)", reg))
    with pytest.raises(u.CalcError):
        reg.define("zero", ev("0 m", reg))
    with pytest.raises(u.CalcError):
        reg.define("kg", ev("1 m", reg))
    reg.define("furlong", ev("201.168 m", reg))
    assert same(ev("8 furlong", reg), ev("1 mi", reg))


# ---- 構文 ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text,want", [
    ("10 m / 2 s", "5 m/s"), ("10 m / (2 s)", "5 m/s"), ("3 m/s * 2 s", "6 m"), ("2 m * 3 m", "6 m^2"),
    ("2^3", "8"), ("-2^2", "-4"), ("2^-2", "1/4"), ("2 ^ 3", "8"), ("(1+2)*3 m", "9 m"), ("1e3 m", "1000 m"),
    (".5 m", "(1/2) m"), ("(1/3) m * 3", "1 m"), ("sqrt(4) m", "2 m"), ("(6 m / 3 m) kg", "2 kg"), ("3×4 m", "12 m"), ("12 m ÷ 4 s", "3 m/s"), ("6 J / s", "6 W"), ("6 J / 2 s", "3 W"),
    ("2 m^2 * 3 m", "6 m^3"), ("1 kg*m/s^2 to N", "1 N"), ("1 J/kg*K", "1 J*K/kg"), ("sqrt(16)", "4"),
    ("2 kW + 500 W", "2.5 kW"), ("2 h - 30 min", "90 min"), ("-3 m", "0 m - 3 m"),
])
def test_expression_forms(text, want, reg):
    assert same(ev(text, reg), ev(want, reg)), text


def test_one_over_three_m_binds_number_and_unit(reg):
    # '1/3 m' は 1 ÷ (3 m)。(1/3) m は括弧で書く
    assert ev("1/3 m", reg).d == ev("1/m", reg).d
    assert same(ev("(1/3) m", reg), u.Q(F(1, 3), u.Z, ev("1 m", reg).d))


# ---- コマンドライン ---------------------------------------------------------------------------------------
def cli(argv, capsys, stdin=""):
    code = u.main(argv, io.StringIO(stdin))
    out = capsys.readouterr().out
    return code, out


def test_cli_exit_codes(capsys):
    assert cli(["3 kW * 2 h -> kWh"], capsys)[0] == 0
    assert cli(["3 m + 2 s"], capsys)[0] == 65
    assert cli(["6 kWh -> W"], capsys)[0] == 65
    assert cli([""], capsys)[0] == 66
    assert cli([], capsys, stdin="\n# コメント\n")[0] == 66
    assert cli(["--dim", "m", "1 m"], capsys)[0] == 65             # 重複する次元名
    assert cli(["-D", "x=sqrt(2 m^2)", "1 m"], capsys)[0] == 65      # 厳密でない定義


def test_cli_precision_does_not_leak_to_api(capsys, monkeypatch):
    monkeypatch.setattr(u, "PREC", 80)
    before = ev("180 deg", u.Reg())
    for args, expected_code in (
        (["--bits", "200", "sqrt(2)"], 0),
        (["--bits", "4096", "2^(1/64)"], 65),
        (["--bits", "4097", "1 m"], 65),
        (["--bits", "4096", ""], 66),
    ):
        assert cli(["--json", *args], capsys)[0] == expected_code
        assert u.PREC == 80
        assert same(ev("180 deg", u.Reg()), before)
    assert ev("2 * pi^5 * k_B^4 / (15 * h_P^3 * c_0^2)", u.Reg()).r > 0


def test_cli_json_and_batch(capsys):
    code, out = cli(["--json", "3 kW * 2 h -> kWh"], capsys)
    rec = json.loads(out)
    assert code == 0 and rec["ok"] and rec["exact"] and rec["shown"] == "6" and rec["unit"] == "kWh"
    code, out = cli(["--json"], capsys, stdin="1 kWh -> J\n1 m + 1 s\n7 h // 2 h\n")
    recs = [json.loads(ln) for ln in out.splitlines()]
    assert code == 65                                              # 1 つでも誤りがあれば 65（残りは続けて計算する）
    assert [r["ok"] for r in recs] == [True, False, True]
    assert recs[0]["shown"] == "3600000" and recs[2]["mid"] == "3"


def test_cli_dim_define_and_precision(capsys):
    code, out = cli(["--json", "--dim", "JPY", "--dim", "item", "-D", "pack=12 item", "2 pack -> item"], capsys)
    assert code == 0 and json.loads(out)["mid"] == "24"
    code, out = cli(["--json", "--bits", "200", "--digits", "40", "sqrt(2)"], capsys)
    rec = json.loads(out)
    assert code == 0 and rec["notes"] and F(rec["rad"]) < F(1, 2 ** 198)
    assert abs(shown_value(rec["shown"]) ** 2 - 2) < F(10) ** -38                                          # 40 桁の四捨五入


def test_cli_steps_lists_the_derivation(capsys):
    code, out = cli(["--steps", "--json", "sqrt(2 m^2) -> m"], capsys)
    assert code == 0 and json.loads(out)["notes"]
    code, out = cli(["--steps", "10 J / 3 s -> W"], capsys)
    assert code == 0 and "🪜" in out


# ---- 次元の知らせ: 無次元（単位なし）と 左辺 = 右辺 ---------------------------------------------------------------
def test_dimensionless_results_are_reported(reg):
    for text, free in (("7 h // 2 h", True), ("3 m / 2 m", True), ("20 pct", True), ("sqrt(2)", True),
                       ("3 m", False), ("1 kWh -> J", False), ("1 Hz * 1 s", True)):
        lines, rec = u.run(text, reg)
        assert rec["dimensionless"] is free, text
        assert ("単位なし" in lines[-1]) is free, text


def test_equation_reports_dimensions_of_both_sides(reg):
    lines, rec = u.run("1 kWh = 3.6e6 J", reg)
    assert lines[1] == "左辺 = 右辺（厳密） ✅"
    assert rec["equal"] is True and rec["dimensionless"] is False and rec["dim_left"] == rec["dim_right"]
    _, rec = u.run("7 h // 2 h = 3", reg)
    assert rec["equal"] is True and rec["dimensionless"] is True and rec["dim_left"] == rec["dim_right"] == "無次元"
    _, rec = u.run("1 m / 3 m = 1/3", reg)
    assert rec["equal"] is True and rec["dimensionless"] is True
    _, rec = u.run("R_gas * T_0 * 1 mol = 101325 Pa * 22.41396954 L", reg)
    assert rec["equal"] is False and F(rec["diff_mid"]) > 0 and rec["diff_rad"] == "0"   # 厳密に異なる（差は厳密な分数）
    with pytest.raises(u.CalcError):
        u.run("1 kWh = 3.6e6 W", reg)                              # 左辺と右辺の次元が違う
    with pytest.raises(u.CalcError):
        u.run("1 m = 1", reg)                                      # 片方だけ無次元でも止まる
    with pytest.raises(u.CalcError):
        u.run("1 m = 1 m -> m", reg)                               # 等式に換算先は付けない


def test_equation_with_enclosures_never_claims_equality(reg):
    _, rec = u.run("sqrt(2) * sqrt(2) = 2", reg)
    assert rec["equal"] is None and F(rec["diff_rad"]) > 0         # 範囲が重なる = 判定できない（等しいとも言わない）
    _, rec = u.run("sqrt(2 m^2) = 1.5 m", reg)
    assert rec["equal"] is False                                   # 範囲が離れていれば異なると言える
    _, rec = u.run("sqrt(2 m^2) = 1.4 m", reg)
    assert rec["equal"] is False


def test_cli_equation_json(capsys):
    code, out = cli(["--json", "7 h // 2 h = 3"], capsys)
    rec = json.loads(out)
    assert code == 0 and rec["kind"] == "eq" and rec["equal"] is True and rec["dimensionless"] is True
    assert cli(["1 kWh = 3.6e6 W"], capsys)[0] == 65


# ---- 支払い: 精算済み・まだ払う分（残）・払いすぎた分（余剰） ------------------------------------------------------
def settle(reg, payable, paid):
    """`支払うべき額 = 支払額` を突き合わせる。order が 0 なら精算済み、1 なら残（支払うべき額 > 支払額）、
    -1 なら余剰（払いすぎ）。戻り値は (状態, 金額)。金額は厳密な分数で、残・余剰は正、精算済みは 0。"""
    _, rec = u.run("%s = %s" % (payable, paid), reg)
    assert rec["dimensionless"] is False and rec["dim_left"] == rec["dim_right"] == "JPY"
    assert rec["diff_rad"] == "0"                                  # 金額はすべて厳密
    return {0: "settled", 1: "remaining", -1: "surplus"}[rec["order"]], abs(F(rec["diff_mid"]))


@pytest.mark.parametrize("payable,paid,state,amount", [
    # 定価 1000 円、20 % 引き（率）= 800 円
    ("1000 JPY * (1 - 20 pct)", "800 JPY", "settled", 0),
    ("1000 JPY * (1 - 20 pct)", "700 JPY", "remaining", 100),
    ("1000 JPY * (1 - 20 pct)", "1000 JPY", "surplus", 200),
    # 定価 1000 円、300 円引き（値）= 700 円
    ("1000 JPY - 300 JPY", "700 JPY", "settled", 0),
    ("1000 JPY - 300 JPY", "500 JPY", "remaining", 200),
    ("1000 JPY - 300 JPY", "1000 JPY", "surplus", 300),
    # 3 個 x 298 円 から 10 % 引き = 804.6 円（小数の金額も厳密）
    ("3 item * 298 JPY/item * (1 - 10 pct)", "804.6 JPY", "settled", 0),
    ("3 item * 298 JPY/item * (1 - 10 pct)", "800 JPY", "remaining", F("4.6")),
    ("3 item * 298 JPY/item * (1 - 10 pct)", "1000 JPY", "surplus", F("195.4")),
    # 割引なし
    ("1000 JPY", "1000 JPY", "settled", 0),
    ("1000 JPY", "1 JPY", "remaining", 999),
])
def test_surplus_and_remaining_payment_are_recognized(payable, paid, state, amount, reg):
    reg.add_dim("JPY")
    reg.add_dim("item")
    assert settle(reg, payable, paid) == (state, amount)


@pytest.mark.parametrize("seed", SEEDS)
def test_settlement_state_is_consistent_for_random_payments(seed, reg):
    rng = random.Random(seed)
    reg.add_dim("JPY")
    for _ in range(200):
        price, hundredths = rng.randint(1, 10 ** 6), rng.randint(0, 10 ** 4)       # 割引率は 0.00..100.00 %
        payable = price * (1 - F(hundredths, 10 ** 4))
        paid = payable + F(rng.randint(-5 * 10 ** 5, 5 * 10 ** 5), rng.randint(1, 100))
        if rng.random() < 0.2:
            paid = payable                                                       # 精算済みも混ぜる
        want = "settled" if paid == payable else "remaining" if payable > paid else "surplus"
        got, amount = settle(reg, "%d JPY * (1 - %d.%02d pct)" % (price, *divmod(hundredths, 100)),
                             "(%d/%d) JPY" % (paid.numerator, paid.denominator))
        assert (got, amount) == (want, abs(payable - paid))


def test_settlement_rejects_mixing_rate_and_amount(reg):
    reg.add_dim("JPY")
    with pytest.raises(u.CalcError):
        u.run("1000 JPY * (1 - 20 pct) = 20 pct", reg)             # 支払うべき額（金額）と率は比べない
    with pytest.raises(u.CalcError):
        u.run("1000 JPY * (1 - 20 pct) = 800", reg)                # 単位のない数とも比べない


def test_discount_value_and_rate_come_out_after_settlement(reg):
    reg.add_dim("JPY")
    assert settle(reg, "1000 JPY * (1 - 20 pct)", "800 JPY") == ("settled", 0)
    list_price, paid = ev("1000 JPY", reg), ev("800 JPY", reg)
    assert same(list_price - paid, ev("200 JPY", reg))             # 精算済みなら 定価 − 支払額 が割引値
    rate = (list_price - paid) / list_price
    assert rate.d == u.DIM0 and rate.m == F(1, 5) and rate.r == 0  # 率も同時に出る（20 %）
    assert u.run("200 JPY / 1000 JPY -> pct", reg)[1]["mid"] == "20"


def test_cli_settlement_json(capsys):
    args = ["--dim", "JPY", "--json"]
    for expr, order in (("1000 JPY * (1 - 20 pct) = 800 JPY", 0), ("1000 JPY * (1 - 20 pct) = 700 JPY", 1),
                        ("1000 JPY * (1 - 20 pct) = 1000 JPY", -1)):
        code, out = cli(args + [expr], capsys)
        rec = json.loads(out)
        assert code == 0 and rec["order"] == order and rec["equal"] is (order == 0)
    assert cli(args + ["1000 JPY * (1 - 20 pct) = 20 pct"], capsys)[0] == 65


def test_difference_sign_is_explicit(reg):
    reg.add_dim("JPY")
    for expr, head, sign in (("1000 JPY * (1 - 20 pct) = 700 JPY", "Δ +100", 1),
                             ("1000 JPY * (1 - 20 pct) = 1000 JPY", "Δ -200", -1),
                             ("sqrt(2 m^2) = 1.5 m", "Δ ≈ -0.08", -1), ("sqrt(2 m^2) = 1.3 m", "Δ ≈ +0.1", 1)):
        lines, rec = u.run(expr, reg)
        assert any(ln.startswith(head) for ln in lines), (expr, lines)
        assert rec["order"] == sign and (F(rec["diff_mid"]) > 0) == (sign > 0)        # JSON は order と diff_mid の符号


# CLI validation and bounded failure must preserve machine-readable batch output.
def test_definition_checks_target_dimension(capsys):
    code, out = cli(["--json", "-D", "foo=1 m -> s", "1 foo"], capsys)
    assert code == 65 and not json.loads(out)["ok"]
    code, out = cli(["--json", "-D", "foo=1 m -> cm", "1 foo -> m"], capsys)
    assert code == 0 and F(json.loads(out)["mid"]) == 1


@pytest.mark.parametrize("flag,value", [("--digits", "0"), ("--digits", "-1"),
    ("--digits", "1001"), ("--bits", "0"), ("--bits", "-1"), ("--bits", "4097")])
def test_invalid_precision_is_json_input_error(flag, value, capsys):
    code, out = cli(["--json", flag, value, "sqrt(2)"], capsys)
    assert code == 65 and not json.loads(out)["ok"]


@pytest.mark.parametrize("flag,value", [("--digits", "1"), ("--digits", "1000"),
    ("--bits", "1"), ("--bits", "4096")])
def test_precision_boundaries(flag, value, capsys):
    code, out = cli(["--json", flag, value, "sqrt(2)"], capsys)
    assert code == 0 and json.loads(out)["ok"]


@pytest.mark.parametrize("bad", ["1e1000^10", "(2^10000)^10000", "9" * 3501,
    "1" * (u.MAX_EXPR_CHARS + 1), "(" * 129 + "1" + ")" * 129,
    "+" * 2000 + "1"])
def test_resource_error_continues_json_batch(bad, capsys):
    code, out = cli(["--json"], capsys, stdin=bad + "\n0.1 m + 0.2 m\n")
    rows = [json.loads(line) for line in out.splitlines()]
    assert code == 65 and [r["ok"] for r in rows] == [False, True]
    assert F(rows[1]["mid"]) == F(3, 10)


def test_large_but_bounded_exact_value(capsys):
    code, out = cli(["--json", "2^10000"], capsys)
    assert code == 0 and F(json.loads(out)["mid"]) == 2**10000


def test_root_intermediate_budget(capsys):
    code, out = cli(["--json", "--bits", "4096", "2^(1/64)"], capsys)
    assert code == 65 and not json.loads(out)["ok"]


def test_large_display_remainder_does_not_change_global_limit(capsys):
    limit = sys.get_int_max_str_digits()
    code, out = cli(["--json", "1/(2^10000+1)"], capsys)
    rec = json.loads(out)
    assert code == 0 and rec["exact"] and "/" in rec["delta"]
    assert len(rec["delta"]) > 4300
    assert sys.get_int_max_str_digits() == limit


def test_definition_rejects_equation_without_exception(capsys):
    code, out = cli(['--json', '-D', 'foo=1 m = 1 m', '1 foo'], capsys)
    assert code == 65 and not json.loads(out)['ok']


# ---- π・deg と、SSIS・FFSS が使う単位 ------------------------------------------------------------------------
PI_100 = F("3.1415926535897932384626433832795028841971693993751058209749445923078164062862089986280348253421170679")
PI_END = PI_100 + F(10) ** -100                                # 真の π は [PI_100, PI_END) の中（100 桁で切り捨て）


@pytest.mark.parametrize("bits", [8, 64, 200])
def test_pi_ball_contains_pi(bits, monkeypatch):
    monkeypatch.setattr(u, "PREC", bits)
    pi = u._pi()
    assert pi.m - pi.r <= PI_100 and PI_END <= pi.m + pi.r                     # 誤差球が真の π を含む
    assert pi.r < F(1, 2 ** bits) and pi.n                                     # 半径は bits より細かく、途中式が残る


def test_degree_is_an_enclosure_and_never_exact(reg):
    half_turn = ev("180 deg", reg)
    assert half_turn.r > 0 and abs(half_turn.m - PI_100) <= half_turn.r         # 180° = π rad（誤差球に入る）
    back = ev("90 deg", reg) / ev("deg", reg)
    assert back.r > 0 and abs(back.m - 90) <= back.r                           # deg へ戻しても「厳密」とは言わない
    _lines, rec = u.run("2 * pi * 50 Hz -> rad/s", reg)
    assert not rec["exact"] and rec["dim"] == "s⁻¹"


@pytest.mark.parametrize("lhs, rhs", [
    ("1 angstrom", "(1/10) nm"), ("1 Å", "100 pm"), ("1 M", "1000 mol/m^3"), ("5 mM", "5 mol/m^3"),
    ("24 mEq/L", "24 mmol/L"), ("1 yr", "(36525/100) d"), ("1 uL", "1 mm^3"),
])
def test_units_used_by_siblings_are_exact(lhs, rhs, reg):
    assert same(ev(lhs, reg), ev(rhs, reg))


def test_constants_with_pi_enclose_the_published_values(reg):
    """係数探し: π が入る定数（σ, ħ）は定義値と π の誤差球から作り、公表値がその近くにあることを数で見る。"""
    sigma = ev("2 * pi^5 * k_B^4 / (15 * h_P^3 * c_0^2)", reg)
    assert sigma.d == ev("W/(m^2*K^4)", reg).d and abs(sigma.m - F("5.670374419e-8")) < F("1e-17")
    hbar = ev("h_P / (2 * pi)", reg)
    assert hbar.d == ev("J*s", reg).d and abs(hbar.m - F("1.054571817e-34")) < F("1e-43")


# ---- 名前の単位（length_m, speed_mps, heat_capacity_j_per_kg_k） -----------------------------------------------
@pytest.mark.parametrize("name, unit", [
    ("length_m", "m"), ("bob_mass_kg", "kg"), ("period_s", "s"), ("current_a", "A"), ("temperature_k", "K"),
    ("amount_mol", "mol"), ("speed_mps", "m/s"), ("gravity_mps2", "m/s^2"), ("g_m_s2", "m/s^2"), ("speed_m_s", "m/s"),
    ("energy_j", "J"), ("power_w", "W"), ("force_n", "N"), ("emf_v", "V"), ("charge_c", "C"), ("capacitance_f", "F"),
    ("inductance_h", "H"), ("mutual_m_h", "H"), ("b_field_t", "T"), ("flux_wb", "Wb"), ("impedance_ohm", "ohm"),
    ("activation_energy_j_per_mol", "J/mol"), ("cv_j_mol_k", "J/(mol*K)"), ("specific_heat_j_per_kg_k", "J/(kg*K)"),
    ("conductivity_w_m_k", "W/(m*K)"), ("density_kg_m3", "kg/m^3"), ("inertia_kg_m2", "kg*m^2"),
    ("angular_momentum_z_kg_m2_s", "kg*m^2/s"), ("momentum_kg_mps", "kg*m/s"), ("viscosity_pa_s", "Pa*s"),
    ("uncertainty_product_j_s", "J*s"), ("torque_n_m", "N*m"), ("surface_tension_n_m", "N/m"),
    ("spring_k_n_per_m", "N/m"), ("bending_moment_nm", "N*m"), ("wavelength_nm", "nm"), ("ic50_nm", "nM"),
    ("km_mm", "mM"), ("pupil_mm", "mm"), ("acid_conc_m", "M"), ("c_anode_m", "M"), ("temp_c", "degC"),
    ("dry_lapse_c_per_m", "degC/m"), ("linear_density_c_per_m", "C/m"), ("tau_m_s", "s"), ("g_m_s", "S"),
    ("conductivity_s_m", "S/m"), ("conductance_ns", "nS"), ("after_ns", "ns"), ("channel_current_pa", "pA"),
    ("pressure_a_pa", "Pa"), ("mass_a_kg", "kg"), ("delta_s_j_per_mol_k", "J/(mol*K)"), ("c_m_f_per_cm2", "F/cm^2"),
    ("r_m_ohm_cm2", "ohm*cm^2"), ("i_cm_kg_m2", "kg*m^2"), ("v_cm_mps", "m/s"), ("electron_density_m3", "1/m^3"),
    ("wavenumber_1_m", "1/m"), ("decay_constant_per_s", "1/s"), ("cardiac_output_l_min", "L/min"),
    ("hco3_meq_l", "mEq/L"), ("arterial_po2_mmhg", "mmHg"), ("peripheral_resistance_mmhg_s_ml", "mmHg*s/mL"),
    ("a_pa_m6_per_mol2", "Pa*m^6/mol^2"), ("kb_k_kg_mol", "K*kg/mol"), ("angle_deg", "deg"), ("omega_rad_s", "rad/s"),
    ("duration_min", "min"), ("age_years", "yr"), ("steam_t_h", "t/h"), ("mass1_amu", "u"), ("fmol_per_ml", "fmol/mL"),
    ("speed_km_per_h", "km/h"), ("v_km_per_s", "km/s"), ("speed_mm_per_s", "mm/s"), ("density_g_per_cm3", "g/cm^3"),
    ("rate_k_per_s", "1/s"), ("rate_mm_per_s", "mM/s"),
    ("yield_g_per_l", "g/L"), ("wave_m_per_s", "m/s"), ("uptake_l_per_min", "L/min"),
])
def test_name_suffix_is_read_as_unit(name, unit):
    assert u._provider_name_unit(name)[0] == unit


@pytest.mark.parametrize("name", [
    "spring_k", "carrying_capacity_k", "sigma_k", "n_k", "k_a", "mode_n", "order_n", "alpha_m", "magnitude_m",
    "reflectance_s", "yield_x_s", "mu_s", "n_min", "x_axis_min", "by_year", "team_years", "resource_value_v",
    "relative_delta_cd", "immediate_negative_v2", "n_a0", "det_j", "magnetic_quantum_ml", "m", "_m", "length", "",
    "speed_mi_per_h", "speed_ft_per_s",                                                            # 読めない分子を落とした 1/h は答えない
])
def test_names_without_a_unit_stay_unread(name):
    assert u._provider_name_unit(name) is None                     # 係数・個数・添字の 1 文字は単位と読まない


def units_in_use():
    sys.path.insert(0, str(ROOT))
    from aoi_paths import parse_toon
    return parse_toon((ROOT / "research" / "unitcalc" / "units-in-use.toon").read_bytes())


def test_recorded_units_still_read_and_keep_their_dimension(reg):
    """--survey の記録（SSIS・FFSS・Aoi を数えた時点の一覧）: 例の名前が同じ単位に読め、次元と倍率が変わらない。"""
    doc = units_in_use()
    rows = doc["units"]
    assert [r["unit"] for r in rows[:6]] == ["m", "kg", "s", "A", "K", "mol"]      # SI 基本単位が先頭（cd は使われていない）
    assert all(r["unit"] != "cd" for r in rows) and len({r["unit"] for r in rows}) == len(rows)
    unknown = [r["unit"] for r in rows if r["dim"] is None]
    assert unknown == ["u"]                                        # 統一原子質量単位は測定値なので表に入れていない
    for r in rows:
        for name in r["examples"].split():
            assert u._provider_name_unit(name)[0] == r["unit"], name
        if r["dim"] is None:
            with pytest.raises(u.UnitError):
                u.unit_of(r["unit"], reg)
            continue
        q = u.unit_of(r["unit"], reg)
        assert reg.dim_str(q.d) == r["dim"], r["unit"]
        assert (u._fs(q.m) == r["factor"]) if not q.r else r["factor"].startswith("≈"), r["unit"]
    labels = [s["label"] for s in doc["sources"]]
    assert all(r["names"] == sum(r[x] for x in labels) for r in rows)
    assert all(len(s["commit"]) == 40 for s in doc["sources"])     # どの時点を数えたか
    assert doc["graph"] == u.survey({}, reg)["graph"]              # 🕸️ 列の意味は数える側に1回だけ書く


def test_survey_counts_names_per_source_without_importing(tmp_path, reg):
    a, b = tmp_path / "alpha", tmp_path / "beta"
    (a / "lib").mkdir(parents=True)
    (a / "vendor").mkdir()
    (a / "tests").mkdir()
    (a / ".git" / "refs" / "heads").mkdir(parents=True)
    (a / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="ascii")
    (a / ".git" / "refs" / "heads" / "main").write_text("a" * 40 + "\n", encoding="ascii")
    (a / "lib" / "pipe.py").write_text(
        "raise SystemExit('import されたら止まる')\n"
        "def pipe(length_m, speed_mps=340.0, spring_k=1.0):\n"
        "    return {'fundamental_hz': 0.0, 'angle_deg': 0.0, 'mass1_amu': 1.0}\n", encoding="utf-8")
    (a / "vendor" / "copy.py").write_text("def f(charge_c):\n    return dict(emf_v=0)\n", encoding="utf-8")
    (a / "tests" / "test_x.py").write_text("def f(power_w):\n    pass\n", encoding="utf-8")
    (a / "broken.py").write_text("def (:\n", encoding="utf-8")
    b.mkdir()
    (b / "sim.py").write_text("def sim(*, length_m=1.0, dt_s=0.1):\n    return dict(final_speed_mps=0.0)\n", encoding="utf-8")
    res = u.survey({"A": str(a), "B": str(b)}, reg)
    assert res["sources"]["A"] == {"commit": "a" * 40, "files": 1, "functions": 1, "names": 6, "with_unit": 5}
    assert res["sources"]["B"]["commit"] is None and res["sources"]["B"]["with_unit"] == 3
    rows = {r["unit"]: r for r in res["units"]}
    assert set(rows) == {"m", "m/s", "Hz", "deg", "u", "s"}        # vendor・tests・壊れたファイルは数えない
    assert [r["unit"] for r in res["units"]][:3] == ["m", "s", "m/s"]             # SI 基本単位 → 両方で使う単位 → 残り
    assert (rows["m"]["A"], rows["m"]["B"], rows["m/s"]["names"]) == (1, 1, 2)
    assert rows["u"]["dim"] is None and rows["Hz"]["dim"] == "s⁻¹" and rows["deg"]["factor"].startswith("≈")


# ---- 関数を単位つきで呼ぶ（工房の入口） ------------------------------------------------------------------------
def pipe(*, length_m=0.5, radius_m=0.02, sound_speed_mps=340.0, open_ends=2, temp_c=20.0, angle_deg=0.0, label="a"):
    """管の基本振動数と、渡された値の写し。"""
    return {"fundamental_hz": sound_speed_mps / (2 * (length_m + open_ends * 0.6 * radius_m)), "temp_c": temp_c,
            "pressure_mmhg": 760.0, "angle_deg": angle_deg, "modes_hz": [1.0, 2.0], "label": label, "open_ends": open_ends}


def stored_energy(capacitance_f=1e-6, voltage_v=5.0):
    """Return the capacitor energy [J] from ½CV²."""
    return 0.5 * capacitance_f * voltage_v ** 2


@pytest.mark.parametrize("seed", SEEDS)
def test_call_converts_arguments_exactly_before_the_float_call(seed, reg):
    rng = random.Random(seed)
    for _ in range(40):
        a, n = rng.randint(100, 999), rng.randint(0, 6)            # A x 10^-N km を m に（厳密な換算のあとで float）
        length, speed = F(a, 100) * F(10) ** -n, F(rng.randint(1000, 9999), 10)
        _lines, rec = u.call(pipe, {"length_m": "%de-%d km" % (a, n + 2), "sound_speed_mps": "(%s) km/h" % speed}, reg)
        assert rec["args"] == {"length_m": float(length * 1000), "sound_speed_mps": float(speed * 1000 / 3600)}
        got = {r["name"]: r for r in rec["results"]}
        assert got["fundamental_hz"]["value"] == pipe(**rec["args"])["fundamental_hz"]
        assert (got["fundamental_hz"]["unit"], got["fundamental_hz"]["dim"]) == ("Hz", "s⁻¹")


def test_call_reads_plain_numbers_in_the_named_unit_and_keeps_integers(reg):
    _lines, rec = u.call(pipe, {"length_m": "0.25", "angle_deg": "30", "open_ends": "1", "label": "open", "temp_c": "300 K"}, reg)
    assert rec["args"]["length_m"] == 0.25 and rec["args"]["angle_deg"] == 30.0   # 数だけ = 名前の単位での値
    assert rec["args"]["open_ends"] == 1 and type(rec["args"]["open_ends"]) is int
    assert rec["args"]["label"] == "open"                          # 単位のない文字はそのまま
    assert rec["args"]["temp_c"] == float(F(300) - F("273.15"))     # K で書いた温度から 273.15 を引く（厳密に）
    _lines, rec = u.call(pipe, {"angle_deg": "(1/2) rad"}, reg)
    assert abs(rec["args"]["angle_deg"] - 28.64788975654116) < 1e-12              # rad → deg は π の誤差球の中心
    assert type(u._argument("water_filtered_l", "(9/50) m^3", reg, like=180)) is int   # 既定値が整数なら 180 のまま


def test_call_labels_results_with_units_and_si_values(reg):
    lines, rec = u.call(pipe, {}, reg)
    got = {r["name"]: r for r in rec["results"]}
    assert (got["pressure_mmhg"]["unit"], got["pressure_mmhg"]["dim"]) == ("mmHg", "kg·m⁻¹·s⁻²")
    assert got["pressure_mmhg"]["si"] == 760.0 * float(F("133.322387415"))     # SI 以外の単位は SI での値も添える（mmHg ≠ Torr）
    assert got["temp_c"]["si"] == pytest.approx(293.15) and got["fundamental_hz"]["si"] is None   # 倍率 1 なら同じ値
    assert got["modes_hz"]["unit"] == "Hz" and got["modes_hz"]["value"] == [1.0, 2.0]
    assert got["label"]["unit"] is None and got["open_ends"]["unit"] is None
    assert len(lines) == 1 + len(rec["results"])
    nested = lambda: {"arm": {"peak_deg": 90.0, "settle_s": 1.5}, "stages_c": {"inlet": 5.0}, "note": {}}   # noqa: E731
    nested.__name__ = "nested"
    got = {r["name"]: r for r in u.call(nested, {}, reg)[1]["results"]}
    assert (got["arm.peak_deg"]["unit"], got["arm.settle_s"]["unit"]) == ("deg", "s")      # 入れ子は 親.子
    assert got["stages_c.inlet"]["unit"] == "degC" and got["stages_c.inlet"]["si"] == 278.15   # 子に単位がなければ親の単位
    assert got["note"]["unit"] is None
    _lines, rec = u.call(stored_energy, {"voltage_v": "12 V"}, reg)             # 数を返す関数は docstring の [J]
    assert rec["results"] == [{"name": "stored_energy", "value": 0.5 * 1e-6 * 144.0, "unit": "J", "dim": "kg·m²·s⁻²", "si": None}]


@pytest.mark.parametrize("args", [
    {"length_m": "3 s"}, {"sound_speed_mps": "1 m"}, {"open_ends": "2 m"}, {"temp_c": "5 m"}, {"length_m": "1 m = 1 m"},
    {"length_m": "1 m -> cm"}, {"length_m": "1 furlong"}, {"nope_m": "1 m"},
])
def test_call_rejects_wrong_dimensions_and_unknown_arguments(args, reg):
    with pytest.raises(u.CalcError):
        u.call(pipe, args, reg)


def test_sweep_compares_default_and_si_arguments(tmp_path, reg, monkeypatch):
    pkg = tmp_path / "demo_pkg"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "ok.py").write_text(
        "def tank(*, volume_l=180, pressure_mmhg=760.0, temp_c=20.0, angle_deg=30.0, n=3):\n"
        "    return {'volume_l': volume_l, 'pressure_pa': pressure_mmhg * 133.322387415, 'kelvin': temp_c + 273.15}\n"
        "def needs_argument(length_m):\n    return length_m\n"
        "def fails(length_m=1.0):\n    raise ValueError('no')\n"
        "def _private(length_m=1.0):\n    return length_m\n", encoding="utf-8")
    (pkg / "drifts.py").write_text(
        "CALLS = []\n"
        "def unstable(length_m=1.0):\n    CALLS.append(1)\n    return {'length_m': length_m + len(CALLS)}\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    res = u.sweep(u._load("demo_pkg", []), reg)
    assert (res["modules"], res["functions"], res["called"], res["with_unit"]) == (2, 3, 2, 2)
    assert (res["si_functions"], res["si_args"], res["same"]) == (2, 4, 1)      # tank は 3 引数とも SI で同じ結果
    assert res["different"] == ["drifts:unstable"] and [f[0] for f in res["failed"]] == ["ok:fails"]


def test_readme_public_name_examples(capsys):
    """The public CLI guide must not teach the provider's legacy name grammar."""
    import shlex

    readme = (ROOT / "research/unitcalc/README.md").read_text(encoding="utf-8")
    commands = [shlex.split(line, comments=True)[2:] for line in readme.splitlines()
                if line.startswith("python research/unitcalc.py --names ")]
    transcript = [shlex.split(line)[2:] for line in readme.splitlines()
                  if line.startswith("$ unitcalc --names ")]
    assert commands == transcript
    assert len(commands) == 2
    code, out = cli(["--json", *commands[0]], capsys)
    records = [json.loads(line) for line in out.splitlines()]
    assert code == 0 and [(record["unit"], record["dim"]) for record in records] == [
        ("m", "m"), ("J/(kg*K)", "m²·s⁻²·K⁻¹")]
    assert all(record["ok"] for record in records)
    code, out = cli(["--json", *commands[1]], capsys)
    assert code == 65 and [json.loads(line)["ok"] for line in out.splitlines()] == [False]


def test_cli_names_call_survey_and_sweep(tmp_path, capsys, monkeypatch):
    code, out = cli(["--json", "--names", "length_meters", "specific_heat_capacity_joules_per_kilogram_per_kelvin", "spring_k", "mass1_amu"], capsys)
    recs = [json.loads(ln) for ln in out.splitlines()]
    assert code == 65 and [r["ok"] for r in recs] == [True, True, False, False]
    assert recs[1]["unit"] == "J/(kg*K)" and recs[1]["dim"] == "m²·s⁻²·K⁻¹"
    pkg = tmp_path / "demo_cli"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "tube.py").write_text("def tube(length_m=0.5, speed_mps=340.0):\n    return {'f_hz': speed_mps / (2 * length_m)}\n",
                                 encoding="utf-8")
    monkeypatch.setattr(sys, "path", list(sys.path))
    base = ["--json", "--path", str(tmp_path)]
    code, out = cli(base + ["--call", "demo_cli.tube:tube", "length_m=25 cm"], capsys)
    rec = json.loads(out)
    assert code == 0 and rec["args"] == {"length_m": 0.25} and rec["results"][0]["value"] == 680.0
    assert cli(base + ["--call", "demo_cli.tube:tube", "length_m=25 s"], capsys)[0] == 65     # 次元違反
    assert cli(base + ["--call", "demo_cli.tube:tube", "25 cm"], capsys)[0] == 65             # 名前=式 でない
    assert cli(base + ["--call", "demo_cli.tube:nope"], capsys)[0] == 65                      # 関数がない
    code, out = cli(["--path", str(tmp_path), "--sweep", "demo_cli"], capsys)
    assert code == 0 and json.loads(out)["same"] == 1
    assert cli(["--sweep", "no_such_package_here"], capsys)[0] == 65
    code, out = cli(["--survey", "demo=" + str(pkg)], capsys)
    assert code == 0 and [r["unit"] for r in json.loads(out)["units"]] == ["m", "Hz", "m/s"]
    assert cli(["--survey"], capsys)[0] == 66


def test_call_finds_the_owner_under_olnm_checkouts_without_a_path(tmp_path, capsys, monkeypatch):
    """olnm aoi research/unitcalc.py --call …: OLNM_CHECKOUTS に並んだ checkout から、そのパッケージを持つ所を探す。"""
    pkg = tmp_path / "SomeProvider" / "demo_olnm"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "tube.py").write_text("def tube(length_m=0.5):\n    return {'half_m': length_m / 2}\n", encoding="utf-8")
    (tmp_path / "Unrelated").mkdir()
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.delenv("OLNM_CHECKOUTS", raising=False)
    assert cli(["--call", "demo_olnm.tube:tube"], capsys)[0] == 65              # 探す先がなければ読み込めない
    monkeypatch.setenv("OLNM_CHECKOUTS", str(tmp_path))
    code, out = cli(["--json", "--call", "demo_olnm.tube:tube", "length_m=30 cm"], capsys)
    assert code == 0 and json.loads(out)["results"][0]["value"] == 0.15
    code, out = cli(["--sweep", "demo_olnm"], capsys)
    assert code == 0 and json.loads(out)["same"] == 1


def test_olnm_checkout_ambiguity_and_cached_provenance(tmp_path, monkeypatch, capsys):
    # Deliberately identical names in two harmless synthetic provider checkouts.
    name = "demo_olnm_ambiguous"
    for owner in ("Alpha", "Zulu"):
        pkg = tmp_path / owner / name
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "sample.py").write_text("def sample(length_m=1):\n    return {'owner': %r, 'length_m': length_m}\n" % owner,
                                       encoding="utf-8")
    monkeypatch.setenv("OLNM_CHECKOUTS", str(tmp_path))
    monkeypatch.setattr(sys, "path", [str(tmp_path / "Alpha"), *sys.path])
    spec = name + ".sample:sample"
    try:
        code, out = cli(["--json", "--call", spec], capsys)
        assert code == 65 and "複数" in json.loads(out)["error"]
        assert name not in sys.modules
        code, out = cli(["--json", "--path", str(tmp_path / "Zulu"), "--call", spec, "length_m=30 cm"], capsys)
        rec = json.loads(out)
        assert code == 0 and rec["args"] == {"length_m": 0.3}
        assert rec["results"][0]["value"] == "Zulu"
        # Cached Zulu must not silently answer a later explicit Alpha request.
        code, out = cli(["--json", "--path", str(tmp_path / "Alpha"), "--call", spec], capsys)
        assert code == 65 and "所有checkout" in json.loads(out)["error"]
        assert sys.modules[name + ".sample"].sample()["owner"] == "Zulu"
        # Repeat in the other direction using only our temporary test module.
        for key in (name, name + ".sample"):
            sys.modules.pop(key, None)
        assert u._load(spec, [str(tmp_path / "Alpha")])()["owner"] == "Alpha"
        with pytest.raises(u.CalcError, match="所有checkout"):
            u._load(spec, [str(tmp_path / "Zulu")])
        assert sys.modules[name + ".sample"].sample()["owner"] == "Alpha"
        # With no explicit selection, distinct checkout owners remain ambiguous.
        with pytest.raises(u.CalcError, match="複数"):
            u._load(spec, [])
        with pytest.raises(u.CalcError, match="読み込めない"):
            u._load("demo_olnm_nonexistent_xyz", [])
    finally:
        for key in (name, name + ".sample"):
            sys.modules.pop(key, None)


def test_answer_is_one_json_ready_call_for_names_expressions_and_errors():
    got = u.answer("3 kW * 2 h -> kWh")
    assert got["ok"] and got["exact"] and got["shown"] == "6" and got["lines"][0] == "= 6 kWh"
    assert u.answer(" specific_heat_capacity_joules_per_kilogram_per_kelvin ")["unit"] == "J/(kg*K)"          # 名前なら単位と次元
    assert u.answer("R_gas")["dim"] == "kg·m²·s⁻²·K⁻¹·mol⁻¹"                    # 表にある名前は式として計算
    assert u.answer("sqrt(2 m^2)", steps=True)["notes"]
    for bad in ("3 m + 2 s", "", "spring_k", "1 m", "1 foo"):
        got = u.answer(bad, digits=0 if bad == "1 m" else 15)
        assert (got["ok"], bool(got["error"]), got["lines"][0][0]) == (False, True, "❌"), bad
    json.dumps(u.answer("180 deg -> rad"))                                      # そのまま JSON にできる


def test_answer_rejects_invalid_json_argument_types_and_bounds():
    for digits in (None, "2", True, False, 1.0, 1.5, 0, -1, 1001, [], {}, float("nan")):
        for text in ("1 m", "sqrt(2 m^2)", "length_m"):
            got = u.answer(text, digits=digits)
            assert got["ok"] is False and "digits" in got["error"], (text, digits)
            assert got["expr"] == text and got["lines"][0].startswith("❌")
            assert json.loads(json.dumps(got)) == got
    for text in (None, 0, 1, 1.5, True, False, [], {"expr": "1 m"}):
        got = u.answer(text)
        assert got["ok"] is False and "text" in got["error"], text
        assert got["expr"] == "" and got["lines"][0].startswith("❌")
        assert json.loads(json.dumps(got)) == got
    for steps in (None, "false", 0, 1, [], {}):
        got = u.answer("1 m", steps=steps)
        assert got["ok"] is False and "steps" in got["error"], steps
        assert got["lines"][0].startswith("❌")
        assert json.loads(json.dumps(got)) == got


def test_answer_accepts_valid_json_boundary_options():
    for digits in (1, 1000):
        for steps in (False, True):
            for text in ("1/3", "  length_meters  "):
                got = u.answer(text, digits=digits, steps=steps)
                assert got["ok"] is True, (text, digits, steps)
                assert json.loads(json.dumps(got)) == got


SIBLINGS = {"ssislib": "SciSeqInfSuites", "fluidlib": "FluidFullSpeedSimulation"}


@pytest.mark.parametrize("package", SIBLINGS)
def test_sweep_of_checked_out_siblings_finds_no_difference(package):
    """兄弟リポジトリが手元にあるときだけ: 既定値で呼べる全関数を、SI 基本単位の引数でも同じ結果になるか総当たりで確かめる。"""
    import os
    import subprocess
    env = {"ssislib": "AOI_SSIS_ROOT", "fluidlib": "AOI_FFSS_ROOT"}[package]
    root = Path(os.environ.get(env, str(ROOT.parent / SIBLINGS[package])))
    if not (root / package).is_dir():
        pytest.skip("%s is not checked out (%s)" % (SIBLINGS[package], env))
    proc = subprocess.run([sys.executable, str(ROOT / "research" / "unitcalc.py"), "--path", str(root),
                           "--sweep", package], capture_output=True, text=True, timeout=1800)
    res = json.loads(proc.stdout)
    assert proc.returncode == 0 and res["different"] == []
    assert res["same"] == res["si_functions"] > 100 and res["si_args"] > res["si_functions"]


def test_review_equation_checks_all_substitutions_dimensions_and_domain():
    import copy
    from pathlib import Path
    temp = {
        "title": "温度の換算", "condition": "絶対零度以上で、摂氏温度は数値。",
        "source": "https://www.bipm.org/en/publications/si-brochure",
        "equation": "T/K=t+273.15",
        "symbols": [{"symbol":"T","label":"熱力学温度","unit":"K","minimum":"0"},
                    {"symbol":"t","label":"セルシウス温度の数値","unit":"1","minimum":"-273.15"}],
        "examples": [{"label":"室温","premise":"25 ℃を仮定する。","values":{"T":"298.15","t":"25"}},
                     {"label":"原点","premise":"絶対零度を換算する。","values":{"T":"0","t":"-273.15"}}],
    }
    _, specs, records = u.review_equation(temp)
    assert list(specs) == ["T","t"] and len(records) == 2
    assert all(u.answer(expression)["equal"] for _,expression,_ in records)
    assert {dimension for _,_,dimension in records} == {"無次元"}
    # Check a separate relation for a temperature difference, not an offset.
    delta = copy.deepcopy(temp)
    delta.update(equation="T/K=t", examples=[
        {"label":"上昇","premise":"24 ℃から25 ℃へ変化。","values":{"T":"1","t":"1"}},
        {"label":"低下","premise":"10 ℃から8 ℃へ変化。","values":{"T":"-2","t":"-2"}}])
    for item in delta["symbols"]:
        item.pop("minimum")
    assert len(u.review_equation(delta)[2]) == 2
    for change in (
        lambda v:v.update(equation="T/K=t+273.14"),
        lambda v:v["symbols"][0].update(unit="m"),
        lambda v:v["examples"][0]["values"].update(T="-1",t="-274.15"),
        lambda v:v["examples"][1].update(premise=""),
        lambda v:v["examples"].__setitem__(1,copy.deepcopy(v["examples"][0])),
        lambda v:v["examples"][0]["values"].pop("T"),
        lambda v:v.update(equation="T/K=t+273.15=298.15"),
        lambda v:v.update(source="javascript:alert(1)"),
    ):
        broken = copy.deepcopy(temp)
        change(broken)
        with pytest.raises((ValueError,u.CalcError)):
            u.review_equation(broken)
    # Existing exact and failed unit-studio entry points stay the same.
    assert u.answer("1 kWh=3.6e6 J")["equal"] is True
    assert u.answer("6 kWh -> W")["ok"] is False


def test_review_equation_rejects_non_exact_equality_and_unbound_symbols():
    base = dict(title="単位",condition="SIの単位の定義",source="https://www.bipm.org/en/publications/si-brochure",
                equation="N=kg*m/s^2",symbols=[],examples=[])
    assert len(u.review_equation(base)[2]) == 1
    for expr in ("1=2","1*m=1*s","pi=pi","unknown=1","1=1=1"):
        with pytest.raises((ValueError,u.CalcError)):
            u.review_equation(dict(base,equation=expr))


def test_a_calculation_says_what_kind_of_answer_each_row_is_and_whether_the_writer_expected_it():
    items = [("exact", "3 kW * 2 h", "kWh", "= 6 kWh"), ("rounded", "10 J / 3 s", "W", "≈ 3.33333333333333 W"), ("interval", "sqrt(2 m^2)", "", "≈ 1.41421356237310 m"),
             ("equality", "1 kWh = 3.6e6 J", "", "左辺 = 右辺"), ("name", "specific_heat_capacity_joules_per_kilogram_per_kelvin", "", "J/(kg·K)"), ("rejected", "6 kWh", "W", ""), ("unequal", "1 m = 2 m", "", "左辺 < 右辺")]
    rows = [dict(label=kind, premise="", expression=text, unit=unit, expect=kind) for kind, text, unit, _ in items]
    got = u.calculate({"results": rows})["results"]
    assert [(row["kind"], row["ok"], row["shown"]) for row in got] == [(kind, True, shown) for kind, *_, shown in items]
    assert "次元が合わない" in got[5]["error"] and got[1]["delta"].endswith(" W") and got[2]["delta"].startswith("[") and "premise" not in got[0]
    alone = u.calculate({"results": [{k: v for k, v in row.items() if k != "expect"} for row in rows]})["results"]
    assert [row["ok"] for row in alone] == [True] * 5 + [False] * 2                   # 見込みを書かなければ、計算できない行と等しくない行は ok でない
    assert not any(row["ok"] for row in u.calculate({"results": [dict(row, expect="unequal" if row["expect"] == "exact" else "exact") for row in rows]})["results"])


def test_a_calculation_reads_a_table_symbol_before_the_unit_of_the_same_spelling():
    """T はテスラ、p・n・m・V も単位や接頭語の綴り。表に書いた記号が勝ち、単位の列はいつも単位。"""
    gas = {"symbols": [dict(symbol="n", value=2, unit="mol"), dict(symbol="T", value=25, unit="°C"), dict(symbol="p", value=1, unit="atm")],
           "results": [dict(symbol="V", expression="n * R_gas * T / p", unit="L"), dict(symbol="m", expression="V/n", unit="L/mol"), dict(expression="m / (22.4 L/mol)", unit="1"),
                       dict(expression="T", unit="°C"), dict(expression="V = 2 * m"), dict(expression="p", unit="mT")]}
    volume, molar, ratio, warm, _, tesla = u.calculate(gas)["results"]
    assert volume["shown"] == u.answer("2 mol * R_gas * 298.15 K / 1 atm -> L")["lines"][0]
    assert molar["shown"] == u.answer("R_gas * 298.15 K / 1 atm -> L/mol")["lines"][0] and ratio["shown"].startswith("≈ 1.092")
    assert (warm["shown"], warm["si"]) == ("= 25 °C", "= 298.15 K") and "kg·s⁻²·A⁻¹" in tesla["error"]
    for text, why in (("2 T", "記号"), ("T K", "記号"), ("(2) T", "記号"), ("T (2)", "記号"), ("x = 1; x*T", ";"), ("later*2", "未知")):
        row, = u.calculate({"symbols": gas["symbols"], "results": [dict(expression=text)]})["results"]
        assert not row["ok"] and why in row["error"], text
    broken = u.calculate({"results": [dict(symbol="q", expression="1 m + 1 s"), dict(expression="q * 2")]})["results"]
    assert broken[1]["error"] == "q は計算できていない"


def test_a_calculation_keeps_the_exact_value_from_row_to_row_whatever_prefix_shows_it():
    rnd = random.Random(20261227)
    for _ in range(40):
        a, power = rnd.randint(1, 10 ** 9), rnd.randint(-20, 20)
        units = [rnd.choice(("kg", "g", "mg", "µg", "Mg")) for _ in range(6)]
        rows = [dict(symbol="w0", expression="%de%d kg" % (a, power))] + [dict(symbol="w%d" % (i + 1), expression="w%d" % i, unit=x) for i, x in enumerate(units)]
        got = u.calculate({"digits": 3, "results": [*rows, dict(expression="w6 = %de%d kg" % (a, power))]})["results"]
        assert got[-1]["kind"] == "equality" and all(row["ok"] for row in got)        # 3 桁で見せても、次の行へは丸めずに渡る


def test_a_calculation_reads_fractions_and_negative_powers_exactly_as_the_calculator_does():
    said = {"(1/2)^-2": "= 4", "4^(-1/2)": "= 0.5", "4^-1/2": "= 0.125", "(-2)^-3": "= -0.125", "-2^2": "= -4", "(9/4)^(3/2)": "= 3.375", "(2/3)^-1 * 6 mg -> g": "= 0.009 g",
            "5 mmol^-1 -> mol^-1": "= 5000 mol⁻¹", "(5 mmol)^-1 -> mol^-1": "= 200 mol⁻¹", "1.5×10⁻³ m": "= 0.0015 m", "(4 m²)^(-1/2)": "= 0.5 m⁻¹", "2 m^-2 -> cm^-2": "= 0.0002 cm⁻²",
            "1/2 m": "= 0.5 m⁻¹", "(1/2) m": "= 0.5 m"}
    got = u.calculate({"results": [dict(expression=text) for text in said]})["results"]
    assert [row["shown"] for row in got] == list(said.values()) == [u.answer(text)["lines"][0] for text in said]
    # 表の記号でも同じ: 分数の値はひとまとまり（1/3 m は 1 ÷ (3 m) と読まれない）
    table = {"symbols": [dict(symbol="d", value="1/3", unit="m"), dict(symbol="n", value="-3/4"), dict(symbol="c", value="2e-3", unit="mol/L")],
             "results": [dict(expression="d^-2", unit="m^-2"), dict(expression="3 * d", unit="m"), dict(expression="n^-1 * 3"), dict(expression="(d * d)^(-1/2)", unit="1/m"), dict(expression="c^-1", unit="L/mmol")]}
    assert [row["shown"] for row in u.calculate(table)["results"]] == ["= 9 m⁻²", "= 1 m", "= -4", "= 3 1/m", "= 0.5 L/mmol"]
    rnd = random.Random(1147)
    for _ in range(60):
        a, b, k = rnd.randint(1, 99), rnd.randint(1, 99), rnd.randint(1, 6)
        row, = u.calculate({"symbols": [dict(symbol="q", value="%d/%d" % (a, b), unit="mg")], "results": [dict(expression="q^-%d = (%d/%d)^%d mg^-%d" % (k, b, a, k, k))]})["results"]
        assert row["kind"] == "equality", (a, b, k, row)


def test_a_fraction_character_is_one_number_and_a_whole_number_joins_it():
    """½ m は 0.5 m（1/2 m は 1 ÷ (2 m)）、2½ は 2.5。計算・表・Wolfram へ渡す文字のどれでも、分けて書いた分数と同じ値。"""
    import unicodedata
    rnd, small = random.Random(1228), "¼½¾⅐⅑⅒⅓⅔⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞↉"
    for ch in small:
        above, below = unicodedata.normalize("NFKC", ch).split("⁄")
        whole = rnd.randint(1, 9999)
        for text, want in (("%s m", "(%s) m"), ("4 kg * %s", "4 kg * (%s)"), ("6 m / %s s", "6 m / ((%s) s)"), ("-%s^2", "-(%s)^2"), ("%s%%", "(%s) pct"), ("%s%% + 1", "(%s) pct + 1"),
                           ("(%s + 1 m/m)²", "((%s) + 1)^2"), ("%s×10³ m", "(%s)*10^3 m"),
                           ("6 / %s×10^-3", "6 / ((%s)*10^-3)")):
            for wrote, plain in (*[(ch, "%s/%s" % (above, below))] * (ch != "↉" or "/" not in text), ("%d%s" % (whole, ch), "%d+%s/%s" % (whole, above, below)), (f"{whole:,}{ch}", "%d+%s/%s" % (whole, above, below))):
                got, expected = u.answer(text % wrote), u.answer(want % plain)
                assert got["ok"] and (got["si"]["mid"], got["dim"]) == (expected["si"]["mid"], expected["dim"]), (text % wrote, got["lines"])
                assert u.answer(got["ask"].replace("percent", "pct"))["si"]["mid"] == got["si"]["mid"]
        table = {"symbols": [dict(symbol="q", value="-%d%s" % (whole, ch), unit="mg")], "results": [dict(expression="q * %s = -(%d+%s/%s)*(%s/%s) mg" % (ch, whole, above, below, above, below))]}
        assert u.calculate(table)["results"][0]["kind"] == "equality", ch
    assert u.answer("8^⅓×10^3")["lines"][0] == "= 2000"                                # 指数の ⅓ は ×10³ をつかまない
    assert u.answer("4^½")["lines"][0] == "= 2" and u.answer("√2¼")["lines"][0] == "= 1.5" and u.answer("36½ °C")["lines"][0] == "= 36.5 °C"
    assert u.answer("T½ = 5 s; 1/T½")["lines"][0] == "= 0.2 Hz"                       # 半減期の T½ は 1 つの名前のまま
    for text in ("2 ½", "½2", "½½", "½.5", "½,000", "½e3", "2.5½", "(2)½", "10²½", "10^(2)½", "x2½", "⅟2"):
        assert not u.answer(text)["ok"], text
    assert u.answer("2 ½ m")["try"] == ["2½ m"]


def test_every_raised_and_lowered_fraction_up_to_two_digits_is_its_exact_value():
    """¹/₇ から ⁹⁹/₉₉ までの 9,801 通りは、書いたとおりの厳密な分数。整数が前に付けば帯分数で、分子が分母より小さいものだけ。"""
    raised, lowered = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"), str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
    written = lambda a, b, slash="/": str(a).translate(raised) + slash + str(b).translate(lowered)
    reg, metre, rnd = u.Reg(), u.Reg().unit("m").d, random.Random(1229)
    for a in range(1, 100):
        for b in range(1, 100):
            q, _, _ = u.evaluate(written(a, b) + " m", reg)
            assert (q.m, q.r, q.d) == (F(a, b), 0, metre), (a, b)
    for _ in range(600):                                                              # 桁数は区切らない。/ の代わりに ⁄（分数の斜線）でも同じ
        whole, b = rnd.randint(0, 10 ** rnd.randint(1, 6)), rnd.randint(2, 10 ** rnd.randint(1, 5))
        a, power = rnd.randint(1, b - 1), rnd.randint(-4, 4)
        text = rnd.choice((str(whole), f"{whole:,}")) + written(a, b, rnd.choice("/⁄∕／"))
        for line, want in ((text, whole + F(a, b)), ("-%s" % text, -(whole + F(a, b))), ("6/%s" % text, 6 / (whole + F(a, b))), ("%s×10^%d" % (text, power), (whole + F(a, b)) * F(10) ** power)):
            assert u.evaluate(line, reg)[0].m == want, line
        improper = str(whole) + written(b + a, b)
        assert "どこまでが分子か" in u.answer(improper)["error"], improper                # 10²¹/₇ は 10 + ²¹/₇ とも 10²¹ ÷ 7 とも読める
    assert u.answer("2¹/₇")["mid"] == "15/7" and u.answer("⅟₇")["mid"] == "1/7" and u.answer("¹/₇²")["mid"] == "1/49" and u.answer("4^¹/₂")["mid"] == "2"
    assert u.answer("10²¹/₇")["try"] == ["10+²¹/₇", "10²¹/7"] and u.answer("2 ¹/₇ m")["try"] == ["2¹/₇ m"]
    for text in ("x²¹/₇", "(2)¹/₇", "2⁻¹/₇", "2.5¹/₇", "¹/₇2", "¹/₇.5", "¹/₇½", "½¹/₇", "½²/₇", "¹/₇e3", "₇", "m¹/₂"):
        assert not u.answer(text)["ok"], text
    for text in ("¹/₀", "⁰/₀", "2¹/₀"):
        assert u.answer(text)["error"] == "0 で割る", text
    table = {"symbols": [dict(symbol="q", value="2¹/₇", unit="mg")], "results": [dict(expression="q * ³/₅ = (15/7 * 3/5) mg")]}
    assert u.calculate(table)["results"][0]["kind"] == "equality"


def test_a_rounded_result_shows_its_short_fraction_too():
    """割り切れない値は小数を丸めて見せるので、短い分数で書けるときは丸めない値も 1 行で出す。書いてあるとおりに打ち直せば同じ値。"""
    for text, line in (("1/7", "🟰 1/7"), ("⅓ m -> cm", "🟰 (100/3) cm"), ("-²²/₇ kg", "🟰 (-22/7) kg")):
        assert line in u.answer(text)["lines"], text
        assert u.answer(line[2:])["si"]["mid"] == u.answer(text)["si"]["mid"]
    for text in ("1/8", "sqrt(2)", "123456789/987654321"):
        assert not any(line.startswith("🟰") for line in u.answer(text)["lines"]), text


def test_a_power_reads_the_same_whether_raised_named_or_grouped():
    for text, want in (("2¹⁻³", "2^(1-3)"), ("2⁺³", "8"), ("n = 3; 10^-n", "0.001"), ("n = 2; (3 m)^n", "9 m^2"), ("5 s⁻¹", "5 s^-1")):
        assert u.answer(text)["mid"] == u.answer(want)["mid"] and u.answer(text)["dim"] == u.answer(want)["dim"], text
    row, = u.calculate({"symbols": [dict(symbol="p", value="7.4")], "results": [dict(expression="10^-3 * 2^(1-3) * p^1")]})["results"]
    assert row["shown"] == "= 0.00185"
    for text in ("2^3^2", "2²^3", "(1 m)^2^3"):                                      # 左からと右からで値が変わる。描画側（Ironmate の formula_line）も断る
        assert "括弧で書く" in u.answer(text)["error"], text
    assert "無次元" in u.answer("2^m")["error"] and "数が必要" in u.answer("2^sin(1)")["error"]


@pytest.mark.parametrize("text", ["0^-1", "1/0", "(0 m)^-1", "0^(-1/2)", "(1 m - 1 m)^-2", "x = 0; x^-1"])
def test_a_negative_power_of_zero_is_a_division_by_zero(text):
    assert u.answer(text)["lines"] == ["❌ 0 で割る"]
    assert ";" in text or u.calculation_markdown({"results": [dict(expression=text)]}).endswith("| ❌ 0 で割る |\n")


def test_a_calculation_counts_things_and_refuses_a_malformed_table():
    shop = u.calculate({"counts": ["円", "個"], "symbols": [dict(symbol="p", value=298, unit="円/個"), dict(symbol="n", value="3", unit="個")],
                        "results": [dict(symbol="s", expression="p * n", unit="円"), dict(expression="s * (1 - 10%)", unit="円"), dict(expression="s + n")]})["results"]
    assert [row["shown"] for row in shop] == ["= 894 円", "= 804.6 円", ""] and shop[0]["si"] == ""
    good = dict(expression="1 m")
    for bad in (None, {}, {"results": []}, {"results": [{}]}, {"results": [dict(good, note="x")]}, {"results": [good], "extra": 1}, {"results": [good] * 33}, {"results": [good], "digits": True},
                {"results": [good], "title": 3}, {"results": [good], "counts": ["m"]}, {"results": [dict(expression=True)]}, {"results": [dict(expression="1 m\n2 m")]},
                {"symbols": [dict(symbol="T", value="1+1")], "results": [good]}, {"symbols": [dict(symbol="T", value="1/0")], "results": [good]}, {"symbols": [dict(symbol="T", value="1", unit="zz")], "results": [good]},
                {"symbols": [dict(symbol="T", value=True)], "results": [good]}, {"symbols": [dict(symbol="sin", value=1)], "results": [good]},
                {"symbols": [dict(symbol="1T", value=1)], "results": [good]}, {"symbols": [dict(symbol="T", value=1)] * 2, "results": [good]}):
        with pytest.raises(ValueError):
            u.calculate(bad)


def test_a_calculation_says_which_symbols_and_constants_each_row_used_so_its_answer_reads_as_a_graph():
    """🕸️ 式の記号を拾うのは、式を計算した読み方そのもの。グラフを作る側（ONTO の table_graph）は graph に書いた列だけを見る。"""
    value = {"title": "気体", "symbols": [dict(symbol="n", value=2, unit="mol"), dict(symbol="T", label="温度", value=25, unit="°C"), dict(symbol="k", value=3), dict(symbol="g_n", value=1, unit="m/s^2")],
             "results": [dict(symbol="V", expression="n×R_gas * T/(1 atm) + 0 * n * T * R_gas/(1 atm)", unit="m^3"), dict(expression="V * k^2 * g_n"), dict(expression="V = V"),
                         dict(expression="6 kWh", unit="W"), dict(expression="2 n"), dict(expression="sqrt(2 m^2)"), dict(expression="specific_heat_capacity_joules_per_kilogram_per_kelvin"), dict(expression="k", unit="1")]}
    got = u.calculate(value)
    assert [(row["uses"], row["constants"], row["shown_unit"]) for row in got["results"]] == [
        (["n", "T"], ["R_gas"], "m³"), (["V", "k", "g_n"], [], got["results"][1]["shown"].split()[-1]), (["V"], [], ""), ([], [], ""), ([], [], ""), ([], [], "m"), ([], [], ""), (["k"], [], "")]
    assert [row["shown_unit"] for row in got["symbols"]] == ["mol", "°C", "", "m/s²"] and "graph" not in value and all("uses" not in row for row in value["results"])
    named, = u.calculate({"results": [dict(expression="I = 2 A; R = 3 kΩ; I*R*q_e")]})["results"]
    assert (named["ok"], named["uses"], named["constants"]) == (True, [], ["q_e"])
    for part, columns in (("nodes", ("id", "name")), ("edges", ("column",))):              # graph が指す列は、本当にある列だけ
        for row in got["graph"][part]:
            assert row["table"] in ("symbols", "results") and {row[c] for c in columns} <= {key for line in got[row["table"]] for key in line} | {"label"}, row
    rnd = random.Random(20261227)
    for _ in range(40):                                                                   # 🎲 書いた記号と拾った記号が同じ
        names = rnd.sample(["a", "b_1", "T", "速さ", "m", "V", "x2", "Δ"], 5)
        used = [rnd.choice(names) for _ in range(rnd.randint(1, 6))]
        row, = u.calculate({"symbols": [dict(symbol=s, value=rnd.randint(1, 9)) for s in names],
                            "results": [dict(expression=" * ".join("%s^%d" % (s, rnd.randint(1, 3)) for s in used))]})["results"]
        assert row["ok"] and row["uses"] == list(dict.fromkeys(used)), row


def test_a_calculation_is_one_markdown_table_with_only_the_columns_it_uses():
    assert u.calculation_markdown({"results": [dict(label="1 日", expression="1 d", unit="s")]}) == (
        "| 内容 | 式 | 値 |\n| --- | --- | --- |\n| 1 日 | `1 d` | = 86400 s |\n")
    text = u.calculation_markdown({"title": "体積", "condition": "理想気体。", "digits": 4, "symbols": [dict(symbol="T", label="温|度", value=273.15, unit="K")],
                                   "results": [dict(symbol="v", expression="R_gas*T/(1 atm)", unit="L/mol"), dict(expression="T", unit="s"), dict(expression="T", unit="K", expect="exact")]})
    assert text.startswith("**体積**\n\n理想気体。\n\n| 記号 | 内容 | 式 | 値 | δ | 🔒 SI 基本単位 |\n")
    assert "| `T` | 温\\|度 |  | 273.15 K |  |  |" in text and "| ≈ 22.41 L/mol | ≈ 0.00397 L/mol | ≈ 0.02241 m³·mol⁻¹ |" in text
    assert "❌ 🧭 出力の次元が合わない" in text and "⚠️ 見込み exact と違う: ≈ 273.1 K" in text


def test_the_answer_shows_whole_powers_raised_and_keeps_the_unit_as_written_for_machines():
    """📐 People read ``kg/m³``; a caller still gets the unit it wrote, and the shown line reads back to the same value."""
    for wrote, shown in (("kg/m^3", "kg/m³"), ("kg*m^2/s^2", "kg·m²/s²"), ("m/s^2", "m/s²"), ("s^-1", "s⁻¹")):
        got = u.answer("7 %s -> %s" % (wrote, wrote))
        assert got["lines"][0] == "= 7 " + shown and got["unit"] == wrote
        assert u.answer(got["lines"][0][2:] + " -> " + wrote)["lines"][0] == got["lines"][0]
    assert u.shown_unit("m^0.5") == "m^0.5" and u.shown_unit("m^12") == "m¹²" and u.shown_unit("℃") == "°C"
    steps = u.answer("R_gas * T_0 / 1 atm -> L/mol", steps=True)["lines"]
    assert any("×10¹³ =" in line for line in steps) and not any("^" in line for line in steps)


def test_is_unit_tells_written_units_from_words_names_and_constants():
    """🏷 強調する側が尋ねる入口。計算表の単位・数え方・その組み合わせは単位、変数名・英語の語・物理定数の名前は単位ではない。"""
    for unit in ("kg", "mL/kg", "m²", "m^2", "s⁻¹", "s^-1", "kg/m^3", "N*m", "L/(mol·cm)", "(mol/L)²", "mL/min/1.73m²", "g/100mL", "1/s",
                 "℃", "°C", "%", "µF", "Ω", "円/日", "m²/人", "回/min", "滴/mL", "人時", "歳", "mOsm/L"):
        assert u.is_unit(unit), unit
    for word in ("体重", "時間", "Na", "PaO", "in", "am", "pH", "pi", "N_A", "k_B", "R_gas", "F_Far", "log", "apples", "px", "", "1.5", "/", "kg/", "kg m", None, 5):
        assert not u.is_unit(word), word


def test_si_base_writes_a_unit_and_its_number_in_si_base_units():
    """🧭 si_base: 単位のあとに添える「SI 基本単位ではこう」。換算は厳密で、丸めたときだけ ≈ が付く。"""
    for label, number, want in (
            ("km/h", None, "m·s⁻¹"), ("km/h", "60", "≈ 16.667 m·s⁻¹"), ("km/h", "72", "20 m·s⁻¹"),
            ("kWh", "3", "1.08×10⁷ kg·m²·s⁻²"), ("N", "5", "5 kg·m·s⁻²"), ("V", "100", "100 kg·m²·s⁻³·A⁻¹"),
            ("mL", "500", "0.0005 m³"), ("mL", "1,500", "0.0015 m³"), ("mL/kg", "10", "1×10⁻⁵ kg⁻¹·m³"),
            ("g/cm³", "1", "1000 kg·m⁻³"), ("nm", "550", "5.5×10⁻⁷ m"), ("cm", "170", "1.7 m"), ("mm", "0", "0 m"),
            ("L", "1.2×10^3^", "1.2 m³"), ("L", "1.2×10⁻³", "1.2×10⁻⁶ m³"), ("km", "999", "999000 m"), ("km", "1000", "1×10⁶ m"),
            ("℃", "25", "298.15 K"), ("degC", "-40", "233.15 K"), ("℉", "−40", "233.15 K"), ("℃", None, "K"),
            ("cm", "99999.5", "≈ 1000 m"), ("km", "読めない", "m")):
        assert u.si_base(label, number) == want, (label, number)
    # 添えるものがない: もう基本単位だけ、数え方、無次元、単位でない文字
    for label in ("kg", "m", "m/s^2", "m/s²", "m²", "kg/m³", "回/min", "%", "円", "rad", "bpm", "N_A", "体重", "", None):
        assert u.si_base(label, "3") is None, label
    # 綴りが同じで意味が複数あるものには添えない（組み合わせの中でも）。意味が 1 つの書き方なら添える
    for label in ("pt", "M", "C", "F", "mol/M", "pt/s"):
        assert u.is_unit(label) and u.si_base(label, "12") is None, label
    assert u.si_base("mol/L", "0.1") == "100 m⁻³·mol" and u.si_base("℃", "25") == "298.15 K" and u.si_base("mM", "5") == "5 m⁻³·mol"
    # kind: 書き手が言う「何の量か」（分野・量の名前、または SI 基本単位での形）で、意味が複数ある綴りが 1 つに決まる
    for label, number, kinds, want in (("pt", "12", ("長さ", "印刷", "m"), "≈ 0.0042333 m"), ("M", "0.1", ("濃度", "化学", "mol/m³"), "100 m⁻³·mol"),
                                       ("a", "3", ("時間", "天文", "s"), "≈ 9.4673×10⁷ s"), ("a", "3", ("面積", "m²", "m^2"), "300 m²"),
                                       ("C", "25", ("温度", "K"), "298.15 K"), ("C", "25", ("電気", "s·A"), "25 s·A"),
                                       ("F", "100", ("温度",), "≈ 310.93 K"), ("F", "100", ("電気",), "100 kg⁻¹·m⁻²·s⁴·A²")):
        for kind in kinds:
            assert u.si_base(label, number, kind) == want, (label, kind)
    assert u.si_base("pt", None, "長さ") == "m" and u.si_base("pt", "12", "体積") is None and u.si_base("pt", "12", "m³") is None
    assert u.si_base("pt/s", "1", "長さ") is None                          # 組み合わせの中の綴りは決めない
    assert u.si_base("km/h", "60", "m/s") == u.si_base("km/h", "60", "速さ") == "≈ 16.667 m·s⁻¹"   # ほかの単位: 名前は選ぶものがないので素通し
    assert u.si_base("km/h", "60", "m") is None and u.si_base("円", "5", "m") is None               # SI 基本単位での形が次元と合わなければ添えない
    for bad in ("", "  ", 3):
        with pytest.raises(u.CalcError):
            u.si_base("km", "1", bad)
    assert u.si_base("yr", "1") == "≈ 3.1558×10⁷ s"                      # 定義に幅はあるが意味は 1 つ（ユリウス年）
    assert u.si_base("eV", "1", sig=3) == "≈ 1.6×10⁻¹⁹ kg·m²·s⁻²" and u.si_base("eV", "1", sig=15).startswith("1.602176634×10⁻¹⁹ ")
    for bad in (0, 16, 2.0, True, None):
        with pytest.raises(u.CalcError):
            u.si_base("km", "1", sig=bad)
    # 🎲 A×10^-N の乱数の値でも、書いた値 × 倍率 と一致する（丸めのない桁数で確かめる）
    rng = random.Random(20261227)
    for _ in range(40):
        a, n = rng.randint(1, 9999), rng.randint(0, 6)
        text = "%d×10⁻%s" % (a, str(n).translate(u.SUP)) if n else str(a)
        shown = u.si_base("km", text, sig=15)
        assert "≈" not in shown and shown.endswith(" m")
        got = shown.removesuffix(" m")
        mantissa, _, power = got.partition("×10")
        value = F(mantissa) * F(10) ** int(power.translate(u._SUPD).replace("⁻", "-") or 0)
        assert value == F(a) * F(10) ** -n * 1000, (text, shown)


# ---- 書き方の揺れ・足りなかった単位（2026-12-27 の書き直し） ---------------------------------------------------
SI_NAMED = ("rad", "sr", "Hz", "N", "Pa", "J", "W", "C", "V", "F", "ohm", "S", "Wb", "T", "H", "lm", "lx", "Bq", "Gy", "Sv", "kat")
SI_BASE = ("m", "g", "s", "A", "K", "mol", "cd")
PREFIXES = {"Q": 30, "R": 27, "Y": 24, "Z": 21, "E": 18, "P": 15, "T": 12, "G": 9, "M": 6, "k": 3, "h": 2, "da": 1, "": 0,
            "d": -1, "c": -2, "m": -3, "µ": -6, "u": -6, "n": -9, "p": -12, "f": -15, "a": -18, "z": -21, "y": -24, "r": -27, "q": -30}


def test_every_si_unit_and_prefix_is_read_as_a_power_of_ten(reg):
    """SI の基本単位 7・固有名の組立単位 22（°C は温度の節）と、24 個の接頭語。接頭語は 10 の整数乗そのもの。"""
    assert len(SI_NAMED) + 1 == 22 and len(set(PREFIXES) - {"", "u"}) == 24
    for root in SI_BASE + SI_NAMED:
        for prefix, power in PREFIXES.items():
            if abs(power) >= 27 and root not in u._NEW_PREFIX_ON:
                with pytest.raises(u.UnitError):              # RT・qt・RC のように、別の意味の 2 文字と紛れる綴りは読まない
                    reg.unit(prefix + root)
                continue
            q = reg.unit(prefix + root)
            assert (q.m, q.r, q.d) == (F(10) ** power * reg.unit(root).m, 0, reg.unit(root).d), prefix + root


@pytest.mark.parametrize("a, b", [("L", "mol"), ("J", "K"), ("mg", "mL"), ("mmol", "min"), ("kΩ", "µs"), ("lm", "W"), ("A", "m")])
def test_every_way_to_write_a_product_or_quotient_reads_the_same(a, b, reg):
    """L/mol と L×mol^-1 の書き方を総当たりにする: 掛け算の記号 × 負の指数の書き方、割り算の記号。"""
    times = ("*", "×", "✖", "✖️", "✕", "·", "⋅", "・", "･", "∙", "•", "＊", " ", " × ", " x ", ".")
    minus = ("^-1", "^−1", "^–1", "⁻¹", "^(-1)", "^{-1}", "**-1", " ^ -1")
    want = ev("22.4 (%s/%s)" % (a, b), reg)
    assert want.d == u.d_div(reg.unit(a).d, reg.unit(b).d)
    for t in times:
        for m in minus:
            assert same(ev("22.4 " + a + t + b + m, reg), want), (t, m)
            assert same(ev("22.4 (" + a + t + b + m + ")", reg), want), (t, m)
            assert u.answer("22.4 " + a + t + b + m)["ok"], (t, m)
    for d in ("/", "÷", "➗", "／", "∕", " / "):
        assert same(ev("22.4 " + a + d + b, reg), want), d
        assert same(ev("22.4 %s%s(%s*s)" % (a, d, b), reg), ev("22.4 %s%s(%s s)" % (a, d, b), reg)), d


@pytest.mark.parametrize("text, want", [
    ("5 A", "5000 mA"), ("22.4 Ｌ／ｍｏｌ", "22.4 L/mol"), ("1 ㎎/㎖", "1 mg/mL"), ("1 ㎡", "1 m^2"), ("1 ㏖", "1 mol"), ("3 cm3", "3 cm^3"),
    ("1.5×10⁻³ mol", "1.5 mmol"), ("6 m / 2×10^3 s", "0.003 m/s"), ("1.5*10^3 s", "1500 s"), ("10^3 m", "1 km"), ("1x10^3 m", "1 km"),
    ("1,000,000 m", "1 Mm"), ("5 ml", "5 mL"), ("3 kΩ", "3000 ohm"), ("5 kg in g", "5 kg"), ("2 in in cm", "5.08 cm"), ("5 [m/s]", "5 m/s"),
    ("50% * 20 kg", "10 kg"), ("5 ‰", "0.005"), ("5 %", "0.05"), ("7 % 3", "1"), ("7 h % 2 h", "1 h"), ("√(4 m^2)", "2 m"), ("√4 m", "2 m"),
    ("1/mol*K", "1 K/mol"), ("6 J / s * 2 s", "12 J"), ("5 kilograms", "5000 g"), ("3 ミリリットル", "3 mL"), ("5 分", "300 s"),
    ("1 ha", "10000 m^2"), ("1 kn", "(1852/3600) m/s"), ("1 mAh", "3.6 C"), ("1 kVA", "1 kW"), ("1 psi", "1 lbf/in^2"), ("36 mph", "57.936384 km/h"),
])
def test_common_spellings(text, want, reg):
    assert same(ev(text, reg), ev(want, reg)), text


@pytest.mark.parametrize("text, tries", [
    ("5 I", "5 A"), ("22.4 L✖️kol^-1", "22.4 L✖️mol^-1"), ("22.4 L mol-1", "22.4 L mol^-1"), ("8.314 J mol-1 K-1", "8.314 J mol^-1 K^-1"),
    ("22.4 Lmol^-1", "22.4 L*mol^-1"), ("8.314 J/mol K", "8.314 J/mol/K"), ("1 KG", "1 kg"), ("1 kkg", "1 Mg"), ("4.18 J/(g*°C)", "4.18 J/(g*K)"),
    ("R_gas * 25 °C", "R_gas * (298.15 K)"), ("5 gal -> L", "5 *(3.785411784 L) -> L"), ("V = I*R", "I = 1 A; R = 1 ohm; V = I*R"),
])
def test_a_refused_spelling_is_not_guessed_but_offers_a_checked_rewrite(text, tries):
    """次元は守る: 読み替えて計算はせず、計算できる書き直しだけを出す。選ぶのは人。"""
    got = u.answer(text)
    assert got["ok"] is False and tries in got["try"] and all(u.answer(x)["ok"] for x in got["try"]), got


def test_named_values_make_symbols_such_as_current_usable(reg):
    assert same(ev("I = 2 A; R = 3 kΩ; V = I*R", reg), ev("6 kV", reg)) and "I" not in reg.t      # 表は書き換えない
    assert u.answer("I = 2 A; R = 3 ohm; I^2 R -> W")["shown"] == "12"
    assert u.answer("x = 3 m; 2 x")["shown"] == "6"
    for bad in ("m = 3 kg; 2*m", "c_0 = 1 m; c_0", "I = 2 A; I = 3 A; I", "2 A; 3 A", "I = 2 A; I + 1 V", "I = 2 A = 2 A; I"):
        assert u.answer(bad)["ok"] is False, bad
    for name in u._SYMBOLS:                                     # 記号の表は、単位と綴りが重ならず、添えた単位が読める
        with pytest.raises(u.UnitError):
            reg.unit(name)
        assert ev("1 " + u._SYMBOLS[name][1], reg).m > 0


@pytest.mark.parametrize("text, shown, inside", [
    ("25 °C -> °F", "77", "5963/20"), ("-40 °F -> °C", "-40", "4663/20"), ("300 K -> ℃", "26.85", "300"), ("25 ℃", "25", None),
    ("25 °C + 5 K -> °C", "30", "6063/20"), ("0 K -> °C", "-273.15", "0"),
])
def test_temperatures_convert_exactly_and_keep_kelvin_inside(text, shown, inside):
    got = u.answer(text)
    assert got["ok"] and got["exact"], got
    if inside:
        assert (got["shown"], got["si"]["mid"], got["si"]["unit"]) == (shown, inside, "K")
    else:
        assert got["si"]["mid"] == "5963/20"


def test_temperatures_that_have_no_one_meaning_are_refused():
    assert u.answer("30 °C - 20 °C")["shown"] == "10"
    for bad in ("30 °C - 20 °C -> °C", "20 °C + 30 °C", "2 * 20 °C", "20 °C * 2", "-300 °C", "5 m -> °C", "R_gas * 25 °C"):
        assert u.answer(bad)["ok"] is False, bad


# ---- 内部の値と、見せる値（接頭語の付け替え） ------------------------------------------------------------------
@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("units", [
    ("kg", "g", "mg", "µg", "Mg", "Yg", "qg"), ("mg/mL", "kg/L", "g/dL", "µg/µL"), ("mol^-1", "mmol^-1", "kmol^-1", "µmol^-1"),
    ("L*mol^-1", "mL*mmol^-1", "L/mol", "dL/kmol"), ("J/(mol*K)", "kJ/(mol*K)", "mJ/(µmol*mK)"), ("m^2", "mm^2", "km^2"), ("W/(m^2*K)", "mW/(cm^2*K)"),
])
def test_changing_the_shown_prefix_never_changes_the_value(seed, units):
    """🔁 kg → g → mg → kg: 見せる単位を何度替えても、内部の値は 1 ビットも動かず、元の単位に戻せば元の数字に戻る。"""
    rng = random.Random(seed)
    value = rand_an(rng) * rng.choice((1, -1)) / rng.choice((1, 3, 7))                 # 割り切れない値も
    text = "(%s) (%s)" % (value, units[0])
    first = u.answer(text, unit=units[0])
    path = [rng.choice(units) for _ in range(12)] + [units[0]]
    for unit in path:
        got = u.answer(text, unit=unit)
        assert got["ok"] and got["si"] == first["si"] and got["dim"] == first["dim"], unit
        reg = u.Reg()
        assert F(got["mid"]) * ev(unit, reg).m == F(first["si"]["mid"])                  # 見せる値 × 単位 = 内部の値（厳密）
        back = u.answer("(%s) (%s)" % (got["mid"], unit), unit=units[0])
        assert back["mid"] == first["mid"] == u._fs(value)                              # 往復
    assert got["lines"] == first["lines"]


def test_the_shown_unit_offers_its_prefixes_and_kilogram_is_not_special():
    parts = u.answer("5 mg/mL")["parts"]
    assert [p if isinstance(p, str) else p["name"] for p in parts] == ["mg", "/", "mL"]
    assert {"kg", "g", "mg", "µg"} <= set(parts[0]["choices"]) and "kkg" not in parts[0]["choices"] and "ug" not in parts[0]["choices"]
    assert parts[0]["choices"].index("kg") < parts[0]["choices"].index("g") < parts[0]["choices"].index("mg")
    assert "ft" not in u.answer("5 t")["parts"][0]["choices"] and u.answer("3 ft")["parts"] == ["ft"]      # フィートをフェムトトンと読まない
    assert [p["name"] for p in u.answer("5 mg/ml")["parts"][::2]] == ["mg", "mL"] and u.answer("25 °C")["parts"] == ["°C"]
    assert "kΩ" in u.answer("3 V / 2 mA")["parts"][0]["choices"]
    for text in ("5 mg/mL", "3 kW * 2 h", "R_gas -> L*atm/(mol*K)", "1 V -> kg*m^2*s^-3*A^-1", "2 m⁻¹", "3 V / 2 mA", "5 µΩ*m", "25 °C -> °F", "50 %", "30°"):
        got = u.answer(text)
        label = "".join(p if isinstance(p, str) else p["name"] for p in got["parts"])
        assert u.answer(text, unit=label)["mid"] == got["mid"], text                    # つないだ文字は、そのまま unit に渡せる
        for i, part in enumerate(got["parts"]):
            for choice in part["choices"] if isinstance(part, dict) else ():
                other = "".join(choice if i == j else p if isinstance(p, str) else p["name"] for j, p in enumerate(got["parts"]))
                assert u.answer(text, unit=other)["si"] == got["si"], (text, other)
    assert u.answer("5 kg", unit="m")["ok"] is False and u.answer("5 kg", unit="")["ok"] is False and u.answer("5 kg", unit=3)["ok"] is False


def test_the_inside_value_is_written_as_a_coefficient_and_a_power_of_ten():
    for text, inside in (("5 µg", "= 5×10⁻⁹ kg"), ("22.4 L/mol", "= 0.0224 m³·mol⁻¹"), ("1 au", "= 1.495978707×10¹¹ m"), ("10 J / 3 s", "≈ 3.33333333333333 kg·m²·s⁻³"),
                         ("120 km", "= 120000 m")):
        assert "🔒 " + inside in u.answer(text)["lines"], text
    assert not any(line.startswith("🔒") for line in u.answer("5 kg")["lines"] + u.answer("5 m/s")["lines"] + u.answer("50 %")["lines"])


# ---- 指数・対数・三角関数 ------------------------------------------------------------------------------------
@pytest.mark.parametrize("seed", SEEDS)
def test_exp_and_logs_enclose_the_value_computed_with_decimal(seed):
    from decimal import Decimal, localcontext
    rng = random.Random(seed)
    with localcontext() as ctx:
        ctx.prec = 60
        for _ in range(12):
            x = rand_an(rng) * rng.choice((1, -1)) if rng.random() < .3 else F(rng.randint(-10 ** 6, 10 ** 6), 10 ** 4)
            d = Decimal(x.numerator) / Decimal(x.denominator)
            for name, q, arg, true in (("exp", u._exp, x, d.exp()), ("ln", u._ln, abs(x), abs(d).ln() if d else None),
                                       ("log10", u.FUNCS["log10"], abs(x), abs(d).log10() if d else None)):
                if true is None:
                    continue
                y = q(u.Q(arg))
                assert abs(y.m - F(true)) <= y.r + abs(F(true)) * F(10) ** -55, (name, x)
                assert y.r <= max(abs(y.m), F(1, 10 ** 6)) * F(1, 10 ** 17), (name, x)     # 15 桁の表示に足りる狭さ


@pytest.mark.parametrize("seed", SEEDS)
def test_trigonometry_encloses_its_identities(seed):
    import math
    rng = random.Random(seed)
    holds = lambda q, v: abs(q.m - v) <= q.r                                                  # noqa: E731
    f = u.FUNCS
    for _ in range(12):
        x = u.Q(F(rng.randint(-10 ** 6, 10 ** 6), 10 ** rng.randint(0, 9)))
        s, c = f["sin"](x), f["cos"](x)
        assert holds(s * s + c * c, 1) and s.r < F(1, 10 ** 17) and c.r < F(1, 10 ** 17)
        assert abs(float(s.m) - math.sin(x.m)) < 1e-9 and abs(float(c.m) - math.cos(x.m)) < 1e-9
        t = u.Q(F(rng.randint(-10 ** 6, 10 ** 6), 10 ** 6))
        assert holds(f["sin"](f["asin"](t)) - t, 0) and holds(f["cos"](f["acos"](t)) - t, 0)
        assert holds(f["tan"](f["atan"](x)) - x, 0) if abs(x.m) < 1000 else True
    for text, value in (("sin(30°)", F(1, 2)), ("cos(60°)", F(1, 2)), ("tan(45°)", 1), ("asin(1) -> deg", 90), ("atan(1) -> deg", 45),
                        ("log10(1e-7)", -7), ("log2(1024)", 10), ("exp(0)", 1), ("ln(1)", 0), ("sin(180°)", 0), ("ln(exp(3))", 3)):
        got = u.answer(text)
        assert got["ok"] and abs(F(got["mid"]) - value) <= F(got["rad"]), text
    assert u.answer("sin(30°)")["shown"] == "0.500000000000000"
    for bad in ("exp(3 m)", "sin(1 s)", "ln(0)", "ln(-1)", "log(10)", "asin(2)", "exp(1e5)", "sin(1e9)", "tan(90°)"):
        assert u.answer(bad)["ok"] is False, bad
    assert u.answer("exp(-50 kJ/mol / (R_gas * 298.15 K))")["ok"]                             # 括弧の中が単位だけでない割り算


def test_the_same_question_can_be_handed_to_a_service_that_does_not_know_these_symbols():
    assert u.answer("R_gas * T_0 / 1 atm -> L/mol")["ask"] == "molar gas constant * 273.15 K / 1 atm to L / mol"
    assert u.answer("5 gal → L")["ask"] == "5 gal to L" and u.answer("1 $ x")["ask"] == "1 $ x"


@pytest.mark.parametrize("text, unit, meters", [("3 inches", "in", "0.0762"), ("2 feet", "ft", "0.6096"), ("5 meters", "m", "5")])
def test_a_plural_word_is_the_same_unit(text, unit, meters):
    got = u.answer(text)
    assert got["ok"] and got["unit"] == unit and F(got["si"]["mid"]) == F(meters)


def test_contextual_calculation_has_distinct_stable_ids_symbols_and_roles():
    value = {"title": "熱量", "condition": "比熱一定、相変化なし（値はモデルの前提）",
             "symbols": [
                 dict(id="mass", symbol="m", label="質量", role="variable", value=2, unit="kg"),
                 dict(id="specific_heat", symbol="c", label="比熱", role="constant", value=4184, unit="J/(kg*K)"),
                 dict(id="temperature_change", symbol="ΔT", label="温度差", role="variable", value=3, unit="K"),
             ],
             "results": [
                 dict(id="heat", symbol="Q", label="熱量", expression="m * c * ΔT", unit="J"),
                 dict(id="converted_energy", label="電力量換算", expression="Q", unit="kWh"),
                 dict(id="with_reference", label="標準重力での計算", expression="m * g_n * (100 cm)", unit="J"),
             ]}
    # The quantity's ID is not a calculator alias; a Greek letter is local to this TOON.
    # If a symbol is also a unit, the equation column is the symbol and the unit column is the unit.
    got = u.calculate(value)
    assert [r["role"] for r in got["symbols"]] == ["variable", "constant", "variable"]
    assert [r["role"] for r in got["results"]] == ["result"] * 3
    assert [r["uses"] for r in got["results"]] == [["mass", "specific_heat", "temperature_change"], ["heat"], ["mass"]]
    assert got["results"][0]["shown"] == "= 25104 J"
    assert got["results"][2]["shown"] == "= 19.6133 J"
    assert got["results"][2]["constants"] == ["g_n"]
    assert all(r["ok"] for r in got["results"])
    assert all(row["id"] == "id" for row in got["graph"]["nodes"])
    text = u.calculation_markdown(value)
    for item in ("区分", "識別名", "参照定数", "固定定数", "入力変数", "計算結果", "`ΔT`", "`mass`", "`g_n`"):
        assert item in text
    renamed = {**value, "symbols": [value["symbols"][0], value["symbols"][1], dict(value["symbols"][2], symbol="θ")],
               "results": [dict(value["results"][0], expression="m*c*θ"), *value["results"][1:]]}
    second = u.calculate(renamed)
    assert [(r["shown"], r["uses"]) for r in got["results"]] == [(r["shown"], r["uses"]) for r in second["results"]]
    for expression in ("mass * 2", "_sym0 * 2", "m * c * ΔT -> W"):
        row, = u.calculate({**value, "results": [dict(value["results"][0], expression=expression)]})["results"]
        assert not row["ok"]


def test_contextual_calculation_refuses_missing_or_ambiguous_identity_and_role():
    a = dict(id="input_power", symbol="P", label="仕事率", role="variable", value=10, unit="W")
    b = dict(id="energy", symbol="E", label="電力量", expression="P * 2 s", unit="J")
    for symbols, results in (
        ([dict(a, id="Energy")], [b]), ([dict(a, id="bad__id")], [b]),
        ([dict(a, id="energy")], [b]), ([dict(a, role="result")], [b]),
        ([dict(a, role="")], [b]), ([dict(a, label="")], [b]),
        ([dict(a, symbol="g_n")], [b]), ([dict(a, symbol="π")], [b]), ([dict(a, symbol="_sym0")], [b]),
        ([a], [dict(b, id="")]), ([{k: v for k, v in a.items() if k != "id"}], [b]),
        ([a, dict(a, id="another_power")], [b]),
    ):
        with pytest.raises(ValueError):
            u.calculate({"symbols": symbols, "results": results})
    for symbol, pairs in {
        "P": ("W", "Pa"), "Q": ("C", "J"), "U": ("V", "J"), "η": ("1", "Pa*s"),
        "λ": ("m", "1/s"), "ρ": ("kg/m^3", "ohm*m"), "c": ("mol/L", "m/s"), "n": ("mol", "1"),
    }.items():
        got = u.answer(symbol)
        assert not got["ok"] and "定義によって次元が異なる" in got["error"] and not got["try"]
        for unit in pairs:
            assert u.answer(f"{symbol} = 2" + (f" * ({unit})" if unit != "1" else "") + f"; {symbol}")["ok"]
    assert not u.answer("P * 1 s")["ok"] and not u.answer("P * 1 s")["try"]


def test_energy_conversions_use_explicit_definitions_and_reject_wrong_dimensions():
    for expression, exact in (
        ("1 kcal_th -> J", "4184"), ("1 kcal_IT -> J", "4186.8"), ("1 kcal -> J", "4184"),
        ("1 kWh -> J", "3600000"), ("1 eV -> J", "1.602176634e-19"), ("1 atm*1 L -> J", "101.325"),
        ("10*log10(1 W/(1 mW))", "30"), ("75 kgf*m/s -> W", "735.49875"),
    ):
        got = u.answer(expression)
        assert got["ok"] and F(got["mid"]) == F(exact) and got["exact"], got
    assert not u.answer("1 atm -> J")["ok"]
    assert not u.answer("1 W -> J")["ok"]
    assert not u.answer("10*log10(1 W)")["ok"]
    assert not u.answer("10*log10(0 W/(1 mW))")["ok"]


def test_contextual_calculation_checks_input_domain_in_the_declared_unit():
    eta = dict(id="efficiency", symbol="η", role="variable", label="効率", unit="1", value="0.8", minimum=0, maximum=1)
    result = dict(id="useful_energy", label="有効な仕事", expression="η*100 J", unit="J")
    for value, expected in [("0", "= 0 J"), ("1", "= 100 J"), ("2/3", "≈ 66.6666666666666 J")]:
        case = {"symbols": [dict(eta, value=value)], "results": [result]}
        got, = u.calculate(case)["results"]
        assert got["shown"] == expected, got
        assert "定義域" in u.calculation_markdown(case)
    for bad in (dict(value="-0.1"), dict(value="1.01"), dict(value="1/0"), dict(minimum="2"), dict(maximum="1e10000000"), dict(maximum="1 kg")):
        with pytest.raises(ValueError):
            u.calculate({"symbols": [dict(eta, **bad)], "results": [result]})
    # Bounds apply to the scalar in the displayed unit, not a differently scaled SI quantity.
    temp = dict(id="time", symbol="t", role="variable", label="時間", unit="h", value=2, minimum=1, maximum=3)
    got, = u.calculate({"symbols": [temp], "results": [dict(id="seconds", label="秒", expression="t", unit="s")]})["results"]
    assert got["shown"] == "= 7200 s"


def test_full_unit_words_and_underscore_syntax_are_unambiguous(reg):
    # The human-facing unit symbol and the fixed-unit machine name are distinct.
    # The general input has no abbreviated-name compatibility route.
    examples = {
        "estimated_energy_joules": ("J", "estimated_energy"),
        "measured_energy_joules": ("J", "measured_energy"),
        "measured_joules": ("J", "measured"),
        "power_watts": ("W", "power"),
        "duration_seconds": ("s", "duration"),
        "distance_kilometers": ("km", "distance"),
        "power_milliwatts": ("mW", "power"),
        "volume_millilitres": ("mL", "volume"),
        "acceleration_meters_per_second_squared": ("m/s^2", "acceleration"),
        "heat_capacity_joules_per_kilogram_per_kelvin": ("J/(kg*K)", "heat_capacity"),
        "torque_newtons_times_meters": ("N*m", "torque"),
        "inertia_kilograms_times_meters_squared": ("kg*m^2", "inertia"),
        "decay_constant_per_second": ("1/s", "decay_constant"),
        "frequency_hertz": ("Hz", "frequency"),
    }
    for key, expected in examples.items():
        assert u.name_unit(key) == expected, key
        got = u.answer(key)
        assert got["ok"] and got["unit"] == expected[0] and got["stem"] == expected[1], got
        assert got["dim"] == reg.dim_str(u.unit_of(expected[0], reg).d)
    # Every spelled word is generated from the existing registry and produces the same scale/dimension.
    for names, connector in ((u._LONG_NUM, "_"), (u._LONG_DEN, "_per_")):
        for word, unit in names.items():
            expr = unit if connector == "_" else "1/" + unit
            assert u.name_unit("quantity" + connector + word) == (expr, "quantity")
            assert same(u.unit_of(expr, reg), ev(expr, reg)), word
    # Do not drop an unrecognized numerator, silently mix abbreviations, or infer a product from adjacency.
    for key in ("energy_joules_seconds", "energy_joules_kg", "energy__joules", "_energy_joules", "energy_joules_",
                "Energy_joules", "energy_JOULES_per_kg", "heat_capacity_joules_per_kg_k", "speed_meters_per_s",
                "speed_m_per_second", "rate_k_per_second", "energy_joules_per_work_unit",
                "energy_joules_per", "energy_joules_times", "energy_joules_per_second_times_meter",
                "energy_joules_per_seconds", "energy_joule", "det_j", "team_years"):
        assert u.name_unit(key) is None, key
        assert not u.answer(key)["ok"], key
    for key in ("energy_joules_per_kg", "heat_capacity_joules_per_kg_k", "energy__joules", "energy_j", "power_w", "duration_s", "heat_capacity_j_per_kg_k"):
        assert u.name_unit(key) is None and "固定単位名" in u.answer(key)["error"]
