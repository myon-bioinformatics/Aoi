"""Internal analysis, simulation, and synthetic-league modules for SakAnalytics."""

def load_cli_args():
    """vendor/cli_args.py as "sakanalytics_cli_args", loaded and source-checked by its own load_vendored."""
    import runpy, sys
    from pathlib import Path

    source = Path(__file__).resolve().parents[1] / "vendor/cli_args.py"
    load = getattr(sys.modules.get("sakanalytics_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
    return load("sakanalytics_cli_args", source)
