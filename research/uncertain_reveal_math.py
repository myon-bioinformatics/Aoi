#!/usr/bin/env python3
"""Uncertain reveal: repeated judgment while the end is unknown (stdlib).

A watcher sees tokens one at a time. A finished-looking phrase or color is
only a candidate answer while another token may still arrive. The unknown
policy judges and re-infers after every token. The announced policy is told
the token count, so it only checks the remaining count until the last token.

Give-up stops after N contradicted candidates. N is an argument, not a
property of this cake. ETA release switches to the announced schedule after
the first contradiction.

A joule budget, divided by the joules of one work unit, is how many
judgments and inferences still fit. The check uses 1 joule per work unit so
the count stays deterministic. --measure prices one work unit from the same
burn and NagoyAction's estimate.

Work units are a deterministic cost. --measure spends real CPU in proportion
to those units and prices the CPU seconds with NagoyAction's
ci_energy_estimate. That joule figure is an estimate. This host has no
readable package energy counter, so measured_joules stays null.

The numbers are the cost of this model. They are not a measurement of a
human brain.
"""

from __future__ import annotations

import argparse
import json
import math
import resource
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBSERVED = Path(__file__).resolve().parent / "uncertain-reveal" / "observed.toon"  # 📜 TOON original
RUNNER_LABEL = "ubuntu-24.04"
GIVE_UP_N = 3
CHECK_JOULES_PER_WORK_UNIT = 1.0
CHECK_UNIT_STEPS = 64
MEASURE_UNIT_STEPS = 250_000

# A token is a candidate answer only while the stream might still continue.
CANDIDATE = {
    "IT'S A BOY": "boy",
    "BLUE": "boy",
    "PINK": "girl",
    "IT'S A GIRL": "girl",
}


def load_tokens(path: Path = OBSERVED) -> tuple[str, ...]:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from aoi_paths import parse_toon

    payload = parse_toon(path.read_bytes())
    tokens = payload.get("tokens")
    if not isinstance(tokens, list) or not tokens or not all(isinstance(item, str) and item for item in tokens):
        raise ValueError("observed tokens must be a non-empty list of strings")
    return tuple(tokens)


def entropy_bits(probabilities: tuple[float, ...]) -> float:
    total = sum(probabilities)
    if total <= 0 or any(p < 0 or not math.isfinite(p) for p in probabilities):
        raise ValueError("entropy needs a finite nonnegative distribution")
    bits = 0.0
    for probability in probabilities:
        if probability == 0:
            continue
        share = probability / total
        bits -= share * math.log2(share)
    return bits


def _candidate(prefix: tuple[str, ...]) -> str | None:
    if not prefix:
        return None
    return CANDIDATE.get(prefix[-1])


