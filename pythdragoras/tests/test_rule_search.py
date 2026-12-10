"""rule_search.py: 条件の組み合わせの総当たり。

- 数え方は命題の判定（propositions.evaluate）と一致する。
- bitmatrix: ビット行列の数え方が、Python 整数のビット集合と上位の並びまで一致すること。
  並べる鍵は MCC（小数第12位で丸める）→ 条件の少なさ → 式の文字列。
  実データはリポジトリ内の cycles/c001-chunichi だけを読む。NPB には取りに行かない。
"""

import json
from pathlib import Path

import numpy as np
import pytest

from pythlib import propositions as pr
from pythlib import rule_search as rs
from pythlib.rule_search import main, rule_text, search

import aoi_paths

ROOT = aoi_paths.resolve_aoi_root(anchor=Path(__file__))
CYCLE = aoi_paths.resolve_cycle_path(ROOT)

ROWS = [  # team, season, rd, rank_ra, wins_vs_pythag, upper_half
    ("a", 2020, 40, 1, 2.0, True), ("b", 2020, 10, 3, -5.0, False), ("c", 2020, -20, 2, 4.0, True),
    ("d", 2020, -60, 5, 1.0, False), ("e", 2020, 5, 3, 0.5, True), ("f", 2020, -10, 6, -1.0, False),
    ("g", 2021, 30, 2, -6.0, False), ("h", 2021, -30, 5, 3.0, False), ("i", 2021, 60, 1, 0.0, True),
]
UNITS = [{"team": t, "team_name": t.upper(), "season": s, "league": "C", "rd": rd, "rank_ra": ra,
          "wins_vs_pythag": w, "upper_half": u} for t, s, rd, ra, w, u in ROWS]
TARGET = [{"col": "upper_half", "op": "==", "value": False}]
CANDS = [{"col": "rd", "op": "<", "value": 0}, {"col": "rank_ra", "op": ">=", "value": 4},
         {"col": "wins_vs_pythag", "op": "<", "value": -4}]
# 同点を含む広い候補（上位だけを残す並びと bitmatrix の比較）
MORE_CANDS = CANDS + [{"col": "rd", "op": "<", "value": 20}, {"col": "rank_ra", "op": ">=", "value": 3},
                      {"col": "wins_vs_pythag", "op": "<", "value": 0}]


def test_counts_agree_with_the_proposition_engine():
    import polars as pl

    for r in search(UNITS, TARGET, CANDS, max_terms=2, max_conds=2, top=50):
        p = {"id": "X", "statement": "s", "strength": "usually", "min_n": 1, "if_any": r["if_any"], "then": TARGET}
        f = {x["form"]: x for x in pr.evaluate(p, pl.DataFrame(UNITS))["forms"]}
        assert (f["original"]["n"], f["original"]["hold"]) == (r["tp"] + r["fp"], r["tp"]), rule_text(r)
        assert (f["converse"]["n"], f["converse"]["hold"]) == (r["tp"] + r["fn"], r["tp"]), rule_text(r)


def test_best_rule_and_tie_break_by_fewer_conditions():
    best = search(UNITS, TARGET, CANDS, top=3)[0]
    # B クラス 5 件（b d f g h）をすべて言い当て、A クラスを含まない式: 失点の順位 4 以下 または 期待より −4 勝未満
    assert best["mcc"] == pytest.approx(1.0) and best["conditions"] == 2
    assert rule_text(best) == "[rank_ra >= 4] または [wins_vs_pythag < -4]"


def test_keeping_only_the_top_gives_the_same_order_as_sorting_everything():
    everything = search(UNITS, TARGET, MORE_CANDS, max_terms=3, max_conds=2, top=10**9)
    assert len(everything) > 100 and len({r["mcc"] for r in everything[:12]}) < 12  # 同点を含む
    for top in (1, 5, 12):
        assert search(UNITS, TARGET, MORE_CANDS, max_terms=3, max_conds=2, top=top) == everything[:top]


def test_same_column_is_not_used_twice_in_one_group_and_bad_conditions_stop():
    rules = search(UNITS, TARGET, CANDS + [{"col": "rd", "op": "<", "value": 20}], top=500)
    assert all(len({c["col"] for c in g}) == len(g) for r in rules for g in r["if_any"])
    with pytest.raises(pr.PropositionError):
        search(UNITS, TARGET, [{"col": "rd", "op": "~", "value": 0}])


