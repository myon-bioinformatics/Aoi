"""Public PNG and SVG entrypoints delegate without a second module or renderer."""
import importlib
import json
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import dragowing

ROOT = Path(__file__).resolve().parents[1]


def _cli(tmp_path, *args, data=None):
    return subprocess.run([sys.executable, "-I", "-S", str(ROOT / "dragowing.py"), *args],
                          input=data, cwd=tmp_path, capture_output=True)


def test_png_accessor_preserves_canonical_identity_and_limits(monkeypatch):
    owner = importlib.import_module("dragolib.png")
    png = dragowing.png()
    assert png is owner is dragowing.png()
    assert png.Image is owner.Image and png.ImageDecodeError is owner.ImageDecodeError
    raw = png.encode_png(png.Image.new("RGBA", (2, 2), (10, 20, 30, 40)))
    assert owner.decode_png_rgba(raw) == (2, 2, [bytes((10, 20, 30, 40)) * 2] * 2)
    monkeypatch.setattr(owner, "MAX_IMAGE_PIXELS", 1)
    with pytest.raises(png.DecompressionBombError):
        png.open_bytes(raw)
    with pytest.raises(owner.ImageDecodeError):
        png.open_bytes(b"not PNG")


def test_png_by_path_and_foreign_module_rejection(tmp_path):
    code = f"""
import importlib.util, sys, types
spec = importlib.util.spec_from_file_location('draw_by_path', {str(ROOT / 'dragowing.py')!r})
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
assert 'dragolib.png' not in sys.modules
assert m.png() is __import__('dragolib.png', fromlist=['Image'])
assert 'png' not in sys.modules
foreign = types.ModuleType('dragolib.png'); foreign.__file__ = '/foreign/png.py'
sys.modules['dragolib.png'] = foreign
try: m.png()
except ImportError: pass
else: raise AssertionError('foreign PNG accepted')
assert sys.modules['dragolib.png'] is foreign
foreign_package = types.ModuleType('dragolib'); foreign_package.__file__ = '/foreign/__init__.py'
sys.modules['dragolib'] = foreign_package
try: m.png()
except ImportError: pass
else: raise AssertionError('foreign package accepted')
assert sys.modules['dragolib'] is foreign_package
"""
    result = subprocess.run([sys.executable, "-I", "-S", "-c", code], cwd=tmp_path, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_png_cli_pixel_io_and_failures(tmp_path):
    png = dragowing.png()
    image = png.Image.new("RGB", (2, 1), (10, 20, 30))
    raw = png.encode_png(image)
    before = tmp_path / "before.png"
    after = tmp_path / "after.png"
    before.write_bytes(raw)
    after.write_bytes(png.encode_png(png.Image("RGB", (2, 1), bytes((11, 20, 30, 10, 20, 30)))))
    info = _cli(tmp_path, "--png-info", str(before))
    assert info.returncode == 0 and json.loads(info.stdout) == {"width": 2, "height": 1, "mode": "RGB", "frames": 1}
    diff = _cli(tmp_path, "--png-diff", "-", str(after), data=raw)
    assert diff.returncode == 0 and json.loads(diff.stdout) == {"changed_pixels": 1, "bbox": [0, 0, 1, 1], "max_diff": 1}
    reencoded = _cli(tmp_path, "--png-reencode", str(before))
    assert reencoded.returncode == 0 and png.decode_png_rgba(reencoded.stdout) == png.decode_png_rgba(raw)
    assert before.read_bytes() == raw
    # A valid one-frame APNG still has animation metadata; reencoding must not drop it.
    chunk = png._png_chunk
    animated = raw[:33] + chunk(b"acTL", struct.pack(">II", 1, 0)) + chunk(b"fcTL", struct.pack(">IIIIIHHBB", 0, 2, 1, 0, 0, 1, 10, 0, 0)) + raw[33:]
    assert "loop" in png.Image.open(animated).info
    bad = tmp_path / "bad.png"; bad.write_bytes(b"not PNG")
    tiny = tmp_path / "tiny.png"; tiny.write_bytes(png.encode_png(png.Image.new("RGB", (1, 1), (0, 0, 0))))
    for args, data in [(("--png-info", str(bad)), None), (("--png-diff", str(before), str(tiny)), None),
                       (("--png-diff", "-", "-"), raw), (("--png-reencode", "-"), animated),
                       (("--png-info", str(before), "--svg"), None)]:
        result = _cli(tmp_path, *args, data=data)
        assert result.returncode != 0 and result.stdout == b"" and result.stderr, args


def test_figure_svg_cli_reuses_existing_svg_and_legacy_html(tmp_path):
    spec = dragowing.series_figure([0, 1], [1, 2], title="画像の例")
    expected = dragowing.figure_svg(spec)
    # Confirm bytes from existing owner, no alternate renderer or SVG rasterizer.
    assert expected == dragowing.static_svg().Figure(spec).to_image("svg")
    assert ET.fromstring(expected).tag.endswith("}svg")
    source = tmp_path / "figure.json"; source.write_text(json.dumps(spec), encoding="utf-8")
    for name, raw in [(str(source), None), ("-", dragowing._json_structure().dump_toon(spec).encode())]:
        result = _cli(tmp_path, "--figure-svg", name, data=raw)
        assert result.returncode == 0 and result.stdout == expected, result.stderr
    for data in [b"{}", b"<svg/>", b'{"data":[{"type":"unsupported"}]}']:
        result = _cli(tmp_path, "--figure-svg", "-", data=data)
        assert result.returncode != 0 and not result.stdout and result.stderr
    legacy = _cli(tmp_path, "-", data=b"<p>one</p><p>two</p>")
    assert legacy.returncode == 0 and json.loads(legacy.stdout) == {"p": 2}
