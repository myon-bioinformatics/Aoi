"""Static hygiene checks for interactive simulation workshops (stdlib only).

Inspects saved HTML plus optional external CSS/JS sources in BlueProbe's static light-tree scope
for mobile gesture safety, animation-loop cleanup/reduced-motion handling, stage SVG
accessibility and hollow-shape fill declarations, and math/integration boundary
violations across ``portfolio`` / ``ui`` / ``provider`` layers.
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Dict, List

from blueprobe import (
    _Element, _TextNode, _CSS_COMMENT, _css_rules, _parse_selector, _selector_list,
    _selector_matches, _static_reference_scope, _walk_elements, _inline_script_kind,
    _name, _associated_labels, _ASCII_ID_SPACE, _ASCII_SPACE,
)

SIMULATION_HYGIENE_SCHEMA = "blueprobe-simulation-hygiene/1"
VALID_LAYERS = frozenset(("portfolio", "ui", "provider"))
_RESTRICTED_LAYERS = frozenset(("portfolio", "ui"))

_STAGE_ATTRS = frozenset(("data-sim-stage", "data-drag", "data-draggable", "data-drag-target", "data-pointer-drag"))
_STAGE_CLASS_RE = re.compile(r"(?:^|-)(?:sim|drag|magsafe)-stage$|^draggable-stage$", re.I)
_STAGE_SVG_CLASS_RE = re.compile(r"(?:stage|magsafe|simulation)", re.I)
_ALLOWED_TOUCH_ACTIONS = frozenset(("none", "pan-x", "pan-y", "manipulation", "pinch-zoom"))
# The shared rule walker returns complete style bodies, including CSS nesting.
# Tokens inside quotes or escaped delimiters are not structural delimiters.
_CSS_BODY_TOKEN_RE = re.compile(r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\\.|[{}();\[\]]""", re.S)
_JS_COMMENT_RE = re.compile(r"/\*.*?\*/|(?<!:)//[^\n]*", re.S)
_RAF_RE = re.compile(r"\brequestAnimationFrame\b")
_CANCEL_RAF_RE = re.compile(r"\bcancelAnimationFrame\b")
_REDUCED_MOTION_RE = re.compile(r"prefers-reduced-motion", re.I)
_UNMOUNT_CUE_RE = re.compile(
    r"\b(?:unmount|cleanup|dispose|destroy|disconnectedCallback|pagehide|beforeunload|AbortController|abort)\b"
    r"|return\s*\(\s*\)\s*=>|return\s+function\b"
)
_HOLLOW_TAGS = frozenset(("circle", "ellipse", "path", "polygon", "polyline", "rect"))
_HOLLOW_ATTRS = frozenset(
    ("data-hollow", "data-ring", "data-contour", "data-trajectory", "data-arc", "data-orbit", "data-ripple", "data-vector")
)
_HOLLOW_CLASS_RE = re.compile(r"(?:ring|contour|zone|capture|arc|trajectory|ripple|vector|hollow)", re.I)
_STYLE_PROP_RE = re.compile(r"\s*([a-z-]+)\s*:\s*(.+?)\s*(!\s*important)?\s*", re.I | re.S)

_POTENTIAL_FN_RE = re.compile(
    r"\b(?:def|function)\s+(?:magsafe_|compute_?)?"
    r"(?:effective_?potential|magnetic_?potential|ring_?potential|alignment_?torque|magsafe_?gradient)\b",
    re.I,
)
_INTEGRATOR_RE = re.compile(
    r"\b(?:rk4|runge_?kutta|verlet|symplectic_?euler|euler_?step|integrate_?step)\b"
    r"|\b(?:vx|vy|vr|omega|vel_?[xyr]?)\s*\+=\s*[^;\n]*\*\s*dt\b",
    re.I,
)
_RADIAL_EXP_RE = re.compile(r"\bMath\.exp\s*\(")
_ANGULAR_TRIG_RE = re.compile(r"\bMath\.(?:cos|sin)\s*\(")
_POTENTIAL_HINT_RE = re.compile(r"\b(?:potential|torque|u_?radial|u_?align)\b", re.I)


def _validate_str_sequence(value: object, name: str) -> list[str]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValueError(f"{name} must be a sequence of strings")
    items: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ValueError(f"{name} items must be strings")
        items.append(item)
    return items


