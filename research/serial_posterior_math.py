#!/usr/bin/env python3
"""Estimate a serial's latent ending from chapter observations.

A long serial keeps a posterior over story completions. Each chapter is a
partial observation. Always winning collapses the next-chapter entropy.
A declared goal keeps a two-level question open. A named secret keeps
``log2(W)`` bits until the contents appear. Disclosing a rule shrinks the
method ensemble. An unpaid victory sits at higher energy than a paid one.
Dramatic irony is the KL divergence between the reader's distribution and
the other characters' distribution. A declared event order is a successor
walk. Zero chapters leave the prior unchanged.

Energies in this checker are dimensionless. The Boltzmann factor is
``exp(−β E)``. Shannon entropy and KL use bits. Bayes' update is the same
canonical update with ``E = −ln prior − ln likelihood``.

SI Boltzmann weights stay in SciSeqInfSuites. Successor order stays in
``research/situation-transition``. Two-state Shannon entropy stays in
``research/uncertain-reveal``. This checker does not measure a human
reader, a sales figure, or a published chapter text.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from aoi_paths import load_ssis, parse_toon, report_checks  # noqa: E402

OBSERVED = Path(__file__).resolve().parent / "serial-posterior" / "observed.toon"  # 📜 TOON original
LOCK_CHAPTERS = 3
SECRET_W = 4
BETA = 1.0
UNPAID_COST = 2.0
HIDDEN_METHODS = 4
SSIS_SHA = "9ddc3cac887bdf247ac2d7546717577e311f215e"
SSIS_MODULES = ("canonical_ensemble_reference", "kinetic_theory_reference")

ALWAYS_WIN = ("easy_win", "easy_win", "easy_win", "easy_win")
CENTRAL = (
    "declare_goal",
    "setback",
    "costly_win",
    "setback",
    "costly_win",
    "finale_goal",
)
JUMP = (
    "declare_goal_and_secret_and_rule",
    "costly_win",
    "secret_still_hidden",
    "costly_win",
    "secret_still_hidden",
    "secret_reveal",
    "costly_win",
    "finale_goal",
)
NAROU = (
    "reader_told_strong",
    "easy_win",
    "others_unaware",
    "easy_win",
    "others_notice",
)
MACRO_ORDER = (
    "departure",
    "interdiction",
    "violation",
    "reconnaissance",
    "delivery",
    "struggle",
    "victory",
    "return",
)
PRIOR_GOAL = (0.5, 0.5)
READER_KNOWS = (0.0, 1.0)
OTHERS_OPEN = (0.5, 0.5)
OTHERS_KNOWS = (0.0, 1.0)


def _load_research(filename: str, module_name: str):
    path = Path(__file__).with_name(filename)
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"{filename} is missing")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reveal = _load_research("uncertain_reveal_math.py", "uncertain_reveal_math")
transition = _load_research("situation_transition_math.py", "situation_transition_math")
entropy_bits = reveal.entropy_bits


def load_observed(path: Path = OBSERVED) -> dict:
    payload = parse_toon(path.read_bytes())
    if not isinstance(payload, dict) or payload.get("schema") != "aoi-serial-posterior-observation/1":
        raise ValueError("observed.toon must carry schema aoi-serial-posterior-observation/1")
    source = payload.get("source")
    if not isinstance(source, dict) or source.get("url") != "https://youtube.com/shorts/Qo1vDoJbxxo":
        raise ValueError("observed source url must be the registered short")
    claims = payload.get("caption_claims")
    if not isinstance(claims, list) or len(claims) != 9:
        raise ValueError("caption_claims must list the nine registered claims")
    return payload


def _finite_nonnegative(values: tuple[float, ...], name: str) -> tuple[float, ...]:
    if not values:
        raise ValueError(f"{name} is empty")
    checked = []
    for index, value in enumerate(values):
        if type(value) is bool or type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"{name}[{index}] must be a finite number >= 0")
        checked.append(float(value))
    if math.fsum(checked) <= 0:
        raise ValueError(f"{name} must have a positive total")
    return tuple(checked)


def normalize(weights: tuple[float, ...]) -> tuple[float, ...]:
    checked = _finite_nonnegative(weights, "weights")
    total = math.fsum(checked)
    return tuple(weight / total for weight in checked)


def canonical_probabilities(energies: tuple[float, ...], beta: float) -> tuple[float, ...]:
    """Return P_i ∝ exp(−β E_i) for a dimensionless spectrum."""
    if type(beta) is bool or type(beta) not in (int, float) or not math.isfinite(beta) or beta <= 0:
        raise ValueError("beta must be a finite number > 0")
    if not energies:
        raise ValueError("energies is empty")
    checked = []
    for index, energy in enumerate(energies):
        if type(energy) is bool or type(energy) not in (int, float) or not math.isfinite(energy):
            raise ValueError(f"energies[{index}] must be a finite number")
        checked.append(float(energy))
    shift = min(checked)
    weights = tuple(math.exp(-beta * (energy - shift)) for energy in checked)
    return normalize(weights)


def two_level_probabilities(gap: float, beta: float) -> tuple[float, float]:
    if type(gap) is bool or type(gap) not in (int, float) or not math.isfinite(gap) or gap < 0:
        raise ValueError("gap must be a finite number >= 0")
    low, high = canonical_probabilities((0.0, float(gap)), beta)
    return low, high


def kl_bits(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    p = normalize(left)
    q = normalize(right)
    if len(p) != len(q):
        raise ValueError("KL arguments must have the same length")
    total = 0.0
    for left_p, right_p in zip(p, q):
        if left_p == 0:
            continue
        if right_p <= 0:
            raise ValueError("KL is undefined when the reference has a zero that the other side uses")
        total += left_p * math.log2(left_p / right_p)
    return total


def bayes_update(prior: tuple[float, ...], likelihood: tuple[float, ...]) -> tuple[float, ...]:
    p = normalize(prior)
    like = _finite_nonnegative(likelihood, "likelihood")
    if len(p) != len(like):
        raise ValueError("prior and likelihood must have the same length")
    return normalize(tuple(prior_i * like_i for prior_i, like_i in zip(p, like)))


def canonical_from_bayes(
    prior: tuple[float, ...],
    likelihood: tuple[float, ...],
    beta: float = BETA,
) -> tuple[float, ...]:
    p = normalize(prior)
    like = _finite_nonnegative(likelihood, "likelihood")
    if any(value == 0 for value in like) or any(value == 0 for value in p):
        raise ValueError("canonical Bayes map needs a strictly positive prior and likelihood")
    energies = tuple(-math.log(prior_i) - math.log(like_i) for prior_i, like_i in zip(p, like))
    return canonical_probabilities(energies, beta)


def information_gain_bits(before: tuple[float, ...], after: tuple[float, ...]) -> float:
    return entropy_bits(before) - entropy_bits(after)


def secret_entropy_bits(microstates: int, revealed: bool) -> float:
    if type(microstates) is not int or microstates < 2:
        raise ValueError("secret microstates must be an integer >= 2")
    if revealed:
        return 0.0
    return math.log2(microstates)


def method_entropy_bits(rule_disclosed: bool, methods: int = HIDDEN_METHODS) -> float:
    if type(methods) is not int or methods < 2:
        raise ValueError("hidden methods must be an integer >= 2")
    if rule_disclosed:
        return 0.0
    return math.log2(methods)


def method_surprise_bits(rule_disclosed: bool, methods: int = HIDDEN_METHODS) -> float:
    if rule_disclosed:
        return 0.0
    if type(methods) is not int or methods < 2:
        raise ValueError("hidden methods must be an integer >= 2")
    return math.log2(methods)


def cost_probabilities(beta: float = BETA, unpaid: float = UNPAID_COST) -> tuple[float, float]:
    paid, unpaid_p = canonical_probabilities((0.0, unpaid), beta)
    return paid, unpaid_p


def always_win_next_entropy(chapters_seen: int) -> float:
    if type(chapters_seen) is not int or chapters_seen < 0:
        raise ValueError("chapters_seen must be an integer >= 0")
    if chapters_seen >= LOCK_CHAPTERS:
        return 0.0
    return 1.0


def continues(latent_entropy_bits: float) -> bool:
    if type(latent_entropy_bits) is bool or type(latent_entropy_bits) not in (int, float):
        raise ValueError("latent entropy must be a finite number")
    if not math.isfinite(latent_entropy_bits) or latent_entropy_bits < 0:
        raise ValueError("latent entropy must be a finite number >= 0")
    return latent_entropy_bits > 0.0


def watch(chapters: tuple[str, ...], policy: str) -> dict:
    """Update the latent posterior after each declared chapter."""
    if policy not in {"always_win", "central", "jump", "narou", "prior_only"}:
        raise ValueError(f"unknown policy {policy!r}")
    if policy != "prior_only" and not chapters:
        raise ValueError("chapter stream is empty")
    if policy == "prior_only" and chapters:
        raise ValueError("prior_only takes no chapters")

    goal = PRIOR_GOAL
    secret_announced = False
    secret_revealed = False
    rule_disclosed = False
    reader = OTHERS_OPEN
    others = OTHERS_OPEN
    seen = 0
    history: list[dict] = []

    if policy == "prior_only":
        latent = entropy_bits(goal)
        return {
            "policy": policy,
            "chapters_seen": 0,
            "goal": goal,
            "goal_entropy_bits": entropy_bits(goal),
            "secret_entropy_bits": 0.0,
            "method_entropy_bits": method_entropy_bits(False),
            "next_entropy_bits": entropy_bits(goal),
            "latent_entropy_bits": latent,
            "continues": continues(latent),
            "reader": reader,
            "others": others,
            "irony_kl_bits": kl_bits(reader, others),
            "history": history,
        }

    for chapter in chapters:
        seen += 1
        if policy == "always_win":
            if chapter != "easy_win":
                raise ValueError("always_win chapters must be easy_win")
        elif policy == "central":
            if chapter == "declare_goal":
                goal = PRIOR_GOAL
            elif chapter == "finale_goal":
                goal = (0.0, 1.0)
            elif chapter not in {"setback", "costly_win"}:
                raise ValueError(f"unknown central chapter {chapter!r}")
        elif policy == "jump":
            if chapter == "declare_goal_and_secret_and_rule":
                goal = PRIOR_GOAL
                secret_announced = True
                rule_disclosed = True
            elif chapter == "secret_reveal":
                secret_revealed = True
            elif chapter == "finale_goal":
                goal = (0.0, 1.0)
            elif chapter not in {"costly_win", "secret_still_hidden"}:
                raise ValueError(f"unknown jump chapter {chapter!r}")
        elif policy == "narou":
            if chapter == "reader_told_strong":
                reader = READER_KNOWS
            elif chapter == "others_notice":
                others = OTHERS_KNOWS
            elif chapter not in {"easy_win", "others_unaware"}:
                raise ValueError(f"unknown narou chapter {chapter!r}")

        secret_h = secret_entropy_bits(SECRET_W, secret_revealed) if secret_announced else 0.0
        method_h = method_entropy_bits(rule_disclosed)
        goal_h = entropy_bits(goal)
        if policy == "always_win":
            next_h = always_win_next_entropy(seen)
            latent = next_h
        elif policy == "narou":
            next_h = kl_bits(reader, others)
            latent = next_h
        else:
            next_h = goal_h
            latent = goal_h + secret_h
        history.append({
            "chapter": chapter,
            "goal_entropy_bits": goal_h,
            "secret_entropy_bits": secret_h,
            "method_entropy_bits": method_h,
            "next_entropy_bits": next_h,
            "latent_entropy_bits": latent,
            "continues": continues(latent),
            "irony_kl_bits": kl_bits(reader, others),
        })

    last = history[-1]
    return {
        "policy": policy,
        "chapters_seen": seen,
        "goal": goal,
        "goal_entropy_bits": last["goal_entropy_bits"],
        "secret_entropy_bits": last["secret_entropy_bits"],
        "method_entropy_bits": last["method_entropy_bits"],
        "next_entropy_bits": last["next_entropy_bits"],
        "latent_entropy_bits": last["latent_entropy_bits"],
        "continues": last["continues"],
        "reader": reader,
        "others": others,
        "irony_kl_bits": last["irony_kl_bits"],
        "history": history,
    }


def identity_error(left: float, right: float) -> float:
    delta = abs(left - right)
    scale = max(abs(left), abs(right))
    if scale == 0:
        return 0.0
    return delta / scale if delta >= 1e-12 else 0.0


def unit_row() -> dict:
    load_observed()
    always = watch(ALWAYS_WIN, "always_win")
    after_two = always["history"][1]
    after_three = always["history"][2]
    always_win_error = 0.0
    if not (
        after_two["next_entropy_bits"] == 1.0
        and after_two["continues"]
        and after_three["next_entropy_bits"] == 0.0
        and not after_three["continues"]
        and always["chapters_seen"] == 4
        and not always["continues"]
    ):
        always_win_error = 1.0

    central = watch(CENTRAL, "central")
    jump = watch(JUMP, "jump")
    central_after_three = central["history"][2]
    jump_after_three = jump["history"][2]
    central_error = 0.0
    if not (
        central_after_three["goal_entropy_bits"] == 1.0
        and central_after_three["continues"]
        and central["goal_entropy_bits"] == 0.0
        and not central["continues"]
        and jump_after_three["goal_entropy_bits"] == 1.0
        and jump_after_three["continues"]
        and jump["goal_entropy_bits"] == 0.0
    ):
        central_error = 1.0

    hidden = jump["history"][0]
    before_reveal = jump["history"][4]
    revealed = jump["history"][5]
    secret_error = 0.0
    if not (
        hidden["secret_entropy_bits"] == 2.0
        and before_reveal["secret_entropy_bits"] == 2.0
        and revealed["secret_entropy_bits"] == 0.0
        and secret_entropy_bits(SECRET_W, False) == math.log2(SECRET_W)
        and revealed["continues"]
    ):
        secret_error = 1.0

    hidden_h = method_entropy_bits(False)
    shown_h = method_entropy_bits(True)
    hidden_s = method_surprise_bits(False)
    shown_s = method_surprise_bits(True)
    rule_error = 0.0
    if not (
        shown_h < hidden_h
        and shown_s < hidden_s
        and hidden_h == 2.0
        and shown_h == 0.0
        and jump["history"][0]["method_entropy_bits"] == 0.0
    ):
        rule_error = 1.0

    paid_p, unpaid_p = cost_probabilities()
    cost_error = identity_error(paid_p + unpaid_p, 1.0)
    if not (UNPAID_COST > 0.0 and paid_p > unpaid_p):
        cost_error = 1.0

    narou = watch(NAROU, "narou")
    before_notice = narou["history"][2]
    after_notice = narou["history"][4]
    irony_error = 0.0
    if not (
        before_notice["irony_kl_bits"] > 0.0
        and identity_error(before_notice["irony_kl_bits"], 1.0) == 0.0
        and after_notice["irony_kl_bits"] == 0.0
        and before_notice["continues"]
        and not after_notice["continues"]
    ):
        irony_error = 1.0

    walked = transition.walk(MACRO_ORDER)
    skipped = transition.is_successor(MACRO_ORDER, MACRO_ORDER[0], MACRO_ORDER[2])
    macro_error = 0.0
    if walked != MACRO_ORDER or skipped:
        macro_error = 1.0
    if not transition.is_successor(MACRO_ORDER, MACRO_ORDER[0], MACRO_ORDER[1]):
        macro_error = 1.0

    prior = watch((), "prior_only")
    prior_error = 0.0
    if not (
        prior["chapters_seen"] == 0
        and prior["goal"] == PRIOR_GOAL
        and prior["goal_entropy_bits"] == 1.0
        and prior["continues"]
    ):
        prior_error = 1.0

    equal = two_level_probabilities(0.0, BETA)
    opened = two_level_probabilities(1.0, BETA)
    canonical_error = max(
        identity_error(math.fsum(equal), 1.0),
        identity_error(equal[0], 0.5),
        identity_error(equal[1], 0.5),
        identity_error(math.fsum(opened), 1.0),
        0.0 if opened[0] > opened[1] else 1.0,
        identity_error(opened[0], 1.0 / (1.0 + math.exp(-BETA * 1.0))),
        identity_error(opened[1], math.exp(-BETA * 1.0) / (1.0 + math.exp(-BETA * 1.0))),
    )

    rejected = []
    for bad in (
        lambda: secret_entropy_bits(1, False),
        lambda: canonical_probabilities((0.0, 1.0), 0.0),
        lambda: watch(ALWAYS_WIN, "elsewhere"),
        lambda: watch((), "always_win"),
        lambda: watch(("easy_win",), "prior_only"),
        lambda: two_level_probabilities(-1.0, BETA),
    ):
        try:
            bad()
        except ValueError:
            rejected.append(True)
        else:
            rejected.append(False)
    reject_error = 0.0 if all(rejected) else 1.0

    prior_mass = (0.5, 0.5)
    likelihood = (0.8, 0.2)
    bayes = bayes_update(prior_mass, likelihood)
    mapped = canonical_from_bayes(prior_mass, likelihood, BETA)
    bayes_error = max(identity_error(bayes[0], mapped[0]), identity_error(bayes[1], mapped[1]))

    revealed_goal = (0.0, 1.0)
    gain_error = max(
        identity_error(information_gain_bits(PRIOR_GOAL, revealed_goal), 1.0),
        identity_error(information_gain_bits(revealed_goal, revealed_goal), 0.0),
    )

    return {
        "always_win_error": always_win_error,
        "central_error": central_error,
        "secret_error": secret_error,
        "rule_error": rule_error,
        "cost_error": cost_error,
        "irony_error": irony_error,
        "macro_error": macro_error,
        "prior_error": prior_error,
        "canonical_error": canonical_error,
        "reject_error": reject_error,
        "bayes_error": bayes_error,
        "gain_error": gain_error,
    }


CHECKS = (
    ("P1", "always_win_error", 1e-12),
    ("P2", "central_error", 1e-12),
    ("P3", "secret_error", 1e-12),
    ("P4", "rule_error", 1e-12),
    ("P5", "cost_error", 1e-12),
    ("P6", "irony_error", 1e-12),
    ("P7", "macro_error", 1e-12),
    ("P8", "prior_error", 1e-12),
    ("P9", "canonical_error", 1e-12),
    ("P10", "reject_error", 1e-12),
    ("P11", "bayes_error", 1e-12),
    ("P12", "gain_error", 1e-12),
)
SSIS_CHECKS = (("PX1", "ssis_ensemble_error", 1e-12),)


def ssis_crosscheck_row(modules: dict) -> dict:
    canonical = modules["canonical_ensemble_reference"]
    kinetic = modules["kinetic_theory_reference"]
    k_b = float(kinetic.K_BOLTZMANN)
    temperature = 1.0 / (k_b * BETA)
    local = two_level_probabilities(1.0, BETA)
    remote = canonical.canonical_probabilities((0.0, 1.0), temperature)
    equal_remote = canonical.canonical_probabilities((0.0, 0.0), temperature)
    error = max(
        identity_error(float(remote[0]), local[0]),
        identity_error(float(remote[1]), local[1]),
        identity_error(float(equal_remote[0]), 0.5),
        identity_error(float(equal_remote[1]), 0.5),
        identity_error(math.fsum(float(value) for value in remote), 1.0),
    )
    return {"ssis_ensemble_error": error}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with canonical_ensemble_reference "
            f"(optional; recorded SHA {SSIS_SHA[:8]})"
        ),
    )
    args = parser.parse_args(argv)
    row = unit_row()
    checks: list[tuple[str, str, float]] = list(CHECKS)

    if args.ssis is not None:
        modules, reason = load_ssis(args.ssis, *SSIS_MODULES, label="canonical ensemble")
        if reason:
            print(f"skip/partial SSIS: {reason}")
        elif modules is not None:
            cross = ssis_crosscheck_row(modules)
            row.update(cross)
            matched = 0
            for item in SSIS_CHECKS:
                if item[1] in cross:
                    checks.append(item)
                    matched += 1
            if matched == 0:
                print("skip/partial SSIS: canonical ensemble has no comparable names")

    return report_checks(row, checks, check=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
