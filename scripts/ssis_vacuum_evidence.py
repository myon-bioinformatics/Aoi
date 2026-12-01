"""Run the existing OnTautoLogy receipt validator from an explicit checkout.

This adapter has no physics, ontology rules or experiment engine: NagoyAction
owns step execution, and OnTautoLogy owns the actual evidence checks.
"""
import argparse
from pathlib import Path
import runpy
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run OnTautoLogy SSIS evidence adapter")
    parser.add_argument("--onto-root", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        root = args.onto_root.resolve(strict=True)
        target = root / "examples" / "ssis_vacuum_evidence.py"
        required = root / "ontautology_shared" / "ontology.py"
        if not target.is_file() or not required.is_file():
            raise ValueError("OnTautoLogy checkout with SSIS evidence adapter is required")
        # OnTautoLogy's checkout root is needed for ontautology_shared imports.
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        sys.argv = [str(target), str(args.input.resolve()), "--output", str(args.output.resolve())]
        # The module's own main raises SystemExit with the real validation status.
        runpy.run_path(str(target), run_name="__main__")
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{parser.prog}: error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
