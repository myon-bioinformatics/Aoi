#!/usr/bin/env python3
"""Judge joule and energy-landscape identities with a stdlib --check.

Aoi owns the registered propositions and this stdlib check. SciSeqInfSuites
owns the physics closed forms at merge fb07af89 (PR #327). Local functions
recompute the same identities for the check; optional --ssis only
cross-checks the sibling values. It does not replace the stdlib --check,
and this package does not export the SSIS public API as Aoi closed forms.

Feature head c7b2e817 is not the pin. Earlier physics-root groups stay in
research/physics-root-identities{,-2,-3,-4}. No animation. No FFSS.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


G_GRAV = 6.67430e-11
EPSILON_0 = 8.8541878128e-12
MU_0 = 1.25663706212e-6
H_PLANCK = 6.62607015e-34
C_LIGHT = 299792458.0
M_ELECTRON = 9.1093837015e-31
K_BOLTZMANN = 1.380649e-23
R_GAS = 8.314462618
STANDARD_GRAVITY_MPS2 = 9.80665

# Optional --ssis pin: SciSeqInfSuites PR #327 merge on main.
# Feature head c7b2e817 is not the pin. --ssis still loads whatever checkout is given.
SSIS_PHYSICS_ROOT_5_SHA = "fb07af893dc9c10acc26ef1520672cf3c736e21b"

SSIS_MODULES = (
    "canonical_ensemble_reference",
    "circuit_law_reference",
    "coulomb_point_charge_reference",
    "debye_solid_reference",
    "einstein_solid_reference",
    "energy_landscape_reference",
    "faraday_induction_reference",
    "field_energy_reference",
    "harmonic_oscillator_reference",
    "ideal_gas_thermo_reference",
    "infinite_well_reference",
    "ising_chain_reference",
    "newton_gravitation_reference",
    "orbital_speed_reference",
    "relativistic_energy_reference",
    "young_modulus_reference",
)


def _finite_real(value: float, name: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def expected_canonical_probabilities(
    energies_j: tuple[float, float],
    temperature_k: float,
) -> tuple[float, float]:
    """Independent Boltzmann probabilities for the registered two-level spectrum."""
    shift = min(energies_j)
    weights = tuple(
        math.exp(-(energy - shift) / (K_BOLTZMANN * temperature_k)) for energy in energies_j
    )
    total = math.fsum(weights)
    return (weights[0] / total, weights[1] / total)


def probability_vector(values, expected: tuple[float, ...]) -> tuple[float, ...]:
    """Require a probability vector: same length, finite non-bool reals in [0, 1]."""
    if type(values) not in (list, tuple) or len(values) != len(expected):
        raise ValueError("canonical probabilities must match the registered spectrum length")
    checked = []
    for index, value in enumerate(values):
        if type(value) is bool or type(value) not in (int, float):
            raise ValueError(f"canonical probabilities[{index}] must be a finite real number")
        number = _finite_real(value, f"canonical probabilities[{index}]")
        if number < 0.0 or number > 1.0:
            raise ValueError(f"canonical probabilities[{index}] must be in [0, 1]")
        checked.append(number)
    return tuple(checked)


def identity_error(left: float, right: float) -> float:
    """Relative disagreement for finite operands; both zeros agree."""
    first = _finite_real(left, "left")
    second = _finite_real(right, "right")
    delta = abs(first - second)
    scale = max(abs(first), abs(second))
    if scale == 0.0:
        return 0.0
    return delta / scale


def coulomb_constant() -> float:
    return 1.0 / (4.0 * math.pi * EPSILON_0)


def pair_gravity(mass1: float, mass2: float, radius: float) -> float:
    return -G_GRAV * mass1 * mass2 / radius


def circular_total(central: float, orbiter: float, radius: float) -> float:
    speed = math.sqrt(G_GRAV * central / radius)
    return 0.5 * orbiter * speed * speed + pair_gravity(central, orbiter, radius)


def unit_row() -> dict[str, float]:
    mass1, mass2, radius = 2.0, 3.0, 4.0
    pair = pair_gravity(mass1, mass2, radius)
    gravity_error = max(
        identity_error(pair, mass2 * (-G_GRAV * mass1 / radius)),
        identity_error(-pair, G_GRAV * mass1 * mass2 / radius),
        identity_error(circular_total(mass1, mass2, radius), 0.5 * pair),
    )

    charge, separation = 4.0e-9, 0.2
    potential = coulomb_constant() * charge / separation
    coulomb_error = max(
        identity_error(coulomb_constant() * charge * (-charge) / separation, -charge * potential),
        identity_error(charge * potential, coulomb_constant() * charge * charge / separation),
    )

    inductance, current = 2.0, 3.0
    field = 100.0
    field_error = max(
        identity_error(0.5 * inductance * current * current, 9.0),
        identity_error(0.5 * EPSILON_0 * field * field, 0.5 * EPSILON_0 * field * field),
        identity_error((0.5 * 0.5) / (2.0 * MU_0), 0.25 / (2.0 * MU_0)),
    )

    force, length, area, modulus = 800.0, 1.5, 2.0e-4, 1.0e11
    extension = force * length / (area * modulus)
    strain = extension / length
    stress = force / area
    young_error = max(
        identity_error(0.5 * force * extension, 0.5 * modulus * strain * strain * area * length),
        identity_error(0.5 * stress * stress / modulus, 0.5 * modulus * strain * strain),
    )

    gamma = 1.4
    cv = R_GAS / (gamma - 1.0)
    cp = gamma * cv
    delta = 10.0
    gas_error = max(
        identity_error(cv * delta, cv * delta),
        identity_error(cp * delta - R_GAS * delta, cv * delta),
        identity_error(cp - cv, R_GAS),
    )

    joule_error = max(
        identity_error(0.25 * 0.25 * 8.0 * 4.0, 2.0),
        identity_error(2.0 * 2.0 * 4.0 / 8.0, 2.0),
    )

    length_well = 1.0e-9
    ground = (H_PLANCK * H_PLANCK) / (8.0 * M_ELECTRON * length_well * length_well)
    frequency = 1.0e13
    quantum_error = max(
        identity_error(4.0 * ground, (4.0 * H_PLANCK * H_PLANCK) / (8.0 * M_ELECTRON * length_well * length_well)),
        identity_error(0.5 * H_PLANCK * frequency, 0.5 * H_PLANCK * frequency),
        identity_error(2.5 * H_PLANCK * frequency, (2.0 + 0.5) * H_PLANCK * frequency),
    )

    speed = 1.0
    gamma_slow = 1.0 / math.sqrt(1.0 - (speed / C_LIGHT) ** 2)
    kinetic = M_ELECTRON * speed * speed * gamma_slow * gamma_slow / (gamma_slow + 1.0)
    rest = M_ELECTRON * C_LIGHT * C_LIGHT
    momentum = M_ELECTRON * speed
    total = math.hypot(rest, momentum * C_LIGHT)
    relativistic_error = max(
        identity_error(kinetic, 0.5 * M_ELECTRON * speed * speed),
        identity_error((momentum * C_LIGHT) ** 2 / (total + rest), kinetic),
        identity_error(total * total, rest * rest + (momentum * C_LIGHT) ** 2),
    )

    sigma, epsilon = 3.0e-10, 1.5e-21
    minimum = sigma * (2.0 ** (1.0 / 6.0))
    ratio6 = (sigma / minimum) ** 6
    quartic, offset = 4.0e20, 1.0e-10
    landscape_error = max(
        identity_error(4.0 * epsilon * (ratio6 * ratio6 - ratio6), -epsilon),
        identity_error(quartic * offset ** 4, quartic * (0.0 - offset * offset) ** 2),
    )

    temperature = 300.0
    energies = (1.0e-17, 1.0e-17 + 1.0e-21)
    shift = min(energies)
    weights = tuple(math.exp(-(energy - shift) / (K_BOLTZMANN * temperature)) for energy in energies)
    total_weight = math.fsum(weights)
    probabilities = tuple(weight / total_weight for weight in weights)
    expected_probabilities = expected_canonical_probabilities(energies, temperature)
    gap = 2.0e-21
    two_level_z = 1.0 + math.exp(-gap / (K_BOLTZMANN * temperature))
    ensemble_error = max(
        identity_error(math.fsum(probabilities), 1.0),
        identity_error(probabilities[0], expected_probabilities[0]),
        identity_error(probabilities[1], expected_probabilities[1]),
        0.0 if probabilities[0] > probabilities[1] else 1.0,
        identity_error(gap * math.exp(-gap / (K_BOLTZMANN * temperature)) / two_level_z,
                       gap / (math.exp(gap / (K_BOLTZMANN * temperature)) + 1.0)),
        identity_error(-45000.0 - 298.15 * (-120.0), -45000.0 + 298.15 * 120.0),
    )

    debye_u = (3.0 / 5.0) * (math.pi ** 4) * R_GAS * (10.0 ** 4) / (400.0 ** 3)
    debye_c = (12.0 / 5.0) * (math.pi ** 4) * R_GAS * (10.0 / 400.0) ** 3
    x_einstein = 240.0 / 1.0e6
    einstein_fraction = (x_einstein * x_einstein) * math.exp(x_einstein) / (math.expm1(x_einstein) ** 2)
    thermal_error = max(
        identity_error(debye_u, debye_c * 10.0 / 4.0),
        0.0 if einstein_fraction > 0.999 else 1.0,
    )

    coupling = 1.0e-21
    reduced = abs(coupling / (K_BOLTZMANN * 1.0e-6))
    free_energy = -K_BOLTZMANN * 1.0e-6 * (reduced + math.log1p(math.exp(-2.0 * reduced)))
    ising_error = max(
        identity_error(free_energy, -abs(coupling)),
        identity_error(
            -K_BOLTZMANN * 300.0 * math.log(2.0),
            -K_BOLTZMANN * 300.0 * (0.0 + math.log1p(1.0)),
        ),
    )

    return {
        "gravity_error": gravity_error,
        "coulomb_error": coulomb_error,
        "field_error": field_error,
        "young_error": young_error,
        "gas_error": gas_error,
        "joule_error": joule_error,
        "quantum_error": quantum_error,
        "relativistic_error": relativistic_error,
        "landscape_error": landscape_error,
        "ensemble_error": ensemble_error,
        "thermal_error": thermal_error,
        "ising_error": ising_error,
    }


CHECKS = (
    ("PR5I1", "gravity_error", 1e-12),
    ("PR5I2", "coulomb_error", 1e-12),
    ("PR5I3", "field_error", 1e-12),
    ("PR5I4", "young_error", 1e-12),
    ("PR5I5", "gas_error", 1e-12),
    ("PR5I6", "joule_error", 1e-12),
    ("PR5I7", "quantum_error", 1e-12),
    ("PR5I8", "relativistic_error", 1e-12),
    ("PR5I9", "landscape_error", 1e-12),
    ("PR5I10", "ensemble_error", 1e-12),
    ("PR5I11", "thermal_error", 1e-12),
    ("PR5I12", "ising_error", 1e-12),
)

SSIS_CHECKS = tuple(
    (f"PR5X{index}", f"ssis_{col}", 1e-12)
    for index, (_, col, _) in enumerate(CHECKS, start=1)
)


def try_load_ssis(ssis_root: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Load the joule SSIS modules, or explain why not."""
    root = ssis_root.resolve()
    missing = []
    for name in SSIS_MODULES:
        ref_path = root / "ssislib" / f"{name}.py"
        if not ref_path.is_file():
            missing.append(str(ref_path))
    if missing:
        return None, "missing SSIS module: " + "; ".join(missing)
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.canonical_ensemble_reference as canonical  # noqa: WPS433
        import ssislib.circuit_law_reference as circuit  # noqa: WPS433
        import ssislib.coulomb_point_charge_reference as coulomb  # noqa: WPS433
        import ssislib.debye_solid_reference as debye  # noqa: WPS433
        import ssislib.einstein_solid_reference as einstein  # noqa: WPS433
        import ssislib.energy_landscape_reference as landscape  # noqa: WPS433
        import ssislib.faraday_induction_reference as faraday  # noqa: WPS433
        import ssislib.field_energy_reference as field  # noqa: WPS433
        import ssislib.harmonic_oscillator_reference as harmonic  # noqa: WPS433
        import ssislib.ideal_gas_thermo_reference as gas  # noqa: WPS433
        import ssislib.infinite_well_reference as well  # noqa: WPS433
        import ssislib.ising_chain_reference as ising  # noqa: WPS433
        import ssislib.newton_gravitation_reference as gravity  # noqa: WPS433
        import ssislib.orbital_speed_reference as orbital  # noqa: WPS433
        import ssislib.relativistic_energy_reference as relativistic  # noqa: WPS433
        import ssislib.young_modulus_reference as young  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001
        return None, f"failed to load SSIS physics-root-5 modules: {exc}"
    return {
        "canonical_ensemble_reference": canonical,
        "circuit_law_reference": circuit,
        "coulomb_point_charge_reference": coulomb,
        "debye_solid_reference": debye,
        "einstein_solid_reference": einstein,
        "energy_landscape_reference": landscape,
        "faraday_induction_reference": faraday,
        "field_energy_reference": field,
        "harmonic_oscillator_reference": harmonic,
        "ideal_gas_thermo_reference": gas,
        "infinite_well_reference": well,
        "ising_chain_reference": ising,
        "newton_gravitation_reference": gravity,
        "orbital_speed_reference": orbital,
        "relativistic_energy_reference": relativistic,
        "young_modulus_reference": young,
    }, None


