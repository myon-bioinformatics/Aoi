"""🖼️ Small pictures: Ironmate's pixel grid and an outline icon drawn as SVG by dragolib/static_svg.py (taken over from PySaiyanWeBoo)."""
from __future__ import annotations

import random
import re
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


def test_a_qr_code_is_drawn_from_its_modules_alike_in_python_and_the_browser():
    """🔳 Every module is where the rows say, 4 light ones around; the page's qrSvg writes the same characters; what is no code is refused."""
    import json, shutil, subprocess
    rng, draw = random.Random(), static_svg()
    codes = [[''.join(rng.choice('01') for _ in range(count)) for _ in range(count)] for count in (21, 17 + 4 * rng.randint(2, 39), 177)]
    for rows in codes:
        svg, side = draw.qr_svg(rows), len(rows) + 8
        assert f'viewBox="0 0 {side} {side}"' in svg and svg.count('<path') == 2
        cells = [[0] * side for _ in range(side)]
        for x, y, wide, back in re.findall(r'M(\d+) (\d+)h(\d+)v1h-(\d+)z', svg):
            assert wide == back
            for at in range(int(x), int(x) + int(wide)):
                cells[int(y)][at] += 1
        assert [''.join(map(str, row[4:-4])) for row in cells[4:-4]] == rows
        assert not any(map(any, cells[:4] + cells[-4:])) and not any(any(row[:4] + row[-4:]) for row in cells)
    wrong = [[], ['1' * 21] * 20, ['1' * 22] * 22, ['1' * 21] * 20 + ['1' * 20], ['2' * 21] * 21, ['1' * 181] * 181]
    for rows in (*wrong, None, '1' * 21):
        with pytest.raises(ValueError, match='QR code'):
            draw.qr_svg(rows)
    if not (node := shutil.which('node')):
        pytest.skip('the browser twin needs Node')
    script = draw.QR_SVG_JS + ('const {codes, wrong} = JSON.parse(require("node:fs").readFileSync(0, "utf8"));'
                               'const refused = wrong.filter(rows => {try {qrSvg(rows); return false} catch {return true}}).length;'
                               'process.stdout.write(JSON.stringify([codes.map(qrSvg), refused]))')
    done = subprocess.run([node, '-e', script], input=json.dumps({'codes': codes, 'wrong': wrong}), capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(done.stdout) == [[draw.qr_svg(rows) for rows in codes], len(wrong)]
