"""Frozen basic contracts; no Polars import is needed by these tests."""
import subprocess
import sys
from pathlib import Path

import pytest

from sakalib.team_summary import summarize_team_games


def team_rows(team, scores, *, season=2024, league="C", home=True):
    return [(season, team, team, league, rf, ra, home) for rf, ra in scores]


def test_seven_games():
    scores = [(3, 2), (2, 1), (4, 2), (6, 1), (1, 2), (0, 8), (2, 2)]
    rows = team_rows("d", scores) + team_rows("g", [(ra, rf) for rf, ra in scores], home=False)
    d, g = summarize_team_games(iter(rows))
    assert d["team"] == "d" and g["team"] == "g"
    assert (d["G"], d["W"], d["L"], d["T"], d["RF"], d["RA"]) == (7, 4, 2, 1, 18, 18)
    assert tuple(d[k] for k in ("w_1", "w_2", "w_3", "w_4plus", "l_1", "l_2", "l_3", "l_4plus")) == (2, 1, 0, 1, 1, 0, 0, 1)
    assert (d["wpct"], d["wpct_1run"], d["wpct_2run"]) == pytest.approx((2/3, 2/3, 1))
    assert (g["W"], g["L"], g["T"], g["RF"], g["RA"]) == (2, 4, 1, 18, 18)
    assert d["rd_home_g"] == 0 and d["rd_away_g"] is None
    assert g["rd_away_g"] == 0 and g["rd_home_g"] is None
    assert (d["rank"], g["rank"], d["upper_half"], g["upper_half"]) == (1, 2, True, False)


def test_rank_ties_and_separate_groups():
    rows = []
    for team, wins, losses, league, season in (
        ("a", 3, 2, "C", 2024), ("b", 1, 1, "C", 2024),
        ("c", 2, 2, "C", 2024), ("d", 2, 3, "C", 2024),
        ("e", 3, 7, "P", 2024), ("a", 1, 2, "C", 2025),
    ):
        rows.extend(team_rows(team, [(1, 0)] * wins + [(0, 1)] * losses, league=league, season=season))
    got = {(r["season"], r["team"]): (r["rank"], r["rank_tie"], r["league_size"]) for r in summarize_team_games(rows)}
    assert got == {(2024, "a"): (1, False, 4), (2024, "b"): (2, True, 4),
                   (2024, "c"): (2, True, 4), (2024, "d"): (4, False, 4),
                   (2024, "e"): (1, False, 1), (2025, "a"): (1, False, 1)}


def test_missing_and_zero_denominator():
    rows = team_rows("a", [(0, 0), (None, 1)]) + team_rows("b", [(1, 0)]) + team_rows("c", [(0, 0)])
    got = {r["team"]: r for r in summarize_team_games(rows)}
    a = got["a"]
    assert (a["G"], a["W"], a["L"], a["T"], a["missing_scores"], a["RF"], a["RA"]) == (2, 0, 0, 1, 1, 0, 1)
    assert a["wpct"] is a["wpct_1run"] is a["wpct_2run"] is a["rank"] is a["upper_half"] is None
    assert a["rank_tie"] is False and got["c"]["rank_tie"] is False
    assert got["b"]["rank"] == 1 and got["b"]["league_size"] == 3
    assert summarize_team_games([]) == []


def test_spread_uses_linear_quartiles_smallest_mode_and_sample_sd():
    rows = team_rows("a", [(1, 0), (3, 1), (5, 2), (9, 3)])
    a = summarize_team_games(iter(rows), include_spread=True)[0]
    # rf [1, 3, 5, 9]: Q1=2.5, Q3=6; all equally frequent.
    assert (a["rf_median"], a["rf_mode"], a["rf_iqr"]) == (4, 1, 3.5)
    assert a["rf_sd_g"] == pytest.approx((35 / 3) ** 0.5)
    assert (a["win_margin_median"], a["win_margin_mode"], a["win_margin_iqr"]) == (2.5, 1, 2.0)
    assert all(a["loss_margin_" + metric] is None for metric in ("median", "mode", "iqr"))


def test_spread_groups_empty_and_missing_values():
    rows = team_rows("a", [(2, 1)]) + team_rows("b", [(None, 5), (4, None), (4, 4)])
    got = {r["team"]: r for r in summarize_team_games(iter(rows), include_spread=True)}
    a, b = got["a"], got["b"]
    assert (a["win_margin_median"], a["win_margin_mode"], a["win_margin_iqr"]) == (1, 1, 0)
    assert a["rf_sd_g"] is None and a["ra_sd_g"] is None
    assert (b["rf_median"], b["rf_mode"], b["rf_iqr"], b["rf_sd_g"]) == (4, 4, 0, 0)
    assert (b["ra_median"], b["ra_mode"], b["ra_iqr"]) == (4.5, 4, 0.5)
    assert b["win_margin_median"] is None and b["loss_margin_median"] is None
    assert summarize_team_games([], include_spread=True) == []
    assert "rf_median" not in summarize_team_games(rows)[0]


def test_stdlib_only():
    root = Path(__file__).resolve().parents[1]
    command = [sys.executable, "-S", "-c", "from sakalib.team_summary import summarize_team_games; assert summarize_team_games([]) == []"]
    subprocess.run(command, cwd=root, check=True)
