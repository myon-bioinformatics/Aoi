"""Encode a QR module matrix in PythDRagoras and hand the same numbers to DRAgoWing."""
from pathlib import Path

import dragowing
from pythlib.qr_code import encode_qr

ROOT = Path(__file__).resolve().parents[1]


def test_encoded_modules_are_the_heatmap_values():
    symbol = encode_qr("Aoi")
    assert Path(encode_qr.__code__.co_filename).resolve().is_relative_to(ROOT / "pythdragoras")
    assert Path(dragowing.matrix_figure.__code__.co_filename).resolve().is_relative_to(ROOT / "dragowing")
    assert symbol["version"] == 1
    assert symbol["size"] == 21
    columns = list(range(symbol["size"]))
    figure = dragowing.matrix_figure(columns, columns, symbol["modules"], title="Aoi")
    assert figure["data"][0]["z"] == symbol["modules"]
    assert figure["data"][0]["z"][0][0] == 1
    assert figure["data"][0]["z"][13][8] == 1


def test_utf8_symbol_keeps_its_module_grid():
    symbol = encode_qr("日本語", ecc="H")
    assert symbol["version"] == 2
    assert symbol["size"] == 25
    columns = list(range(symbol["size"]))
    figure = dragowing.matrix_figure(columns, columns, symbol["modules"])
    assert figure["data"][0]["z"] == symbol["modules"]
    assert all(bit in (0, 1) for row in symbol["modules"] for bit in row)