def test_cli_applies_exclusions_and_drops_missing(tmp_path, capsys):
    season = tmp_path / "season.jsonl"
    rows = [*UNITS, {"team": "z", "team_name": "Z", "season": 2021, "league": "C", "rd": None, "rank_ra": 3,
                     "wins_vs_pythag": 0.0, "upper_half": True}]
    season.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    cfg = tmp_path / "a.toml"
    cfg.write_text('[[exclude]]\nseason = 2021\nreason = "テスト"\n', encoding="utf-8")
    cand = tmp_path / "c.toml"
    cand.write_text("target = [{col = \"upper_half\", op = \"==\", value = false}]\n"
                    + "".join(f"[[candidate]]\ncol = \"{c['col']}\"\nop = \"{c['op']}\"\nvalue = {c['value']}\n" for c in CANDS),
                    encoding="utf-8")
    out = tmp_path / "rules.jsonl"
    assert main(["--season", str(season), "--config", str(cfg), "--candidates", str(cand), "--out", str(out)]) == 0
    first = json.loads(out.read_text().splitlines()[0])
    assert first["units"] == 6 and first["dropped_for_missing_values"] == 0  # 2021 は除外（z も 2021）


# ──── bitmatrix ─────────────────────────────────────────────────────

BIT_UNITS = [{k: v for k, v in row.items() if k not in ("team_name", "league")} for row in UNITS]


def ranking(rows):
    return [(round(r["mcc"], 12), r["conditions"], rule_text(r), r["tp"], r["fp"], r["fn"], r["tn"],
             r["precision"], r["recall"]) for r in rows]


def assert_same(a, b):
    assert ranking(a) == ranking(b)
    assert [r["if_any"] for r in a] == [r["if_any"] for r in b]


def test_default_uses_bitmatrix_only_when_the_count_stays_exact(monkeypatch):
    called = {"matrix": 0, "bits": 0}
    matrix, bits = rs._search_bitmatrix, rs._search_bitset

    def wrap_matrix(*a, **k):
        called["matrix"] += 1
        return matrix(*a, **k)

    def wrap_bits(*a, **k):
        called["bits"] += 1
        return bits(*a, **k)

    monkeypatch.setattr(rs, "_search_bitmatrix", wrap_matrix)
    monkeypatch.setattr(rs, "_search_bitset", wrap_bits)
    search(BIT_UNITS, TARGET, MORE_CANDS, max_terms=2)
    assert called == {"matrix": 1, "bits": 0}
    search(BIT_UNITS, TARGET, MORE_CANDS, max_terms=3)
    assert called == {"matrix": 1, "bits": 1}
    with pytest.raises(rs.PropositionError):
        search(BIT_UNITS, TARGET, MORE_CANDS, max_terms=3, backend="bitmatrix")


def test_small_table_matches_bitset_including_ties():
    for top in (1, 3, 12, 50):
        bitset = search(BIT_UNITS, TARGET, MORE_CANDS, max_terms=2, max_conds=2, top=top, backend="bitset")
        matrix = search(BIT_UNITS, TARGET, MORE_CANDS, max_terms=2, max_conds=2, top=top, backend="bitmatrix")
        default = search(BIT_UNITS, TARGET, MORE_CANDS, max_terms=2, max_conds=2, top=top)
        assert_same(matrix, bitset)
        assert_same(default, bitset)
    best = search(BIT_UNITS, TARGET, MORE_CANDS, top=1)[0]
    assert best["mcc"] == pytest.approx(1.0) and best["conditions"] == 2
    assert rule_text(best) == "[rank_ra >= 4] または [wins_vs_pythag < -4]"
    # 同点のときは条件が少ない式が先、条件数も同じなら式の文字列
    ordered = search(BIT_UNITS, TARGET, MORE_CANDS, top=30)
    keys = [(-round(r["mcc"], 12), r["conditions"], json.dumps(r["if_any"], ensure_ascii=False)) for r in ordered]
    assert keys == sorted(keys)
    assert len({k[0] for k in keys}) < len(keys)  # MCC の同点がある


def random_case(seed, n=60, ncol=5, ncand=10):
    rng = np.random.default_rng(seed)
    cols = {f"c{j}": rng.integers(0, 6, n) for j in range(ncol)}  # 小さい整数なので同点が多い
    cols["y"] = rng.random(n) < 0.5
    cands = [{"col": f"c{int(rng.integers(ncol))}", "op": "<", "value": int(rng.integers(1, 6))} for _ in range(ncand)]
    return [dict(zip(cols, values)) for values in zip(*(column.tolist() for column in cols.values()))], cands


