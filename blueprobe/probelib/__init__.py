"""Sub-feature modules for BlueProbe."""

def load_cli_args():
    """vendor/cli_args.py as "blueprobe_cli_args", loaded and source-checked by its own load_vendored."""
    import runpy, sys
    from pathlib import Path

    source = Path(__file__).resolve().parents[1] / "vendor/cli_args.py"
    load = getattr(sys.modules.get("blueprobe_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
    return load("blueprobe_cli_args", source)
