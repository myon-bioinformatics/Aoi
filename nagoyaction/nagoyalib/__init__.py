"""NagoyAction sub-feature modules."""

def load_cli_args():
    """vendor/cli_args.py as "nagoyaction_cli_args", loaded and source-checked by its own load_vendored."""
    import runpy, sys
    from pathlib import Path

    source = Path(__file__).resolve().parents[1] / "vendor/cli_args.py"
    load = getattr(sys.modules.get("nagoyaction_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
    return load("nagoyaction_cli_args", source)


def load_model_provider():
    """Load the pinned MAKIMONO modules against the existing CCCC copy."""
    import sys
    import types
    from importlib import import_module
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "vendor"
    name = "nagoyaction_makimonolib"
    package = types.ModuleType(name)
    package.__path__ = [str(root)]
    if sys.modules.setdefault(name, package).__path__ != package.__path__:
        raise ImportError("unexpected model provider path")
    sys.modules[name + "._cacherecycle"] = load_cli_args().load_vendored(
        "nagoyaction_cacherecycle", root / "cacherecycle.py")
    return import_module(name + ".model_prepare"), import_module(name + ".model_runtime")