def _element_label(node: _Element) -> str:
    el_id = (node.attributes.get("id") or "").strip()
    if el_id:
        return f"<{node.tag}#{el_id}>"
    classes = (node.attributes.get("class") or "").split()
    if classes:
        return f"<{node.tag}.{'.'.join(classes[:2])}>"
    return f"<{node.tag}>"


def _raw_text(node: _Element) -> str:
    return "".join(child.data for child in node.children if isinstance(child, _TextNode))


def _strip_css_comments(text: str) -> str:
    return _CSS_COMMENT.sub(lambda match: " " if match["comment"] else match[0], text)


def _strip_js_comments(text: str) -> str:
    return _JS_COMMENT_RE.sub(" ", text)


def _parse_style_attr(style: str) -> dict[str, str]:
    props: dict[str, str] = {}
    important: set[str] = set()
    for declaration in _direct_declarations(_strip_css_comments(style)):
        match = _STYLE_PROP_RE.fullmatch(declaration)
        if match is None:
            continue
        key, val, priority = match.groups()
        key = key.lower()
        if key in important and not priority:
            continue
        props[key] = val.strip().lower()
        if priority:
            important.add(key)
    return props


def _is_touch_action_controlled(value: str) -> bool:
    tokens = value.strip().lower().split()
    if not tokens or "auto" in tokens:
        return False
    return all(token in _ALLOWED_TOUCH_ACTIONS for token in tokens)


def _is_stage_element(node: _Element) -> bool:
    if any(attr in node.attributes for attr in _STAGE_ATTRS):
        return True
    if (node.attributes.get("draggable") or "").strip().lower() == "true":
        return True
    classes = (node.attributes.get("class") or "").split()
    return any(_STAGE_CLASS_RE.search(cls) for cls in classes)


def _selector_targets_stage(selector: str, node: _Element) -> bool:
    # A stage token can occur in a selector for a different element. Reuse
    # BlueProbe's supported CSS subset rather than treating it as a match.
    for candidate in _selector_list(selector):
        try:
            compounds, combinators = _parse_selector(candidate)
        except ValueError:
            # Unsupported/dynamic selectors are not static proof of a match.
            continue
        if _selector_matches(node, compounds, combinators):
            return True
    return False


def _direct_declarations(body: str):
    """Yield only declarations outside nested blocks in a style body.

    _css_rules already removes comments and checks block structure. This is
    only a declaration boundary scan, not a nested-selector/cascade evaluator.
    Nested blocks are skipped as units, including their selector/at-rule prelude.
    """
    start = 0
    stack: list[str] = []
    closing = {"{": "}", "(": ")", "[": "]"}
    for token in _CSS_BODY_TOKEN_RE.finditer(body):
        ch = token[0]
        if ch in closing:
            stack.append(closing[ch])
        elif stack and ch == stack[-1]:
            stack.pop()
            if not stack and ch == "}":
                start = token.end()
        elif not stack and ch == ";":
            yield body[start:token.start()]
            start = token.end()
    if not stack:
        yield body[start:]


def _has_touch_action_control(node: _Element, css_rules: list[tuple[str, str]]) -> bool:
    inline = _parse_style_attr(node.attributes.get("style") or "")
    if "touch-action" in inline:
        return _is_touch_action_controlled(inline["touch-action"])
    for selector, body in css_rules:
        if not _selector_targets_stage(selector, node):
            continue
        # Compare the winning direct declaration in this rule, not any
        # earlier declaration that a later one overrides.
        if _is_touch_action_controlled(_parse_style_attr(body).get("touch-action", "")):
            return True
    return False


def _has_stage_ancestor(node: _Element, stage_set: set[int]) -> bool:
    current = node.parent
    while current is not None:
        if id(current) in stage_set:
            return True
        current = current.parent
    return False


def _is_stage_svg(node: _Element, stage_set: set[int]) -> bool:
    if node.tag != "svg":
        return False
    if id(node) in stage_set or _has_stage_ancestor(node, stage_set):
        return True
    classes = (node.attributes.get("class") or "").split()
    return any(_STAGE_SVG_CLASS_RE.search(cls) for cls in classes)


