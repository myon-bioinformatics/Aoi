"""部屋・仮想盤面の配置判定（github.io #1174 の Aoi 層、stdlibのみ）。

自由配置（部屋）とグリッド吸着（例 8×8 の仮想盤面）を同じ形状ID・
Transform から切り替えるための汎用座標／占有判定だけを置く。状態・
履歴（Undo/Redo）・TOON保存・描画は組み立て側（PSWB／github.io）の
責務であり、ここでは入力座標に対する決定論的な判定結果だけを返す。

約束:
- セル座標は ``(column, row)`` の整数対で、原点セルの左上隅が
  ``(origin_x, origin_y)``、一辺が ``cell_size``（呼び出し側の単位）。
- セル境界上の点は右／下のセルに属する（``floor`` 規約）。盤面の
  右端・下端ちょうどの点は範囲外として reject する。境界を曖昧に
  丸めず、呼び出し側が取消・再配置を選べるよう理由を分けて返す。
- 占有セルへの配置は上書きせず ``reject_occupied`` とし、最も近い
  空きセルを提案として添える。提案は自動配置ではなく、確定は
  呼び出し側の明示操作に委ねる（予期せぬ移動・削除をしない）。
"""

from __future__ import annotations

import math

from triglib.primitives import _finite, clamp

__all__ = (
    "snap_to_grid_cell",
    "grid_cell_center",
    "classify_grid_placement",
    "nearest_free_grid_cell",
    "clamp_point_to_bounds",
)

_MAX_CELLS = 4096  # 提案探索の上限。盤面は表示部品であり巨大化させない


def _positive(value, name):
    result = _finite(value, name)
    if result <= 0.0:
        raise ValueError(f"{name} must be a finite number > 0")
    return result


def _count(value, name):
    if type(value) is not int or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _cell(value, name):
    if (
        type(value) not in (tuple, list)
        or len(value) != 2
        or type(value[0]) is not int
        or type(value[1]) is not int
    ):
        raise ValueError(f"{name} must be a (column, row) pair of integers")
    return (value[0], value[1])


def _occupied_cells(occupied, columns, rows):
    cells = set()
    for index, entry in enumerate(occupied):
        cell = _cell(entry, f"occupied[{index}]")
        if not (0 <= cell[0] < columns and 0 <= cell[1] < rows):
            raise ValueError(f"occupied[{index}] is outside the board")
        cells.add(cell)
    return cells


def snap_to_grid_cell(*, x, y, cell_size, origin_x=0.0, origin_y=0.0):
    """点が属するセルと、そのセル中心への吸着座標を返す。

    範囲判定はしない（盤面の大きさを知らない層のため）。盤面内か
    どうかと占有は ``classify_grid_placement`` が判定する。
    """
    size = _positive(cell_size, "cell_size")
    ox, oy = _finite(origin_x, "origin_x"), _finite(origin_y, "origin_y")
    px, py = _finite(x, "x"), _finite(y, "y")
    column = math.floor((px - ox) / size)
    row = math.floor((py - oy) / size)
    center = grid_cell_center(
        column=column, row=row, cell_size=size, origin_x=ox, origin_y=oy)
    return {
        "schema": "aoi-grid-snap/1",
        "cell": (column, row),
        "center": center,
        "offset": (px - center[0], py - center[1]),
    }


def grid_cell_center(*, column, row, cell_size, origin_x=0.0, origin_y=0.0):
    """セル ``(column, row)`` の中心座標を返す。"""
    if type(column) is not int or type(row) is not int:
        raise ValueError("column and row must be integers")
    size = _positive(cell_size, "cell_size")
    ox, oy = _finite(origin_x, "origin_x"), _finite(origin_y, "origin_y")
    return (ox + (column + 0.5) * size, oy + (row + 0.5) * size)


def nearest_free_grid_cell(*, column, row, columns, rows, occupied=()):
    """``(column, row)`` からマンハッタン距離で最も近い空きセルを返す。

    同距離では行・列の小さい順に決定的に選ぶ。空きが無ければ
    ``None``。開始セル自体が空いていればそれを返す。
    """
    cols, rws = _count(columns, "columns"), _count(rows, "rows")
    if cols * rws > _MAX_CELLS:
        raise ValueError(f"board must have at most {_MAX_CELLS} cells")
    if type(column) is not int or type(row) is not int:
        raise ValueError("column and row must be integers")
    taken = _occupied_cells(occupied, cols, rws)
    best = None
    for candidate_row in range(rws):
        for candidate_column in range(cols):
            if (candidate_column, candidate_row) in taken:
                continue
            key = (
                abs(candidate_column - column) + abs(candidate_row - row),
                candidate_row,
                candidate_column,
            )
            if best is None or key < best[0]:
                best = (key, (candidate_column, candidate_row))
    return None if best is None else best[1]


def classify_grid_placement(
    *,
    x,
    y,
    columns,
    rows,
    cell_size,
    occupied=(),
    origin_x=0.0,
    origin_y=0.0,
):
    """盤面への配置を ``place`` / reject 2種に分類する。

    - ``place``: 範囲内かつ空きセル。吸着先中心を返す。
    - ``reject_out_of_bounds``: 盤面外（右端・下端ちょうどを含む）。
    - ``reject_occupied``: 占有セル。上書きせず、最も近い空きセル
      （無ければ ``None``）を提案として返す。

    取り消し・置き換え（swap）・履歴は呼び出し側の状態管理であり、
    ここでは判定だけを行う。
    """
    cols, rws = _count(columns, "columns"), _count(rows, "rows")
    if cols * rws > _MAX_CELLS:
        raise ValueError(f"board must have at most {_MAX_CELLS} cells")
    size = _positive(cell_size, "cell_size")
    taken = _occupied_cells(occupied, cols, rws)
    snapped = snap_to_grid_cell(
        x=x, y=y, cell_size=size, origin_x=origin_x, origin_y=origin_y)
    column, row = snapped["cell"]
    result = {
        "schema": "aoi-grid-placement/1",
        "cell": (column, row),
        "center": snapped["center"],
        "columns": cols,
        "rows": rws,
    }
    if not (0 <= column < cols and 0 <= row < rws):
        result["state"] = "reject_out_of_bounds"
        result["suggested_cell"] = nearest_free_grid_cell(
            column=min(max(column, 0), cols - 1),
            row=min(max(row, 0), rws - 1),
            columns=cols,
            rows=rws,
            occupied=taken,
        )
        return result
    if (column, row) in taken:
        result["state"] = "reject_occupied"
        result["suggested_cell"] = nearest_free_grid_cell(
            column=column, row=row, columns=cols, rows=rws, occupied=taken)
        return result
    result["state"] = "place"
    result["suggested_cell"] = None
    return result


def clamp_point_to_bounds(*, x, y, min_x, min_y, max_x, max_y):
    """自由配置（部屋）の点を境界内へクランプし、動いたかを返す。

    グリッド吸着と対になる自由配置側の判定。境界上は内側として
    そのまま保持し、壁を越えた分だけを切り詰める。
    """
    px, py = _finite(x, "x"), _finite(y, "y")
    lo_x, hi_x = _finite(min_x, "min_x"), _finite(max_x, "max_x")
    lo_y, hi_y = _finite(min_y, "min_y"), _finite(max_y, "max_y")
    cx = clamp(value=px, low=lo_x, high=hi_x)
    cy = clamp(value=py, low=lo_y, high=hi_y)
    return {
        "schema": "aoi-free-placement-clamp/1",
        "point": (cx, cy),
        "clamped": (cx, cy) != (px, py),
        "clamped_x": cx != px,
        "clamped_y": cy != py,
    }
