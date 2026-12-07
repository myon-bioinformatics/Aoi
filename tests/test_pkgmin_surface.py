"""Regression checks for the historically empty requests/tqdm/Bio surface.

The live inventory guards new static imports; these tests retain the actual
project-path traces, absence-check failure case and enrolled stand-in contract.
Uncalled upstream API demonstrations are not project equivalence tests.
"""
from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "vendor"))
import pkgmin.trace_used as trace  # noqa: E402
from cli_args import run_cli  # noqa: E402

EVIDENCE = ROOT / "pkgmin" / "evidence" / "used-surface.json"
WORKFLOW = ROOT / ".github" / "workflows" / "stdlib-min.yml"
MIN_FILES = {
    "requests": ROOT / "pkgmin" / "requests_min.py",
    "tqdm": ROOT / "pkgmin" / "tqdm_min.py",
    "Bio": ROOT / "pkgmin" / "biopython_min.py",
}



def test_absent_traceback_names_the_import(tmp_path: Path):
    script = tmp_path / "use_requests.py"
    script.write_text("import requests\n", encoding="utf-8")
    data = trace.launch("absent", [str(script)], tmp_path / "absent.json", tmp_path, ("requests",))
    assert data["status"] == 1
    assert data["hits"] == ["requests"]
    assert "ModuleNotFoundError" in (data["traceback"] or "")
    assert "use_requests.py" in (data["traceback"] or "")


def test_stub_logs_the_attribute_the_ast_would_miss_on_a_returned_value(tmp_path: Path):
    script = tmp_path / "use_stub.py"
    script.write_text(
        "import requests\n"
        "response = requests.get('http://127.0.0.1/nope')\n"
        "response.status_code\n",
        encoding="utf-8",
    )
    data = trace.launch("stub", [str(script)], tmp_path / "stub.json", tmp_path, ("requests",))
    assert data["status"] == 0, data.get("traceback")
    assert "requests.get" in data["dynamic_attributes"]
    assert "requests.get().status_code" in data["dynamic_attributes"]


def test_project_paths_do_not_import_the_packages():
    saved = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    fresh = trace.collect(ROOT)
    assert fresh == saved["traces"]
    for row in fresh:
        assert row["hits"] == []
        assert row["dynamic_attributes"] == []
        assert row["status"] == 0
        assert row["exception"] is None


def test_real_paths_match_when_the_standins_are_injected(tmp_path: Path):
    none = tmp_path / "none.json"
    injected = tmp_path / "min.json"
    for label, path in (("none", none), ("min", injected)):
        proc = run_cli(
            "pkgmin/run_paths.py", "--inject", label, str(path),
            cwd=ROOT,
        )
        assert proc.returncode == 0, proc.stderr
    assert none.read_bytes() == injected.read_bytes()


def test_standins_are_stdlib_and_cover_only_the_empty_surface():
    for name, path in MIN_FILES.items():
        proc = subprocess.run(
            [sys.executable, "-S", "-c", textwrap.dedent(f"""
                import importlib.util
                spec = importlib.util.spec_from_file_location({name!r}, {str(path)!r}, submodule_search_locations=[])
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                assert module.SURFACE == ()
                try:
                    getattr(module, "get" if {name!r} != "tqdm" else "tqdm")
                except AttributeError as exc:
                    assert type(exc).__name__ == "UsedSurfaceError"
                else:
                    raise SystemExit("unused name was exported")
            """)],
            capture_output=True, text=True, check=False,
        )
        assert proc.returncode == 0, proc.stderr
        import ast
        imported: set[str] = set()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".", 1)[0])
        assert not imported & {"requests", "tqdm", "Bio", "biopython"}


def test_workflow_absence_check_uses_the_declared_cli():
    assert ".venv/bin/python scripts/ci_checks.py require-absent requests tqdm Bio" in WORKFLOW.read_text(encoding="utf-8")
    command = "scripts/ci_checks.py"
    absent = run_cli(command, "require-absent", "aoi_pkgmin_absence_probe_nonexistent", cwd=ROOT)
    assert absent.returncode == 0, absent.stderr
    present = run_cli(command, "require-absent", "sys", cwd=ROOT)
    assert present.returncode != 0
    assert "unexpected installed module: sys" in present.stderr
