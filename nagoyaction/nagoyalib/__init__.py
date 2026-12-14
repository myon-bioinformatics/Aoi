"""NagoyAction sub-feature modules."""

def load_cli_args():
    """vendor/cli_args.py as "nagoyaction_cli_args", loaded and source-checked by its own load_vendored."""
    import runpy, sys
    from pathlib import Path

    source = Path(__file__).resolve().parents[1] / "vendor/cli_args.py"
    load = getattr(sys.modules.get("nagoyaction_cli_args"), "load_vendored", None) or runpy.run_path(str(source))["load_vendored"]
    return load("nagoyaction_cli_args", source)


def load_model_prepare():
    """vendor/model_prepare.py (MAKIMONO, fixed SHA in vendor.lock.json).

    MAKIMONO's canonical model preparation (#300) imports CCCC
    ``verify_stream`` as ``._cacherecycle``; inject the already vendored
    vendor/cacherecycle.py (byte-identical) instead of vendoring a second
    copy, then load model_prepare under a package name so the relative
    import resolves to that injected module.
    """
    import importlib.util
    import sys
    import types
    from pathlib import Path

    name = "nagoyaction_makimonolib.model_prepare"
    if name in sys.modules:
        return sys.modules[name]
    root = Path(__file__).resolve().parents[1]
    cli_args = load_cli_args()
    cacherecycle = cli_args.load_vendored(
        "nagoyaction_cacherecycle", root / "vendor/cacherecycle.py")
    package = types.ModuleType("nagoyaction_makimonolib")
    package.__path__ = []
    sys.modules.setdefault("nagoyaction_makimonolib", package)
    sys.modules["nagoyaction_makimonolib._cacherecycle"] = cacherecycle
    source = root / "vendor/model_prepare.py"
    spec = importlib.util.spec_from_file_location(name, source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module
