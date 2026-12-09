"""Basic season aggregation shared with MAKIMONO's browser SQL lane."""
from __future__ import annotations

import sqlite3
import statistics
from collections.abc import Iterable
from contextlib import closing
from itertools import groupby
from pathlib import Path

TEAM_GAME_COLUMNS = ("season", "team", "team_name", "league", "rf", "ra", "is_home")
SCORING_COLUMNS = ("rf_def_floor", "rf_def_mid", "rf_def_ceiling", "rf_def_k67", "rf_def_total",
                   "rf_def_floor_minus_ceiling", "rf_def_floor_minus_k67")
SPREAD_FIELDS = ("win_margin", "loss_margin", "rf", "ra")
SPREAD_COLUMNS = tuple(f"{field}_{metric}" for field in SPREAD_FIELDS for metric in ("median", "mode", "iqr"))


def _spread(values):
    if not values:
        return None, None, None
    if len(values) == 1:
        return float(values[0]), values[0], 0.0
    q1, _, q3 = statistics.quantiles(values, n=4, method="inclusive")
    return statistics.median(values), min(statistics.multimode(values)), q3 - q1


def _add_spread(db, rows):
    by_team = {(r["season"], r["team"]): r for r in rows}
    scores = db.execute("SELECT season, team, rf, ra FROM team_games ORDER BY season, team")
    # Consume one team-season at a time, without another all-game frame.
    for key, group in groupby(scores, key=lambda r: (r[0], r[1])):
        values = {field: [] for field in SPREAD_FIELDS}
        for _, _, rf, ra in group:
            if rf is not None:
                values["rf"].append(rf)
            if ra is not None:
                values["ra"].append(ra)
            if rf is not None and ra is not None:
                if rf > ra:
                    values["win_margin"].append(rf - ra)
                elif ra > rf:
                    values["loss_margin"].append(ra - rf)
        row = by_team[key]
        for field, samples in values.items():
            row.update(zip((f"{field}_{metric}" for metric in ("median", "mode", "iqr")), _spread(samples), strict=True))
        for field in ("rf", "ra"):
            samples = values[field]
            row[f"{field}_sd_g"] = statistics.stdev(samples) if len(samples) > 1 else None


def summarize_team_games(rows: Iterable[tuple], *, include_spread: bool = False) -> list[dict]:
    """Aggregate validated team-perspective rows in TEAM_GAME_COLUMNS order.

    The caller validates raw game keys and team membership before expanding
    games. NULL scores and undefined rates/ranks are retained as such.
    The existing SQL file is the sole definition of basic and score-band summaries, also used by DuckDB-Wasm.
    Score-band comparisons require complete scoring observations in a league-season and another team.
    Optional spread metrics use stdlib statistics over the same staged input.
    """
    sql = Path(__file__).with_name("team_season.sql").read_text(encoding="utf-8")
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE team_games (season INTEGER, team TEXT, team_name TEXT, "
                   "league TEXT, rf INTEGER, ra INTEGER, is_home BOOLEAN)")
        db.executemany("INSERT INTO team_games VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        result = []
        for row in db.execute(sql):
            value = dict(row)
            value["rank_tie"] = bool(value["rank_tie"])
            if value["upper_half"] is not None:
                value["upper_half"] = bool(value["upper_half"])
            result.append(value)
        if include_spread:
            _add_spread(db, result)
        return result
