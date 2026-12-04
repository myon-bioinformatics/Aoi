"""NagoyAction sub-feature modules."""

def load_cli_args():
    """Load the locked CLI provider only for checkout tools and tests."""
    import importlib.util
    import sys
    from pathlib import Path

    name = "nagoyaction_cli_args"
    source = (Path(__file__).resolve().parents[1] / "vendor/cli_args.py").resolve(strict=True)
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, source)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(name, None)
            raise
    provider = sys.modules[name]
    if Path(provider.__file__).resolve() != source:
        raise ImportError("cli_args already loaded from a different source")
    return provider
