"""Aoi's repository layout (stdlib only). The single place that knows it.

Child projects (QueRyu, DRAgoWing, PythDRagoras, SakAnalytics) do not resolve the Aoi root,
cycle names or results folders; Aoi resolves them here and passes explicit paths and NPB config
(``aoi_npb.py``) to the children. The research checks share two helpers here: ``load_ssis`` (an SSIS
checkout's ``ssislib`` modules) and ``report_checks`` (the OK/FAIL lines and exit code of ``--check``).
``python aoi_paths.py ask "問い" [queryu.py ask の引数]`` runs QueRyu's
ask with the resolved ``--results`` / ``--cycle-dir`` and the NPB team table.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from threading import RLock

DEFAULT_CYCLE = "c001-chunichi"
_CLI_ARGS_LOCK = RLock()


def load_cli_args():
    """vendor/cli_args.py as "aoi_cli_args", loaded and source-checked by its own load_vendored."""
    import runpy

    source = Path(__file__).resolve().parent / "vendor/cli_args.py"
    with _CLI_ARGS_LOCK:  # threads making the first call together wait for one complete load
        load = getattr(sys.modules.get("aoi_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
        return load("aoi_cli_args", source)


def parse_toon(source):
    """📜 One TOON document read with Ironmate's parse_toon (vendor/json_structure.py and its pinned codec)."""
    path = Path(__file__).resolve().parent / "vendor/json_structure.py"
    return load_cli_args().load_vendored("aoi_json_structure", path).parse_toon(source)


def infer_aoi_root(anchor: Path) -> Path:
    """Walk upward from a file or directory to the Aoi repository root."""
    here = anchor.resolve()
    if here.is_file():
        here = here.parent
    for candidate in (here, *here.parents):
        if (candidate / "pyproject.toml").is_file() and (candidate / "cycles").is_dir():
            return candidate
    if len(here.parents) >= 2:
        return here.parents[1]
    return here


def resolve_aoi_root(explicit: Path | str | None = None, *, anchor: Path | None = None) -> Path:
    if explicit is not None:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("AOI_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    if anchor is None:
        anchor = Path.cwd()
    return infer_aoi_root(anchor)


def ssis_root() -> Path:
    """The SciSeqInfSuites checkout: AOI_C004_SSIS_ROOT, else AOI_SSIS_ROOT, else Aoi's sibling directory."""
    sibling = Path(__file__).resolve().parent.parent / "SciSeqInfSuites"
    return Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(sibling))))


def load_ssis(ssis_root: Path, *names: str, label: str | None = None):
    """🔬 ``ssislib.<name>`` from an SSIS checkout: ``(module, None)``, or ``(None, why not)``.

    Several names load together and come back as ``{name: module}``; a missing file names every path
    it looked for. ``label`` (default: the one name) names what failed to import in the reason.
    """
    root = Path(ssis_root).resolve()
    missing = [str(root / "ssislib" / f"{name}.py") for name in names if not (root / "ssislib" / f"{name}.py").is_file()]
    if missing:
        return None, "missing SSIS module: " + "; ".join(missing)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    import importlib

    try:
        modules = {name: importlib.import_module(f"ssislib.{name}") for name in names}
    except Exception as exc:  # noqa: BLE001 — the reason is printed as a skip
        return None, f"failed to load SSIS {label or names[0]}: {exc}"
    return (modules if len(names) > 1 else modules[names[0]]), None


def report_checks(row: dict, checks, *, check: bool = False) -> int:
    """🧪 One ``OK``/``FAIL`` line per pre-registered ``(id, column, limit[, op])``; 1 when ``check`` and one failed.

    ``op`` is ``<`` (the default), ``==`` or ``>``; a value that is not finite fails. The line names the op
    only when the check gives one. The failed ids go to stderr.
    """
    import math

    failed = []
    for pid, col, limit, *op in checks:
        value = row[col]
        compare = op[0] if op else "<"
        ok = math.isfinite(value) and (value < limit if compare == "<" else value == limit if compare == "==" else value > limit)
        print(f"{'OK' if ok else 'FAIL'} {pid} {col}={value:.3e} (limit {limit:g}" + (f", op {compare})" if op else ")"))
        if not ok:
            failed.append(pid)
    if check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


def cycle_name(explicit: str | None = None) -> str:
    return explicit or os.environ.get("AOI_RESEARCH_CYCLE") or DEFAULT_CYCLE


def resolve_cycle_path(root: Path, cycle: str | Path | None = None) -> Path:
    """Return the cycle directory under ``root`` (or an absolute cycle path)."""
    if cycle is None:
        return (root / "cycles" / cycle_name()).resolve()
    path = Path(cycle)
    if path.is_absolute():
        return path.resolve()
    if path.parts[:1] == ("cycles",):
        return (root / path).resolve()
    if len(path.parts) == 1:
        return (root / "cycles" / path).resolve()
    return (root / path).resolve()


def default_cycle_outputs(root: Path | None = None, *, cycle: str | None = None) -> Path:
    base = root or resolve_aoi_root()
    return resolve_cycle_path(base, cycle) / "outputs"


def pipeline_out(root: Path, cycle: str) -> Path:
    """The ``out`` folder declared in ``cycles/<cycle>/pipeline.toml``."""
    if not isinstance(cycle, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", cycle):
        raise FileNotFoundError(f"結果が読めない: サイクル名が不正 ({cycle})")
    config = root / "cycles" / cycle / "pipeline.toml"
    if not config.is_file():
        raise FileNotFoundError(f"結果が読めない: サイクル設定がない {config}")
    match = re.search(r'(?m)^out\s*=\s*"([^"]+)"', config.read_text(encoding="utf-8"))
    if not match:
        raise FileNotFoundError(f"結果が読めない: {config} に out がない")
    return root / match.group(1)


def ask_main(argv: list[str], *, root: Path | None = None) -> int:
    """Run QueRyu's ask with Aoi's resolved results, cycle folder and NPB team table."""
    root = resolve_aoi_root(root, anchor=Path(__file__))
    cycle = cycle_name()
    try:
        results = pipeline_out(root, cycle)
    except FileNotFoundError as error:
        if "--results" not in argv and "--schema" not in argv:
            print(str(error), file=sys.stderr)
            return 1
        results = None
    for path in (root, root / "queryu"):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    import aoi_npb
    from queryulib import ask

    ask.set_teams(aoi_npb.TEAMS)
    defaults = ["--cycle-dir", str(resolve_cycle_path(root, cycle))]
    if results is not None:
        defaults += ["--results", str(results)]
    # 呼び出し側の --results・--cycle-dir が後ろにあれば、そちらが勝つ
    return ask.main([*defaults, *argv])


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] != ["ask"]:
        raise SystemExit("usage: python aoi_paths.py ask \"問い\" [queryu.py ask の引数]")
    return ask_main(argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