def _has_accessible_svg_name(node: _Element, ids: dict[str, _Element], labels) -> bool:
    # This is the workshop's explicit naming contract, not a computed
    # browser accessibility tree. A direct label remains acceptable.
    label = (node.attributes.get("aria-label") or "").strip()
    if label:
        return True
    labelledby = (node.attributes.get("aria-labelledby") or "").strip(_ASCII_SPACE)
    if not labelledby:
        return False
    refs = _ASCII_ID_SPACE.split(labelledby)
    if not all(ref in ids for ref in refs):
        return False
    name, source = _name(node, "img", ids, labels)
    return bool(name) and source == "aria-labelledby"


def _is_hollow_shape_missing_fill_none(node: _Element) -> bool:
    if node.tag not in _HOLLOW_TAGS:
        return False
    inline = _parse_style_attr(node.attributes.get("style") or "")
    # Direct inline declarations take precedence over presentation attributes.
    # This remains a local declaration check, not a computed cascade.
    stroke_val = (inline.get("stroke") or node.attributes.get("stroke") or "").strip().lower()
    if not stroke_val or stroke_val == "none":
        return False
    has_fill_attr = "fill" in node.attributes
    has_fill_style = "fill" in inline
    fill_val = (inline.get("fill") or node.attributes.get("fill") or "").strip().lower()
    if fill_val == "none":
        return False
    classes = (node.attributes.get("class") or "").split()
    marked_hollow = (
        any(attr in node.attributes for attr in _HOLLOW_ATTRS)
        or any(_HOLLOW_CLASS_RE.search(cls) for cls in classes)
    )
    if marked_hollow:
        return True
    if node.tag in ("polyline", "path") and not has_fill_attr and not has_fill_style:
        return True
    return False


def _check_math_boundary(stripped_scripts: str) -> str | None:
    match = _POTENTIAL_FN_RE.search(stripped_scripts)
    if match:
        return f"potential/torque solver '{match.group(0)}' belongs in Aoi/FFSS"
    match = _INTEGRATOR_RE.search(stripped_scripts)
    if match:
        return f"time integration logic '{match.group(0)}' belongs in FluidFullSpeedSimulation"
    if (
        _RADIAL_EXP_RE.search(stripped_scripts)
        and _ANGULAR_TRIG_RE.search(stripped_scripts)
        and _POTENTIAL_HINT_RE.search(stripped_scripts)
    ):
        return "inline radial/angular potential formula belongs in Aoi"
    return None


