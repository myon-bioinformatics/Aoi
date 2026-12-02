"""Copy QueRyu's canonical, standalone source to a distribution path.

No concatenation, codegen, compatibility modules or third-party imports.
"""
from __future__ import annotations
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(out: Path) -> None:
    source = ROOT / "queryu.py"
    if source.resolve() == out.resolve():
        raise ValueError("destination must not overwrite the canonical queryu.py")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(source.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="destination path, e.g. dist-single/queryu.py")
    build(parser.parse_args().output)
