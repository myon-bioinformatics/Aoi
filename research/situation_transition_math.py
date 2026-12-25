#!/usr/bin/env python3
"""Judge the generic identities behind ordered situation transitions.

A situation that must pass through named states has a mathematics that does
not belong to any one device: the next state is the declared successor, a
skip is not that successor, hop delays add, and a later arrival cannot
precede an earlier one. Medium delay ``L / v`` with ``v = c / n`` is the
identity ``n L / c``. Payload time ``bytes / rate`` doubles when the payload
doubles. UTF-8 round-trips text. A reversible model seal restores the bytes
and is not LINE Letter Sealing. Balance minus fare restores the printed
remainder.

The optical closed form ``c = 1 / sqrt(μ₀ ε₀)`` stays in SciSeqInfSuites.
Discrete walks of the three shorts stay in FluidFullSpeedSimulation.
This checker does not animate and does not implement a cipher.
"""

from __future__ import annotations

import argparse
import sys

# Declared orders taken from the published short transcripts. Not a device trace.
BOOT_ORDER = (
    "off",
    "power_signal",
    "rails_powered",
    "voltage_stable",
    "cpu_started",
    "firmware",
    "memory_ready",
    "logo",
    "ssd_to_memory",
    "os_handoff",
    "signed_in",
    "desktop",
)
LINE_ORDER = (
    "typed",
    "encoded",
    "sealed",
    "wifi_router",
    "optical_edge",
    "fiber",
    "routed",
    "line_server",
    "friend_wifi",
    "opened",
    "shown",
)
CARD_ORDER = (
    "away",
    "powered",
    "replied",
    "entry_written",
    "exit_tapped",
    "settled",
)

# Model numbers for the identities. The shorts print no fiber length or index.
MODEL_C_MPS = 299792458.0
MODEL_INDEX = 1.468
MODEL_LENGTH_M = 8000.0
MODEL_BYTES = 12
MODEL_RATE_BPS = 1000.0
MODEL_KEY = b"model-seal"
MESSAGE = "おはよう"
PRINTED_BALANCE = 1000
PRINTED_FARE = 220
PRINTED_REMAINING = 780


def successor(order: tuple[str, ...], state: str) -> str:
    """Return the next declared state. The last state has no successor."""
    index = order.index(state)
    if index + 1 >= len(order):
        raise ValueError(f"{state} is the last declared state")
    return order[index + 1]


def is_successor(order: tuple[str, ...], current: str, proposed: str) -> bool:
    try:
        return successor(order, current) == proposed
    except (ValueError, IndexError):
        return False


def walk(order: tuple[str, ...]) -> tuple[str, ...]:
    """Return the unique walk that takes every declared successor."""
    state = order[0]
    seen = [state]
    while state != order[-1]:
        state = successor(order, state)
        seen.append(state)
    return tuple(seen)


def cumulative_arrivals(delays: tuple[float, ...]) -> tuple[float, ...]:
    """Arrival time after each hop is the sum of the delays so far."""
    total = 0.0
    arrivals = []
    for delay in delays:
        if delay < 0.0:
            raise ValueError("delay must be nonnegative")
        total += delay
        arrivals.append(total)
    return tuple(arrivals)


def medium_speed(c_mps: float, refractive_index: float) -> float:
    return c_mps / refractive_index


def medium_delay(length_m: float, c_mps: float, refractive_index: float) -> float:
    return length_m / medium_speed(c_mps, refractive_index)


def optical_path_delay(length_m: float, c_mps: float, refractive_index: float) -> float:
    return refractive_index * length_m / c_mps


def transfer_time(nbytes: float, rate: float) -> float:
    return nbytes / rate


def step_progress(step: int, last_step: int) -> float:
    """Dimensionless progress ``step / last_step``. The axis is the step count."""
    if not isinstance(step, int) or not isinstance(last_step, int) or isinstance(step, bool) or isinstance(last_step, bool):
        raise ValueError("step and last_step must be integers")
    if last_step <= 0 or step < 0 or step > last_step:
        raise ValueError("step must lie on 0..last_step")
    return step / last_step


def inverse_duration(duration: float) -> float:
    """Return ``1 / t`` for a positive duration. A zero duration has no rate."""
    if duration <= 0.0:
        raise ValueError("duration must be positive for 1/t")
    return 1.0 / duration


def model_seal(payload: bytes, key: bytes = MODEL_KEY) -> bytes:
    """Reversible model seal. This is not Letter Sealing and not a cipher product."""
    if not key:
        raise ValueError("model key must be nonempty")
    return bytes(byte ^ key[index % len(key)] for index, byte in enumerate(payload))