def audit_simulation_hygiene(
    html: str,
    *,
    scripts: Sequence[str] = (),
    styles: Sequence[str] = (),
    layer: str | None = None,
) -> Dict[str, object]:
    """Audit simulation workshop HTML/CSS/JS statically and return structured findings."""
    if not isinstance(html, str):
        raise ValueError("html must be a string")
    extra_scripts = _validate_str_sequence(scripts, "scripts")
    extra_styles = _validate_str_sequence(styles, "styles")
    if layer is not None and layer not in VALID_LAYERS:
        raise ValueError(f"layer must be None or one of {sorted(VALID_LAYERS)}")

    # Share the static light-tree scope with ID/asset reference observations.
    # Inert template descendants are not evidence of live stages or styles.
    nodes, _, _, _, _ = _static_reference_scope(html)
    elements = [el for _, el in nodes]
    live_elements = set(elements)
    # Label associations use the first live ID, just like accessible names.
    # But strict SVG references accept only unique, ASCII-space-free IDs.
    # Observe both scopes in one pass; a duplicate never re-enters the latter.
    first_ids, ids = {}, {}
    for el in elements:
        identifier = el.attributes.get("id")
        if not identifier:
            continue
        if identifier in first_ids:
            ids.pop(identifier, None)
        else:
            first_ids[identifier] = el
            if not _ASCII_ID_SPACE.search(identifier):
                ids[identifier] = el
    labels = _associated_labels(elements, first_ids)

    style_elements = [el for el in elements if el.tag == "style"]
    # Keep conditional live sheets as reduced-motion hints, but not as
    # unconditional touch-action evidence. An empty media list means all.
    all_styles = [_raw_text(el) for el in style_elements] + extra_styles
    unconditional_styles = [
        _raw_text(el) for el in style_elements
        if (el.attributes.get("media") or "").strip().lower() in ("", "all")
    ] + extra_styles
    stripped_styles = _strip_css_comments("\n".join(all_styles))
    # A conditional rule or keyframe is not evidence of a stage declaration
    # outside that context. Reuse the existing CSS rule walker, keeping sheets
    # separate so a malformed sheet cannot borrow braces from another sheet.
    css_rules: list[tuple[str, str]] = []
    for sheet in unconditional_styles:
        rules = list(_css_rules(sheet))
        if any(kind == "unbalanced" for kind, _, _, _ in rules):
            continue
        for kind, selector, body, context in rules:
            if kind == "style" and all(
                item.lower() == "@layer" or item.lower().startswith("@layer ")
                for item in context
            ):
                css_rules.append((selector, body))

    # Data blocks and inline documentation of external scripts are not JS evidence.
    all_scripts = [_raw_text(el) for el in elements if _inline_script_kind(el) is not None] + extra_scripts
    stripped_scripts = _strip_js_comments("\n".join(all_scripts))

    findings: List[Dict[str, str]] = []

    stages = [el for el in elements if _is_stage_element(el)]
    stage_set = {id(el) for el in stages}
    for stage in stages:
        if not _has_touch_action_control(stage, css_rules):
            findings.append(
                {
                    "signal": "missing_stage_touch_action",
                    "target": _element_label(stage),
                    "detail": "draggable/stage element lacks intentional touch-action (e.g. touch-action: none)",
                }
            )

    raf_detected = bool(_RAF_RE.search(stripped_scripts))
    if raf_detected:
        if not _REDUCED_MOTION_RE.search(stripped_scripts) and not _REDUCED_MOTION_RE.search(stripped_styles):
            findings.append(
                {
                    "signal": "missing_reduced_motion_guard",
                    "target": "script",
                    "detail": "requestAnimationFrame loop lacks prefers-reduced-motion handling",
                }
            )
        if not (_CANCEL_RAF_RE.search(stripped_scripts) and _UNMOUNT_CUE_RE.search(stripped_scripts)):
            findings.append(
                {
                    "signal": "missing_raf_cancel_on_unmount",
                    "target": "script",
                    "detail": "requestAnimationFrame loop lacks cancelAnimationFrame paired with unmount/cleanup handling",
                }
            )

    stage_svgs = [el for el in elements if _is_stage_svg(el, stage_set)]
    for svg in stage_svgs:
        role = (svg.attributes.get("role") or "").strip().lower()
        if role != "img" or not _has_accessible_svg_name(svg, ids, labels):
            findings.append(
                {
                    "signal": "missing_stage_svg_a11y",
                    "target": _element_label(svg),
                    "detail": 'stage SVG requires role="img" and non-empty aria-label or uniquely resolved aria-labelledby with non-empty static name evidence',
                }
            )
        for child in _walk_elements(svg):
            if child in live_elements and _is_hollow_shape_missing_fill_none(child):
                findings.append(
                    {
                        "signal": "missing_hollow_shape_fill_none",
                        "target": _element_label(child),
                        "detail": 'hollow stroked SVG shape must explicitly specify fill="none"',
                    }
                )

    if layer in _RESTRICTED_LAYERS:
        violation = _check_math_boundary(stripped_scripts)
        if violation is not None:
            findings.append(
                {
                    "signal": "simulation_math_boundary_violation",
                    "target": layer,
                    "detail": violation,
                }
            )

    return {
        "schema": SIMULATION_HYGIENE_SCHEMA,
        "layer": layer,
        "ok": len(findings) == 0,
        "signals": sorted({item["signal"] for item in findings}),
        "findings": findings,
        "counts": {
            "stages": len(stages),
            "stage_svgs": len(stage_svgs),
            "raf_detected": raf_detected,
            "findings": len(findings),
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m probelib.simulation_hygiene",
        description="Static hygiene audit for simulation workshop HTML/CSS/JS (#185).",
    )
    parser.add_argument("html", type=Path, help="Path to HTML file to inspect.")
    parser.add_argument("--script", action="append", type=Path, default=[], help="External JS/source file.")
    parser.add_argument("--style", action="append", type=Path, default=[], help="External CSS file.")
    parser.add_argument("--layer", choices=sorted(VALID_LAYERS), default=None, help="Ownership layer to audit.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    result = audit_simulation_hygiene(
        args.html.read_text(encoding="utf-8"),
        scripts=[path.read_text(encoding="utf-8") for path in args.script],
        styles=[path.read_text(encoding="utf-8") for path in args.style],
        layer=args.layer,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