def watch(tokens: tuple[str, ...], policy: str, *, give_up_n: int = GIVE_UP_N) -> dict:
    """Run one policy. policy is unknown, announced, give_up, or eta."""
    if policy not in {"unknown", "announced", "give_up", "eta"}:
        raise ValueError(f"unknown policy {policy!r}")
    if type(give_up_n) is not int or give_up_n < 1:
        raise ValueError("give_up_n must be an integer >= 1")
    if not tokens:
        raise ValueError("token stream is empty")

    n = len(tokens)
    prefix: list[str] = []
    judgments = 0
    inferences = 0
    work = 0
    mismatches = 0
    pending: str | None = None
    announced_from: int | None = 0 if policy == "announced" else None
    stopped_at: int | None = None
    answer: str | None = None
    entropy_trace: list[float] = []
    steps: list[dict] = []
    open_bits = entropy_bits((0.5, 0.5))

    for index, token in enumerate(tokens):
        prefix.append(token)
        depth = len(prefix)
        last = index == n - 1
        use_announced = announced_from is not None and index >= announced_from

        if use_announced and not last:
            judgments += 1
            work += 1
            steps.append({"judgment_work": 1, "inference_work": 0, "inferences": 0})
            entropy_trace.append(open_bits)
            pending = None
            continue

        # Unknown end, or the announced last token: judge the prefix and infer.
        judgments += 1
        inferences += 1
        if use_announced and last:
            judgment_work, inference_work = depth, 2
        else:
            judgment_work, inference_work = depth, 2 * depth
        work += judgment_work + inference_work
        steps.append({
            "judgment_work": judgment_work,
            "inference_work": inference_work,
            "inferences": 1,
        })

        candidate = _candidate(tuple(prefix))
        if pending is not None and candidate != pending:
            mismatches += 1
            if policy == "eta" and announced_from is None:
                announced_from = index + 1
            if policy == "give_up" and mismatches >= give_up_n:
                stopped_at = index
                entropy_trace.append(open_bits)
                break
        if candidate is None:
            pending = None
            entropy_trace.append(open_bits)
        elif last or use_announced:
            pending = None
            answer = candidate
            entropy_trace.append(0.0)
        else:
            # Provisional collapse: the phrase looks finished, the end is not known.
            pending = candidate
            entropy_trace.append(0.0)

    if stopped_at is None and answer is None and prefix:
        # Stream ended without a candidate on the last token.
        answer = None

    resolved = stopped_at is None and answer == "girl" and tokens[-1] == "IT'S A GIRL"
    return {
        "policy": policy,
        "tokens_seen": len(prefix),
        "judgments": judgments,
        "inferences": inferences,
        "work_units": work,
        "mismatches": mismatches,
        "stopped_at": stopped_at,
        "answer": answer,
        "resolved": resolved,
        "entropy_after_or": _entropy_after(tokens, entropy_trace, "OR"),
        "entropy_final": entropy_trace[-1] if entropy_trace else None,
        "entropy_trace": entropy_trace,
        "give_up_n": give_up_n if policy == "give_up" else None,
        "steps": steps,
    }


def capacity(
    tokens: tuple[str, ...],
    policy: str,
    *,
    joule_budget: float,
    joules_per_work_unit: float,
    give_up_n: int = GIVE_UP_N,
) -> dict:
    """Count judgments and inferences whose work still fits in joule_budget.

    A step is taken only when its whole judgment-plus-inference cost fits.
    joules_per_work_unit converts the deterministic work units into joules.
    """
    if type(joule_budget) not in (int, float) or not math.isfinite(joule_budget) or joule_budget < 0:
        raise ValueError("joule_budget must be a finite number >= 0")
    if (
        type(joules_per_work_unit) not in (int, float)
        or not math.isfinite(joules_per_work_unit)
        or joules_per_work_unit <= 0
    ):
        raise ValueError("joules_per_work_unit must be a finite number > 0")

    result = watch(tokens, policy, give_up_n=give_up_n)
    spent = 0.0
    judgments = 0
    inferences = 0
    judgment_work = 0
    inference_work = 0
    for step in result["steps"]:
        step_work = step["judgment_work"] + step["inference_work"]
        step_joules = step_work * joules_per_work_unit
        if spent + step_joules > joule_budget:
            break
        spent += step_joules
        judgments += 1
        inferences += step["inferences"]
        judgment_work += step["judgment_work"]
        inference_work += step["inference_work"]
    return {
        "policy": policy,
        "joule_budget": float(joule_budget),
        "joules_per_work_unit": float(joules_per_work_unit),
        "judgments": judgments,
        "inferences": inferences,
        "judgment_work": judgment_work,
        "inference_work": inference_work,
        "joules_spent": spent,
        "full_judgments": result["judgments"],
        "full_inferences": result["inferences"],
        "exhausted": judgments < result["judgments"],
    }


def give_up_table(tokens: tuple[str, ...], limit: int | None = None) -> list[dict]:
    """Outcome of give-up for each N from 1 through the stream's mismatch count plus one."""
    mismatches = watch(tokens, "unknown")["mismatches"]
    last = mismatches + 1 if limit is None else limit
    if type(last) is not int or last < 1:
        raise ValueError("give-up table limit must be an integer >= 1")
    rows = []
    for give_up_n in range(1, last + 1):
        result = watch(tokens, "give_up", give_up_n=give_up_n)
        rows.append({
            "give_up_n": give_up_n,
            "tokens_seen": result["tokens_seen"],
            "mismatches": result["mismatches"],
            "resolved": result["resolved"],
            "answer": result["answer"],
        })
    return rows