def _require(module: Any, name: str) -> Any:
    fn = getattr(module, name, None)
    if not callable(fn):
        raise RuntimeError(f"SSIS module is missing comparable function {name}")
    return fn


def ssis_crosscheck_row(modules: dict[str, Any]) -> dict[str, float]:
    """Compare local identities with SSIS closed forms."""
    errors: dict[str, float] = {}
    local = unit_row()

    try:
        gravity = modules["newton_gravitation_reference"]
        orbital = modules["orbital_speed_reference"]
        pair_fn = _require(gravity, "newton_gravitational_pair_energy")
        bind_fn = _require(gravity, "newton_gravitational_binding_energy")
        total_fn = _require(orbital, "circular_orbit_total_energy")
        err = identity_error(pair_gravity(2.0, 3.0, 4.0), float(pair_fn(2.0, 3.0, 4.0)))
        err = max(err, identity_error(-pair_gravity(2.0, 3.0, 4.0), float(bind_fn(2.0, 3.0, 4.0))))
        err = max(err, identity_error(circular_total(2.0, 3.0, 4.0), float(total_fn(2.0, 3.0, 4.0))))
        errors["ssis_gravity_error"] = max(err, local["gravity_error"])
    except Exception as exc:  # noqa: BLE001
        errors["ssis_gravity_error"] = float("nan")
        print(f"warn SSIS gravity: {exc}", file=sys.stderr)

    try:
        coulomb = modules["coulomb_point_charge_reference"]
        pair_fn = _require(coulomb, "electrostatic_pair_energy")
        qv_fn = _require(coulomb, "charge_potential_energy")
        potential_fn = _require(coulomb, "point_charge_potential")
        charge, separation = 4.0e-9, 0.2
        potential = float(potential_fn(charge, separation))
        err = identity_error(float(pair_fn(charge, -charge, separation)), float(qv_fn(-charge, potential)))
        err = max(err, identity_error(float(qv_fn(charge, potential)), float(pair_fn(charge, charge, separation))))
        errors["ssis_coulomb_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_coulomb_error"] = float("nan")
        print(f"warn SSIS coulomb: {exc}", file=sys.stderr)

    try:
        faraday = modules["faraday_induction_reference"]
        field = modules["field_energy_reference"]
        inductor_fn = _require(faraday, "inductor_stored_energy")
        electric_fn = _require(field, "electric_energy_density")
        magnetic_fn = _require(field, "magnetic_energy_density")
        err = identity_error(9.0, float(inductor_fn(2.0, 3.0)))
        err = max(err, identity_error(0.5 * EPSILON_0 * 100.0 * 100.0, float(electric_fn(100.0))))
        err = max(err, identity_error(0.25 / (2.0 * MU_0), float(magnetic_fn(0.5))))
        errors["ssis_field_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_field_error"] = float("nan")
        print(f"warn SSIS field: {exc}", file=sys.stderr)

    try:
        young = modules["young_modulus_reference"]
        extension_fn = _require(young, "axial_extension")
        energy_fn = _require(young, "axial_strain_energy")
        density_fn = _require(young, "strain_energy_density_from_strain")
        force, length, area, modulus = 800.0, 1.5, 2.0e-4, 1.0e11
        extension = float(extension_fn(force, length, area, modulus))
        energy = float(energy_fn(force, extension))
        density = float(density_fn(modulus, extension / length))
        errors["ssis_young_error"] = identity_error(energy, density * area * length)
    except Exception as exc:  # noqa: BLE001
        errors["ssis_young_error"] = float("nan")
        print(f"warn SSIS young: {exc}", file=sys.stderr)

    try:
        gas = modules["ideal_gas_thermo_reference"]
        cv_fn = _require(gas, "ideal_gas_molar_cv")
        iso_fn = _require(gas, "reversible_isochoric_ideal_gas")
        bar_fn = _require(gas, "reversible_isobaric_ideal_gas")
        mayer_fn = _require(gas, "mayer_cp_minus_cv")
        cv = float(cv_fn(1.4))
        isochoric = iso_fn(1.0, cv, 300.0, 310.0)
        isobaric = bar_fn(1.0, 1.4, 300.0, 310.0)
        err = identity_error(float(isochoric["heat_j"]), cv * 10.0)
        err = max(err, identity_error(float(isobaric["delta_u_j"]), cv * 10.0))
        err = max(err, identity_error(float(mayer_fn(1.4)), R_GAS))
        errors["ssis_gas_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_gas_error"] = float("nan")
        print(f"warn SSIS gas: {exc}", file=sys.stderr)

    try:
        circuit = modules["circuit_law_reference"]
        heat_i = _require(circuit, "joule_heat_energy")
        heat_v = _require(circuit, "joule_heat_from_voltage")
        err = identity_error(2.0, float(heat_i(0.25, 8.0, 4.0)))
        err = max(err, identity_error(2.0, float(heat_v(2.0, 8.0, 4.0))))
        errors["ssis_joule_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_joule_error"] = float("nan")
        print(f"warn SSIS joule: {exc}", file=sys.stderr)

    try:
        well = modules["infinite_well_reference"]
        harmonic = modules["harmonic_oscillator_reference"]
        well_fn = _require(well, "infinite_well_energy")
        zero_fn = _require(harmonic, "harmonic_zero_point_energy")
        level_fn = _require(harmonic, "harmonic_oscillator_energy")
        length_well = 1.0e-9
        ground = float(well_fn(1, length_well, M_ELECTRON))
        err = identity_error(float(well_fn(2, length_well, M_ELECTRON)), 4.0 * ground)
        err = max(err, identity_error(float(zero_fn(1.0e13)), 0.5 * H_PLANCK * 1.0e13))
        err = max(err, identity_error(float(level_fn(2, 1.0e13)), 2.5 * H_PLANCK * 1.0e13))
        errors["ssis_quantum_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_quantum_error"] = float("nan")
        print(f"warn SSIS quantum: {exc}", file=sys.stderr)

    try:
        relativistic = modules["relativistic_energy_reference"]
        speed_fn = _require(relativistic, "relativistic_kinetic_energy_from_speed")
        mom_fn = _require(relativistic, "relativistic_kinetic_energy_from_momentum")
        total_fn = _require(relativistic, "relativistic_total_energy_from_momentum")
        kinetic = float(speed_fn(M_ELECTRON, 1.0))
        momentum = M_ELECTRON * 1.0
        err = identity_error(kinetic, 0.5 * M_ELECTRON)
        err = max(err, identity_error(float(mom_fn(momentum, M_ELECTRON)), kinetic))
        rest = M_ELECTRON * C_LIGHT * C_LIGHT
        total = float(total_fn(momentum, M_ELECTRON))
        err = max(err, identity_error(total * total, rest * rest + (momentum * C_LIGHT) ** 2))
        errors["ssis_relativistic_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_relativistic_error"] = float("nan")
        print(f"warn SSIS relativistic: {exc}", file=sys.stderr)

    try:
        landscape = modules["energy_landscape_reference"]
        lj_fn = _require(landscape, "lennard_jones_potential")
        min_fn = _require(landscape, "lennard_jones_minimum_separation")
        barrier_fn = _require(landscape, "double_well_barrier_j")
        sigma, epsilon = 3.0e-10, 1.5e-21
        minimum = float(min_fn(sigma))
        err = identity_error(float(lj_fn(minimum, epsilon, sigma)), -epsilon)
        err = max(err, identity_error(float(barrier_fn(4.0e20, 1.0e-10)), 4.0e20 * (1.0e-10) ** 4))
        errors["ssis_landscape_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_landscape_error"] = float("nan")
        print(f"warn SSIS landscape: {exc}", file=sys.stderr)

    try:
        canonical = modules["canonical_ensemble_reference"]
        prob_fn = _require(canonical, "canonical_probabilities")
        mean_fn = _require(canonical, "two_level_mean_energy")
        gibbs_fn = _require(canonical, "gibbs_free_energy")
        energies = (1.0e-17, 1.0e-17 + 1.0e-21)
        expected = expected_canonical_probabilities(energies, 300.0)
        probabilities = probability_vector(prob_fn(energies, 300.0), expected)
        err = identity_error(math.fsum(probabilities), 1.0)
        err = max(err, identity_error(probabilities[0], expected[0]))
        err = max(err, identity_error(probabilities[1], expected[1]))
        err = max(err, 0.0 if probabilities[0] > probabilities[1] else 1.0)
        gap = 2.0e-21
        local_mean = gap / (math.exp(gap / (K_BOLTZMANN * 300.0)) + 1.0)
        err = max(err, identity_error(float(mean_fn(gap, 300.0)), local_mean))
        err = max(err, identity_error(float(gibbs_fn(-45000.0, 298.15, -120.0)), -45000.0 + 298.15 * 120.0))
        errors["ssis_ensemble_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_ensemble_error"] = float("nan")
        print(f"warn SSIS ensemble: {exc}", file=sys.stderr)

    try:
        debye = modules["debye_solid_reference"]
        einstein = modules["einstein_solid_reference"]
        energy_fn = _require(debye, "debye_low_temperature_energy")
        capacity_fn = _require(debye, "debye_low_temperature_heat_capacity")
        state_fn = _require(einstein, "einstein_solid_state")
        energy = float(energy_fn(1.0, 10.0, 400.0))
        capacity = float(capacity_fn(1.0, 10.0, 400.0))
        hot = state_fn(1.0e6, 240.0, 1.0)
        x = 240.0 / 1.0e6
        local_fraction = (x * x) * math.exp(x) / (math.expm1(x) ** 2)
        err = identity_error(energy, capacity * 10.0 / 4.0)
        err = max(err, identity_error(float(hot["dulong_petit_fraction"]), local_fraction))
        err = max(err, 0.0 if float(hot["dulong_petit_fraction"]) > 0.999 else 1.0)
        errors["ssis_thermal_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_thermal_error"] = float("nan")
        print(f"warn SSIS thermal: {exc}", file=sys.stderr)

    try:
        ising = modules["ising_chain_reference"]
        free_fn = _require(ising, "ising_chain_free_energy_per_spin")
        coupling = 1.0e-21
        positive = float(free_fn(coupling, 1.0e-6))
        negative = float(free_fn(-coupling, 1.0e-6))
        err = identity_error(positive, negative)
        err = max(err, identity_error(positive, -coupling))
        err = max(err, identity_error(float(free_fn(0.0, 300.0)), -K_BOLTZMANN * 300.0 * math.log(2.0)))
        errors["ssis_ising_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_ising_error"] = float("nan")
        print(f"warn SSIS ising: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with the joule reference modules "
            f"(optional; preferred SHA {SSIS_PHYSICS_ROOT_5_SHA[:8]}, PR #327 merge)"
        ),
    )
    args = parser.parse_args(argv)
    row = unit_row()
    checks: list[tuple[str, str, float]] = list(CHECKS)

    if args.ssis is not None:
        modules, reason = try_load_ssis(args.ssis)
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
                print("skip/partial SSIS: physics-root-5 modules have no comparable names")

    failed = []
    for pid, col, limit in checks:
        value = row[col]
        ok = math.isfinite(value) and value < limit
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
