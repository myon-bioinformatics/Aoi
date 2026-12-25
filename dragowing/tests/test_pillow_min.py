"""pillow_min is DRAgoWing's stdlib PNG/APNG module; consumers lock these bytes."""
import ast
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "dragolib" / "pillow_min.py"


def test_pillow_min_imports_only_the_standard_library():
    tree = ast.parse(MODULE.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            names.add((node.module or "").split(".")[0])
    assert names <= set(sys.stdlib_module_names) | {"__future__"}


def test_pillow_min_resize_box_and_png_round_trip():
    pm = runpy.run_path(str(MODULE))
    Image = pm["Image"]
    rgba = Image("RGBA", (2, 2), bytes([255, 0, 0, 255, 0, 0, 255, 255, 0, 0, 0, 0, 0, 0, 255, 255]))
    one = rgba.resize((1, 1))
    assert one.getpixel((0, 0)) == (85, 0, 170, 191)
    square = Image.open(pm["encode_png"](rgba.resize((8, 8))))
    assert square.size == (8, 8) and square.mode == "RGBA"
    cropped = rgba.crop((0, 0, 1, 1))
    assert cropped.size == (1, 1) and cropped.getpixel((0, 0)) == (255, 0, 0, 255)
