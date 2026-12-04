"""Internal analysis, simulation, and synthetic-league modules for SakAnalytics."""

def load_cli_args():
    """Bootstrap the locked CLI provider, only when a checkout tool needs it."""
    import importlib.util
    import sys
    from pathlib import Path

    key = "sakanalytics_cli_args"
    source = (Path(__file__).resolve().parents[1] / "vendor/cli_args.py").resolve(strict=True)
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, source)
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(key, None)
            raise
    provider = sys.modules[key]
    if Path(provider.__file__).resolve() != source:
        raise ImportError("cli_args already loaded from a different source")
    return provider