def _entropy_after(tokens: tuple[str, ...], trace: list[float], token: str) -> float | None:
    if token not in tokens:
        return None
    index = tokens.index(token)
    if index >= len(trace):
        return None
    return trace[index]


def burn(units: int, unit_steps: int) -> int:
    if units < 0 or unit_steps < 0:
        raise ValueError("burn sizes must be nonnegative")
    acc = 1
    for _ in range(units * unit_steps):
        acc = (acc * 1_103_515_245 + 12_345) & 0xFFFFFFFF
    return acc


def cpu_seconds() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return usage.ru_utime + usage.ru_stime


def energy_estimate(cpu_s: float) -> dict:
    nagoya = str(ROOT / "nagoyaction")
    if nagoya not in sys.path:
        sys.path.insert(0, nagoya)
    from nagoyaction import CI_ENERGY_WATTS_PER_VCPU, ci_energy_estimate

    estimate = ci_energy_estimate(RUNNER_LABEL, cpu_seconds=cpu_s)
    estimate["watts_per_vcpu"] = CI_ENERGY_WATTS_PER_VCPU
    estimate["measured_joules"] = read_measured_joules()
    estimate["runner_label_note"] = (
        "ubuntu-24.04 selects the existing coefficient table; "
        "this process is not claimed to be that GitHub runner"
    )
    return estimate


def read_measured_joules() -> float | None:
    """Return package joules only when a counter is readable. Otherwise None."""
    root = Path("/sys/class/powercap")
    if not root.is_dir():
        return None
    readings = []
    for energy in sorted(root.glob("intel-rapl:*/energy_uj")):
        try:
            readings.append(int(energy.read_text(encoding="utf-8").strip()))
        except (OSError, ValueError):
            return None
    if not readings:
        return None
    return sum(readings) / 1_000_000


def measure(tokens: tuple[str, ...], unit_steps: int) -> dict:
    rows = []
    for policy in ("announced", "unknown", "eta", "give_up"):
        result = watch(tokens, policy)
        before = cpu_seconds()
        started = time.perf_counter()
        burn(result["work_units"], unit_steps)
        wall = time.perf_counter() - started
        cpu = cpu_seconds() - before
        priced = energy_estimate(cpu)
        rows.append({
            "policy": policy,
            "work_units": result["work_units"],
            "judgments": result["judgments"],
            "inferences": result["inferences"],
            "mismatches": result["mismatches"],
            "resolved": result["resolved"],
            "cpu_seconds": cpu,
            "wall_seconds": wall,
            "estimated_joules": priced["estimated_joules"],
            "energy_time_basis": priced["energy_time_basis"],
            "measured_joules": priced["measured_joules"],
            "watts_per_vcpu": priced["watts_per_vcpu"],
        })
    return {
        "unit_steps": unit_steps,
        "runner_label": RUNNER_LABEL,
        "rows": rows,
    }


