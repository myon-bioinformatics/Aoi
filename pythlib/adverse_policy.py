"""Experimental disadvantage/uncertainty regime selector (stdlib only, single file).

Separates honest state evaluation from search-time action selection when a
state is disadvantaged (below ``-threshold``) or ``unknown`` without yet being
a confirmed ``terminal_loss``.

- ``true_eval`` and ``terminal_loss`` are never altered or fabricated.
- In ``normal`` or ``terminal_loss`` regimes, selection stays deterministic on
  the caller's ``seed`` with ``epsilon_applied = 0.0`` and zero jitter.
- In ``disadvantaged`` or ``unknown`` regimes, the search criterion shifts by
  ``epsilon`` (bounding optimistic upside and widening the playable band),
  discounts sterile repetitive lines, rewards complexity/ambiguity, and derives
  a deterministic perturbed ``effective_seed`` via SHA-256 without mutating
  global ``random`` state.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

SCHEMA = "pythdragoras-adverse-policy/1"

REGIME_NORMAL = "normal"
REGIME_DISADVANTAGED = "disadvantaged"
REGIME_UNKNOWN = "unknown"
REGIME_TERMINAL_LOSS = "terminal_loss"

_CANDIDATE_FIELDS = frozenset({"id", "value", "upper", "complexity", "repetitive", "terminal_loss"})
_DEFAULT_THRESHOLD = 0.25
_DEFAULT_EPSILON = 0.20
_DEFAULT_COMPLEXITY_WEIGHT = 0.35
_DEFAULT_REPETITION_PENALTY = 0.50
_DEFAULT_JITTER_SCALE = 0.15
_DEFAULT_TEMPERATURE = 0.0


@dataclass(frozen=True)
class ActionCandidate:
    id: str
    value: float
    upper: float | None = None
    complexity: float = 0.0
    repetitive: bool = False
    terminal_loss: bool = False


def _finite_number(value: Any, name: str, *, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite real number")
    number = float(value)
    if minimum is not None and number < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return number


def _nonneg_int(value: Any, name: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")
    return value


def _normalize_seed(seed: int | str) -> int:
    if isinstance(seed, bool):
        raise ValueError("seed must be an int or str, not bool")
    if isinstance(seed, int):
        return seed
    if isinstance(seed, str):
        return int.from_bytes(hashlib.sha256(seed.encode("utf-8")).digest()[:8], "big")
    raise ValueError("seed must be an int or str")


def derive_effective_seed(
    base_seed: int | str,
    *,
    regime: str,
    state_key: str = "",
    attempt: int = 0,
) -> tuple[int, bool]:
    """Return ``(effective_seed, seed_shifted)`` without mutating global RNG."""
    normalized = _normalize_seed(base_seed)
    _nonneg_int(attempt, "attempt")
    if not isinstance(state_key, str):
        raise ValueError("state_key must be a str")
    if regime not in (REGIME_NORMAL, REGIME_DISADVANTAGED, REGIME_UNKNOWN, REGIME_TERMINAL_LOSS):
        raise ValueError(f"unknown regime: {regime}")
    if regime in (REGIME_NORMAL, REGIME_TERMINAL_LOSS):
        return normalized, False
    payload = json.dumps(
        {"base_seed": normalized, "regime": regime, "state_key": state_key, "attempt": attempt},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    derived = int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")
    if derived == normalized:
        derived ^= 0x9E3779B97F4A7C15
    return derived, True


def classify_regime(
    state_eval: float | None,
    *,
    threshold: float = _DEFAULT_THRESHOLD,
    terminal_loss: bool = False,
) -> str:
    """Classify state into terminal_loss, unknown, disadvantaged, or normal."""
    if type(terminal_loss) is not bool:
        raise ValueError("terminal_loss must be a bool")
    threshold = _finite_number(threshold, "threshold", minimum=0.0)
    if state_eval is not None:
        state_eval = _finite_number(state_eval, "state_eval")
    if terminal_loss:
        return REGIME_TERMINAL_LOSS
    if state_eval is None:
        return REGIME_UNKNOWN
    if state_eval < -threshold:
        return REGIME_DISADVANTAGED
    return REGIME_NORMAL


def _parse_candidate(raw: ActionCandidate | Mapping[str, Any]) -> ActionCandidate:
    if isinstance(raw, ActionCandidate):
        cid = raw.id
        value = raw.value
        upper = raw.upper
        complexity = raw.complexity
        repetitive = raw.repetitive
        terminal_loss = raw.terminal_loss
    elif isinstance(raw, Mapping):
        unknown = set(raw) - _CANDIDATE_FIELDS
        if unknown:
            raise ValueError(f"unknown candidate fields: {sorted(unknown)}")
        if "id" not in raw or "value" not in raw:
            raise ValueError("candidate requires 'id' and 'value'")
        cid = raw["id"]
        value = raw["value"]
        upper = raw.get("upper")
        complexity = raw.get("complexity", 0.0)
        repetitive = raw.get("repetitive", False)
        terminal_loss = raw.get("terminal_loss", False)
    else:
        raise ValueError("candidate must be ActionCandidate or mapping")

    if not isinstance(cid, str) or not cid.strip():
        raise ValueError("candidate id must be a non-empty str")
    val = _finite_number(value, "candidate.value")
    up = None if upper is None else _finite_number(upper, "candidate.upper")
    if up is not None and up < val:
        raise ValueError("candidate.upper must be >= candidate.value")
    comp = _finite_number(complexity, "candidate.complexity", minimum=0.0)
    if type(repetitive) is not bool:
        raise ValueError("candidate.repetitive must be a bool")
    if type(terminal_loss) is not bool:
        raise ValueError("candidate.terminal_loss must be a bool")
    return ActionCandidate(
        id=cid,
        value=val,
        upper=up,
        complexity=comp,
        repetitive=repetitive,
        terminal_loss=terminal_loss,
    )


def _softmax_pick(scores: Sequence[float], temperature: float, rng: random.Random) -> tuple[int, list[float]]:
    if temperature == 0.0:
        best_idx = max(range(len(scores)), key=lambda i: (scores[i], -i))
        probs = [1.0 if i == best_idx else 0.0 for i in range(len(scores))]
        return best_idx, probs
    scaled = [s / temperature for s in scores]
    top = max(scaled)
    weights = [math.exp(x - top) for x in scaled]
    total = math.fsum(weights)
    probs = [w / total for w in weights]
    draw = rng.random()
    acc = 0.0
    for idx, prob in enumerate(probs):
        acc += prob
        if draw < acc or idx == len(probs) - 1:
            return idx, probs
    return len(probs) - 1, probs  # pragma: no cover


def select_action(
    candidates: Sequence[ActionCandidate | Mapping[str, Any]],
    *,
    state_eval: float | None,
    terminal_loss: bool = False,
    threshold: float = _DEFAULT_THRESHOLD,
    epsilon: float = _DEFAULT_EPSILON,
    complexity_weight: float = _DEFAULT_COMPLEXITY_WEIGHT,
    repetition_penalty: float = _DEFAULT_REPETITION_PENALTY,
    jitter_scale: float = _DEFAULT_JITTER_SCALE,
    temperature: float = _DEFAULT_TEMPERATURE,
    seed: int | str = 0,
    state_key: str = "",
    attempt: int = 0,
) -> dict[str, Any]:
    """Select an action while keeping true evaluation separate from search bias.

    In ``disadvantaged`` or ``unknown`` regimes:
    - Non-``terminal_loss`` candidates are always preferred over confirmed
      ``terminal_loss`` moves when at least one non-terminal move exists.
    - ``perceived_eval`` shifts ``state_eval`` upward by ``epsilon`` (recorded
      separately from ``true_eval``; ``None`` stays ``None``).
    - Each eligible candidate's search score adds optimistic upside
      ``min(epsilon, max(0, upper - value))`` plus ``complexity_weight *
      complexity``, subtracts ``repetition_penalty`` if ``repetitive``, and adds
      bounded deterministic jitter in ``[-jitter_scale, +jitter_scale]`` from
      ``random.Random(effective_seed)``.
    """
    if not isinstance(candidates, Sequence) or isinstance(candidates, (str, bytes)) or not candidates:
        raise ValueError("candidates must be a non-empty sequence")
    parsed = [_parse_candidate(item) for item in candidates]
    ids = [c.id for c in parsed]
    if len(set(ids)) != len(ids):
        raise ValueError("candidate ids must be unique")

    threshold = _finite_number(threshold, "threshold", minimum=0.0)
    epsilon = _finite_number(epsilon, "epsilon", minimum=0.0)
    complexity_weight = _finite_number(complexity_weight, "complexity_weight", minimum=0.0)
    repetition_penalty = _finite_number(repetition_penalty, "repetition_penalty", minimum=0.0)
    jitter_scale = _finite_number(jitter_scale, "jitter_scale", minimum=0.0)
    temperature = _finite_number(temperature, "temperature", minimum=0.0)

    true_eval = None if state_eval is None else _finite_number(state_eval, "state_eval")
    regime = classify_regime(true_eval, threshold=threshold, terminal_loss=terminal_loss)
    effective_seed, seed_shifted = derive_effective_seed(
        seed, regime=regime, state_key=state_key, attempt=attempt,
    )
    active = regime in (REGIME_DISADVANTAGED, REGIME_UNKNOWN)

    has_non_terminal = any(not c.terminal_loss for c in parsed)
    eligible_indices = [
        i for i, c in enumerate(parsed) if (not has_non_terminal or not c.terminal_loss)
    ]

    rng = random.Random(effective_seed)
    eligible_scores: list[float] = []
    scored_rows: list[dict[str, Any]] = []

    best_eligible_value = max(parsed[i].value for i in eligible_indices)
    for i, c in enumerate(parsed):
        eligible = i in eligible_indices
        if active and eligible:
            upside = 0.0 if c.upper is None else max(0.0, c.upper - c.value)
            optimism = min(epsilon, upside)
            in_epsilon_band = (best_eligible_value - c.value) <= epsilon or (
                c.upper is not None and c.upper >= best_eligible_value - epsilon
            )
            complexity_bonus = complexity_weight * c.complexity
            rep_pen = repetition_penalty if c.repetitive else 0.0
            jitter = rng.uniform(-jitter_scale, jitter_scale) if jitter_scale > 0.0 else 0.0
            search_score = c.value + optimism + complexity_bonus - rep_pen + jitter
        else:
            upside = 0.0 if c.upper is None else max(0.0, c.upper - c.value)
            optimism = 0.0
            in_epsilon_band = c.value == best_eligible_value if eligible else False
            complexity_bonus = 0.0
            rep_pen = 0.0
            jitter = 0.0
            search_score = c.value

        row = {
            "id": c.id,
            "eligible": eligible,
            "true_value": c.value,
            "upper": c.upper,
            "complexity": c.complexity,
            "repetitive": c.repetitive,
            "terminal_loss": c.terminal_loss,
            "in_epsilon_band": in_epsilon_band,
            "optimism_applied": optimism,
            "complexity_bonus": complexity_bonus,
            "repetition_penalty": rep_pen,
            "jitter": jitter,
            "search_score": search_score,
            "probability": 0.0,
        }
        scored_rows.append(row)
        if eligible:
            eligible_scores.append(search_score)

    picked_local_idx, probs = _softmax_pick(
        eligible_scores, temperature if active else 0.0, rng,
    )
    for local_idx, global_idx in enumerate(eligible_indices):
        scored_rows[global_idx]["probability"] = probs[local_idx]
    chosen = scored_rows[eligible_indices[picked_local_idx]]

    greedy_idx = max(eligible_indices, key=lambda idx: (parsed[idx].value, -idx))
    greedy_id = parsed[greedy_idx].id

    perceived_eval = None if true_eval is None else (true_eval + epsilon if active else true_eval)
    return {
        "schema": SCHEMA,
        "regime": regime,
        "true_eval": true_eval,
        "perceived_eval": perceived_eval,
        "apparent_recovery": None if perceived_eval is None else perceived_eval >= 0.0,
        "threshold": threshold,
        "epsilon_applied": epsilon if active else 0.0,
        "base_seed": _normalize_seed(seed),
        "effective_seed": effective_seed,
        "seed_shifted": seed_shifted,
        "selected_id": chosen["id"],
        "greedy_id": greedy_id,
        "deviated_from_greedy": chosen["id"] != greedy_id,
        "candidates": scored_rows,
    }


def simulate_imperfect_opponent_trial(
    candidates: Sequence[ActionCandidate | Mapping[str, Any]],
    *,
    state_eval: float | None,
    rounds: int = 40,
    seed: int | str = 0,
    threshold: float = _DEFAULT_THRESHOLD,
    epsilon: float = _DEFAULT_EPSILON,
    complexity_weight: float = _DEFAULT_COMPLEXITY_WEIGHT,
    repetition_penalty: float = _DEFAULT_REPETITION_PENALTY,
    jitter_scale: float = _DEFAULT_JITTER_SCALE,
    temperature: float = _DEFAULT_TEMPERATURE,
    opponent_error_scale: float = 0.45,
) -> dict[str, Any]:
    """Compare greedy vs. adverse_policy against a bounded imperfect opponent.

    Purely an abstract mathematical sanity check (not a game engine): each
    candidate's probability that an opponent blunders/fails to refute is
    modeled monotonically in ``complexity`` when ``not repetitive`` and
    ``not terminal_loss``. Reports honest counts without claiming real-game
    transfer.
    """
    if type(rounds) is not int or rounds < 1:
        raise ValueError("rounds must be a positive integer")
    opponent_error_scale = _finite_number(opponent_error_scale, "opponent_error_scale", minimum=0.0)
    if opponent_error_scale > 1.0:
        raise ValueError("opponent_error_scale must be <= 1.0")

    parsed = [_parse_candidate(c) for c in candidates]
    by_id = {c.id: c for c in parsed}
    rng = random.Random(_normalize_seed(seed) ^ 0xA5A5A5A5)

    def _recovery_prob(c: ActionCandidate) -> float:
        if c.terminal_loss or c.repetitive or c.complexity <= 0.0:
            return 0.0
        # Bounded logistic-like saturation in [0, opponent_error_scale].
        return opponent_error_scale * (c.complexity / (1.0 + c.complexity))

    greedy_wins = 0
    adverse_wins = 0
    for step in range(rounds):
        greedy_id = max(range(len(parsed)), key=lambda i: (parsed[i].value, -i))
        g_cand = parsed[greedy_id]
        decision = select_action(
            parsed,
            state_eval=state_eval,
            threshold=threshold,
            epsilon=epsilon,
            complexity_weight=complexity_weight,
            repetition_penalty=repetition_penalty,
            jitter_scale=jitter_scale,
            temperature=temperature,
            seed=seed,
            state_key=f"trial:{step}",
            attempt=step,
        )
        a_cand = by_id[decision["selected_id"]]
        if rng.random() < _recovery_prob(g_cand):
            greedy_wins += 1
        if rng.random() < _recovery_prob(a_cand):
            adverse_wins += 1

    return {
        "schema": SCHEMA,
        "rounds": rounds,
        "greedy_recoveries": greedy_wins,
        "adverse_recoveries": adverse_wins,
        "greedy_rate": greedy_wins / rounds,
        "adverse_rate": adverse_wins / rounds,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Experimental disadvantage/uncertainty regime policy selector (stdlib only).",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sel = sub.add_parser("select", help="select an action from a JSON payload (file or stdin)")
    sel.add_argument("input", nargs="?", type=Path, help="JSON file; standard input when omitted")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "select":
        try:
            text = args.input.read_text(encoding="utf-8") if args.input else sys.stdin.read()
            payload = json.loads(text)
            if not isinstance(payload, dict) or "candidates" not in payload:
                raise ValueError("JSON payload must be an object with 'candidates' and 'state_eval'")
            allowed_top = {
                "candidates", "state_eval", "terminal_loss", "threshold", "epsilon",
                "complexity_weight", "repetition_penalty", "jitter_scale", "temperature",
                "seed", "state_key", "attempt",
            }
            extra = set(payload) - allowed_top
            if extra:
                raise ValueError(f"unknown payload fields: {sorted(extra)}")
            result = select_action(
                payload["candidates"],
                state_eval=payload.get("state_eval"),
                terminal_loss=payload.get("terminal_loss", False),
                threshold=payload.get("threshold", _DEFAULT_THRESHOLD),
                epsilon=payload.get("epsilon", _DEFAULT_EPSILON),
                complexity_weight=payload.get("complexity_weight", _DEFAULT_COMPLEXITY_WEIGHT),
                repetition_penalty=payload.get("repetition_penalty", _DEFAULT_REPETITION_PENALTY),
                jitter_scale=payload.get("jitter_scale", _DEFAULT_JITTER_SCALE),
                temperature=payload.get("temperature", _DEFAULT_TEMPERATURE),
                seed=payload.get("seed", 0),
                state_key=payload.get("state_key", ""),
                attempt=payload.get("attempt", 0),
            )
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            print(f"{parser.prog}: error: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False))
        return 0
    return 2  # pragma: no cover


if __name__ == "__main__":
    raise SystemExit(main())
