"""NagoyAction sub-feature modules."""

def load_cli_args():
    """vendor/cli_args.py as "nagoyaction_cli_args", loaded and source-checked by its own load_vendored."""
    import runpy, sys
    from pathlib import Path

    source = Path(__file__).resolve().parents[1] / "vendor/cli_args.py"
    load = getattr(sys.modules.get("nagoyaction_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
    return load("nagoyaction_cli_args", source)


def load_model_provider():
    """Load the pinned MAKIMONO package via the shared source-checked loader."""
    from importlib import import_module
    from pathlib import Path

    source = Path(__file__).resolve().parents[1] / "vendor/makimonolib/__init__.py"
    package = load_cli_args().load_vendored("nagoyaction_makimonolib", source)
    return import_module(".model_prepare", package.__name__), import_module(".model_runtime", package.__name__)


def load_json_structure():
    """📜 Ironmate's pinned ironlib/json_structure.py (dump_toon / parse_json_or_toon; codec in vendor/toon_format/)."""
    from pathlib import Path

    return load_cli_args().load_vendored("nagoyaction_json_structure",
                                         Path(__file__).resolve().parents[1] / "vendor/ironlib/json_structure.py")
