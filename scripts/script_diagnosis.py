#!/usr/bin/env python3
"""Join script observations with declared propositions and counted waste.

BlueProbe records source facts. BrowserTestKit may supply a rendered snapshot.
PythDRagoras evaluates the caller's propositions. SakAnalytics measures the
counted share. This route does not invent a score and does not patch sibling
subtrees: pass the provider files explicitly.

    python -S scripts/script_diagnosis.py page.html \\
      --blueprobe blueprobe/blueprobe.py \\
      --max-scripts 8 --max-inline-bytes 4096
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def facts_from(observation: dict, rendered: dict | None) -> dict:
    facts = {
        "script_count": observation["scripts"],
        "duplicate_src_extra": observation["duplicate_src_extra"],
        "inline_bytes": observation["inline_bytes"],
        "rendered_script_count": None if rendered is None else rendered["scripts"],
        "added_after_script": None if rendered is None else rendered["scripts"] - observation["scripts"],
    }
    return facts


def propositions(max_scripts: int | None, max_inline_bytes: int | None) -> dict:
    declared = {
        "no_duplicate_src": {"col": "duplicate_src_extra", "op": "==", "value": 0},
    }
    if max_scripts is not None:
        declared["script_count_within_limit"] = {"col": "script_count", "op": "<=", "value": max_scripts}
    if max_inline_bytes is not None:
        declared["inline_bytes_within_limit"] = {"col": "inline_bytes", "op": "<=", "value": max_inline_bytes}
    return declared


def diagnose(html: str, *, blueprobe: Path, rendered: dict | None = None,
             max_scripts: int | None = None, max_inline_bytes: int | None = None) -> dict:
    probe = _load("_aoi_script_blueprobe", blueprobe)
    observe = getattr(getattr(probe, "scripts", None), "observe", None)
    if not callable(observe):
        raise ValueError("BlueProbe scripts.observe is required")
    conditions = _load("_aoi_script_conditions", ROOT / "pythdragoras" / "pythlib" / "conditions.py")
    metrics = _load("_aoi_script_metrics", ROOT / "sakanalytics" / "sakalib" / "metrics.py")
    observation = observe(html)
    facts = facts_from(observation, rendered)
    declared = propositions(max_scripts, max_inline_bytes)
    verdicts = conditions.compare_conditions(facts, declared)
    total = facts["script_count"]
    duplicate_share = metrics.observed_proportion(
        facts["duplicate_src_extra"], total, total) if total else metrics.observed_proportion(0, 0, 0)
    return {
        "schema": "aoi-script-diagnosis/1",
        "observation": observation,
        "facts": facts,
        "propositions": declared,
        "verdicts": verdicts,
        "duplicate_share": duplicate_share,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("page", type=Path)
    parser.add_argument("--blueprobe", type=Path, required=True)
    parser.add_argument("--rendered", type=Path, help="btk-script-snapshot/1 rendered JSON")
    parser.add_argument("--max-scripts", type=int)
    parser.add_argument("--max-inline-bytes", type=int)
    args = parser.parse_args(argv)
    try:
        rendered = json.loads(args.rendered.read_text(encoding="utf-8")) if args.rendered else None
        if rendered is not None and rendered.get("kind") == "compare":
            rendered = rendered["rendered"]
        report = diagnose(args.page.read_text(encoding="utf-8"), blueprobe=args.blueprobe,
                          rendered=rendered, max_scripts=args.max_scripts,
                          max_inline_bytes=args.max_inline_bytes)
        print(json.dumps(report, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f"script_diagnosis: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
