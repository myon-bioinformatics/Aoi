"""Small, explicit Aoi integration cases for math and physical replay.

Only adapter/observation logic lives here. The expression evaluator, SVD and
reconstruction, Ising thermodynamic-limit reference, and Metropolis decision
are owned by their existing providers. No new solver or display engine.
"""
from __future__ import annotations

import itertools
import math

from funclib.expressions import evaluate_expression
from pythlib.matrix_factors import matrix_approximation, matrix_approximation_view
from ssislib.ising_chain_reference import (
    ising_chain_energy_per_spin, ising_chain_free_energy_per_spin,
)
from ssislib.kinetic_theory_reference import K_BOLTZMANN
from ssislib.optimization_primitives import simulated_annealing


def cumulative_case(operation, terms):
    """Trace actual evaluated prefixes, not a naïve floating-point sum."""
    if operation not in ("sum", "product") or not terms:
        raise ValueError("expected a nonempty sum or product")
    terms = list(terms)
    values = [evaluate_expression(term) for term in terms]
    rows = [{"step": 0, "term": None, "value": 0 if operation == "sum" else 1}]
    for i, value in enumerate(values, 1):
        prefix = values[:i]
        result = evaluate_expression({operation: prefix}) if i > 1 else value
        rows.append({"step": i, "term": value, "value": result})
    return {"operation": operation, "terms": values, "rows": rows,
            "result": rows[-1]["value"]}


def matrix_case(matrix, *, budget):
    """Projection only: the source stays intact and over-budget is explicit."""
    return {"source": matrix, "error_budget": budget,
            "rows": [matrix_approximation_view(matrix, matrix_approximation(
                matrix, rank=rank, max_abs_error=budget))
                for rank in range(1, min(len(matrix), len(matrix[0])) + 1)]}


def limit_case(samples):
    """Evaluate in the natural-log domain before restoring the value with exp."""
    expression = {"^": [{"+": [1, {"/": [1, "n"]}]}, "n"]}
    log_expression = {"*": ["n", {"log1p": {"/": [1, "n"]}}]}
    stable_expression = {"exp": log_expression}
    axis_expression = {"log": "n"}
    rows = []
    for n in samples:
        if type(n) is not int or n <= 0:
            raise ValueError("n must be a positive integer")
        bindings = {"n": n}
        natural_log_n = evaluate_expression(axis_expression, bindings)
        scaled_natural_log = evaluate_expression(log_expression, bindings)
        value = evaluate_expression({"exp": scaled_natural_log})
        rows.append({"n": n, "natural_log_n": natural_log_n,
                     "scaled_natural_log": scaled_natural_log,
                     "natural_log_error": abs(1 - scaled_natural_log),
                     "value": value, "absolute_error": abs(math.e - value)})
    return {"expression": expression, "log_expression": log_expression,
            "stable_expression": stable_expression, "axis_expression": axis_expression,
            "natural_log_reference": 1, "reference": math.e,
            "scope": "numerical_samples_not_proof", "rows": rows}


def _chain_energy(spins, coupling):
    # Fixture Hamiltonian from SSIS's documented zero-field periodic chain.
    # This finite chain is not SSIS's thermodynamic-limit reference.
    return -coupling * evaluate_expression({"sum": [
        a * b for a, b in zip(spins, spins[1:] + spins[:1], strict=True)]})


