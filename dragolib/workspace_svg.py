"""3D工房ワークスペースの描画専用SVG（stdlibのみ）。

受け取るのは「固有形状（局所座標の頂点・面）＋Transform＋操作状態」
の素のデータだけ。状態の再判定・入力ロジックは持ち込まない
（退避かどうか、ダイヤルがストッパーに到達したかは呼び出し側が
判定済みの値を渡す）。形状は破壊せず、Transformだけを適用して
正射影で描く。退避中の物体は削除されたように見せず、破線の輪郭と
存在バッジで「保持されている」ことを示す。
"""

from __future__ import annotations

import math
from html import escape

__all__ = ["workspace_svg", "dial_feedback_svg"]


def _finite(value, name):
    if type(value) in (int, float):
        try:
            number = float(value)
        except OverflowError:
            pass
        else:
            if math.isfinite(number):
                return number
    raise ValueError(f"{name} must be a finite number")


def _vec3(value, name):
    if isinstance(value, (str, bytes)) or len(value) != 3:
        raise ValueError(f"{name} must be a 3-sequence")
    return tuple(_finite(c, name) for c in value)


def _rotate(point, rotation_deg):
    """XYZ Euler（度）を局所座標へ適用。入力点は変更しない。"""
    x, y, z = point
    rx, ry, rz = (math.radians(a) for a in rotation_deg)
    y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
    x, z = x * math.cos(ry) + z * math.sin(ry), -x * math.sin(ry) + z * math.cos(ry)
    x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
    return (x, y, z)


def _contour_point(value):
    """輪郭点は固有座標の2点（平面 z=0）か3点。形状そのものは変更しない。"""
    if isinstance(value, (str, bytes)) or len(value) not in (2, 3):
        raise ValueError("contour point must be a 2- or 3-sequence")
    x, y = _finite(value[0], "contour"), _finite(value[1], "contour")
    return (x, y, _finite(value[2], "contour") if len(value) == 3 else 0.0)


def _project(obj, *, cx, cy, unit):
    vertices = [_vec3(v, "vertex") for v in obj.get("vertices") or ()]
    contour = [_contour_point(v) for v in obj.get("contour") or ()]
    if contour and len(contour) < 3:
        raise ValueError("contour needs at least three points")
    if not vertices and not contour:
        raise ValueError("object needs vertices or a contour")
    position = _vec3(obj.get("position", (0, 0, 0)), "position")
    rotation = _vec3(obj.get("rotation_deg", (0, 0, 0)), "rotation_deg")
    scale = _vec3(obj.get("scale", (1, 1, 1)), "scale")
    def place(local_points):
        placed = []
        for vertex in local_points:
            local = tuple(v * s for v, s in zip(vertex, scale))
            world = tuple(p + r for p, r in zip(position, _rotate(local, rotation)))
            placed.append((cx + world[0] * unit, cy - world[1] * unit, world[2]))
        return placed

    return place(vertices), place(contour)


def _fmt(value):
    return f"{_finite(value, 'SVG number'):.2f}".rstrip("0").rstrip(".") or "0"


def workspace_svg(objects, *, width=640, height=480, unit=40.0, dial=None):
    """物体列をSVG文字列へ。objects は素のdict列（状態判定は済んでいる前提）。

    各dict: ``id`` と、固有座標の ``vertices``（任意で ``faces``）か
    閉じた輪郭 ``contour``（2点=平面上の固有座標、3点も可）の少なくとも
    一方。任意で ``position`` / ``rotation_deg`` / ``scale`` / ``stashed``。
    輪郭も形状の一部として保持し、Transformだけを適用して描く（紙面の
    ような2D物体を3D頂点へ無理に変換しない）。``dial`` は
    :func:`dial_feedback_svg` へそのまま渡すdict。
    """
    w = _finite(width, "width")
    h = _finite(height, "height")
    u = _finite(unit, "unit")
    if w <= 0 or h <= 0 or u <= 0:
        raise ValueError("width/height/unit must be > 0")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_fmt(w)} {_fmt(h)}" '
        f'role="img" aria-label="3D workspace">'
    ]
    stashed_count = 0
    for obj in objects:
        object_id = escape(str(obj["id"]), quote=True)
        stashed = bool(obj.get("stashed", False))
        stashed_count += stashed
        points, contour_points = _project(obj, cx=w / 2, cy=h / 2, unit=u)
        cls = "workspace-object stashed" if stashed else "workspace-object"
        style = (
            'fill="none" stroke="#888" stroke-dasharray="4 3" opacity="0.55"'
            if stashed else 'fill="rgba(80,140,255,0.25)" stroke="#36c"'
        )
        if contour_points:
            pts = " ".join(f"{_fmt(x)},{_fmt(y)}" for x, y, _ in contour_points)
            parts.append(
                f'<polygon class="{cls} workspace-contour" '
                f'data-object-id="{object_id}" '
                f'data-stashed="{str(stashed).lower()}" points="{pts}" {style}/>')
        faces = obj.get("faces") or []
        if faces:
            for face in faces:
                if not isinstance(face, (list, tuple)) or len(face) != 3:
                    raise ValueError("face must be a triangle")
                if any(isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < len(points)
                       for i in face):
                    raise ValueError("face indices must be integers in vertex range")
                pts = " ".join(
                    f"{_fmt(points[i][0])},{_fmt(points[i][1])}" for i in face)
                parts.append(
                    f'<polygon class="{cls}" data-object-id="{object_id}" '
                    f'data-stashed="{str(stashed).lower()}" points="{pts}" {style}/>')
        elif points:
            pts = " ".join(f"{_fmt(x)},{_fmt(y)}" for x, y, _ in points)
            parts.append(
                f'<polyline class="{cls}" data-object-id="{object_id}" '
                f'data-stashed="{str(stashed).lower()}" points="{pts}" {style}/>')
    if stashed_count:
        # 退避は削除ではない: 存在を常時表示し、呼び戻し可能だと分かる形にする
        parts.append(
            f'<g class="workspace-stash-badge" data-stashed-count="{stashed_count}">'
            f'<rect x="8" y="8" rx="6" width="118" height="24" '
            f'fill="rgba(0,0,0,0.55)"/>'
            f'<text x="16" y="24" fill="#fff" font-size="13">'
            f'退避中 {stashed_count}（保持）</text></g>')
    if dial is not None:
        parts.append(dial_feedback_svg(**dial))
    parts.append("</svg>")
    return "".join(parts)