def check_rows(tokens: tuple[str, ...]) -> list[tuple[str, bool, str]]:
    unknown = watch(tokens, "unknown")
    announced = watch(tokens, "announced")
    give_up = watch(tokens, "give_up", give_up_n=GIVE_UP_N)
    eta = watch(tokens, "eta")
    boy_at = tokens.index("IT'S A BOY")
    or_at = tokens.index("OR")

    # ETA remaining cost: tokens after OR, unknown schedule vs announced schedule.
    suffix = tokens[or_at + 1 :]
    suffix_unknown = watch(suffix, "unknown")
    suffix_announced = watch(suffix, "announced")

    sample_cpu = 0.25
    priced = energy_estimate(sample_cpu)
    identity = priced["estimated_joules"] == sample_cpu * priced["watts_per_vcpu"]

    rejected = []
    for bad in (
        lambda: watch((), "unknown"),
        lambda: watch(tokens, "nope"),
        lambda: watch(tokens, "give_up", give_up_n=0),
        lambda: capacity(tokens, "unknown", joule_budget=-1, joules_per_work_unit=1),
        lambda: capacity(tokens, "unknown", joule_budget=1, joules_per_work_unit=0),
    ):
        try:
            bad()
        except ValueError:
            rejected.append(True)
        else:
            rejected.append(False)

    tiny = measure(tokens, CHECK_UNIT_STEPS)
    by_policy = {row["policy"]: row for row in tiny["rows"]}

    rows = [
        ("U1", tokens[boy_at] == "IT'S A BOY" and tokens[or_at] == "OR" and tokens[-1] == "IT'S A GIRL"
         and unknown["resolved"] and announced["resolved"],
         "stream has BOY, then OR, and ends on GIRL; unknown and announced both resolve"),
        ("U2", unknown["judgments"] == len(tokens) and announced["judgments"] == len(tokens)
         and unknown["inferences"] == len(tokens) and announced["inferences"] == 1,
         "unknown infers on every token; announced infers once"),
        ("U3", unknown["work_units"] > announced["work_units"],
         "unknown work units exceed announced work units"),
        ("U4", give_up["mismatches"] >= GIVE_UP_N and give_up["stopped_at"] is not None
         and give_up["answer"] is None and not give_up["resolved"]
         and give_up["tokens_seen"] < len(tokens),
         "give-up after N=3 contradictions stops before GIRL"),
        ("U5", eta["mismatches"] >= 1 and suffix_unknown["work_units"] > suffix_announced["work_units"]
         and eta["resolved"],
         "after the first contradiction, knowing the rest costs less than continued uncertainty"),
        ("U6", unknown["entropy_after_or"] == 1.0 and unknown["entropy_final"] == 0.0
         and entropy_bits((0.5, 0.5)) == 1.0 and entropy_bits((1.0, 0.0)) == 0.0,
         "entropy is 1 bit while boy and girl stay open, and 0 when the end resolves girl"),
        ("U7", identity and priced["energy_time_basis"] == "cpu"
         and (priced["measured_joules"] is None or priced["measured_joules"] >= 0)
         and by_policy["unknown"]["work_units"] == unknown["work_units"],
         "joule estimate equals cpu seconds times the NagoyAction watt coefficient; a missing counter stays null"),
        ("U8", all(rejected),
         "empty stream, unknown policy, give-up N=0, and a nonpositive joule rate are rejected"),
        ("U9", _give_up_is_generic(tokens),
         "give-up N is generic: N at most the mismatch count misses GIRL, and N above it resolves"),
        ("U10", _capacity_follows_budget(tokens, announced, unknown),
         "at 1 joule per work unit, the announced budget buys fewer unknown inferences than the full unknown budget"),
    ]
    return rows


def _give_up_is_generic(tokens: tuple[str, ...]) -> bool:
    mismatches = watch(tokens, "unknown")["mismatches"]
    if mismatches < 1:
        return False
    rows = give_up_table(tokens)
    early = rows[:mismatches]
    later = rows[mismatches:]
    seen = [row["tokens_seen"] for row in rows]
    return (
        all(not row["resolved"] and row["answer"] is None for row in early)
        and all(row["resolved"] and row["answer"] == "girl" for row in later)
        and seen == sorted(seen)
        and rows[0]["tokens_seen"] < rows[-1]["tokens_seen"]
    )


