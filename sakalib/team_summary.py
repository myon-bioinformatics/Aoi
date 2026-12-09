"""Basic season aggregation shared with MAKIMONO's browser SQL lane."""
from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path

TEAM_GAME_COLUMNS = ("season", "team", "team_name", "league", "rf", "ra", "is_home")


def summarize_team_games(rows: Iterable[tuple]) -> list[dict]:
    """Aggregate validated team-perspective rows in TEAM_GAME_COLUMNS order.

    The caller validates raw game keys and team membership before expanding
    games. NULL scores and undefined rates/ranks are retained as such.
    The existing SQL file is the sole definition, also used by DuckDB-Wasm.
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
        return result
