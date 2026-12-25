"""SakAnalytics は Aoi の兄弟サブプロジェクト（pythdragoras など）と Aoi の scripts/ を import しない。

使ってよいのは、標準ライブラリ、pyproject の dev の依存（polars）と pytest、任意の ortools
（npb/season-requirements.txt。入っていなければ exact のテストは skip）、このリポジトリの
モジュールだけ。既知の例外は KNOWN_EXCEPTIONS に (ファイル, 対象) で書く。
例外が使われなくなったら、このテストが落ちるので消す。Aoi の sakanalytics/ でも同じ結果になる。
"""
from pathlib import Path

from sakalib import load_cli_args

ROOT = Path(__file__).resolve().parents[1]
fleet = load_cli_args().load_vendored("sakanalytics_fleet_check", ROOT / "vendor/fleet_check.py")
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
    # CI の契約テストが固定している関門のコマンド（.test-deps/sentinel/ に取り寄せた NagoyAction の role-report）。
    # テストは文字列を照合するだけで、Aoi の兄弟 nagoyaction/ は import も実行もしない
    ("tests/test_fleet.py", "path:nagoyaction/nagoyaction.py role-report "),
    # このリポジトリ自身の scripts/ci_checks.py（CI ワークフロー契約テスト）。Aoi の scripts/ ではない
    ("sakalib/proposition_seed_audit.py", "import:pythlib"),
    ("sakalib/synthetic_rule_discovery.py", "import:pythlib"),
    # もしもボックスの --readout / readout() は、同じ表を PythDRagoras の評価で読み戻す（任意。遅延 import）
    ("sakalib/moshimo_box.py", "import:pythlib"),
    # 上流の pythdragoras.py の CLI（conditions / set-cover）だけが遅延 import する。無ければ CLI がエラーで知らせる
    ("vendor/pythdragoras.py", "import:pythlib"),
    # 📜 Ironmate の json_structure をそのまま置いた写し（TOON の入力）。ironlib を読むのは Ironmate 自身の CLI の経路だけ
    ("vendor/json_structure.py", "import:ironlib"),
}


def _local_modules():
    modules = {p.stem for d in (".", "tests") for p in (ROOT / d).glob("*.py")}
    if (ROOT / "sakalib" / "__init__.py").is_file():
        modules.add("sakalib")
    return modules


def find_uses():
    # The parent's fleet_check.sibling_uses reads every file; this file names the patterns, so it is left out.
    return fleet.sibling_uses(ROOT, SIBLING_DIRS, allowed=THIRD_PARTY | AOI_PROVIDED | _local_modules(), skip_dirs=SKIP_DIRS,
                              exclude=(Path(__file__),))


def test_no_sibling_subproject_imports():
    unexpected = find_uses() - KNOWN_EXCEPTIONS
    assert not unexpected, f"Aoi の兄弟サブプロジェクトか scripts/ を使っている: {sorted(unexpected)}"


def test_known_exceptions_are_still_used():
    stale = KNOWN_EXCEPTIONS - find_uses()
    assert not stale, f"使われなくなった例外を KNOWN_EXCEPTIONS から消す: {sorted(stale)}"
