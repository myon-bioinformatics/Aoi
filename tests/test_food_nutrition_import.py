"""Source pinning, nutrition notations and OOXML display-text boundaries."""

import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / "research" / "food-nutrition-graph"
SPEC = importlib.util.spec_from_file_location("food_nutrition_import", Path(__file__).resolve().parents[1] / "research" / "import_mext.py")
importer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(importer)


class FoodNutritionImportTests(unittest.TestCase):
    def test_trace_estimate_missing_and_true_zero_stay_distinct(self):
        expected = {
            "0": (0.0, "numeric"), "(0)": (0.0, "estimated"),
            "Tr": (None, "trace"), "(Tr)": (None, "estimated_trace"),
            "-": (None, "missing"), "*": (None, "missing"),
            "(7.8)": (7.8, "estimated"), "20.3†": (20.3, "numeric"),
            "64.900000000000006": (64.9, "numeric"),
        }
        for raw, (value, status) in expected.items():
            with self.subTest(raw=raw):
                result = importer.parse_value(raw)
                self.assertEqual((result["value"], result["status"]), (value, status))
                self.assertEqual(result["raw"], raw)
        self.assertEqual(importer.parse_value("20.3†")["annotation"], "†")
        self.assertIn("第3章", importer.parse_value("*")["annotation"])
        for invalid in ("NaN", "inf", "1e999", "-1", "N/A", "1??"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                importer.parse_value(invalid)

    def test_phonetic_guides_do_not_leak_into_displayed_names(self):
        root = ET.fromstring(
            '<si xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<r><t>木綿</t></r><r><t>豆腐</t></r>'
            '<rPh sb="0" eb="2"><t>モメン</t></rPh>'
            '<rPh sb="2" eb="4"><t>トウフ</t></rPh></si>'
        )
        self.assertEqual(importer.rich_text(root), "木綿豆腐")

    def test_cached_source_is_verified_and_reused_without_network(self):
        payload = b"verified workbook bytes"
        expected = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source.xlsx"
            source.write_bytes(payload)
            with mock.patch.object(importer, "SOURCE_SHA256", expected), mock.patch.object(importer, "urlopen") as download:
                self.assertEqual(importer.ensure_source(source, download=True), source)
                download.assert_not_called()

    def test_mismatched_cached_source_is_not_overwritten_or_redownloaded(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source.xlsx"
            source.write_bytes(b"old source")
            with mock.patch.object(importer, "urlopen") as download, self.assertRaises(ValueError):
                importer.ensure_source(source, download=True)
            download.assert_not_called()
            self.assertEqual(source.read_bytes(), b"old source")

    def test_new_download_is_only_installed_after_digest_verification(self):
        payload = b"downloaded workbook bytes"
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source.xlsx"
            with mock.patch.object(importer, "urlopen", return_value=io.BytesIO(payload)), self.assertRaises(ValueError):
                importer.ensure_source(source, download=True)
            self.assertEqual(list(Path(folder).iterdir()), [])
            expected = hashlib.sha256(payload).hexdigest()
            with mock.patch.object(importer, "SOURCE_SHA256", expected), mock.patch.object(importer, "urlopen", return_value=io.BytesIO(payload)):
                importer.ensure_source(source, download=True)
            self.assertEqual(source.read_bytes(), payload)
            self.assertEqual(list(Path(folder).iterdir()), [source])

    def test_xlsx_formula_and_unexpected_sheet_fail_instead_of_using_cached_values(self):
        for name, cell in (
            ("別の表", '<c r="A1"><v>100</v></c>'),
            ("表全体", '<c r="A1"><f>1+1</f><v>2</v></c>'),
        ):
            with self.subTest(name=name, cell=cell):
                buffer = io.BytesIO()
                with ZipFile(buffer, "w") as archive:
                    archive.writestr("xl/workbook.xml", f'<workbook xmlns="{importer.NS["x"]}"><sheets><sheet name="{name}"/></sheets></workbook>')
                    archive.writestr("xl/sharedStrings.xml", f'<sst xmlns="{importer.NS["x"]}"/>')
                    archive.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{importer.NS["x"]}"><sheetData><row r="1">{cell}</row></sheetData></worksheet>')
                buffer.seek(0)
                with ZipFile(buffer) as archive, self.assertRaises(ValueError):
                    importer._sheet_rows(archive)

    def test_snapshot_matches_reviewed_source_identity_and_representative_values(self):
        with gzip.open(ROOT / "snapshot.json.gz", "rt", encoding="utf-8") as stream:
            data = json.load(stream)
        self.assertEqual(data["source"]["sha256"], importer.SOURCE_SHA256)
        foods = {food["code"]: food for food in data["foods"]}
        self.assertEqual(len(foods), 2538)
        self.assertEqual(len(foods), len(data["foods"]))
        self.assertEqual(len(data["nutrients"]), 54)
        self.assertEqual(sum(food["group_code"] == "18" for food in foods.values()), 55)
        self.assertEqual(foods["01088"]["name"], "こめ　［水稲めし］　精白米　うるち米")
        for code, expected in {
            "01088": (156.0, 2.5, 0.3, 37.1),
            "04032": (73.0, 7.0, 4.9, 1.5),
            "18049": (104.0, 7.8, 6.8, 3.8),
        }.items():
            actual = tuple(foods[code]["nutrients"][key]["value"] for key in ("ENERC_KCAL", "PROT-", "FAT-", "CHOCDF-"))
            self.assertEqual(actual, expected)
        self.assertEqual(foods["18049"]["nutrients"]["PROT-"]["status"], "estimated")
        self.assertEqual(foods["03032"]["nutrients"]["FIB-"]["annotation"], "†")
        self.assertIsNone(foods["06371"]["nutrients"]["ID"]["value"])
        self.assertEqual(foods["06371"]["nutrients"]["ID"]["raw"], "*")


if __name__ == "__main__":
    unittest.main()