def dial_feedback_svg(*, rotation_deg, travel_deg, at_stopper,
                      cx=560.0, cy=400.0, radius=56.0,
                      returning=False, return_ms=600.0):
    """回転ダイヤルの視覚フィードバック（回転角の弧＋ストッパー到達表示）。

    到達判定そのものは呼び出し側（Aoi/PSWB）が済ませ、ここは
    ``at_stopper`` を色とクラスへ写すだけ。``returning`` はリリース後の
    復帰中であることを呼び出し側が判定済みで渡す値で、真のときだけ
    現在角から0へ戻る宣言的アニメーション（SMIL、JSなし）を描く。
    動きを減らす設定の利用者向けに止めるかどうかも呼び出し側が決め、
    その場合は ``returning=False`` で静止表示になる。
    """
    rotation = _finite(rotation_deg, "rotation_deg")
    travel = _finite(travel_deg, "travel_deg")
    if travel <= 0:
        raise ValueError("travel_deg must be > 0")
    cx = _finite(cx, "cx")
    cy = _finite(cy, "cy")
    radius = _finite(radius, "radius")
    duration = _finite(return_ms, "return_ms")
    if returning and duration <= 0:
        raise ValueError("return_ms must be > 0 when returning")
    shown = min(max(rotation, 0.0), travel)
    # 真上から時計回り（PSWB/Aoiと同一の角度約束）
    def point(angle_deg):
        rad = math.radians(angle_deg)
        return (cx + radius * math.sin(rad), cy - radius * math.cos(rad))
    x0, y0 = point(0.0)
    x1, y1 = point(shown)
    xs, ys = point(travel)
    large = 1 if shown > 180 else 0
    cls = "workspace-dial at-stopper" if at_stopper else "workspace-dial"
    if returning:
        cls += " returning"
    color = "#2a9d4a" if at_stopper else "#36c"
    rotor = ""
    if returning and shown > 0:
        # マーカーは真上（0度）に置き、現在角から0へ回して復帰を見せる。
        # 状態は変えない描画だけのアニメーションで、終了後は0で静止する。
        rotor = (
            f'<g class="workspace-dial-rotor">'
            f'<animateTransform attributeName="transform" type="rotate" '
            f'from="{_fmt(shown)} {_fmt(cx)} {_fmt(cy)}" '
            f'to="0 {_fmt(cx)} {_fmt(cy)}" dur="{_fmt(duration)}ms" '
            f'fill="freeze"/>'
            f'<circle cx="{_fmt(x0)}" cy="{_fmt(y0)}" r="7" '
            f'fill="{color}"/></g>')
    returning_attr = ' data-returning="true"' if returning else ""
    return (
        f'<g class="{cls}" data-rotation="{_fmt(shown)}" '
        f'data-at-stopper="{str(bool(at_stopper)).lower()}"{returning_attr}>'
        f'<circle cx="{_fmt(cx)}" cy="{_fmt(cy)}" r="{_fmt(radius)}" '
        f'fill="none" stroke="#bbb"/>'
        f'<path d="M {_fmt(x0)} {_fmt(y0)} A {_fmt(radius)} {_fmt(radius)} 0 '
        f'{large} 1 {_fmt(x1)} {_fmt(y1)}" fill="none" stroke="{color}" '
        f'stroke-width="5"/>'
        f'<circle class="workspace-dial-stopper" cx="{_fmt(xs)}" cy="{_fmt(ys)}" '
        f'r="6" fill="{color}"/>{rotor}</g>')