@pytest.mark.parametrize("seed", range(12))
@pytest.mark.parametrize("top", [1, 5, 20])
def test_random_tables_match_bitset(seed, top):
    df, cands = random_case(seed)
    target = [{"col": "y", "op": "==", "value": True}]
    assert_same(search(df, target, cands, 2, 2, top), search(df, target, cands, 2, 2, top, backend="bitset"))
    assert_same(search(df, target, cands, 1, 2, top), search(df, target, cands, 1, 2, top, backend="bitset"))


def test_real_season_top20_matches_bitset():
    import tomllib

    cfg = tomllib.loads((CYCLE / "analysis.toml").read_text(encoding="utf-8"))
    spec = tomllib.loads((CYCLE / "rule_candidates.toml").read_text(encoding="utf-8"))
    cols = sorted({c["col"] for c in [*spec["target"], *spec["candidate"]]})
    usable, _ = rs.load_units(CYCLE / "outputs" / "season.jsonl", cfg.get("exclude", []), cols)
    assert len(usable) > 100 and len(spec["candidate"]) >= 17
    kw = dict(max_terms=int(spec["max_terms"]), max_conds=int(spec["max_conds"]), top=20)
    assert_same(search(usable, spec["target"], spec["candidate"], **kw),
                search(usable, spec["target"], spec["candidate"], backend="bitset", **kw))


def test_many_candidates_fall_back_to_bitset_instead_of_building_huge_matrices(monkeypatch):
    # 単位数は少ないが候補が多い: T = C + C(C-1)/2。C=200 なら T=20100 で T×T が数十 GB になる
    cands = [{"col": f"c{j}", "op": "<", "value": 1} for j in range(200)]
    assert rs._count_terms(cands, 2) == 200 + 200 * 199 // 2
    assert rs._matrix_bytes(rs._count_terms(cands, 2), 5, 2) > rs._MATRIX_BYTES
    df = [{**{f"c{j}": value for j in range(200)}, "y": y}
          for value, y in zip([0, 1, 0, 1, 1], [True, False, True, False, True])]
    target = [{"col": "y", "op": "==", "value": True}]
    called = {"matrix": 0, "bits": 0}

    def no_matrix(*a, **k):
        called["matrix"] += 1
        raise AssertionError("bitmatrix must not run")

    def fake_bits(*a, **k):
        called["bits"] += 1
        return []

    monkeypatch.setattr(rs, "_search_bitmatrix", no_matrix)
    monkeypatch.setattr(rs, "_search_bitset", fake_bits)
    assert search(df, target, cands, max_terms=2) == []
    assert called == {"matrix": 0, "bits": 1}
    with pytest.raises(rs.PropositionError, match="見積りメモリ"):
        search(df, target, cands, max_terms=2, backend="bitmatrix")


def test_memory_cap_is_respected_with_small_limit(monkeypatch):
    monkeypatch.setattr(rs, "_MATRIX_BYTES", 1)
    with pytest.raises(rs.PropositionError):
        search(BIT_UNITS, TARGET, MORE_CANDS, backend="bitmatrix")
    assert_same(search(BIT_UNITS, TARGET, MORE_CANDS, top=5), search(BIT_UNITS, TARGET, MORE_CANDS, top=5, backend="bitset"))


def test_all_ties_keep_only_top_result_objects(monkeypatch):
    # 64 条件から 2080 件が同点になる。行列とは別の Python オブジェクトの保持量も制限する。
    class TrackedRow(dict):
        live = peak = 0

        def __init__(self, row):
            super().__init__(row)
            type(self).live += 1
            type(self).peak = max(type(self).peak, type(self).live)

        def __del__(self):
            type(self).live -= 1

    original = rs._record

    def tracked(*args):
        key, row = original(*args)
        return key, TrackedRow(row)

    cands = [{"col": f"c{i}", "op": "==", "value": 1} for i in range(64)]
    df = [{**{f"c{i}": 1 for i in range(64)}, "y": True} for _ in range(2)]
    target = [{"col": "y", "op": "==", "value": True}]
    top = 3
    expected = search(df, target, cands, max_conds=1, top=top, backend="bitset")
    monkeypatch.setattr(rs, "_record", tracked)
    actual = search(df, target, cands, max_conds=1, top=top, backend="bitmatrix")
    assert_same(actual, expected)
    # heap の top 件に加え、評価中と generator が直前に返した行だけを許容する。
    assert TrackedRow.peak <= top + 2


@pytest.mark.parametrize("backend", [None, "bitset", "bitmatrix"])
@pytest.mark.parametrize("top", [0, -1, True, 1.5])
def test_top_must_be_positive_int_for_every_backend(backend, top):
    with pytest.raises(ValueError):
        search(BIT_UNITS, TARGET, MORE_CANDS, top=top, backend=backend)


