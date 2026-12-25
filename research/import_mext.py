"""Import the pinned MEXT 2023 supplement (2026-03-27 revision).

Python 3.12+, standard library only. This is deliberately a snapshot importer,
not a general-purpose spreadsheet reader. An unreviewed source/layout change
fails closed. Source notations are kept alongside numeric values.
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
from urllib.request import urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SOURCE_URL = "https://www.mext.go.jp/content/20260327-mxt_kagsei-mext-000029402_02.xlsx"
SOURCE_SHA256 = "0d5a77077dd6cd91cbc2e6e317b8b218a38728c409eed452f1c10635a0d3099c"
LANDING_URL = "https://www.mext.go.jp/a_menu/syokuhinseibun/mext_00001.html"
SOURCE_ID = "mext-2023-20260327"
EXPECTED_FOODS = 2538
NS = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
TAG = "{" + NS["x"] + "}"

GROUPS = dict(zip((f"{i:02d}" for i in range(1, 19)), (
    "穀類", "いも及びでん粉類", "砂糖及び甘味類", "豆類", "種実類", "野菜類",
    "果実類", "きのこ類", "藻類", "魚介類", "肉類", "卵類", "乳類", "油脂類",
    "菓子類", "し好飲料類", "調味料及び香辛料類", "調理済み流通食品類",
)))

# Explicit columns and units prevent a shifted header from changing meanings.
# REFUSE is retained as source metadata: it is NOT a nutrient per edible 100 g.
FIELDS = (
    ("E", "REFUSE", "廃棄率", "%"),
    ("F", "ENERC", "エネルギー", "kJ"),
    ("G", "ENERC_KCAL", "エネルギー", "kcal"),
    ("H", "WATER", "水分", "g"),
    ("I", "PROTCAA", "アミノ酸組成によるたんぱく質", "g"),
    ("J", "PROT-", "たんぱく質", "g"),
    ("K", "FATNLEA", "脂肪酸のトリアシルグリセロール当量", "g"),
    ("L", "CHOLE", "コレステロール", "mg"),
    ("M", "FAT-", "脂質", "g"),
    ("N", "CHOAVLM", "利用可能炭水化物（単糖当量）", "g"),
    ("P", "CHOAVL", "利用可能炭水化物（質量計）", "g"),
    ("Q", "CHOAVLDF-", "差引き法による利用可能炭水化物", "g"),
    ("S", "FIB-", "食物繊維総量", "g"),
    ("T", "POLYL", "糖アルコール", "g"),
    ("U", "CHOCDF-", "炭水化物", "g"),
    ("V", "OA", "有機酸", "g"),
    ("W", "ASH", "灰分", "g"),
    ("X", "NA", "ナトリウム", "mg"),
    ("Y", "K", "カリウム", "mg"),
    ("Z", "CA", "カルシウム", "mg"),
    ("AA", "MG", "マグネシウム", "mg"),
    ("AB", "P", "リン", "mg"),
    ("AC", "FE", "鉄", "mg"),
    ("AD", "ZN", "亜鉛", "mg"),
    ("AE", "CU", "銅", "mg"),
    ("AF", "MN", "マンガン", "mg"),
    ("AH", "ID", "ヨウ素", "ug"),
    ("AI", "SE", "セレン", "ug"),
    ("AJ", "CR", "クロム", "ug"),
    ("AK", "MO", "モリブデン", "ug"),
    ("AL", "RETOL", "レチノール", "ug"),
    ("AM", "CARTA", "α-カロテン", "ug"),
    ("AN", "CARTB", "β-カロテン", "ug"),
    ("AO", "CRYPXB", "β-クリプトキサンチン", "ug"),
    ("AP", "CARTBEQ", "β-カロテン当量", "ug"),
    ("AQ", "VITA_RAE", "レチノール活性当量", "ug"),
    ("AR", "VITD", "ビタミンD", "ug"),
    ("AS", "TOCPHA", "α-トコフェロール", "mg"),
    ("AT", "TOCPHB", "β-トコフェロール", "mg"),
    ("AU", "TOCPHG", "γ-トコフェロール", "mg"),
    ("AV", "TOCPHD", "δ-トコフェロール", "mg"),
    ("AW", "VITK", "ビタミンK", "ug"),
    ("AX", "THIA", "ビタミンB1", "mg"),
    ("AY", "RIBF", "ビタミンB2", "mg"),
    ("AZ", "NIA", "ナイアシン", "mg"),
    ("BA", "NE", "ナイアシン当量", "mg"),
    ("BB", "VITB6A", "ビタミンB6", "mg"),
    ("BC", "VITB12", "ビタミンB12", "ug"),
    ("BD", "FOL", "葉酸", "ug"),
    ("BE", "PANTAC", "パントテン酸", "mg"),
    ("BF", "BIOT", "ビオチン", "ug"),
    ("BG", "VITC", "ビタミンC", "mg"),
    ("BH", "ALC", "アルコール", "g"),
    ("BI", "NACL_EQ", "食塩相当量", "g"),
)


def rich_text(element: ET.Element) -> str:
    """Return displayed OOXML text, excluding phonetic guides (rPh)."""
    parts = []
    for child in element:
        if child.tag == TAG + "t":
            parts.append(child.text or "")
        elif child.tag == TAG + "r":
            parts.extend(t.text or "" for t in child.findall("x:t", NS))
    return "".join(parts)


def parse_value(raw: str) -> dict:
    """Preserve trace, estimate, missing and source-note distinctions."""
    original = raw
    value = raw.strip()
    annotations = []
    if value.endswith("†"):
        value = value[:-1].strip()
        annotations.append("†")
    estimated = value.startswith("(") and value.endswith(")")
    if estimated:
        value = value[1:-1].strip()
    if value in ("", "-", "*"):
        if value == "*":
            annotations.append("*（第3章参照）")
        result = {"value": None, "raw": original, "status": "missing"}
    elif value == "Tr":
        result = {"value": None, "raw": original,
                  "status": "estimated_trace" if estimated else "trace"}
    else:
        if not re.fullmatch(r"(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?", value):
            raise ValueError(f"unrecognized source value: {original!r}")
        number = float(value)
        if not math.isfinite(number) or number < 0:
            raise ValueError(f"invalid source value: {original!r}")
        result = {"value": round(number, 10), "raw": original,
                  "status": "estimated" if estimated else "numeric"}
    if annotations:
        result["annotation"] = " ".join(annotations)
    return result


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def ensure_source(path: Path | str, download: bool = False) -> Path:
    """Reuse a verified local file; download atomically only when absent.

    A mismatched existing file is never overwritten. A mismatched download is
    never installed. The URL and digest describe one reviewed source version.
    """
    path = Path(path)
    if path.exists():
        if _sha256(path) != SOURCE_SHA256:
            raise ValueError(f"source SHA-256 mismatch; existing file kept: {path}")
        return path
    if not download:
        raise FileNotFoundError(f"source absent: {path}; use --download to fetch the pinned source")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".mext-", suffix=".xlsx", delete=False) as stream:
            temporary = Path(stream.name)
            with urlopen(SOURCE_URL, timeout=60) as response:
                total = 0
                while chunk := response.read(64 * 1024):
                    total += len(chunk)
                    if total > 10 * 1024 * 1024:
                        raise ValueError("source exceeds the 10 MiB download limit")
                    stream.write(chunk)
        if _sha256(temporary) != SOURCE_SHA256:
            raise ValueError("download SHA-256 mismatch; no source file installed")
        if path.exists():
            # Another process may have populated the cache during the transfer.
            return ensure_source(path)
        os.replace(temporary, path)
        temporary = None
        return path
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _sheet_rows(archive: ZipFile) -> dict[int, dict[str, str]]:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    sheets = workbook.find("x:sheets", NS)
    if sheets is None or not len(sheets) or sheets[0].get("name") != "表全体":
        raise ValueError("the first worksheet must be 表全体")
    shared = [rich_text(si) for si in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
    root = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    rows = {}
    for row in root.findall("x:sheetData/x:row", NS):
        number = int(row.attrib["r"])
        values = {}
        for cell in row.findall("x:c", NS):
            reference = cell.attrib["r"]
            match = re.fullmatch(r"([A-Z]+)(\d+)", reference)
            if match is None or int(match[2]) != number:
                raise ValueError(f"invalid cell reference: {reference}")
            column = match[1]
            value_node = cell.find("x:v", NS)
            value = value_node.text or "" if value_node is not None else ""
            cell_type = cell.get("t", "n")
            if cell_type == "s":
                value = shared[int(value)]
            elif cell_type == "inlineStr":
                inline = cell.find("x:is", NS)
                value = rich_text(inline) if inline is not None else ""
            elif cell_type not in ("n", "str"):
                raise ValueError(f"unsupported cell type at {reference}: {cell_type}")
            if cell.find("x:f", NS) is not None:
                raise ValueError(f"unexpected formula at {reference}")
            if column in values:
                raise ValueError(f"duplicate cell: {reference}")
            values[column] = value
        if number in rows:
            raise ValueError(f"duplicate row: {number}")
        rows[number] = values
    return rows


def parse_workbook(source: Path | str, retrieved_at: str | None = None) -> dict:
    """Read the verified full table once; group-specific sheets are duplicates."""
    source = ensure_source(source)
    retrieved_at = retrieved_at or date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", retrieved_at):
        raise ValueError("retrieved_at must be YYYY-MM-DD")
    date.fromisoformat(retrieved_at)
    with ZipFile(source) as archive:
        rows = _sheet_rows(archive)
    if rows.get(1, {}).get("BJ") != "更新日：2026年3月27日":
        raise ValueError("unexpected source revision")
    header = {column: value.strip() for column, value in rows.get(12, {}).items() if value.strip()}
    expected = {column: key for column, key, _, _ in FIELDS}
    expected["D"] = "成分識別子"
    if header != expected:
        raise ValueError("source nutrient columns differ from the reviewed schema")
    foods, seen = [], set()
    for row_number, row in rows.items():
        if row_number <= 12:
            continue
        code = row.get("B", "").strip()
        if not code and not row.get("D", "").strip():
            continue
        if not re.fullmatch(r"\d{5}", code) or code in seen:
            raise ValueError(f"invalid or duplicate food code at row {row_number}: {code!r}")
        group = row.get("A", "").strip()
        if group not in GROUPS or not code.startswith(group):
            raise ValueError(f"invalid food group at row {row_number}")
        name = row.get("D", "").strip()
        if not name:
            raise ValueError(f"empty food name at row {row_number}")
        nutrients = {}
        for column, key, _, _ in FIELDS:
            try:
                nutrients[key] = parse_value(row.get(column, ""))
            except ValueError as exc:
                raise ValueError(f"{code} {column}{row_number}: {exc}") from exc
        for column, key in (("O", "CHOAVLM"), ("R", "CHOAVLDF-")):
            marker = row.get(column, "").strip()
            if marker not in ("", "*"):
                raise ValueError(f"unrecognized annotation at {column}{row_number}")
            if marker:
                nutrients[key]["annotation"] = " ".join(filter(None, (nutrients[key].get("annotation"), marker)))
        if row.get("AG", "").strip():
            raise ValueError(f"unrecognized content at AG{row_number}")
        seen.add(code)
        foods.append({
            "id": f"mext:{code}", "code": code, "name": name,
            "group_code": group, "group_name": GROUPS[group], "basis_g": 100,
            "source_row": row_number, "source_url": (
                f"https://fooddb.mext.go.jp/details/details.pl?ITEM_NO={int(group)}_{code}_7&MODE=0&TYPE=print&WEIGHT=100"
            ), "note": row.get("BJ", "").strip(), "nutrients": nutrients,
        })
    if len(foods) != EXPECTED_FOODS:
        raise ValueError(f"expected {EXPECTED_FOODS} foods, got {len(foods)}")
    return {
        "schema_version": 1,
        "source": {
            "id": SOURCE_ID,
            "title": "日本食品標準成分表（八訂）増補2023年（2026年3月27日更新）",
            "url": SOURCE_URL, "landing_url": LANDING_URL,
            "retrieved_at": retrieved_at, "revision_date": "2026-03-27",
            "sha256": SOURCE_SHA256,
            "attribution": "日本食品標準成分表（八訂）増補2023年から引用",
            "terms_url": "https://www.mext.go.jp/a_menu/syokuhinseibun/index.htm",
        },
        "nutrients": [{
            "id": key, "label": label, "unit": unit,
            "basis": "as_purchased_mass_percent" if key == "REFUSE" else "per_100g_edible",
        } for _, key, label, unit in FIELDS],
        "foods": foods,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(".cache/mext-20260327.xlsx"))
    parser.add_argument("--output", type=Path, default=Path("data/foods.json"))
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--retrieved-at", help="source acquisition date, YYYY-MM-DD; default today")
    args = parser.parse_args(argv)
    data = parse_workbook(ensure_source(args.source, args.download), args.retrieved_at)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"foods": len(data["foods"]), "fields": len(data["nutrients"]), "output": str(args.output)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
