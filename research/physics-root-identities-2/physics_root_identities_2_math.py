#!/usr/bin/env python3
"""Judge fifteen physics-root identities with a stdlib --check.

Aoi owns the registered propositions and this stdlib check. SciSeqInfSuites
owns the physics closed forms at merge e67d59a1 (PR #323). Local functions
recompute the same identities for the check; optional --ssis only
cross-checks the sibling values. It does not replace the stdlib --check,
and this package does not export the SSIS public API as Aoi closed forms.

Feature head 99aef7c3 is not the pin. Poisson-ratio printed claims stay in
research/poisson-ratio. Bernoulli streamline identities stay in
research/bernoulli-streamline. Nuclear binding stays with the first
physics-root package. No animation. No FFSS.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any, Iterable


# Documented SI constants matching the SSIS values at the pin below.
G_GRAV = 6.67430e-11
EPSILON_0 = 8.8541878128e-12
H_PLANCK = 6.62607015e-34
R_GAS = 8.314462618
K_BOLTZMANN = 1.380649e-23
C_LIGHT = 299792458.0
STANDARD_GRAVITY_MPS2 = 9.80665

# Optional --ssis pin: SciSeqInfSuites PR #323 merge on main.
# Feature head 99aef7c3 is not the pin. --ssis still loads whatever checkout is given.
SSIS_PHYSICS_ROOT_2_SHA = "e67d59a194fcfe9d6caf212abe391be3472d16eb"

SSIS_MODULES = (
    "newton_gravitation_reference",
    "hooke_law_reference",
    "hydrostatic_pressure_reference",
    "parallel_plate_capacitor_reference",
    "lorentz_force_reference",
    "radioactive_half_life_reference",
    "de_broglie_reference",
    "continuity_flow_reference",
    "centripetal_reference",
    "thermal_expansion_reference",
    "latent_heat_reference",
    "kinetic_theory_reference",
    "elastic_moduli_reference",
    "lensmaker_reference",
    "nuclear_reaction_reference",
)

GRAVITY_SAMPLES = (
    (5.972e24, 7.342e22, 3.844e8),
    (1.0, 1.0, 1.0),
    (2.5, 4.0, 0.80),
)
GRAVITY_FIELD_MASS_KG = 5.972e24
GRAVITY_FIELD_RADIUS_M = 6.371e6

HOOKE_K = 120.0
HOOKE_X_M = 0.045
HOOKE_X_COMPRESS_M = -0.030

HYDRO_P0_PA = 101325.0
HYDRO_DENSITY = 998.0
HYDRO_DEPTHS_M = (0.0, 1.5, 10.0)

CAP_AREA_M2 = 0.020
CAP_GAP_M = 1.0e-3
CAP_KAPPA = 3.5
CAP_VOLTAGE_V = 12.0
CAP_SERIES_F = (2.0e-6, 3.0e-6, 6.0e-6)
CAP_PARALLEL_F = (1.5e-6, 2.5e-6)

LORENTZ_Q_C = 1.6e-19
LORENTZ_V = (3.0e5, -1.0e5, 2.0e5)
LORENTZ_E = (0.0, 1500.0, -400.0)
LORENTZ_B = (0.20, 0.0, -0.35)

DECAY_LAMBDA = 0.085
DECAY_N0 = 4.0e6
DECAY_TIMES_S = (0.0, 2.5, 8.0, 16.0)

DE_BROGLIE_P = 2.4e-24
DE_BROGLIE_MASS_KG = 9.1093837015e-31
DE_BROGLIE_K_J = 1.6e-18

CONTINUITY_A1 = 0.040
CONTINUITY_V1 = 1.25
CONTINUITY_A2 = 0.010

CENTRIPETAL_V = 12.0
CENTRIPETAL_R = 4.0
CENTRIPETAL_OMEGA = 3.0
CENTRIPETAL_MASS_KG = 2.5

THERMAL_ALPHA = 1.2e-5
THERMAL_L0_M = 2.0
THERMAL_DT_K = 40.0
THERMAL_V0_M3 = 0.008

LATENT_MASS_KG = 0.35
LATENT_L_J_PER_KG = 3.34e5
LATENT_L_FREEZE_J_PER_KG = -3.34e5

KINETIC_T_K = 300.0
KINETIC_M_KG_PER_MOL = 0.0280134

SHEAR_STRESS_PA = 8.0e7
SHEAR_STRAIN = 0.001
BULK_DP_PA = 2.0e6
BULK_DV_M3 = -4.0e-6
BULK_V_M3 = 0.020
POISSON_NU = 0.30

LENS_N = 1.50
LENS_R1_M = 0.20
LENS_R2_M = -0.20
LENS_PLANO_R1_M = 0.25

# Caller-style reaction masses. Not a reaction table.
NUCLEAR_INITIAL_KG = (3.0160492e-27, 2.0135532e-27)
NUCLEAR_FINAL_KG = (6.644656e-27, 1.674927e-27)
NUCLEAR_ENDO_INITIAL_KG = (1.0e-27,)
NUCLEAR_ENDO_FINAL_KG = (1.2e-27,)


def _finite_real(value: float, name: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _positive(value: float, name: str) -> float:
    number = _finite_real(value, name)
    if number <= 0.0:
        raise ValueError(f"{name} must be positive")
    return number


def identity_error(left: float, right: float) -> float:
    """Relative disagreement, or the absolute gap when both values are near zero."""
    first = float(left)
    second = float(right)
    delta = abs(first - second)
    scale = max(abs(first), abs(second))
    if scale < 1e-12:
        return delta
    return delta / scale


def _vector3(vector: Iterable[float], name: str) -> tuple[float, float, float]:
    values = tuple(float(component) for component in vector)
    if len(values) != 3:
        raise ValueError(f"{name} must be a length-3 vector")
    for index, component in enumerate(values):
        _finite_real(component, f"{name}[{index}]")
    return values  # type: ignore[return-value]


def gravitational_force(mass1_kg: float, mass2_kg: float, separation_m: float) -> float:
    """F = G m1 m2 / r^2. Local identity helper, not an exported SSIS API."""
    mass1 = _positive(mass1_kg, "mass1_kg")
    mass2 = _positive(mass2_kg, "mass2_kg")
    separation = _positive(separation_m, "separation_m")
    return G_GRAV * mass1 * mass2 / (separation * separation)


def gravitational_field(mass_kg: float, radius_m: float) -> float:
    """g = G M / r^2."""
    mass = _positive(mass_kg, "mass_kg")
    radius = _positive(radius_m, "radius_m")
    return G_GRAV * mass / (radius * radius)


def gravitational_potential(mass_kg: float, radius_m: float) -> float:
    """Φ = −G M / r."""
    mass = _positive(mass_kg, "mass_kg")
    radius = _positive(radius_m, "radius_m")
    return -G_GRAV * mass / radius


def hooke_restoring_force(spring_k: float, displacement_m: float) -> float:
    """F = −k x."""
    stiffness = _positive(spring_k, "spring_k")
    displacement = _finite_real(displacement_m, "displacement_m")
    return -stiffness * displacement


def hooke_energy(spring_k: float, displacement_m: float) -> float:
    """U = (1/2) k x^2."""
    stiffness = _positive(spring_k, "spring_k")
    displacement = _finite_real(displacement_m, "displacement_m")
    return 0.5 * stiffness * displacement * displacement


def hydrostatic_column_pressure(
    surface_pressure_pa: float,
    density_kg_m3: float,
    depth_m: float,
    gravity_mps2: float = STANDARD_GRAVITY_MPS2,
) -> float:
    """p = p0 + ρ g h."""
    p0 = _finite_real(surface_pressure_pa, "surface_pressure_pa")
    density = _positive(density_kg_m3, "density_kg_m3")
    depth = _finite_real(depth_m, "depth_m")
    if depth < 0.0:
        raise ValueError("depth_m must be nonnegative")
    gravity = _positive(gravity_mps2, "gravity_mps2")
    return p0 + density * gravity * depth


def plate_capacitance(
    area_m2: float,
    separation_m: float,
    relative_permittivity: float = 1.0,
    epsilon0: float = EPSILON_0,
) -> float:
    """C = κ ε0 A / d."""
    area = _positive(area_m2, "area_m2")
    separation = _positive(separation_m, "separation_m")
    kappa = _finite_real(relative_permittivity, "relative_permittivity")
    if kappa < 1.0:
        raise ValueError("relative_permittivity must be >= 1")
    eps = _positive(epsilon0, "epsilon0")
    return kappa * eps * area / separation


def capacitor_stored_charge(capacitance_f: float, voltage_v: float) -> float:
    """Q = C V."""
    return _positive(capacitance_f, "capacitance_f") * _finite_real(voltage_v, "voltage_v")


def capacitor_energy_voltage(capacitance_f: float, voltage_v: float) -> float:
    """U = (1/2) C V^2."""
    capacitance = _positive(capacitance_f, "capacitance_f")
    voltage = _finite_real(voltage_v, "voltage_v")
    return 0.5 * capacitance * voltage * voltage


def capacitor_energy_charge(charge_c: float, capacitance_f: float) -> float:
    """U = Q^2 / (2 C)."""
    charge = _finite_real(charge_c, "charge_c")
    capacitance = _positive(capacitance_f, "capacitance_f")
    return charge * charge / (2.0 * capacitance)


def series_capacitors(capacitances_f: Iterable[float]) -> float:
    """1/C = Σ 1/C_i."""
    values = tuple(_positive(value, "capacitance") for value in capacitances_f)
    if not values:
        raise ValueError("capacitances_f must be nonempty")
    return 1.0 / math.fsum(1.0 / value for value in values)


def parallel_capacitors(capacitances_f: Iterable[float]) -> float:
    """C = Σ C_i."""
    values = tuple(_positive(value, "capacitance") for value in capacitances_f)
    if not values:
        raise ValueError("capacitances_f must be nonempty")
    return math.fsum(values)


def _cross(
    left: tuple[float, float, float], right: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        left[1] * right[2] - left[2] * right[1],
        left[2] * right[0] - left[0] * right[2],
        left[0] * right[1] - left[1] * right[0],
    )


def magnetic_force(
    charge_c: float, velocity_mps: Iterable[float], b_field_t: Iterable[float]
) -> tuple[float, float, float]:
    """F_m = q (v × B)."""
    charge = _finite_real(charge_c, "charge_c")
    velocity = _vector3(velocity_mps, "velocity_mps")
    field = _vector3(b_field_t, "b_field_t")
    cross = _cross(velocity, field)
    return charge * cross[0], charge * cross[1], charge * cross[2]


def lorentz_vector(
    charge_c: float,
    velocity_mps: Iterable[float],
    e_field_v_per_m: Iterable[float],
    b_field_t: Iterable[float],
) -> tuple[float, float, float]:
    """F = q (E + v × B)."""
    charge = _finite_real(charge_c, "charge_c")
    electric = _vector3(e_field_v_per_m, "e_field_v_per_m")
    magnetic = magnetic_force(charge_c, velocity_mps, b_field_t)
    return (
        charge * electric[0] + magnetic[0],
        charge * electric[1] + magnetic[1],
        charge * electric[2] + magnetic[2],
    )


def magnetic_power(
    charge_c: float, velocity_mps: Iterable[float], b_field_t: Iterable[float]
) -> float:
    """F_magnetic · v. The magnetic force is perpendicular to v."""
    force = magnetic_force(charge_c, velocity_mps, b_field_t)
    velocity = _vector3(velocity_mps, "velocity_mps")
    return force[0] * velocity[0] + force[1] * velocity[1] + force[2] * velocity[2]


def decay_half_life(decay_constant_per_s: float) -> float:
    """T_half = ln(2) / λ."""
    decay = _positive(decay_constant_per_s, "decay_constant_per_s")
    return math.log(2.0) / decay


def remaining_exponential(
    initial_quantity: float, decay_constant_per_s: float, time_s: float
) -> float:
    """N(t) = N0 exp(−λ t)."""
    initial = _finite_real(initial_quantity, "initial_quantity")
    if initial < 0.0:
        raise ValueError("initial_quantity must be nonnegative")
    decay = _positive(decay_constant_per_s, "decay_constant_per_s")
    time = _finite_real(time_s, "time_s")
    if time < 0.0:
        raise ValueError("time_s must be nonnegative")
    return initial * math.exp(-decay * time)


def remaining_from_half_life(
    initial_quantity: float, half_life_s: float, time_s: float
) -> float:
    """N(t) = N0 (1/2)^(t / T_half)."""
    initial = _finite_real(initial_quantity, "initial_quantity")
    if initial < 0.0:
        raise ValueError("initial_quantity must be nonnegative")
    half = _positive(half_life_s, "half_life_s")
    time = _finite_real(time_s, "time_s")
    if time < 0.0:
        raise ValueError("time_s must be nonnegative")
    return initial * (0.5 ** (time / half))


def decay_rate_activity(decay_constant_per_s: float, remaining: float) -> float:
    """A = λ N."""
    decay = _positive(decay_constant_per_s, "decay_constant_per_s")
    quantity = _finite_real(remaining, "remaining")
    if quantity < 0.0:
        raise ValueError("remaining must be nonnegative")
    return decay * quantity


def broglie_wavelength(momentum_kg_mps: float) -> float:
    """λ = h / p."""
    momentum = _positive(momentum_kg_mps, "momentum_kg_mps")
    return H_PLANCK / momentum


def broglie_wavelength_kinetic(mass_kg: float, kinetic_energy_j: float) -> float:
    """λ = h / sqrt(2 m K)."""
    mass = _positive(mass_kg, "mass_kg")
    kinetic = _positive(kinetic_energy_j, "kinetic_energy_j")
    return H_PLANCK / math.sqrt(2.0 * mass * kinetic)


def duct_flow_rate(area_m2: float, speed_mps: float) -> float:
    """Q = A v."""
    return _positive(area_m2, "area_m2") * _finite_real(speed_mps, "speed_mps")


def continuity_speed(area1_m2: float, speed1_mps: float, area2_m2: float) -> float:
    """v2 = A1 v1 / A2 from A1 v1 = A2 v2."""
    area1 = _positive(area1_m2, "area1_m2")
    speed1 = _finite_real(speed1_mps, "speed1_mps")
    area2 = _positive(area2_m2, "area2_m2")
    return area1 * speed1 / area2


def inward_acceleration(speed_mps: float, radius_m: float) -> float:
    """a = v^2 / r."""
    speed = _finite_real(speed_mps, "speed_mps")
    radius = _positive(radius_m, "radius_m")
    return speed * speed / radius


def inward_acceleration_omega(angular_speed_rad_s: float, radius_m: float) -> float:
    """a = ω^2 r."""
    omega = _finite_real(angular_speed_rad_s, "angular_speed_rad_s")
    radius = _positive(radius_m, "radius_m")
    return omega * omega * radius


def inward_force(mass_kg: float, speed_mps: float, radius_m: float) -> float:
    """F = m v^2 / r."""
    return _positive(mass_kg, "mass_kg") * inward_acceleration(speed_mps, radius_m)


def linear_length_change(
    linear_coefficient_per_k: float, original_length_m: float, delta_temperature_k: float
) -> float:
    """ΔL = α L0 ΔT."""
    alpha = _finite_real(linear_coefficient_per_k, "linear_coefficient_per_k")
    length = _positive(original_length_m, "original_length_m")
    delta_t = _finite_real(delta_temperature_k, "delta_temperature_k")
    return alpha * length * delta_t


def isotropic_volume_coefficient(linear_coefficient_per_k: float) -> float:
    """β = 3 α for isotropic linear expansion."""
    return 3.0 * _finite_real(linear_coefficient_per_k, "linear_coefficient_per_k")


def volume_length_change(
    original_volume_m3: float,
    delta_temperature_k: float,
    linear_coefficient_per_k: float,
) -> float:
    """ΔV = β V0 ΔT with β = 3 α."""
    volume = _positive(original_volume_m3, "original_volume_m3")
    delta_t = _finite_real(delta_temperature_k, "delta_temperature_k")
    beta = isotropic_volume_coefficient(linear_coefficient_per_k)
    return beta * volume * delta_t


def transition_heat(mass_kg: float, latent_heat_j_per_kg: float) -> float:
    """Q = m L."""
    return _positive(mass_kg, "mass_kg") * _finite_real(
        latent_heat_j_per_kg, "latent_heat_j_per_kg"
    )


def avogadro_from_gas_constants() -> float:
    """N_A = R / k_B."""
    return R_GAS / K_BOLTZMANN


def kinetic_rms_speed(temperature_k: float, molar_mass_kg_per_mol: float) -> float:
    """v_rms = sqrt(3 R T / M)."""
    temperature = _positive(temperature_k, "temperature_k")
    molar_mass = _positive(molar_mass_kg_per_mol, "molar_mass_kg_per_mol")
    return math.sqrt(3.0 * R_GAS * temperature / molar_mass)


def molecular_mean_energy(temperature_k: float) -> float:
    """(3/2) k_B T."""
    return 1.5 * K_BOLTZMANN * _positive(temperature_k, "temperature_k")


def molar_mean_energy(temperature_k: float) -> float:
    """(3/2) R T."""
    return 1.5 * R_GAS * _positive(temperature_k, "temperature_k")


def modulus_shear(shear_stress_pa: float, shear_strain: float) -> float:
    """G = τ / γ."""
    stress = _finite_real(shear_stress_pa, "shear_stress_pa")
    strain = _finite_real(shear_strain, "shear_strain")
    if strain == 0.0:
        raise ValueError("shear_strain must be nonzero")
    return stress / strain


def modulus_bulk(
    pressure_change_pa: float, volume_change_m3: float, original_volume_m3: float
) -> float:
    """K = −ΔP / (ΔV / V)."""
    pressure = _finite_real(pressure_change_pa, "pressure_change_pa")
    volume_change = _finite_real(volume_change_m3, "volume_change_m3")
    volume = _positive(original_volume_m3, "original_volume_m3")
    strain = volume_change / volume
    if strain == 0.0:
        raise ValueError("volume strain must be nonzero")
    return -pressure / strain


def young_from_shear(shear_modulus_pa: float, poisson_ratio: float) -> float:
    """E = 2 G (1 + ν)."""
    shear = _positive(shear_modulus_pa, "shear_modulus_pa")
    nu = _finite_real(poisson_ratio, "poisson_ratio")
    if nu <= -1.0:
        raise ValueError("poisson_ratio must be greater than -1")
    return 2.0 * shear * (1.0 + nu)


def young_from_bulk(bulk_modulus_pa: float, poisson_ratio: float) -> float:
    """E = 3 K (1 − 2 ν)."""
    bulk = _positive(bulk_modulus_pa, "bulk_modulus_pa")
    nu = _finite_real(poisson_ratio, "poisson_ratio")
    if nu >= 0.5:
        raise ValueError("poisson_ratio must be less than 1/2")
    return 3.0 * bulk * (1.0 - 2.0 * nu)


def _curvature(radius_m: float, name: str) -> float:
    if math.isinf(radius_m):
        return 0.0
    radius = _finite_real(radius_m, name)
    if radius == 0.0:
        raise ValueError(f"{name} must be nonzero")
    return 1.0 / radius


def cartesian_lens_power(relative_index: float, radius1_m: float, radius2_m: float) -> float:
    """1/f = (n − 1) (1/R1 − 1/R2). Cartesian: biconvex R1 > 0, R2 < 0."""
    index = _positive(relative_index, "relative_index")
    if index == 1.0:
        raise ValueError("relative_index must differ from 1")
    return (index - 1.0) * (_curvature(radius1_m, "radius1_m") - _curvature(radius2_m, "radius2_m"))


def cartesian_lens_focal_length(
    relative_index: float, radius1_m: float, radius2_m: float
) -> float:
    """f from the Cartesian lensmaker power."""
    power = cartesian_lens_power(relative_index, radius1_m, radius2_m)
    if power == 0.0:
        raise ValueError("lens power must be nonzero")
    return 1.0 / power


def reaction_delta_mass(initial_masses_kg: Iterable[float], final_masses_kg: Iterable[float]) -> float:
    """Δm = m_initial − m_final."""
    initial = tuple(_positive(value, "initial_mass") for value in initial_masses_kg)
    final = tuple(_positive(value, "final_mass") for value in final_masses_kg)
    if not initial or not final:
        raise ValueError("mass lists must be nonempty")
    return math.fsum(initial) - math.fsum(final)


def reaction_energy_q(initial_masses_kg: Iterable[float], final_masses_kg: Iterable[float]) -> float:
    """Q = (m_initial − m_final) c^2."""
    return reaction_delta_mass(initial_masses_kg, final_masses_kg) * C_LIGHT * C_LIGHT


def _vector_error(
    left: tuple[float, float, float], right: tuple[float, float, float]
) -> float:
    return max(identity_error(left[index], right[index]) for index in range(3))


def unit_row() -> dict[str, float]:
    # PR2I1: F = G m1 m2 / r^2, g = G M / r^2, Φ = −G M / r.
    gravity_error = identity_error(G_GRAV, 6.67430e-11)
    for mass1, mass2, separation in GRAVITY_SAMPLES:
        force = gravitational_force(mass1, mass2, separation)
        gravity_error = max(
            gravity_error,
            identity_error(force, G_GRAV * mass1 * mass2 / (separation * separation)),
        )
        field_at_pair = gravitational_field(mass1, separation)
        gravity_error = max(gravity_error, identity_error(force, mass2 * field_at_pair))
    field = gravitational_field(GRAVITY_FIELD_MASS_KG, GRAVITY_FIELD_RADIUS_M)
    potential = gravitational_potential(GRAVITY_FIELD_MASS_KG, GRAVITY_FIELD_RADIUS_M)
    gravity_error = max(
        gravity_error,
        identity_error(field, G_GRAV * GRAVITY_FIELD_MASS_KG / GRAVITY_FIELD_RADIUS_M**2),
    )
    gravity_error = max(
        gravity_error,
        identity_error(potential, -G_GRAV * GRAVITY_FIELD_MASS_KG / GRAVITY_FIELD_RADIUS_M),
    )
    gravity_error = max(
        gravity_error, identity_error(field, -potential / GRAVITY_FIELD_RADIUS_M)
    )
    if not (potential < 0.0 and field > 0.0):
        gravity_error = max(gravity_error, 1.0)

    # PR2I2: F = −k x, U = (1/2) k x^2.
    hooke_error = 0.0
    for displacement in (HOOKE_X_M, HOOKE_X_COMPRESS_M, 0.0):
        force = hooke_restoring_force(HOOKE_K, displacement)
        energy = hooke_energy(HOOKE_K, displacement)
        hooke_error = max(hooke_error, identity_error(force, -HOOKE_K * displacement))
        hooke_error = max(hooke_error, identity_error(energy, 0.5 * HOOKE_K * displacement * displacement))
        if displacement > 0.0 and not (force < 0.0):
            hooke_error = max(hooke_error, 1.0)
        if energy < 0.0:
            hooke_error = max(hooke_error, 1.0)

    # PR2I3: p = p0 + ρ g h.
    hydro_error = identity_error(STANDARD_GRAVITY_MPS2, 9.80665)
    for depth in HYDRO_DEPTHS_M:
        pressure = hydrostatic_column_pressure(HYDRO_P0_PA, HYDRO_DENSITY, depth)
        hydro_error = max(
            hydro_error,
            identity_error(
                pressure, HYDRO_P0_PA + HYDRO_DENSITY * STANDARD_GRAVITY_MPS2 * depth
            ),
        )
    hydro_error = max(
        hydro_error,
        identity_error(
            hydrostatic_column_pressure(HYDRO_P0_PA, HYDRO_DENSITY, 0.0), HYDRO_P0_PA
        ),
    )
    if not (
        hydrostatic_column_pressure(HYDRO_P0_PA, HYDRO_DENSITY, 10.0)
        > hydrostatic_column_pressure(HYDRO_P0_PA, HYDRO_DENSITY, 1.5)
    ):
        hydro_error = max(hydro_error, 1.0)

    # PR2I4: C = κ ε0 A / d, Q = C V, U = (1/2) C V^2 = Q^2 / (2 C).
    capacitor_error = identity_error(EPSILON_0, 8.8541878128e-12)
    vacuum = plate_capacitance(CAP_AREA_M2, CAP_GAP_M)
    dielectric = plate_capacitance(CAP_AREA_M2, CAP_GAP_M, CAP_KAPPA)
    capacitor_error = max(
        capacitor_error, identity_error(vacuum, EPSILON_0 * CAP_AREA_M2 / CAP_GAP_M)
    )
    capacitor_error = max(capacitor_error, identity_error(dielectric, CAP_KAPPA * vacuum))
    charge = capacitor_stored_charge(dielectric, CAP_VOLTAGE_V)
    energy_v = capacitor_energy_voltage(dielectric, CAP_VOLTAGE_V)
    energy_q = capacitor_energy_charge(charge, dielectric)
    capacitor_error = max(capacitor_error, identity_error(charge, dielectric * CAP_VOLTAGE_V))
    capacitor_error = max(
        capacitor_error, identity_error(energy_v, 0.5 * dielectric * CAP_VOLTAGE_V * CAP_VOLTAGE_V)
    )
    capacitor_error = max(capacitor_error, identity_error(energy_v, energy_q))
    series = series_capacitors(CAP_SERIES_F)
    parallel = parallel_capacitors(CAP_PARALLEL_F)
    capacitor_error = max(
        capacitor_error,
        identity_error(series, 1.0 / math.fsum(1.0 / value for value in CAP_SERIES_F)),
    )
    capacitor_error = max(capacitor_error, identity_error(parallel, math.fsum(CAP_PARALLEL_F)))

    # PR2I5: F = q (E + v × B); magnetic force is perpendicular to v.
    lorentz_error = 0.0
    force = lorentz_vector(LORENTZ_Q_C, LORENTZ_V, LORENTZ_E, LORENTZ_B)
    magnetic = magnetic_force(LORENTZ_Q_C, LORENTZ_V, LORENTZ_B)
    expected = (
        LORENTZ_Q_C * (LORENTZ_E[0] + (LORENTZ_V[1] * LORENTZ_B[2] - LORENTZ_V[2] * LORENTZ_B[1])),
        LORENTZ_Q_C * (LORENTZ_E[1] + (LORENTZ_V[2] * LORENTZ_B[0] - LORENTZ_V[0] * LORENTZ_B[2])),
        LORENTZ_Q_C * (LORENTZ_E[2] + (LORENTZ_V[0] * LORENTZ_B[1] - LORENTZ_V[1] * LORENTZ_B[0])),
    )
    lorentz_error = max(lorentz_error, _vector_error(force, expected))
    lorentz_error = max(lorentz_error, identity_error(magnetic_power(LORENTZ_Q_C, LORENTZ_V, LORENTZ_B), 0.0))
    rebuilt = (
        LORENTZ_Q_C * LORENTZ_E[0] + magnetic[0],
        LORENTZ_Q_C * LORENTZ_E[1] + magnetic[1],
        LORENTZ_Q_C * LORENTZ_E[2] + magnetic[2],
    )
    lorentz_error = max(lorentz_error, _vector_error(force, rebuilt))

    # PR2I6: T_half = ln(2)/λ; two remaining-quantity forms; A = λ N.
    half_error = 0.0
    half = decay_half_life(DECAY_LAMBDA)
    half_error = max(half_error, identity_error(half, math.log(2.0) / DECAY_LAMBDA))
    for time in DECAY_TIMES_S:
        exponential = remaining_exponential(DECAY_N0, DECAY_LAMBDA, time)
        from_half = remaining_from_half_life(DECAY_N0, half, time)
        half_error = max(half_error, identity_error(exponential, DECAY_N0 * math.exp(-DECAY_LAMBDA * time)))
        half_error = max(half_error, identity_error(exponential, from_half))
        half_error = max(
            half_error,
            identity_error(decay_rate_activity(DECAY_LAMBDA, exponential), DECAY_LAMBDA * exponential),
        )
    half_error = max(
        half_error,
        identity_error(remaining_exponential(DECAY_N0, DECAY_LAMBDA, half), 0.5 * DECAY_N0),
    )

    # PR2I7: λ = h / p and nonrelativistic λ = h / sqrt(2 m K).
    broglie_error = identity_error(H_PLANCK, 6.62607015e-34)
    wavelength = broglie_wavelength(DE_BROGLIE_P)
    broglie_error = max(broglie_error, identity_error(wavelength, H_PLANCK / DE_BROGLIE_P))
    kinetic_wavelength = broglie_wavelength_kinetic(DE_BROGLIE_MASS_KG, DE_BROGLIE_K_J)
    broglie_error = max(
        broglie_error,
        identity_error(
            kinetic_wavelength, H_PLANCK / math.sqrt(2.0 * DE_BROGLIE_MASS_KG * DE_BROGLIE_K_J)
        ),
    )
    momentum_from_kinetic = math.sqrt(2.0 * DE_BROGLIE_MASS_KG * DE_BROGLIE_K_J)
    broglie_error = max(
        broglie_error, identity_error(kinetic_wavelength, broglie_wavelength(momentum_from_kinetic))
    )

    # PR2I8: A1 v1 = A2 v2.
    continuity_error = 0.0
    speed2 = continuity_speed(CONTINUITY_A1, CONTINUITY_V1, CONTINUITY_A2)
    flow1 = duct_flow_rate(CONTINUITY_A1, CONTINUITY_V1)
    flow2 = duct_flow_rate(CONTINUITY_A2, speed2)
    continuity_error = max(continuity_error, identity_error(flow1, flow2))
    continuity_error = max(
        continuity_error, identity_error(speed2, CONTINUITY_A1 * CONTINUITY_V1 / CONTINUITY_A2)
    )

    # PR2I9: a = v^2 / r = ω^2 r, F = m v^2 / r.
    centripetal_error = 0.0
    accel = inward_acceleration(CENTRIPETAL_V, CENTRIPETAL_R)
    omega = CENTRIPETAL_V / CENTRIPETAL_R
    accel_omega = inward_acceleration_omega(omega, CENTRIPETAL_R)
    force_c = inward_force(CENTRIPETAL_MASS_KG, CENTRIPETAL_V, CENTRIPETAL_R)
    centripetal_error = max(centripetal_error, identity_error(accel, CENTRIPETAL_V**2 / CENTRIPETAL_R))
    centripetal_error = max(centripetal_error, identity_error(accel, accel_omega))
    centripetal_error = max(
        centripetal_error,
        identity_error(
            inward_acceleration_omega(CENTRIPETAL_OMEGA, CENTRIPETAL_R),
            CENTRIPETAL_OMEGA**2 * CENTRIPETAL_R,
        ),
    )
    centripetal_error = max(
        centripetal_error, identity_error(force_c, CENTRIPETAL_MASS_KG * accel)
    )

    # PR2I10: ΔL = α L0 ΔT; isotropic β = 3 α.
    thermal_error = 0.0
    delta_l = linear_length_change(THERMAL_ALPHA, THERMAL_L0_M, THERMAL_DT_K)
    thermal_error = max(
        thermal_error, identity_error(delta_l, THERMAL_ALPHA * THERMAL_L0_M * THERMAL_DT_K)
    )
    beta = isotropic_volume_coefficient(THERMAL_ALPHA)
    thermal_error = max(thermal_error, identity_error(beta, 3.0 * THERMAL_ALPHA))
    delta_v = volume_length_change(THERMAL_V0_M3, THERMAL_DT_K, THERMAL_ALPHA)
    thermal_error = max(thermal_error, identity_error(delta_v, beta * THERMAL_V0_M3 * THERMAL_DT_K))

    # PR2I11: Q = m L.
    latent_error = 0.0
    heat = transition_heat(LATENT_MASS_KG, LATENT_L_J_PER_KG)
    latent_error = max(latent_error, identity_error(heat, LATENT_MASS_KG * LATENT_L_J_PER_KG))
    freeze = transition_heat(LATENT_MASS_KG, LATENT_L_FREEZE_J_PER_KG)
    latent_error = max(latent_error, identity_error(freeze, -heat))

    # PR2I12: v_rms, molecular and molar means, N_A = R / k_B.
    kinetic_error = identity_error(R_GAS, 8.314462618)
    kinetic_error = max(kinetic_error, identity_error(K_BOLTZMANN, 1.380649e-23))
    na = avogadro_from_gas_constants()
    kinetic_error = max(kinetic_error, identity_error(na, R_GAS / K_BOLTZMANN))
    v_rms = kinetic_rms_speed(KINETIC_T_K, KINETIC_M_KG_PER_MOL)
    kinetic_error = max(
        kinetic_error,
        identity_error(v_rms, math.sqrt(3.0 * R_GAS * KINETIC_T_K / KINETIC_M_KG_PER_MOL)),
    )
    molecular = molecular_mean_energy(KINETIC_T_K)
    molar = molar_mean_energy(KINETIC_T_K)
    kinetic_error = max(kinetic_error, identity_error(molecular, 1.5 * K_BOLTZMANN * KINETIC_T_K))
    kinetic_error = max(kinetic_error, identity_error(molar, 1.5 * R_GAS * KINETIC_T_K))
    kinetic_error = max(kinetic_error, identity_error(molar, na * molecular))

    # PR2I13: G = τ / γ, K = −ΔP / (ΔV / V); optional isotropic E checks.
    elastic_error = 0.0
    shear = modulus_shear(SHEAR_STRESS_PA, SHEAR_STRAIN)
    bulk = modulus_bulk(BULK_DP_PA, BULK_DV_M3, BULK_V_M3)
    elastic_error = max(elastic_error, identity_error(shear, SHEAR_STRESS_PA / SHEAR_STRAIN))
    elastic_error = max(
        elastic_error,
        identity_error(bulk, -BULK_DP_PA / (BULK_DV_M3 / BULK_V_M3)),
    )
    if not (shear > 0.0 and bulk > 0.0):
        elastic_error = max(elastic_error, 1.0)
    young_g = young_from_shear(shear, POISSON_NU)
    young_k = young_from_bulk(bulk, POISSON_NU)
    elastic_error = max(elastic_error, identity_error(young_g, 2.0 * shear * (1.0 + POISSON_NU)))
    elastic_error = max(elastic_error, identity_error(young_k, 3.0 * bulk * (1.0 - 2.0 * POISSON_NU)))

    # PR2I14: Cartesian 1/f = (n − 1) (1/R1 − 1/R2); biconvex R1 > 0, R2 < 0.
    lens_error = 0.0
    power = cartesian_lens_power(LENS_N, LENS_R1_M, LENS_R2_M)
    closed = (LENS_N - 1.0) * (1.0 / LENS_R1_M - 1.0 / LENS_R2_M)
    lens_error = max(lens_error, identity_error(power, closed))
    focal = cartesian_lens_focal_length(LENS_N, LENS_R1_M, LENS_R2_M)
    lens_error = max(lens_error, identity_error(focal, 1.0 / power))
    if not (LENS_R1_M > 0.0 and LENS_R2_M < 0.0 and focal > 0.0):
        lens_error = max(lens_error, 1.0)
    plano = cartesian_lens_power(LENS_N, LENS_PLANO_R1_M, math.inf)
    lens_error = max(lens_error, identity_error(plano, (LENS_N - 1.0) / LENS_PLANO_R1_M))

    # PR2I15: Q = (m_initial − m_final) c^2. Sample masses only.
    nuclear_error = identity_error(C_LIGHT, 299792458.0)
    delta_m = reaction_delta_mass(NUCLEAR_INITIAL_KG, NUCLEAR_FINAL_KG)
    q_value = reaction_energy_q(NUCLEAR_INITIAL_KG, NUCLEAR_FINAL_KG)
    nuclear_error = max(
        nuclear_error,
        identity_error(delta_m, math.fsum(NUCLEAR_INITIAL_KG) - math.fsum(NUCLEAR_FINAL_KG)),
    )
    nuclear_error = max(nuclear_error, identity_error(q_value, delta_m * C_LIGHT * C_LIGHT))
    endo_q = reaction_energy_q(NUCLEAR_ENDO_INITIAL_KG, NUCLEAR_ENDO_FINAL_KG)
    if not (q_value != 0.0 and endo_q < 0.0):
        nuclear_error = max(nuclear_error, 1.0)

    return {
        "gravity_error": gravity_error,
        "hooke_error": hooke_error,
        "hydro_error": hydro_error,
        "capacitor_error": capacitor_error,
        "lorentz_error": lorentz_error,
        "half_error": half_error,
        "broglie_error": broglie_error,
        "continuity_error": continuity_error,
        "centripetal_error": centripetal_error,
        "thermal_error": thermal_error,
        "latent_error": latent_error,
        "kinetic_error": kinetic_error,
        "elastic_error": elastic_error,
        "lens_error": lens_error,
        "nuclear_error": nuclear_error,
    }


CHECKS = (
    ("PR2I1", "gravity_error", 1e-12),
    ("PR2I2", "hooke_error", 1e-12),
    ("PR2I3", "hydro_error", 1e-12),
    ("PR2I4", "capacitor_error", 1e-12),
    ("PR2I5", "lorentz_error", 1e-12),
    ("PR2I6", "half_error", 1e-12),
    ("PR2I7", "broglie_error", 1e-12),
    ("PR2I8", "continuity_error", 1e-12),
    ("PR2I9", "centripetal_error", 1e-12),
    ("PR2I10", "thermal_error", 1e-12),
    ("PR2I11", "latent_error", 1e-12),
    ("PR2I12", "kinetic_error", 1e-12),
    ("PR2I13", "elastic_error", 1e-12),
    ("PR2I14", "lens_error", 1e-12),
    ("PR2I15", "nuclear_error", 1e-12),
)

SSIS_CHECKS = (
    ("PR2X1", "ssis_gravity_error", 1e-12),
    ("PR2X2", "ssis_hooke_error", 1e-12),
    ("PR2X3", "ssis_hydro_error", 1e-12),
    ("PR2X4", "ssis_capacitor_error", 1e-12),
    ("PR2X5", "ssis_lorentz_error", 1e-12),
    ("PR2X6", "ssis_half_error", 1e-12),
    ("PR2X7", "ssis_broglie_error", 1e-12),
    ("PR2X8", "ssis_continuity_error", 1e-12),
    ("PR2X9", "ssis_centripetal_error", 1e-12),
    ("PR2X10", "ssis_thermal_error", 1e-12),
    ("PR2X11", "ssis_latent_error", 1e-12),
    ("PR2X12", "ssis_kinetic_error", 1e-12),
    ("PR2X13", "ssis_elastic_error", 1e-12),
    ("PR2X14", "ssis_lens_error", 1e-12),
    ("PR2X15", "ssis_nuclear_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Load the fifteen SSIS physics-root-2 modules, or explain why not."""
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
        import ssislib.centripetal_reference as centripetal  # noqa: WPS433
        import ssislib.continuity_flow_reference as continuity  # noqa: WPS433
        import ssislib.de_broglie_reference as broglie  # noqa: WPS433
        import ssislib.elastic_moduli_reference as elastic  # noqa: WPS433
        import ssislib.hooke_law_reference as hooke  # noqa: WPS433
        import ssislib.hydrostatic_pressure_reference as hydro  # noqa: WPS433
        import ssislib.kinetic_theory_reference as kinetic  # noqa: WPS433
        import ssislib.latent_heat_reference as latent  # noqa: WPS433
        import ssislib.lensmaker_reference as lens  # noqa: WPS433
        import ssislib.lorentz_force_reference as lorentz  # noqa: WPS433
        import ssislib.newton_gravitation_reference as gravity  # noqa: WPS433
        import ssislib.nuclear_reaction_reference as nuclear  # noqa: WPS433
        import ssislib.parallel_plate_capacitor_reference as capacitor  # noqa: WPS433
        import ssislib.radioactive_half_life_reference as half  # noqa: WPS433
        import ssislib.thermal_expansion_reference as thermal  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS physics-root-2 modules: {exc}"
    return {
        "centripetal_reference": centripetal,
        "continuity_flow_reference": continuity,
        "de_broglie_reference": broglie,
        "elastic_moduli_reference": elastic,
        "hooke_law_reference": hooke,
        "hydrostatic_pressure_reference": hydro,
        "kinetic_theory_reference": kinetic,
        "latent_heat_reference": latent,
        "lensmaker_reference": lens,
        "lorentz_force_reference": lorentz,
        "newton_gravitation_reference": gravity,
        "nuclear_reaction_reference": nuclear,
        "parallel_plate_capacitor_reference": capacitor,
        "radioactive_half_life_reference": half,
        "thermal_expansion_reference": thermal,
    }, None