def ising_case():
    """Same physical premises feed a limit curve and a finite-chain trace.

    Four spins and a finite exact partition-sum fixture; a fixed-temperature
    run of the actual SSIS acceptance primitive, not an equilibrium estimate.
    """
    n, temperature, seed, steps = 4, 300.0, 19, 32
    coupling = K_BOLTZMANN * temperature
    thermal_energy = K_BOLTZMANN * temperature
    temperatures = [150.0, temperature, 600.0]
    physical = [{"temperature_k": t,
                 "energy_per_spin_j": ising_chain_energy_per_spin(coupling, t),
                 "free_energy_per_spin_j": ising_chain_free_energy_per_spin(coupling, t)}
                for t in temperatures]
    configurations = []
    for spins in itertools.product((-1, 1), repeat=n):
        energy = _chain_energy(spins, coupling)
        boltzmann = evaluate_expression({"exp": -energy / thermal_energy})
        bond_weights = [evaluate_expression({"exp": coupling * a * b / thermal_energy})
                        for a, b in zip(spins, spins[1:] + spins[:1], strict=True)]
        product = evaluate_expression({"product": bond_weights})
        if not math.isclose(product, boltzmann, rel_tol=1e-14, abs_tol=0.0):
            raise ValueError("bond product does not match Boltzmann weight")
        configurations.append({"spins": list(spins), "energy_j": energy, "weight": boltzmann,
                               "bond_weights": bond_weights, "product_weight": product})
    partition = cumulative_case("sum", [row["weight"] for row in configurations])
    for row, part in zip(configurations, partition["rows"][1:], strict=True):
        row["partition_partial"] = part["value"]

    proposals = []

    def neighbor(state, rng):
        index = rng.randrange(n)
        candidate = tuple(-s if i == index else s for i, s in enumerate(state))
        proposals.append((state, candidate, index))
        return candidate

    initial = (1,) * n
    run = simulated_annealing(initial, lambda s: _chain_energy(s, coupling), neighbor,
                              steps=steps, t_initial=thermal_energy, t_final=thermal_energy,
                              schedule=lambda _step: thermal_energy, seed=seed,
                              record_history=True, history_stride=1)
    # Observe the actual next state passed by SSIS, including neutral moves.
    # No second random generator or accept/reject implementation.
    trace = []
    for index, (before, candidate, site) in enumerate(proposals):
        after = proposals[index + 1][0] if index + 1 < len(proposals) else run["final_state"]
        if after not in (before, candidate):
            raise ValueError("recorded proposal has no valid subsequent state")
        energy = run["history"][index + 1]["current_energy"]
        if energy != _chain_energy(after, coupling):
            raise ValueError("recorded energy does not match actual state")
        trace.append({"step": index + 1, "site": site, "before": list(before),
                      "candidate": list(candidate), "after": list(after),
                      "delta_energy_j": _chain_energy(candidate, coupling) - _chain_energy(before, coupling),
                      "accepted": after == candidate, "energy_j": energy,
                      "magnetization_per_spin": sum(after) / n})
    if sum(row["accepted"] for row in trace) != run["accepted_count"]:
        raise ValueError("recorded decisions do not match accepted count")
    return {"premises": {"spins": n, "coupling_j": coupling, "temperature_k": temperature,
                         "thermal_energy_j": thermal_energy, "seed": seed, "steps": steps,
                         "field": "zero", "boundary": "periodic"},
            "physical_reference": {"scope": "thermodynamic_limit", "energy_scale_j": 1e-21,
                                   "rows": physical},
            "finite_partition": {"scope": "four_spin_exact_enumeration", "rows": configurations,
                                 "partition": partition["result"],
                                 "bond_product_example": cumulative_case("product", configurations[0]["bond_weights"])},
            "metropolis": {"scope": "fixed_temperature_short_trace_not_equilibrium_estimate",
                           "rows": trace, "accepted_count": run["accepted_count"],
                           "rejected_count": run["rejected_count"]}}


def build_cases():
    return {"schema": "aoi-math-replay/1",
            "cumulative": [cumulative_case("sum", [3, -2, 5, 4]),
                           cumulative_case("product", [2, -3, 4, 0])],
            "matrix": matrix_case([[4, 0, 0], [0, 2, 0], [0, 0, 1]], budget=1.0),
            "limit": limit_case([1, 2, 4, 8, 16, 32, 64, 128, 1024, 1048576]),
            "ising": ising_case()}
