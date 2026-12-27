"""🪧 絵文字のしるし（TaxOntOy の対応表）を Aoi のテストから行き来する。

``vendor/taxolib/emoji-signs.toon`` は「名前: 絵文字 言葉」の対応表（TaxOntOy が持ち主、``vendor.lock.json`` で固定）。
ここでは 2 つを確かめる: 名前 → 表示 → 名前 と戻れること、Aoi が出す文字のうち、ボタンや設定のしるしの絵文字を
別の言葉に付けている所（使い回し）が、下に書いた一覧のままであること。新しい使い回しを足すとこのテストが落ちる。
"""
from __future__ import annotations

import ast
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
import toon_format  # noqa: E402

_spec = importlib.util.spec_from_file_location("aoi_emoji_signs", ROOT / "vendor/taxolib/emoji_signs.py")
signs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(signs)
TABLE = signs.table(toon_format.decode)

# ボタン・設定のしるしの区分。state（✅ ⚠️ など）は文の頭に付ける印なので、言葉が続いても使い回しに数えない。
LABEL_AREAS = ("header", "switch", "setting", "action")
# いま Aoi にある使い回し: 「出している文字」→ その絵文字がもともと表すしるし。減らすのはよい。増やさない。
KNOWN_REUSE = {
    "❓ 誤差の範囲が重なり": "header.help",
    "🔎 引数を": "action.search",
    "🧭 %s": "switch.si",
    "🧭 SI": "switch.si",
    "🧭 出力の次元が合わない": "switch.si",
    "🧭 単位が残る": "switch.si",
    "🧭 左辺": "switch.si",
    "🧹 パッケージの関数を総当たりで": "action.clear",
}


def shown_pairs():
    """Aoi のソースの文字列（説明文は除く）にある「しるしの絵文字 + 言葉」: {出している文字: [ファイル]}。"""
    marks = sorted({signs.sign(f"{area}.{name}", TABLE)["emoji"].replace("\ufe0f", "") for area in LABEL_AREAS for name in TABLE["signs"][area]},
                   key=len, reverse=True)
    pattern = re.compile("(?:" + "|".join(map(re.escape, marks)) + ")\ufe0f? [^\\s{}<>\"'`:：。、,()（）\\[\\]/|\\\\=]{1,24}")
    found = {}
    files = [ROOT / "aoi.py", *(path for folder in ("research", "scripts", "tools", "mindeps") for path in sorted((ROOT / folder).rglob("*.py")))]
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docs = {id(node.body[0].value) for node in ast.walk(tree)
                if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body
                and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                for hit in pattern.findall(node.value):
                    found.setdefault(hit, []).append(path.relative_to(ROOT).as_posix())
    return found


def test_every_sign_goes_from_its_name_to_what_is_shown_and_back():
    count = 0
    for area, names in TABLE["signs"].items():
        for short in names:
            name = f"{area}.{short}"
            for labels in signs.LABELS:
                for lang in ("ja", "en"):
                    assert signs.name_of(signs.show(name, TABLE, labels, lang), TABLE, area) == name
            count += 1
    assert count >= 30 and signs.confusable(TABLE) == {}                   # 絵文字を共有するしるしは、1 つが絵文字を持ち、ほかは自前の絵を持つ
    assert signs.keeper("🧭", TABLE) == "world.radar" and not signs.keeps_emoji("switch.si", TABLE) and signs.icon("switch.si", TABLE)["width"] == 8
    assert signs.show("state.done", TABLE) == "✅" and signs.name_of("⚠️", TABLE, "state") == "state.failed"   # 文の頭の印からも名前へ


def test_aoi_adds_no_new_reuse_of_a_sign_emoji():
    found = shown_pairs()
    reuse = {row["text"]: ", ".join(row["names"]) for area in LABEL_AREAS for row in signs.misused(sorted(found), TABLE, area)}
    new = {text: (name, found[text][0]) for text, name in reuse.items() if text not in KNOWN_REUSE}
    assert not new, f"しるしの絵文字を別の言葉に付けている: {new}。別の絵文字にするか、TaxOntOy の emoji-signs.toon に意味を足す"
    assert reuse == KNOWN_REUSE, f"一覧から消えた使い回し: {sorted(set(KNOWN_REUSE) - set(reuse))}。KNOWN_REUSE からも消す"