def unit_row() -> dict[str, float]:
    # T1: each declared order is exactly the successor walk.
    order_error = 0.0
    for order in (BOOT_ORDER, LINE_ORDER, CARD_ORDER):
        if walk(order) != order:
            order_error = 1.0

    # T2: a skip is not the successor. Desktop does not follow the logo.
    skip_error = 0.0
    if is_successor(BOOT_ORDER, "logo", "desktop"):
        skip_error = 1.0
    if not is_successor(BOOT_ORDER, "logo", "ssd_to_memory"):
        skip_error = 1.0
    if is_successor(CARD_ORDER, "powered", "settled"):
        skip_error = 1.0

    # T3: cumulative arrival is the partial sum, and it does not go backwards.
    delays = (0.0, 0.001, 0.002, 0.00004, 0.005)
    arrivals = cumulative_arrivals(delays)
    sum_error = abs(arrivals[-1] - sum(delays))
    for earlier, later in zip(arrivals, arrivals[1:]):
        if later < earlier:
            sum_error = 1.0

    # T4: L / (c / n) equals n L / c.
    via_speed = medium_delay(MODEL_LENGTH_M, MODEL_C_MPS, MODEL_INDEX)
    via_path = optical_path_delay(MODEL_LENGTH_M, MODEL_C_MPS, MODEL_INDEX)
    delay_error = abs(via_speed - via_path)

    # T5: doubling the payload doubles the transfer time at a fixed rate.
    once = transfer_time(MODEL_BYTES, MODEL_RATE_BPS)
    twice = transfer_time(2 * MODEL_BYTES, MODEL_RATE_BPS)
    rate_error = abs(twice - 2.0 * once)

    # T6: UTF-8 restores the short's message.
    encoded = MESSAGE.encode("utf-8")
    text_error = 0.0 if encoded.decode("utf-8") == MESSAGE and len(encoded) == MODEL_BYTES else 1.0

    # T7: the model seal hides the bytes and the inverse restores them.
    sealed = model_seal(encoded)
    opened = model_seal(sealed)
    seal_error = 0.0
    if opened != encoded or sealed == encoded:
        seal_error = 1.0

    # T8: the printed fare arithmetic is conserved.
    remaining = PRINTED_BALANCE - PRINTED_FARE
    fare_error = abs(remaining - PRINTED_REMAINING) + abs(remaining + PRINTED_FARE - PRINTED_BALANCE)

    # T9: with no printed timeline, the step index is the dimensionless axis.
    step_error = 0.0
    for order in (BOOT_ORDER, LINE_ORDER, CARD_ORDER):
        last = len(order) - 1
        progress = [step_progress(step, last) for step in range(last + 1)]
        if progress[0] != 0.0 or progress[-1] != 1.0:
            step_error = 1.0
        if any(later <= earlier for earlier, later in zip(progress, progress[1:])):
            step_error = 1.0
        if walk(order)[3] != order[3] or step_progress(3, last) != 3 / last:
            step_error = 1.0

    # T10: a positive duration has rate 1/t, and doubling t halves the rate.
    duration = transfer_time(MODEL_BYTES, MODEL_RATE_BPS)
    rate = inverse_duration(duration)
    inverse_error = abs(rate * duration - 1.0) + abs(inverse_duration(2.0 * duration) - 0.5 * rate)
    try:
        inverse_duration(0.0)
    except ValueError:
        pass
    else:
        inverse_error = 1.0

    return {
        "order_error": order_error,
        "skip_error": skip_error,
        "sum_error": sum_error,
        "delay_error": delay_error,
        "rate_error": rate_error,
        "text_error": text_error,
        "seal_error": seal_error,
        "fare_error": float(fare_error),
        "step_error": step_error,
        "inverse_error": inverse_error,
    }


CHECKS = (
    ("T1", "order_error", 1e-12),
    ("T2", "skip_error", 1e-12),
    ("T3", "sum_error", 1e-12),
    ("T4", "delay_error", 1e-12),
    ("T5", "rate_error", 1e-12),
    ("T6", "text_error", 1e-12),
    ("T7", "seal_error", 1e-12),
    ("T8", "fare_error", 1e-12),
    ("T9", "step_error", 1e-12),
    ("T10", "inverse_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, col, limit in CHECKS:
        value = row[col]
        ok = value < limit
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {col}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