def _require(module: Any, name: str) -> Any:
    fn = getattr(module, name, None)
    if not callable(fn):
        raise RuntimeError(f"SSIS module is missing comparable function {name}")
    return fn


def ssis_crosscheck_row(modules: dict[str, Any]) -> dict[str, float]:
    """Compare local identities with SSIS closed forms.

    Aoi keeps the registered propositions. This only checks that the sibling
    values agree. It does not replace the stdlib --check.
    """
    errors: dict[str, float] = {}

    gravity = modules["newton_gravitation_reference"]
    try:
        force_fn = _require(gravity, "newton_gravitational_force")
        field_fn = _require(gravity, "newton_gravitational_field")
        potential_fn = _require(gravity, "newton_gravitational_potential")
        err = identity_error(float(getattr(gravity, "G_GRAV", G_GRAV)), G_GRAV)
        for mass1, mass2, separation in GRAVITY_SAMPLES:
            err = max(
                err,
                identity_error(
                    gravitational_force(mass1, mass2, separation),
                    float(force_fn(mass1, mass2, separation)),
                ),
            )
        err = max(
            err,
            identity_error(
                gravitational_field(GRAVITY_FIELD_MASS_KG, GRAVITY_FIELD_RADIUS_M),
                float(field_fn(GRAVITY_FIELD_MASS_KG, GRAVITY_FIELD_RADIUS_M)),
            ),
        )
        err = max(
            err,
            identity_error(
                gravitational_potential(GRAVITY_FIELD_MASS_KG, GRAVITY_FIELD_RADIUS_M),
                float(potential_fn(GRAVITY_FIELD_MASS_KG, GRAVITY_FIELD_RADIUS_M)),
            ),
        )
        errors["ssis_gravity_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_gravity_error"] = float("nan")
        print(f"warn SSIS gravitation: {exc}", file=sys.stderr)

    hooke = modules["hooke_law_reference"]
    try:
        force_fn = _require(hooke, "hooke_force")
        energy_fn = _require(hooke, "hooke_elastic_energy")
        err = 0.0
        for displacement in (HOOKE_X_M, HOOKE_X_COMPRESS_M, 0.0):
            err = max(
                err,
                identity_error(
                    hooke_restoring_force(HOOKE_K, displacement),
                    float(force_fn(HOOKE_K, displacement)),
                ),
            )
            err = max(
                err,
                identity_error(
                    hooke_energy(HOOKE_K, displacement),
                    float(energy_fn(HOOKE_K, displacement)),
                ),
            )
        errors["ssis_hooke_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_hooke_error"] = float("nan")
        print(f"warn SSIS Hooke: {exc}", file=sys.stderr)

    hydro = modules["hydrostatic_pressure_reference"]
    try:
        pressure_fn = _require(hydro, "hydrostatic_pressure")
        err = identity_error(
            float(getattr(hydro, "STANDARD_GRAVITY_MPS2", STANDARD_GRAVITY_MPS2)),
            STANDARD_GRAVITY_MPS2,
        )
        for depth in HYDRO_DEPTHS_M:
            err = max(
                err,
                identity_error(
                    hydrostatic_column_pressure(HYDRO_P0_PA, HYDRO_DENSITY, depth),
                    float(pressure_fn(HYDRO_P0_PA, HYDRO_DENSITY, depth)),
                ),
            )
        errors["ssis_hydro_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_hydro_error"] = float("nan")
        print(f"warn SSIS hydrostatic: {exc}", file=sys.stderr)

    capacitor = modules["parallel_plate_capacitor_reference"]
    try:
        cap_fn = _require(capacitor, "parallel_plate_capacitance")
        charge_fn = _require(capacitor, "capacitor_charge")
        energy_v_fn = _require(capacitor, "capacitor_energy_from_voltage")
        energy_q_fn = _require(capacitor, "capacitor_energy_from_charge")
        series_fn = _require(capacitor, "series_capacitance")
        parallel_fn = _require(capacitor, "parallel_capacitance")
        err = identity_error(float(getattr(capacitor, "EPSILON_0", EPSILON_0)), EPSILON_0)
        local_c = plate_capacitance(CAP_AREA_M2, CAP_GAP_M, CAP_KAPPA)
        sibling_c = float(cap_fn(CAP_AREA_M2, CAP_GAP_M, CAP_KAPPA))
        err = max(err, identity_error(local_c, sibling_c))
        err = max(
            err,
            identity_error(
                plate_capacitance(CAP_AREA_M2, CAP_GAP_M),
                float(cap_fn(CAP_AREA_M2, CAP_GAP_M)),
            ),
        )
        local_q = capacitor_stored_charge(local_c, CAP_VOLTAGE_V)
        sibling_q = float(charge_fn(sibling_c, CAP_VOLTAGE_V))
        err = max(err, identity_error(local_q, sibling_q))
        err = max(
            err,
            identity_error(
                capacitor_energy_voltage(local_c, CAP_VOLTAGE_V),
                float(energy_v_fn(sibling_c, CAP_VOLTAGE_V)),
            ),
        )
        err = max(
            err,
            identity_error(
                capacitor_energy_charge(local_q, local_c),
                float(energy_q_fn(sibling_q, sibling_c)),
            ),
        )
        err = max(
            err,
            identity_error(series_capacitors(CAP_SERIES_F), float(series_fn(CAP_SERIES_F))),
        )
        err = max(
            err,
            identity_error(
                parallel_capacitors(CAP_PARALLEL_F), float(parallel_fn(CAP_PARALLEL_F))
            ),
        )
        errors["ssis_capacitor_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_capacitor_error"] = float("nan")
        print(f"warn SSIS capacitor: {exc}", file=sys.stderr)

    lorentz = modules["lorentz_force_reference"]
    try:
        force_fn = _require(lorentz, "lorentz_force")
        magnetic_fn = _require(lorentz, "lorentz_magnetic_force")
        power_fn = _require(lorentz, "magnetic_force_dot_velocity")
        local_force = lorentz_vector(LORENTZ_Q_C, LORENTZ_V, LORENTZ_E, LORENTZ_B)
        sibling_force = tuple(float(component) for component in force_fn(LORENTZ_Q_C, LORENTZ_V, LORENTZ_E, LORENTZ_B))
        err = _vector_error(local_force, sibling_force)  # type: ignore[arg-type]
        local_magnetic = magnetic_force(LORENTZ_Q_C, LORENTZ_V, LORENTZ_B)
        sibling_magnetic = tuple(float(component) for component in magnetic_fn(LORENTZ_Q_C, LORENTZ_V, LORENTZ_B))
        err = max(err, _vector_error(local_magnetic, sibling_magnetic))  # type: ignore[arg-type]
        err = max(
            err,
            identity_error(
                magnetic_power(LORENTZ_Q_C, LORENTZ_V, LORENTZ_B),
                float(power_fn(LORENTZ_Q_C, LORENTZ_V, LORENTZ_B)),
            ),
        )
        err = max(err, identity_error(float(power_fn(LORENTZ_Q_C, LORENTZ_V, LORENTZ_B)), 0.0))
        errors["ssis_lorentz_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_lorentz_error"] = float("nan")
        print(f"warn SSIS Lorentz: {exc}", file=sys.stderr)

    half = modules["radioactive_half_life_reference"]
    try:
        half_fn = _require(half, "half_life")
        remain_fn = _require(half, "remaining_quantity")
        remain_half_fn = _require(half, "remaining_quantity_from_half_life")
        activity_fn = _require(half, "decay_activity")
        local_half = decay_half_life(DECAY_LAMBDA)
        sibling_half = float(half_fn(DECAY_LAMBDA))
        err = identity_error(local_half, sibling_half)
        for time in DECAY_TIMES_S:
            local_n = remaining_exponential(DECAY_N0, DECAY_LAMBDA, time)
            err = max(err, identity_error(local_n, float(remain_fn(DECAY_N0, DECAY_LAMBDA, time))))
            err = max(
                err,
                identity_error(
                    remaining_from_half_life(DECAY_N0, local_half, time),
                    float(remain_half_fn(DECAY_N0, sibling_half, time)),
                ),
            )
            err = max(
                err,
                identity_error(
                    decay_rate_activity(DECAY_LAMBDA, local_n),
                    float(activity_fn(DECAY_LAMBDA, local_n)),
                ),
            )
        errors["ssis_half_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_half_error"] = float("nan")
        print(f"warn SSIS half-life: {exc}", file=sys.stderr)

    broglie = modules["de_broglie_reference"]
    try:
        wave_fn = _require(broglie, "de_broglie_wavelength")
        kinetic_fn = _require(broglie, "de_broglie_wavelength_from_kinetic_energy")
        err = identity_error(float(getattr(broglie, "H_PLANCK", H_PLANCK)), H_PLANCK)
        err = max(
            err,
            identity_error(broglie_wavelength(DE_BROGLIE_P), float(wave_fn(DE_BROGLIE_P))),
        )
        err = max(
            err,
            identity_error(
                broglie_wavelength_kinetic(DE_BROGLIE_MASS_KG, DE_BROGLIE_K_J),
                float(kinetic_fn(DE_BROGLIE_MASS_KG, DE_BROGLIE_K_J)),
            ),
        )
        errors["ssis_broglie_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_broglie_error"] = float("nan")
        print(f"warn SSIS de Broglie: {exc}", file=sys.stderr)

    continuity = modules["continuity_flow_reference"]
    try:
        flow_fn = _require(continuity, "volume_flow_rate")
        missing_fn = _require(continuity, "continuity_missing_speed")
        local_v2 = continuity_speed(CONTINUITY_A1, CONTINUITY_V1, CONTINUITY_A2)
        sibling_v2 = float(missing_fn(CONTINUITY_A1, CONTINUITY_V1, CONTINUITY_A2))
        err = identity_error(local_v2, sibling_v2)
        err = max(
            err,
            identity_error(
                duct_flow_rate(CONTINUITY_A1, CONTINUITY_V1),
                float(flow_fn(CONTINUITY_A1, CONTINUITY_V1)),
            ),
        )
        err = max(
            err,
            identity_error(
                duct_flow_rate(CONTINUITY_A2, local_v2),
                float(flow_fn(CONTINUITY_A2, sibling_v2)),
            ),
        )
        errors["ssis_continuity_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_continuity_error"] = float("nan")
        print(f"warn SSIS continuity: {exc}", file=sys.stderr)

    centripetal = modules["centripetal_reference"]
    try:
        accel_fn = _require(centripetal, "centripetal_acceleration")
        omega_fn = _require(centripetal, "centripetal_acceleration_from_omega")
        force_fn = _require(centripetal, "centripetal_force")
        err = identity_error(
            inward_acceleration(CENTRIPETAL_V, CENTRIPETAL_R),
            float(accel_fn(CENTRIPETAL_V, CENTRIPETAL_R)),
        )
        err = max(
            err,
            identity_error(
                inward_acceleration_omega(CENTRIPETAL_OMEGA, CENTRIPETAL_R),
                float(omega_fn(CENTRIPETAL_OMEGA, CENTRIPETAL_R)),
            ),
        )
        err = max(
            err,
            identity_error(
                inward_force(CENTRIPETAL_MASS_KG, CENTRIPETAL_V, CENTRIPETAL_R),
                float(force_fn(CENTRIPETAL_MASS_KG, CENTRIPETAL_V, CENTRIPETAL_R)),
            ),
        )
        errors["ssis_centripetal_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_centripetal_error"] = float("nan")
        print(f"warn SSIS centripetal: {exc}", file=sys.stderr)

    thermal = modules["thermal_expansion_reference"]
    try:
        linear_fn = _require(thermal, "linear_expansion")
        volume_fn = _require(thermal, "volume_expansion")
        err = identity_error(
            linear_length_change(THERMAL_ALPHA, THERMAL_L0_M, THERMAL_DT_K),
            float(linear_fn(THERMAL_ALPHA, THERMAL_L0_M, THERMAL_DT_K)),
        )
        local_dv = volume_length_change(THERMAL_V0_M3, THERMAL_DT_K, THERMAL_ALPHA)
        sibling_dv = float(
            volume_fn(THERMAL_V0_M3, THERMAL_DT_K, linear_coefficient_per_k=THERMAL_ALPHA)
        )
        err = max(err, identity_error(local_dv, sibling_dv))
        err = max(
            err,
            identity_error(
                sibling_dv,
                isotropic_volume_coefficient(THERMAL_ALPHA) * THERMAL_V0_M3 * THERMAL_DT_K,
            ),
        )
        errors["ssis_thermal_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_thermal_error"] = float("nan")
        print(f"warn SSIS thermal expansion: {exc}", file=sys.stderr)

    latent = modules["latent_heat_reference"]
    try:
        heat_fn = _require(latent, "latent_heat")
        err = identity_error(
            transition_heat(LATENT_MASS_KG, LATENT_L_J_PER_KG),
            float(heat_fn(LATENT_MASS_KG, LATENT_L_J_PER_KG)),
        )
        err = max(
            err,
            identity_error(
                transition_heat(LATENT_MASS_KG, LATENT_L_FREEZE_J_PER_KG),
                float(heat_fn(LATENT_MASS_KG, LATENT_L_FREEZE_J_PER_KG)),
            ),
        )
        errors["ssis_latent_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_latent_error"] = float("nan")
        print(f"warn SSIS latent heat: {exc}", file=sys.stderr)

    kinetic = modules["kinetic_theory_reference"]
    try:
        na_fn = _require(kinetic, "avogadro_number")
        rms_fn = _require(kinetic, "rms_speed")
        molecular_fn = _require(kinetic, "mean_molecular_translational_energy")
        molar_fn = _require(kinetic, "molar_mean_translational_energy")
        err = identity_error(float(getattr(kinetic, "R_GAS", R_GAS)), R_GAS)
        err = max(err, identity_error(float(getattr(kinetic, "K_BOLTZMANN", K_BOLTZMANN)), K_BOLTZMANN))
        err = max(err, identity_error(avogadro_from_gas_constants(), float(na_fn())))
        err = max(
            err,
            identity_error(
                kinetic_rms_speed(KINETIC_T_K, KINETIC_M_KG_PER_MOL),
                float(rms_fn(KINETIC_T_K, KINETIC_M_KG_PER_MOL)),
            ),
        )
        err = max(
            err,
            identity_error(molecular_mean_energy(KINETIC_T_K), float(molecular_fn(KINETIC_T_K))),
        )
        err = max(err, identity_error(molar_mean_energy(KINETIC_T_K), float(molar_fn(KINETIC_T_K))))
        errors["ssis_kinetic_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_kinetic_error"] = float("nan")
        print(f"warn SSIS kinetic theory: {exc}", file=sys.stderr)

    elastic = modules["elastic_moduli_reference"]
    try:
        shear_fn = _require(elastic, "shear_modulus")
        bulk_fn = _require(elastic, "bulk_modulus")
        young_g_fn = _require(elastic, "isotropic_young_from_shear")
        young_k_fn = _require(elastic, "isotropic_young_from_bulk")
        local_g = modulus_shear(SHEAR_STRESS_PA, SHEAR_STRAIN)
        local_k = modulus_bulk(BULK_DP_PA, BULK_DV_M3, BULK_V_M3)
        sibling_g = float(shear_fn(SHEAR_STRESS_PA, SHEAR_STRAIN))
        sibling_k = float(bulk_fn(BULK_DP_PA, BULK_DV_M3, BULK_V_M3))
        err = identity_error(local_g, sibling_g)
        err = max(err, identity_error(local_k, sibling_k))
        err = max(
            err,
            identity_error(young_from_shear(local_g, POISSON_NU), float(young_g_fn(sibling_g, POISSON_NU))),
        )
        err = max(
            err,
            identity_error(young_from_bulk(local_k, POISSON_NU), float(young_k_fn(sibling_k, POISSON_NU))),
        )
        errors["ssis_elastic_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_elastic_error"] = float("nan")
        print(f"warn SSIS elastic moduli: {exc}", file=sys.stderr)

    lens = modules["lensmaker_reference"]
    try:
        power_fn = _require(lens, "lensmaker_power")
        focal_fn = _require(lens, "lensmaker_focal_length")
        err = identity_error(
            cartesian_lens_power(LENS_N, LENS_R1_M, LENS_R2_M),
            float(power_fn(LENS_N, LENS_R1_M, LENS_R2_M)),
        )
        err = max(
            err,
            identity_error(
                cartesian_lens_focal_length(LENS_N, LENS_R1_M, LENS_R2_M),
                float(focal_fn(LENS_N, LENS_R1_M, LENS_R2_M)),
            ),
        )
        err = max(
            err,
            identity_error(
                cartesian_lens_power(LENS_N, LENS_PLANO_R1_M, math.inf),
                float(power_fn(LENS_N, LENS_PLANO_R1_M, math.inf)),
            ),
        )
        if not (float(focal_fn(LENS_N, LENS_R1_M, LENS_R2_M)) > 0.0):
            err = max(err, 1.0)
        errors["ssis_lens_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_lens_error"] = float("nan")
        print(f"warn SSIS lensmaker: {exc}", file=sys.stderr)

    nuclear = modules["nuclear_reaction_reference"]
    try:
        mass_fn = _require(nuclear, "reaction_mass_change")
        q_fn = _require(nuclear, "reaction_q_value")
        err = identity_error(float(getattr(nuclear, "C_LIGHT", C_LIGHT)), C_LIGHT)
        err = max(
            err,
            identity_error(
                reaction_delta_mass(NUCLEAR_INITIAL_KG, NUCLEAR_FINAL_KG),
                float(mass_fn(NUCLEAR_INITIAL_KG, NUCLEAR_FINAL_KG)),
            ),
        )
        err = max(
            err,
            identity_error(
                reaction_energy_q(NUCLEAR_INITIAL_KG, NUCLEAR_FINAL_KG),
                float(q_fn(NUCLEAR_INITIAL_KG, NUCLEAR_FINAL_KG)),
            ),
        )
        err = max(
            err,
            identity_error(
                reaction_energy_q(NUCLEAR_ENDO_INITIAL_KG, NUCLEAR_ENDO_FINAL_KG),
                float(q_fn(NUCLEAR_ENDO_INITIAL_KG, NUCLEAR_ENDO_FINAL_KG)),
            ),
        )
        errors["ssis_nuclear_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_nuclear_error"] = float("nan")
        print(f"warn SSIS nuclear Q-value: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with the fifteen physics-root-2 reference modules "
            f"(optional; preferred SHA {SSIS_PHYSICS_ROOT_2_SHA[:8]}, PR #323 merge)"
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
                print("skip/partial SSIS: physics-root-2 modules have no comparable names")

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