def _capacity_follows_budget(tokens: tuple[str, ...], announced: dict, unknown: dict) -> bool:
    rate = CHECK_JOULES_PER_WORK_UNIT
    tight = capacity(
        tokens, "unknown",
        joule_budget=announced["work_units"] * rate,
        joules_per_work_unit=rate,
    )
    full = capacity(
        tokens, "unknown",
        joule_budget=unknown["work_units"] * rate,
        joules_per_work_unit=rate,
    )
    zero = capacity(tokens, "unknown", joule_budget=0, joules_per_work_unit=rate)
    return (
        tight["inferences"] < unknown["inferences"]
        and tight["judgments"] < unknown["judgments"]
        and full["inferences"] == unknown["inferences"]
        and full["judgments"] == unknown["judgments"]
        and full["joules_spent"] == unknown["work_units"] * rate
        and zero["judgments"] == 0
        and zero["inferences"] == 0
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--measure", action="store_true", help="burn CPU in proportion to work units and print estimated joules")
    parser.add_argument("--unit-steps", type=int, default=None, help="inner steps per work unit for --measure")
    parser.add_argument("--give-up-n", type=int, default=GIVE_UP_N, help="stop after this many contradicted candidates")
    parser.add_argument("--joules", type=float, default=None, help="joule budget for the judgment and inference count")
    parser.add_argument(
        "--joules-per-work-unit",
        type=float,
        default=None,
        help="joules charged for one work unit; --check uses 1 when this is omitted",
    )
    args = parser.parse_args(argv)

    tokens = load_tokens()
    rate = CHECK_JOULES_PER_WORK_UNIT if args.joules_per_work_unit is None else args.joules_per_work_unit
    if args.measure:
        steps = MEASURE_UNIT_STEPS if args.unit_steps is None else args.unit_steps
        if steps < 1:
            raise SystemExit("unit steps must be >= 1")
        report = measure(tokens, steps)
        if args.joules_per_work_unit is None:
            unknown_row = next(row for row in report["rows"] if row["policy"] == "unknown")
            if unknown_row["work_units"] and unknown_row["cpu_seconds"] > 0:
                rate = unknown_row["estimated_joules"] / unknown_row["work_units"]
        budget = args.joules
        if budget is None:
            announced_row = next(row for row in report["rows"] if row["policy"] == "announced")
            budget = announced_row["estimated_joules"]
        report["joules_per_work_unit"] = rate
        report["joule_budget"] = budget
        report["capacity"] = [
            capacity(tokens, policy, joule_budget=budget, joules_per_work_unit=rate, give_up_n=args.give_up_n)
            for policy in ("announced", "unknown", "eta", "give_up")
        ]
        report["give_up"] = give_up_table(tokens)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if not args.check and args.joules is None:
            return 0

    if args.joules is not None and not args.measure:
        budget = args.joules
        print(json.dumps({
            "joule_budget": budget,
            "joules_per_work_unit": rate,
            "give_up_n": args.give_up_n,
            "capacity": [
                capacity(tokens, policy, joule_budget=budget, joules_per_work_unit=rate, give_up_n=args.give_up_n)
                for policy in ("announced", "unknown", "eta", "give_up")
            ],
            "give_up": give_up_table(tokens),
        }, ensure_ascii=False, indent=2))
        if not args.check:
            return 0

    if args.check or (not args.measure and args.joules is None):
        failed = []
        for pid, ok, detail in check_rows(tokens):
            print(f"{'OK' if ok else 'FAIL'} {pid} {detail}")
            if not ok:
                failed.append(pid)
        unknown = watch(tokens, "unknown")
        announced = watch(tokens, "announced")
        give_up = watch(tokens, "give_up", give_up_n=args.give_up_n)
        budget = announced["work_units"] * CHECK_JOULES_PER_WORK_UNIT if args.joules is None else args.joules
        fitted = capacity(
            tokens, "unknown",
            joule_budget=budget,
            joules_per_work_unit=CHECK_JOULES_PER_WORK_UNIT if args.joules_per_work_unit is None else rate,
            give_up_n=args.give_up_n,
        )
        print(
            f"tokens={len(tokens)} unknown_work={unknown['work_units']} "
            f"announced_work={announced['work_units']} give_up_n={args.give_up_n} "
            f"give_up_seen={give_up['tokens_seen']} mismatches_unknown={unknown['mismatches']} "
            f"joule_budget={budget:g} unknown_judgments_within={fitted['judgments']} "
            f"unknown_inferences_within={fitted['inferences']}"
        )
        for row in give_up_table(tokens):
            print(
                f"give_up_n={row['give_up_n']} seen={row['tokens_seen']} "
                f"mismatches={row['mismatches']} resolved={row['resolved']}"
            )
        if args.check and failed:
            print("failed:", ", ".join(failed), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
