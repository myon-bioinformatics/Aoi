"""Turn a function-plot request into samples and a DRAgoWing figure request.

Math expressions are evaluated here. Physics closed forms are sampled by
SciSeqInfSuites. DRAgoWing receives the resulting points and draws them.
TOON text is read with Ironmate ``parse_toon``.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

from funclib.expressions import formula_variable, parse_formula, sample_expression, sample_named_function

ROOT = Path(__file__).resolve().parents[1]
MAX_TOON_BYTES = 65536
_PLOT_KEYS = frozenset((
    "function", "formula", "expression", "closed-form", "variable", "along", "parameters",
    "from", "to", "steps", "trace", "title", "name", "x_title", "y_title",
))
_TRACES = frozenset(("series", "gif-series"))

__all__ = (
    "figure_request",
    "plot_html",
    "plot_text",
    "read_plot_request",
    "sample_plot",
)


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _ironmate():
    candidates = []
    configured = os.environ.get("AOI_IRONMATE_ROOT")
    if configured:
        candidates.append(Path(configured))
    candidates.append(ROOT.parent / "Ironmate")
    for root in candidates:
        source = root / "ironlib" / "json_structure.py"
        codec = root / "vendor" / "toon_format" / "__init__.py"
        if source.is_file() and codec.is_file():
            return _load_module("aoi_ironmate_json_structure", source)
    raise ValueError("TOON reading requires Ironmate parse_toon")


def read_plot_request(source):
    """Read one TOON plot request, or accept an already decoded object."""
    if type(source) is dict:
        record = source
    elif isinstance(source, (str, bytes)):
        raw = source.encode("utf-8") if isinstance(source, str) else source
        if len(raw) > MAX_TOON_BYTES:
            raise ValueError("TOON plot request exceeds 64 KiB")
        record = _ironmate().parse_toon(source)
    else:
        raise ValueError("plot request must be TOON text or an object")
    if type(record) is dict and set(record) == {"function-plot"}:
        record = record["function-plot"]
    if type(record) is not dict:
        raise ValueError("function-plot request must be an object")
    return record


def _ssis_sampler():
    candidates = []
    configured = os.environ.get("AOI_SSIS_ROOT") or os.environ.get("AOI_C004_SSIS_ROOT")
    if configured:
        candidates.append(Path(configured))
    candidates.append(ROOT.parent / "SciSeqInfSuites")
    for root in candidates:
        source = root / "ssislib" / "closed_form_samples.py"
        if source.is_file():
            root_text = str(root)
            if root_text not in sys.path:
                sys.path.append(root_text)
            from ssislib.closed_form_samples import sample_closed_form
            return sample_closed_form
    raise ValueError("closed-form sampling requires SciSeqInfSuites")


def _label(value, name):
    if value is None:
        return ""
    if type(value) is not str or len(value) > 120 or any(ord(char) < 32 for char in value):
        raise ValueError(f"{name} must be short text")
    return value


def sample_plot(request):
    """Sample the function named by one plot request.

    The request may be a decoded object or TOON text. Exactly one of
    ``function``, ``formula``, ``expression`` or ``closed-form`` selects the owner.
    """
    record = read_plot_request(request)
    unknown = set(record) - _PLOT_KEYS
    if unknown:
        raise ValueError("unknown plot field: " + ", ".join(sorted(unknown)))
    chosen = [key for key in ("function", "formula", "expression", "closed-form") if key in record]
    if len(chosen) != 1:
        raise ValueError("plot request requires one of function, formula, expression, or closed-form")
    for key in ("from", "to", "steps"):
        if key not in record:
            raise ValueError(f"plot request requires {key}")
    trace = record.get("trace", "gif-series")
    if trace not in _TRACES:
        raise ValueError("trace must be series or gif-series")
    start, stop, steps = record["from"], record["to"], record["steps"]
    if chosen[0] == "closed-form":
        if "variable" in record or "expression" in record or "function" in record or "formula" in record:
            raise ValueError("closed-form request cannot also name a math function")
        sampled = _ssis_sampler()(
            record["closed-form"],
            start=start,
            stop=stop,
            steps=steps,
            parameters=record.get("parameters"),
            along=record.get("along"),
        )
        owner = "SciSeqInfSuites"
        default_x = sampled["along"]
        default_name = sampled["name"]
    else:
        if "parameters" in record or "along" in record:
            raise ValueError("math plot cannot carry closed-form parameters")
        if chosen[0] == "formula":
            tree = parse_formula(record["formula"])
            inferred = formula_variable(tree)
            variable = record.get("variable", inferred or "x")
            if inferred is not None and variable != inferred:
                raise ValueError("formula variable does not match")
            sampled = sample_expression(
                tree, variable=variable, start=start, stop=stop, steps=steps,
            )
            stripped = record["formula"].strip()
            default_name = stripped if len(stripped) <= 120 else "formula"
        else:
            variable = record.get("variable", "x")
            if chosen[0] == "function":
                sampled = sample_named_function(
                    record["function"], variable=variable, start=start, stop=stop, steps=steps,
                )
                default_name = record["function"]
            else:
                sampled = sample_expression(
                    record["expression"], variable=variable, start=start, stop=stop, steps=steps,
                )
                default_name = "expression"
        owner = "Aoi"
        default_x = variable
    return {
        "schema": "aoi-function-plot/1",
        "owner": owner,
        "trace": trace,
        "title": _label(record.get("title"), "title"),
        "name": _label(record.get("name", default_name), "name") or default_name,
        "x_title": _label(record.get("x_title", default_x), "x_title") or default_x,
        "y_title": _label(record.get("y_title"), "y_title"),
        "steps": sampled["steps"],
        "x": sampled["x"],
        "y": sampled["y"],
        "source": sampled,
    }


def figure_request(request):
    """Return the DRAgoWing constructor request for sampled points."""
    sampled = sample_plot(request)
    if sampled["trace"] == "series":
        args = {
            "x": sampled["x"],
            "y": sampled["y"],
            "name": sampled["name"],
            "title": sampled["title"],
            "x_title": sampled["x_title"],
            "y_title": sampled["y_title"],
            "mode": "lines+markers",
        }
        return {"kind": "series", "args": args, "samples": sampled}
    if any(value is None for value in sampled["y"]):
        raise ValueError("gif-series requires every sample to be defined")
    frames = min(120, max(2, sampled["steps"]))
    args = {
        "series": [{
            "name": sampled["name"],
            "x": sampled["x"],
            "y": sampled["y"],
            "mode": "lines+markers",
        }],
        "title": sampled["title"],
        "x_title": sampled["x_title"],
        "y_title": sampled["y_title"],
        "frames": frames,
    }
    return {"kind": "gif-series", "args": args, "samples": sampled}


def _dragowing():
    vendor = ROOT / "dragowing"
    vendor_text = str(vendor)
    if vendor_text not in sys.path:
        sys.path.append(vendor_text)
    import dragowing
    return dragowing


def _fence(request):
    figure = figure_request(request)
    payload = {"kind": figure["kind"], "args": figure["args"]}
    return json.dumps(payload, ensure_ascii=False, allow_nan=False)


def plot_html(request):
    """Render one plot request as the existing DRAgoWing HTML figure."""
    return _dragowing().figure_fence_html(_fence(request))


def plot_text(request):
    """Render one plot request as the existing DRAgoWing terminal figure."""
    return _dragowing().figure_fence_text(_fence(request))


def plot_markdown(request):
    """Return a dragowing-figure fence for the sampled points."""
    figure = figure_request(request)
    return _dragowing().figure_markdown(figure["kind"], **figure["args"])
