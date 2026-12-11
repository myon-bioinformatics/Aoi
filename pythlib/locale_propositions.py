"""Proposition generator and minimum-step evaluator for English-mode leak checks.

Composes with BlueProbe (static HTML/DOM) and BrowserTestKit (live Playwright DOM)
without importing either: callers pass the check callbacks, and PythDRagoras owns
proposition generation, deduplication, cheapest-first ordering, short-circuiting on
the first universal counterexample, and three-valued verdicts (True / False / None).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from typing import Any

from pythlib.conditions import compare_condition


def generate_locale_propositions(
    targets: Sequence[Mapping[str, Any]],
    *,
    target_lang: str = "en",
) -> list[dict[str, Any]]:
    """Generate deduplicated universal propositions ordered cheapest-first (static -> browser)."""
    if not isinstance(targets, (list, tuple)) or not targets:
        raise ValueError("targets must be a non-empty sequence")
    if not isinstance(target_lang, str) or not target_lang.strip():
        raise ValueError("target_lang must be a non-empty string")

    seen_ids: set[str] = set()
    seen_scopes: list[tuple[str, str, dict[str, Any]]] = []
    static_props: list[dict[str, Any]] = []
    browser_props: list[dict[str, Any]] = []

    for idx, raw in enumerate(targets):
        if not isinstance(raw, Mapping):
            raise ValueError(f"target[{idx}] must be a mapping")
        tid, kind = raw.get("id"), raw.get("kind")
        locator = raw.get("locator") or raw.get("route") or raw.get("action")
        if not all(isinstance(value, str) and value.strip()
                   for value in (tid, kind, locator)):
            raise ValueError(f"target[{idx}] requires nonblank string id, kind and locator")
        tid, kind, locator = tid.strip(), kind.strip(), locator.strip()
        if not tid or kind not in ("static", "browser") or not locator:
            raise ValueError(
                f"target[{idx}] requires non-empty id, kind in ('static', 'browser'), and locator/route/action"
            )
        if tid in seen_ids:
            raise ValueError(f"duplicate target id: {tid}")
        seen_ids.add(tid)
        # Preserve route, action, viewport and any other caller-supplied
        # dimensions. A common route alone is not the same observed scope.
        scope = deepcopy({key: value for key, value in raw.items() if key not in ("id", "kind", "locator")})
        identity = (kind, locator, scope)
        if identity in seen_scopes:
            continue
        seen_scopes.append(identity)

        prop = {
            "id": f"locale:{target_lang}:{tid}",
            "target_id": tid,
            "kind": kind,
            "locator": locator,
            "target_lang": target_lang,
            "scope": scope,
            "strength": "always",
            "statement": f"{tid} ({kind}:{locator}) has no findings in the configured {target_lang} observation",
        }
        if kind == "static":
            static_props.append(prop)
        else:
            browser_props.append(prop)

    # Static (BlueProbe) checks always precede live browser (BTK) checks.
    return static_props + browser_props


def evaluate_locale_propositions(
    targets: Sequence[Mapping[str, Any]],
    *,
    run_static: Callable[[dict[str, Any]], Sequence[Any] | None] | None = None,
    run_browser: Callable[[dict[str, Any]], Sequence[Any] | None] | None = None,
    target_lang: str = "en",
    stop_on_failure: bool = True,
) -> dict[str, Any]:
    """Evaluate with three-valued verdicts and short-circuiting on counterexamples.

    A runner must establish complete observation of its declared scope before
    returning a findings sequence, including an empty sequence for observed
    clean content. Return None for unknown/incomplete observation; malformed
    results raise rather than silently becoming a clean observation. Runners
    must not mutate the declared proposition or its nested scope.
    """
    propositions = generate_locale_propositions(targets, target_lang=target_lang)
    results: list[dict[str, Any]] = []
    halted = False
    steps_run = 0

    for prop in propositions:
        if halted:
            results.append({**prop, "verdict": None, "findings": None, "skipped": True})
            continue

        runner = run_static if prop["kind"] == "static" else run_browser
        if runner is None:
            results.append({**prop, "verdict": None, "findings": None, "skipped": True})
            continue

        request = deepcopy(prop)
        observation = runner(request)
        if request != prop:
            raise ValueError(f"runner changed declared proposition {prop['id']}")
        steps_run += 1
        if observation is not None and (
            not isinstance(observation, Sequence)
            or isinstance(observation, (str, bytes, bytearray))
        ):
            raise ValueError(f"invalid findings sequence for {prop['id']}")
        findings = None if observation is None else deepcopy(list(observation))
        passed = compare_condition(
            {"finding_count": None if findings is None else len(findings)},
            {"col": "finding_count", "op": "==", "value": 0},
        )
        results.append({**prop, "verdict": passed, "findings": findings, "skipped": False})
        if passed is False and stop_on_failure:
            halted = True

    verdicts = [r["verdict"] for r in results]
    if any(v is False for v in verdicts):
        overall = "Rejected"
    elif any(v is None for v in verdicts):
        overall = "Inconclusive"
    else:
        overall = "Supported"

    return {
        "verdict": overall,
        "target_lang": target_lang,
        "steps_run": steps_run,
        "steps_total": len(propositions),
        "propositions": results,
    }
