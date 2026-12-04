"""SakAnalytics は Aoi の兄弟サブプロジェクト（pythdragoras など）と Aoi の scripts/ を import しない。

使ってよいのは、標準ライブラリ、pyproject の dev の依存（polars）と pytest、任意の ortools
（npb/season-requirements.txt。入っていなければ exact のテストは skip）、このリポジトリの
モジュールだけ。既知の例外は KNOWN_EXCEPTIONS に (ファイル, 対象) で書く。
例外が使われなくなったら、このテストが落ちるので消す。Aoi の sakanalytics/ でも同じ結果になる。
"""
import ast, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".venv", ".test-deps", ".parent-dispatch", "build", "reports", "__pycache__"}
THIRD_PARTY = {"polars", "pytest", "ortools"}
# Aoi の pyproject の pythonpath にある兄弟と、Aoi の scripts/
SIBLING_DIRS = ("blueprobe", "queryu", "pythdragoras", "nagoyaction", "dragowing", "scripts")
# Aoi のルートの aoi_paths.py（AOI_ROOT から読む。このリポジトリには置かない）。
# 読むのはテストのデータの場所だけ。CLI は --cycle-dir を受け取る。
AOI_PROVIDED = {"aoi_paths"}
KNOWN_EXCEPTIONS = {
    ("tests/test_fleet.py", "path:scripts/ci_checks.py"),
    # 親の fleet_check.check_scripts の既定の glob（このリポジトリ自身の scripts/。Aoi の scripts/ ではない）
    ("vendor/fleet_check.py", "path:scripts/*"),
    # 兄弟の import 経路は AOI_ROOT の Aoi の aoi.py（environment()）に聞く
    ("conftest.py", "import:aoi"),
    ("tests/test_sakanalytics.py", "path:scripts"),
    # このリポジトリの scripts/ のベンチマーク（-O ガードが親の fleet_check.run_main に渡す場所）。Aoi の scripts/ ではない
    ("tests/test_fleet.py", "path:scripts/benchmark_neighbor_retention.py"),
    # このリポジトリ自身の scripts/ci_checks.py（CI ワークフロー契約テスト）。Aoi の scripts/ ではない
    ("tests/test_fleet.py", "path:scripts/ci_checks.py checkout-parent --repo myon-bioinformatics/myon-bioinformatics"),
    ("tests/test_fleet.py", "path:scripts/ci_checks.py resolve-repo --repo myon-bioinformatics/myon-bioinformatics --repo-id 638801160 --ref refs/heads/main --heading Parent"),
    ("tests/test_fleet.py", "path:scripts/ci_checks.py verify-vendor-dispatch --parent-dir .parent-dispatch --manifest vendor.lock.json"),
    ("tests/test_proposition_seed_audit.py", "path:scripts/ci_checks.py"),
    ("tests/test_proposition_seed_audit.py", "path:scripts/ci_checks.py resolve-repo --repo myon-bioinformatics/Aoi --repo-id 1402862784 --ref refs/heads/main --heading Aoi"),
    ("sakalib/proposition_seed_audit.py", "import:pythlib"),
    ("sakalib/synthetic_rule_discovery.py", "import:pythlib"),
    # もしもボックスの --readout / readout() は、同じ表を PythDRagoras の評価で読み戻す（任意。遅延 import）
    ("sakalib/moshimo_box.py", "import:pythlib"),
}


def _sources():
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT)
        # このファイルは検出用の名前を文字列で持つので、自分は対象にしない
        if not SKIP_DIRS.intersection(rel.parts[:-1]) and path != Path(__file__).resolve():
            yield rel.as_posix(), path


def _local_modules():
    modules = {p.stem for d in (".", "tests") for p in (ROOT / d).glob("*.py")}
    if (ROOT / "sakalib" / "__init__.py").is_file():
        modules.add("sakalib")
    return modules


def _uses(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield "import:" + alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield "import:" + node.module.split(".")[0]
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            value = node.value.strip("/")
            if any(value == d or value.startswith(d + "/") for d in SIBLING_DIRS):
                yield "path:" + value


def find_uses():
    allowed = set(sys.stdlib_module_names) | THIRD_PARTY | AOI_PROVIDED | _local_modules()
    found = set()
    for rel, path in _sources():
        for use in _uses(ast.parse(path.read_text(encoding="utf-8"), filename=rel)):
            if use.startswith("path:") or use[len("import:"):] not in allowed:
                found.add((rel, use))
    return found


def test_aoi_layout_shim_is_gone():
    assert not (ROOT / "aoi_layout.py").exists()


def test_no_sibling_subproject_imports():
    unexpected = find_uses() - KNOWN_EXCEPTIONS
    assert not unexpected, f"Aoi の兄弟サブプロジェクトか scripts/ を使っている: {sorted(unexpected)}"


def test_known_exceptions_are_still_used():
    stale = KNOWN_EXCEPTIONS - find_uses()
    assert not stale, f"使われなくなった例外を KNOWN_EXCEPTIONS から消す: {sorted(stale)}"


def test_detector_catches_imports_and_paths():
    code = ("import sakanalytics.x\nfrom queryu import a\nfrom . import b\nimport json\n"
            "p = 'scripts/x.py'\nq = '/dragowing/'\nr = 'cycles/c001'\ns = 'scriptsx'\n")
    uses = set(_uses(ast.parse(code)))
    assert {"import:sakanalytics", "import:queryu", "import:json", "path:scripts/x.py", "path:dragowing"} == uses
