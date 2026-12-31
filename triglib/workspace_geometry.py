"""3D工房（AR作業空間）向けの感覚的操作の数理・境界判定（stdlibのみ）。

UI・描画・状態管理には依存しない純粋関数だけを置く。組み立て側
（PSWBの単一状態、github.ioの3D工房）はここで判定し、結果を
stash/recall・ダイヤル確定・整列配置の各操作へ渡す。

角度の約束はPSWB回転ダイヤルと同一: 画面座標（x右・y下）で
「真上から時計回り」の度数。手操作は大ざっぱでよいので、境界は
すべてε許容幅を持ち、未到達と到達の境目をテストで固定する。
"""

from __future__ import annotations

import math

from triglib.primitives import _finite, _tolerance, clamp

__all__ = (
    "polar_angle_deg",
    "forward_rotation_deg",
    "clamp_forward_rotation",
    "stopper_reached",
    "classify_stash_drop",
    "equal_spacing_positions",
)

DEFAULT_FLICK_SPEED = 800.0  # px/s 相当。呼び出し側の単位に合わせて上書きする
DEFAULT_STOPPER_EPS_DEG = 6.0


def _positive(value, name):
    result = _finite(value, name)
    if result <= 0.0:
        raise ValueError(f"{name} must be a finite number > 0")
    return result


def polar_angle_deg(*, x, y, center_x=0.0, center_y=0.0):
    """中心から見た点の角度（真上=0°、時計回り、[0, 360)）。

    中心と一致する点は角度が定義できないため推測せず例外にする。
    """
    dx = _finite(x, "x") - _finite(center_x, "center_x")
    dy = _finite(y, "y") - _finite(center_y, "center_y")
    if dx == 0.0 and dy == 0.0:
        raise ValueError("polar angle is undefined at the center")
    return math.degrees(math.atan2(dx, -dy)) % 360.0


def forward_rotation_deg(*, start_deg, current_deg):
    """開始角から現在角までの時計回り回転量（[0, 360)）。

    0°/360°境界を跨いでも正の小さい回転として返す
    （例: 350°→10° は 20°）。逆回転は大きな正値になるので、
    順方向クランプと組み合わせて「戻せない」ダイヤルを作る。
    """
    start = _finite(start_deg, "start_deg")
    current = _finite(current_deg, "current_deg")
    return (current - start) % 360.0


def clamp_forward_rotation(*, rotation_deg, travel_deg):
    """順方向回転を [0, travel] にクランプ（逆回転・ストッパー超過なし）。"""
    travel = _positive(travel_deg, "travel_deg")
    return clamp(value=_finite(rotation_deg, "rotation_deg"), low=0.0, high=travel)


def stopper_reached(*, rotation_deg, travel_deg, eps_deg=DEFAULT_STOPPER_EPS_DEG):
    """ストッパー到達判定。travel-eps 以上で到達（境界含む）。"""
    travel = _positive(travel_deg, "travel_deg")
    eps = _tolerance(eps_deg)
    rotation = _finite(rotation_deg, "rotation_deg")
    return rotation >= travel - eps


def classify_stash_drop(
    *,
    x,
    y,
    width,
    height,
    velocity_x=0.0,
    velocity_y=0.0,
    flick_speed=DEFAULT_FLICK_SPEED,
    margin=0.0,
):
    """ドロップ位置とフリック速度から退避（stash）か保持（keep）かを判定。

    - 視界（[margin, width-margin] × [margin, height-margin]）の外へ
      落としたら退避。境界上は視界内として保持する。
    - 視界内でも、速さが flick_speed 以上で、かつ速度方向が
      最寄りの境界の外向きなら「ポイっと放った」として退避。
      境界へ向かわない速い移動（横切り等）は保持する。
    退避は削除ではない。呼び戻しは状態側（PSWB）の責務。
    """
    px, py = _finite(x, "x"), _finite(y, "y")
    w, h = _positive(width, "width"), _positive(height, "height")
    vx, vy = _finite(velocity_x, "velocity_x"), _finite(velocity_y, "velocity_y")
    threshold = _positive(flick_speed, "flick_speed")
    m = _tolerance(margin)
    if 2 * m >= min(w, h):
        raise ValueError("margin must leave a visible region")
    speed = math.hypot(vx, vy)
    outside = px < m or px > w - m or py < m or py > h - m
    # 最寄り境界の外向き成分: 左右上下のうち最も近い辺への距離で選ぶ
    distances = {"left": px - m, "right": w - m - px, "top": py - m, "bottom": h - m - py}
    nearest = min(distances, key=distances.get)
    outward = {"left": -vx, "right": vx, "top": -vy, "bottom": vy}[nearest]
    flicked = (not outside) and speed >= threshold and outward > 0.0
    return {
        "schema": "aoi-workspace-stash-drop/1",
        "state": "stash" if (outside or flicked) else "keep",
        "outside": outside,
        "flicked": flicked,
        "speed": speed,
        "nearest_edge": nearest,
        "edge_distance": distances[nearest],
    }


def equal_spacing_positions(*, count, start, end):
    """count 個を start..end に等間隔配置する座標列（両端含む）。

    count=1 は中点。テキスト精密入力の「等間隔整列」が使う。
    """
    if type(count) is not int or count < 1:
        raise ValueError("count must be an int >= 1")
    lo, hi = _finite(start, "start"), _finite(end, "end")
    if count == 1:
        return ((lo + hi) / 2.0,)
    step = (hi - lo) / (count - 1)
    return tuple(lo + step * i for i in range(count))
