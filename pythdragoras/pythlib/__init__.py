"""Sub-feature modules for PythDRagoras."""

def load_cli_args():
    """vendor/cli_args.py as "pythdragoras_cli_args", loaded and source-checked by its own load_vendored."""
    import runpy, sys
    from pathlib import Path

    source = Path(__file__).resolve().parents[1] / "vendor/cli_args.py"
    load = getattr(sys.modules.get("pythdragoras_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
    return load("pythdragoras_cli_args", source)
