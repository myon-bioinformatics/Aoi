"""Shared CLI test transport, without importing domain fixtures or third-party packages."""
from queryu import load_vendored


run_cli = load_vendored("queryu_cli_args", "vendor/cli_args.py").run_cli
