#!/usr/bin/env python3
"""Run research_digest.collect and write canonical bytes.

``--deps real`` requires the installed polars package. ``--deps min`` refuses to
start when that import succeeds, then passes the pinned private polars_min
module explicitly to research_digest.collect. The two modes write
the same bytes when the vendored surface matches the collect call.

This file is stdlib-only. research_digest still loads Aoi's vendored markdown
helper from the parent of this tree, so the command is run with this repository
overlaid on Aoi.
"""
from __future__ import annotations

import argparse, hashlib, importlib.util, json, sys
from pathlib import Path

NAGOYA = Path(__file__).resolve().parents[1]
AOI = NAGOYA.parent
DEFAULT_CYCLE = AOI / "cycles" / "c001-chunichi"
MIN_PATH = NAGOYA / "vendor" / "aoi" / "shrink" / "polars_min.py"


def canonical(notes, codes, catalog) -> bytes:
    payload = {
        "schema": "nagoyaction-collect/1",
        "catalog": sorted(catalog),
        "codes": {key: codes[key] for key in sorted(codes)},
        "notes": notes,
    }
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return (text + "\n").encode("utf-8")


def _real_polars():
    try:
        return importlib.import_module("polars")
    except ModuleNotFoundError as exc:
        if exc.name != "polars":
            raise
        return None


def _load_polars_min():
    spec = importlib.util.spec_from_file_location("nagoyaction_polars_min", MIN_PATH)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {MIN_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--deps", choices=("real", "min"), required=True)
    parser.add_argument("--cycle", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args(argv)
    cycle = (args.cycle or DEFAULT_CYCLE).resolve()
    if not (cycle / "research").is_dir():
        print(f"no research notes under {cycle}", file=sys.stderr)
        return 1
    backend = _real_polars()
    if args.deps == "real":
        if backend is None:
            print("real collect needs polars installed", file=sys.stderr)
            return 1
        if str(backend.__file__).endswith("polars_min.py"):
            print("real collect found polars_min, not polars", file=sys.stderr)
            return 1
    else:
        if backend is not None:
            print("min collect refuses to run while import polars succeeds", file=sys.stderr)
            return 1
        backend = _load_polars_min()
        if Path(backend.__file__).resolve() != MIN_PATH.resolve():
            print("unexpected polars_min origin", file=sys.stderr)
            return 1
    sys.path.insert(0, str(NAGOYA))
    from nagoyalib import research_digest

    notes, codes, catalog = research_digest.collect(cycle, polars_module=backend)
    if args.deps == "min" and "polars" in sys.modules:
        raise RuntimeError("minimal collect must not load or register polars")
    data = canonical(notes, codes, catalog)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)
    print(
        f"deps={args.deps} notes={len(notes)} "
        f"sha256={hashlib.sha256(data).hexdigest()} bytes={len(data)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