@pytest.mark.parametrize("n", [0, 1, 7, 8, 9, 63, 64, 65])
@pytest.mark.parametrize("max_terms", [1, 2])
def test_widths_around_byte_and_word_boundaries_match_bitset(n, max_terms):
    rng = np.random.default_rng(n)
    cols = [rng.integers(0, 4, n).tolist() for _ in range(3)] + [(rng.random(n) < 0.5).tolist()]
    df = [dict(zip(("c0", "c1", "c2", "y"), values)) for values in zip(*cols)]
    cands = [{"col": "c0", "op": "<", "value": 2}, {"col": "c1", "op": "<", "value": 2},
             {"col": "c2", "op": ">=", "value": 2}, {"col": "c0", "op": ">=", "value": 3}]
    target = [{"col": "y", "op": "==", "value": True}]
    for top in (1, 5, 50):
        assert_same(search(df, target, cands, max_terms, 2, top, backend="bitmatrix"),
                    search(df, target, cands, max_terms, 2, top, backend="bitset"))


def test_row_search_masks_keep_unknown_distinct_and_validate_declared_values():
    from pythlib.conditions import ConditionError

    rows = [{"x": 1}, {"x": None}, {}, {"x": 2}]
    cond = {"col": "x", "op": "!=", "value": 1, "source": "declared"}
    assert rs._mask(rows, [cond]) == 0b1000
    assert rs._mask(rows, []) == 0b1111
    with pytest.raises(pr.DataError, match="存在しない列"):
        rs._mask(rows, [{"col": "absent", "op": "==", "value": 1}])
    with pytest.raises(ConditionError, match="incompatible types"):
        rs._mask([{"x": True}], [cond])
    with pytest.raises(pr.PropositionError):
        rs._mask([], [{"col": "x", "op": "==", "value": float("nan")}])


def test_load_units_projects_jsonl_and_counts_dropped_observations(tmp_path):
    path = tmp_path / "season.jsonl"
    path.write_text('{"season":2020,"x":1,"unused":2}\n{"season":2020}\n'
                    '{"season":2021,"x":2}\n{"season":2020,"x":null}\n'
                    '{"x":3}\n{"season":null,"x":4}\n',
                    encoding="utf-8")
    rows, dropped = rs.load_units(path, [{"season": 2021, "reason": "test"}], ["x"])
    assert rows == [{"season": 2020, "x": 1}]
    assert dropped == 2
    rows, dropped = rs.load_units(path, [], ["x"])
    assert rows == [{"season": 2020, "x": 1}, {"season": 2021, "x": 2}]
    assert dropped == 2
    with pytest.raises(pr.DataError, match="存在しない列"):
        rs.load_units(path, [], ["missing"])


def test_bitset_search_and_cli_without_site_packages(tmp_path):
    import sys

    from pythlib import load_cli_args

    root = Path(__file__).resolve().parents[1]
    path = tmp_path / "season.jsonl"
    path.write_text('{"season":2020,"x":0,"y":false}\n'
                    '{"season":2020,"x":1,"y":true}\n', encoding="utf-8")
    cfg = tmp_path / "analysis.toml"
    cfg.write_text("", encoding="utf-8")
    cand = tmp_path / "candidates.toml"
    cand.write_text('target = [{col="y", op="==", value=true}]\n'
                    '[[candidate]]\ncol="x"\nop="=="\nvalue=1\n', encoding="utf-8")
    out = tmp_path / "rules.jsonl"
    code = """
import sys
sys.path.insert(0, sys.argv[1])
from pythlib import rule_search
rows = [{"x": 0, "y": False}, {"x": 1, "y": True}]
target = [{"col": "y", "op": "==", "value": True}]
candidates = [{"col": "x", "op": "==", "value": 1}]
assert rule_search.search(rows, target, candidates, backend="bitset")[0]["mcc"] == 1.0
assert rule_search.main(sys.argv[2:]) == 0
assert "polars" not in sys.modules and "numpy" not in sys.modules
"""
    cli = load_cli_args()
    result = cli.run_command(cli.Command((sys.executable, "-I", "-S", "-c", code, str(root),
                            "--season", str(path), "--config", str(cfg), "--candidates", str(cand),
                            "--out", str(out), "--backend", "bitset")), timeout=20)
    assert result.returncode == 0, result.stderr
    assert json.loads(out.read_text(encoding="utf-8").splitlines()[0])["mcc"] == 1.0
