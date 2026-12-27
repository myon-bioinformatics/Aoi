"""🖼️ Small pictures: Ironmate's pixel grid and an outline icon drawn as SVG by dragolib/static_svg.py (taken over from PySaiyanWeBoo)."""
from __future__ import annotations

import random
import xml.etree.ElementTree as ET

import pytest

from dragowing import static_svg

GRID = {"schema": "ironmate-pixel-grid/1", "width": 2, "height": 2, "colors": ["#00000000", "#ff0000ff", "#00ff0080"], "pixels": [[1, 0], [2, 1]]}
OUTLINE = {"schema": "taxontoy-icon-path/1", "size": 24, "fill": "#2563eb", "d": "M2 2H22V22H2Z"}


def test_a_pixel_grid_is_one_rect_a_cell_as_ironmates_tools_write_it():
    svg = static_svg().pixel_grid_svg(GRID, 3)
    assert svg == ('<svg xmlns="http://www.w3.org/2000/svg" width="6" height="6" viewBox="0 0 2 2" shape-rendering="crispEdges">'
                   '<rect x="0" y="0" width="1" height="1" fill="#ff0000" fill-opacity="1"/>'
                   '<rect x="0" y="1" width="1" height="1" fill="#00ff00" fill-opacity="0.5019607843137255"/>'
                   '<rect x="1" y="1" width="1" height="1" fill="#ff0000" fill-opacity="1"/></svg>')
    assert static_svg().pixel_grid_svg(GRID) == svg.replace('width="6" height="6"', 'width="2" height="2"')
    assert GRID["pixels"] == [[1, 0], [2, 1]]   # the grid is read, not changed


def test_random_grids_draw_every_visible_cell_once():
    rng, draw = random.Random(11), static_svg().pixel_grid_svg
    for _ in range(40):
        width, height, scale = rng.randint(1, 12), rng.randint(1, 12), rng.randint(1, 16)
        colors = ["#%06x%02x" % (rng.getrandbits(24), rng.choice((0, 1, 127, 255))) for _ in range(rng.randint(1, 6))]
        grid = {"schema": static_svg().PIXEL_GRID, "width": width, "height": height, "colors": colors,
                "pixels": [[rng.randrange(len(colors)) for _ in range(width)] for _ in range(height)]}
        root = ET.fromstring(draw(grid, scale))
        assert (root.get("width"), root.get("height"), root.get("viewBox")) == (str(width * scale), str(height * scale), f"0 0 {width} {height}")
        seen = {(int(rect.get("x")), int(rect.get("y"))): (rect.get("fill"), float(rect.get("fill-opacity"))) for rect in root}
        want = {(x, y): (colors[i][:7], int(colors[i][7:], 16) / 255) for y, row in enumerate(grid["pixels"]) for x, i in enumerate(row) if int(colors[i][7:], 16)}
        assert seen == want and len(root) == len(want)


def test_an_icon_is_an_outline_or_a_square_grid_at_one_size():
    draw = static_svg().icon_svg
    assert draw(OUTLINE) == '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path d="M2 2H22V22H2Z" fill="#2563eb"/></svg>'
    assert draw(OUTLINE, 48).startswith('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24">')
    dots = draw(GRID, 24)
    assert dots.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 2 2" shape-rendering="crispEdges">')
    assert dots.count("<rect ") == 3
    assert draw(GRID, 24) != draw(OUTLINE, 24)


@pytest.mark.parametrize("bad,scale,message", [
    (None, 1, "a pixel grid is"), ([], 1, "a pixel grid is"), ({**GRID, "schema": "x"}, 1, "a pixel grid is"), ({**GRID, "width": 300}, 1, "a pixel grid is"),
    ({**GRID, "width": 2.0}, 1, "a pixel grid is"), ({**GRID, "colors": ["#ff0000"]}, 1, "colors are #RRGGBBAA"), ({**GRID, "colors": ['#ff0000ff"']}, 1, "colors are #RRGGBBAA"),
    ({**GRID, "colors": []}, 1, "colors are #RRGGBBAA"), ({**GRID, "pixels": []}, 1, "pixels are height rows"), ({**GRID, "pixels": [[1, 0], [3, 1]]}, 1, "pixels are height rows"),
    ({**GRID, "pixels": [[1, 0], [True, 1]]}, 1, "pixels are height rows"), (GRID, 0, "1 to 16 times"), (GRID, 17, "1 to 16 times"), (GRID, 2.0, "1 to 16 times"),
])
def test_a_grid_that_is_not_one_is_refused(bad, scale, message):
    with pytest.raises(ValueError, match=message):
        static_svg().pixel_grid_svg(bad, scale)


@pytest.mark.parametrize("bad,size,message", [
    (OUTLINE, 4, "8 to 512 px"), (OUTLINE, 24.0, "8 to 512 px"), ({**OUTLINE, "fill": "blue"}, 24, "an outline icon is"), ({**OUTLINE, "size": 0}, 24, "an outline icon is"),
    ({**OUTLINE, "d": 'M2 2Z"/><script>alert(1)</script>'}, 24, "an outline icon is"), ({**OUTLINE, "d": "2 2Z"}, 24, "an outline icon is"), ({**OUTLINE, "d": ""}, 24, "an outline icon is"),
    ({**GRID, "width": 1, "pixels": [[1], [2]]}, 24, "is square"), ({"schema": "other"}, 24, "a pixel grid is"), (None, 24, "a pixel grid is"),
])
def test_an_icon_that_is_not_one_is_refused(bad, size, message):
    with pytest.raises(ValueError, match=message):
        static_svg().icon_svg(bad, size)
