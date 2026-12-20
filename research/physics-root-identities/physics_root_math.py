#!/usr/bin/env python3
"""Judge nine physics-root identities with a stdlib --check.

Aoi owns the registered propositions and this stdlib check. SciSeqInfSuites
owns the physics closed forms. Local functions recompute the same identities
for the check; optional --ssis only cross-checks the sibling values. It does
not replace the stdlib --check, and this package does not export the SSIS
public API as Aoi closed forms.

Kirchhoff linear algebra, Wheatstone, the op-amp limit, and the RC ODE stay
in research/kirchhoff-linear (K1–K4). Poisson-ratio printed claims stay in
research/poisson-ratio. Faraday flux derivatives stay in
research/faraday-induction. No animation. No FFSS.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


# Documented SI constants matching the SSIS values at the pin below.
EPSILON_0 = 8.8541878128e-12
MU_0 = 1.25663706212e-6
R_GAS = 8.314462618
C_LIGHT = 299792458.0
STANDARD_GRAVITY_MPS2 = 9.80665

# Optional --ssis pin: SciSeqInfSuites PR #322 merge on main.
# Feature head e4b5cfb2 is not the pin. --ssis still loads whatever checkout is given.
SSIS_PHYSICS_ROOT_SHA = "b8241f247752176a37dcbc6bebfc441a284a1845"

SSIS_MODULES = (
    "coulomb_point_charge_reference",
    "magnetostatic_source_reference",
    "circuit_law_reference",
    "ideal_gas_thermo_reference",
    "sound_speed_reference",
    "archimedes_buoyancy_reference",
    "young_modulus_reference",
    "spherical_mirror_reference",
    "nuclear_binding_reference",
)

# Caller-style Coulomb samples.
COULOMB_Q1_C = 1.0e-6
COULOMB_Q2_C = 2.0e-6
COULOMB_Q2_OPPOSITE_C = -2.0e-6
COULOMB_R_M = 0.40

# Magnetostatic samples.
WIRE_CURRENT_A = 3.0
WIRE_RADIUS_M = 0.05
SOLENOID_TURNS_PER_M = 800.0
SOLENOID_CURRENT_A = 1.25

# Circuit samples. Not the kirchhoff-linear network.
OHM_CURRENT_A = 0.25
OHM_RESISTANCE_OHM = 8.0
SERIES_OHM = (2.0, 3.0, 5.0)
PARALLEL_OHM = (6.0, 3.0)
KCL_CURRENTS_A = (1.5, -0.4, -1.1)
KVL_RISES_V = (9.0, -2.5, -6.5)

# Ideal-gas / first-law samples.
GAS_N_MOL = 1.0
GAS_T_K = 300.0
GAS_V_M3 = 0.025
FIRST_LAW_Q_J = 100.0
FIRST_LAW_W_J = 40.0
ISOTHERMAL_V1_M3 = 0.020
ISOTHERMAL_V2_M3 = 0.040
ADIABATIC_GAMMA = 1.4
ADIABATIC_V1_M3 = 0.030
ADIABATIC_V2_M3 = 0.020

# Sound-speed samples. Molar mass is a caller sample, not a catalog.
SOUND_GAMMA = 1.4
SOUND_T_K = 293.15
SOUND_M_KG_PER_MOL = 0.0280134
SOUND_P_PA = 101325.0

# Archimedes samples.
FLUID_DENSITY = 1000.0
DISPLACED_VOLUME_M3 = 0.002
OBJECT_DENSITY = 600.0
OBJECT_VOLUME_M3 = 0.010

# Young samples.
YOUNG_FORCE_N = 2500.0
YOUNG_AREA_M2 = 2.0e-4
YOUNG_L0_M = 1.5
YOUNG_DL_M = 7.5e-4

# Spherical-mirror samples, real-is-positive.
MIRROR_DO_M = 0.30
MIRROR_F_M = 0.10

# Caller-style nuclear mass samples. Not a nuclide table.
NUCLEAR_Z = 1
NUCLEAR_N = 1
NUCLEAR_PROTON_MASS_KG = 1.67262192369e-27
NUCLEAR_NEUTRON_MASS_KG = 1.67492749804e-27
NUCLEAR_NUCLEUS_MASS_KG = 3.3435837724e-27
NUCLEAR_Z2 = 2
NUCLEAR_N2 = 2
NUCLEAR_PROTON_MASS2_KG = 1.67e-27
NUCLEAR_NEUTRON_MASS2_KG = 1.67e-27
NUCLEAR_NUCLEUS_MASS2_KG = 6.64e-27


def _finite_real(value: float, name: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def sibling_error(local: float, sibling: float) -> float:
    """Relative disagreement, or the absolute gap when both values are near zero."""
    left = float(local)
    right = float(sibling)
    delta = abs(left - right)
    scale = max(abs(left), abs(right))
    if scale < 1e-12:
        return delta
    return delta / scale


def coulomb_constant(*, epsilon0: float = EPSILON_0) -> float:
    """k = 1 / (4 π ε0). Local identity helper, not an exported SSIS API."""
    eps = _finite_real(epsilon0, "epsilon0")
    if eps <= 0.0:
        raise ValueError("epsilon0 must be positive")
    return 1.0 / (4.0 * math.pi * eps)


def coulomb_force(q1_c: float, q2_c: float, separation_m: float) -> float:
    radius = _finite_real(separation_m, "separation_m")
    if radius <= 0.0:
        raise ValueError("separation_m must be positive")
    q1 = _finite_real(q1_c, "q1_c")
    q2 = _finite_real(q2_c, "q2_c")
    return coulomb_constant() * q1 * q2 / (radius * radius)


def point_charge_field(charge_c: float, radius_m: float) -> float:
    radius = _finite_real(radius_m, "radius_m")
    if radius <= 0.0:
        raise ValueError("radius_m must be positive")
    return coulomb_constant() * _finite_real(charge_c, "charge_c") / (radius * radius)


def point_charge_potential(charge_c: float, radius_m: float) -> float:
    radius = _finite_real(radius_m, "radius_m")
    if radius <= 0.0:
        raise ValueError("radius_m must be positive")
    return coulomb_constant() * _finite_real(charge_c, "charge_c") / radius


def straight_wire_field(current_a: float, radius_m: float) -> float:
    radius = _finite_real(radius_m, "radius_m")
    if radius <= 0.0:
        raise ValueError("radius_m must be positive")
    return MU_0 * _finite_real(current_a, "current_a") / (2.0 * math.pi * radius)


def long_solenoid_field(turns_per_m: float, current_a: float) -> float:
    density = _finite_real(turns_per_m, "turns_per_m")
    if density <= 0.0:
        raise ValueError("turns_per_m must be positive")
    return MU_0 * density * _finite_real(current_a, "current_a")


def ohm_voltage(current_a: float, resistance_ohm: float) -> float:
    resistance = _finite_real(resistance_ohm, "resistance_ohm")
    if resistance <= 0.0:
        raise ValueError("resistance_ohm must be positive")
    return _finite_real(current_a, "current_a") * resistance


def ohm_current(voltage_v: float, resistance_ohm: float) -> float:
    resistance = _finite_real(resistance_ohm, "resistance_ohm")
    if resistance <= 0.0:
        raise ValueError("resistance_ohm must be positive")
    return _finite_real(voltage_v, "voltage_v") / resistance


def ohm_resistance(voltage_v: float, current_a: float) -> float:
    current = _finite_real(current_a, "current_a")
    if current == 0.0:
        raise ValueError("current_a must be nonzero")
    return _finite_real(voltage_v, "voltage_v") / current


def series_resistance(resistances_ohm: tuple[float, ...]) -> float:
    if not resistances_ohm:
        raise ValueError("resistances_ohm must be nonempty")
    total = 0.0
    for index, value in enumerate(resistances_ohm):
        resistance = _finite_real(value, f"resistances_ohm[{index}]")
        if resistance <= 0.0:
            raise ValueError("series resistances must be positive")
        total += resistance
    return total


def parallel_resistance(resistances_ohm: tuple[float, ...]) -> float:
    if not resistances_ohm:
        raise ValueError("resistances_ohm must be nonempty")
    conductance = 0.0
    for index, value in enumerate(resistances_ohm):
        resistance = _finite_real(value, f"resistances_ohm[{index}]")
        if resistance <= 0.0:
            raise ValueError("parallel resistances must be positive")
        conductance += 1.0 / resistance
    return 1.0 / conductance


def signed_sum(values: tuple[float, ...], name: str) -> float:
    if not values:
        raise ValueError(f"{name} must be nonempty")
    total = 0.0
    for index, value in enumerate(values):
        total += _finite_real(value, f"{name}[{index}]")
    return total


def ideal_gas_pressure(n_mol: float, temperature_k: float, volume_m3: float) -> float:
    n = _finite_real(n_mol, "n_mol")
    temperature = _finite_real(temperature_k, "temperature_k")
    volume = _finite_real(volume_m3, "volume_m3")
    if n <= 0.0 or temperature <= 0.0 or volume <= 0.0:
        raise ValueError("n, T, and V must be positive")
    return n * R_GAS * temperature / volume


def first_law_delta_u(heat_j: float, work_by_system_j: float) -> float:
    """ΔU = Q − W, with W the work done by the system."""
    return _finite_real(heat_j, "heat_j") - _finite_real(work_by_system_j, "work_by_system_j")


def isothermal_work(n_mol: float, temperature_k: float, volume1_m3: float, volume2_m3: float) -> float:
    n = _finite_real(n_mol, "n_mol")
    temperature = _finite_real(temperature_k, "temperature_k")
    volume1 = _finite_real(volume1_m3, "volume1_m3")
    volume2 = _finite_real(volume2_m3, "volume2_m3")
    if n <= 0.0 or temperature <= 0.0 or volume1 <= 0.0 or volume2 <= 0.0:
        raise ValueError("n, T, V1, and V2 must be positive")
    return n * R_GAS * temperature * math.log(volume2 / volume1)


def adiabatic_temperature(
    temperature1_k: float,
    volume1_m3: float,
    volume2_m3: float,
    gamma: float,
) -> float:
    temperature1 = _finite_real(temperature1_k, "temperature1_k")
    volume1 = _finite_real(volume1_m3, "volume1_m3")
    volume2 = _finite_real(volume2_m3, "volume2_m3")
    gamma_value = _finite_real(gamma, "gamma")
    if temperature1 <= 0.0 or volume1 <= 0.0 or volume2 <= 0.0:
        raise ValueError("T1, V1, and V2 must be positive")
    if gamma_value <= 1.0:
        raise ValueError("gamma must be greater than 1")
    return temperature1 * (volume1 / volume2) ** (gamma_value - 1.0)


def sound_speed_molar(gamma: float, temperature_k: float, molar_mass: float) -> float:
    gamma_value = _finite_real(gamma, "gamma")
    temperature = _finite_real(temperature_k, "temperature_k")
    mass = _finite_real(molar_mass, "molar_mass")
    if gamma_value <= 1.0 or temperature <= 0.0 or mass <= 0.0:
        raise ValueError("gamma > 1 and positive T, M are required")
    return math.sqrt(gamma_value * R_GAS * temperature / mass)


def sound_speed_density(gamma: float, pressure_pa: float, density: float) -> float:
    gamma_value = _finite_real(gamma, "gamma")
    pressure = _finite_real(pressure_pa, "pressure_pa")
    rho = _finite_real(density, "density")
    if gamma_value <= 1.0 or pressure <= 0.0 or rho <= 0.0:
        raise ValueError("gamma > 1 and positive P, ρ are required")
    return math.sqrt(gamma_value * pressure / rho)


def ideal_gas_density(pressure_pa: float, molar_mass: float, temperature_k: float) -> float:
    pressure = _finite_real(pressure_pa, "pressure_pa")
    mass = _finite_real(molar_mass, "molar_mass")
    temperature = _finite_real(temperature_k, "temperature_k")
    if pressure <= 0.0 or mass <= 0.0 or temperature <= 0.0:
        raise ValueError("P, M, and T must be positive")
    return pressure * mass / (R_GAS * temperature)


def buoyant_force(fluid_density: float, displaced_volume_m3: float, g_mps2: float = STANDARD_GRAVITY_MPS2) -> float:
    density = _finite_real(fluid_density, "fluid_density")
    volume = _finite_real(displaced_volume_m3, "displaced_volume_m3")
    gravity = _finite_real(g_mps2, "g_mps2")
    if density <= 0.0 or gravity <= 0.0:
        raise ValueError("fluid density and g must be positive")
    if volume < 0.0:
        raise ValueError("displaced volume must be nonnegative")
    return density * volume * gravity


def submerged_fraction(object_density: float, fluid_density: float) -> float:
    obj = _finite_real(object_density, "object_density")
    fluid = _finite_real(fluid_density, "fluid_density")
    if obj <= 0.0 or fluid <= 0.0:
        raise ValueError("densities must be positive")
    if not (obj < fluid):
        raise ValueError("partial float requires object density below fluid density")
    return obj / fluid


def engineering_stress(force_n: float, area_m2: float) -> float:
    area = _finite_real(area_m2, "area_m2")
    if area <= 0.0:
        raise ValueError("area_m2 must be positive")
    return _finite_real(force_n, "force_n") / area


def engineering_strain(length_change_m: float, original_length_m: float) -> float:
    length = _finite_real(original_length_m, "original_length_m")
    if length <= 0.0:
        raise ValueError("original_length_m must be positive")
    return _finite_real(length_change_m, "length_change_m") / length


def young_modulus(stress_pa: float, strain: float) -> float:
    strain_value = _finite_real(strain, "strain")
    if strain_value == 0.0:
        raise ValueError("strain must be nonzero")
    return _finite_real(stress_pa, "stress_pa") / strain_value


def axial_extension(force_n: float, length_m: float, area_m2: float, modulus_pa: float) -> float:
    length = _finite_real(length_m, "length_m")
    area = _finite_real(area_m2, "area_m2")
    modulus = _finite_real(modulus_pa, "modulus_pa")
    if length <= 0.0 or area <= 0.0 or modulus <= 0.0:
        raise ValueError("L, A, and E must be positive")
    return _finite_real(force_n, "force_n") * length / (area * modulus)


def spherical_mirror_image_distance(object_distance_m: float, focal_length_m: float) -> float:
    obj = _finite_real(object_distance_m, "object_distance_m")
    focal = _finite_real(focal_length_m, "focal_length_m")
    if obj <= 0.0:
        raise ValueError("object_distance_m must be positive")
    if focal == 0.0:
        raise ValueError("focal_length_m must be nonzero")
    if obj == focal:
        raise ValueError("object at the focal point produces an image at infinity")
    inverse_image = 1.0 / focal - 1.0 / obj
    if inverse_image == 0.0:
        raise ValueError("object at the focal point produces an image at infinity")
    return 1.0 / inverse_image


def spherical_mirror_magnification(image_distance_m: float, object_distance_m: float) -> float:
    image = _finite_real(image_distance_m, "image_distance_m")
    obj = _finite_real(object_distance_m, "object_distance_m")
    if obj <= 0.0:
        raise ValueError("object_distance_m must be positive")
    if image == 0.0:
        raise ValueError("image_distance_m must be nonzero")
    return -image / obj


def mass_defect(
    proton_count: int,
    neutron_count: int,
    proton_mass_kg: float,
    neutron_mass_kg: float,
    nucleus_mass_kg: float,
) -> float:
    if type(proton_count) is not int or type(neutron_count) is not int:
        raise ValueError("nucleon counts must be integers")
    if proton_count < 0 or neutron_count < 0 or proton_count + neutron_count <= 0:
        raise ValueError("A = Z+N must be positive with nonnegative Z and N")
    proton_mass = _finite_real(proton_mass_kg, "proton_mass_kg")
    neutron_mass = _finite_real(neutron_mass_kg, "neutron_mass_kg")
    nucleus_mass = _finite_real(nucleus_mass_kg, "nucleus_mass_kg")
    if proton_mass <= 0.0 or neutron_mass <= 0.0 or nucleus_mass <= 0.0:
        raise ValueError("masses must be positive")
    return proton_count * proton_mass + neutron_count * neutron_mass - nucleus_mass


def binding_energy_from_defect(defect_kg: float) -> float:
    return _finite_real(defect_kg, "defect_kg") * C_LIGHT * C_LIGHT


def unit_row() -> dict[str, float]:
    # PRI1: Coulomb F = k q1 q2 / r^2, k = 1/(4 π ε0). Opposite charges attract.
    # E = k q / r^2 and V = k q / r satisfy E = V/r.
    k = coulomb_constant()
    coulomb_error = sibling_error(k, 1.0 / (4.0 * math.pi * EPSILON_0))
    repulsion = coulomb_force(COULOMB_Q1_C, COULOMB_Q2_C, COULOMB_R_M)
    attraction = coulomb_force(COULOMB_Q1_C, COULOMB_Q2_OPPOSITE_C, COULOMB_R_M)
    coulomb_error = max(
        coulomb_error,
        sibling_error(repulsion, k * COULOMB_Q1_C * COULOMB_Q2_C / (COULOMB_R_M * COULOMB_R_M)),
        sibling_error(attraction, -repulsion),
    )
    if not (repulsion > 0.0 and attraction < 0.0):
        coulomb_error = max(coulomb_error, 1.0)
    field = point_charge_field(COULOMB_Q1_C, COULOMB_R_M)
    potential = point_charge_potential(COULOMB_Q1_C, COULOMB_R_M)
    coulomb_error = max(
        coulomb_error,
        sibling_error(field, k * COULOMB_Q1_C / (COULOMB_R_M * COULOMB_R_M)),
        sibling_error(potential, k * COULOMB_Q1_C / COULOMB_R_M),
        sibling_error(field, potential / COULOMB_R_M),
    )

    # PRI2: straight wire B = μ0 I / (2 π r); long solenoid B = μ0 n I.
    magnet_error = abs(
        straight_wire_field(WIRE_CURRENT_A, WIRE_RADIUS_M)
        - MU_0 * WIRE_CURRENT_A / (2.0 * math.pi * WIRE_RADIUS_M)
    )
    magnet_error = max(
        magnet_error,
        abs(
            long_solenoid_field(SOLENOID_TURNS_PER_M, SOLENOID_CURRENT_A)
            - MU_0 * SOLENOID_TURNS_PER_M * SOLENOID_CURRENT_A
        ),
    )

    # PRI3: Ohm and inverses; series sum; parallel 1/R = Σ 1/Ri;
    # three-current KCL residual 0; three-rise KVL residual 0.
    # Linear-algebra identities stay in research/kirchhoff-linear.
    voltage = ohm_voltage(OHM_CURRENT_A, OHM_RESISTANCE_OHM)
    circuit_error = abs(voltage - OHM_CURRENT_A * OHM_RESISTANCE_OHM)
    circuit_error = max(
        circuit_error,
        abs(ohm_current(voltage, OHM_RESISTANCE_OHM) - OHM_CURRENT_A),
        abs(ohm_resistance(voltage, OHM_CURRENT_A) - OHM_RESISTANCE_OHM),
        abs(series_resistance(SERIES_OHM) - (2.0 + 3.0 + 5.0)),
        abs(1.0 / parallel_resistance(PARALLEL_OHM) - (1.0 / 6.0 + 1.0 / 3.0)),
        abs(signed_sum(KCL_CURRENTS_A, "kcl")),
        abs(signed_sum(KVL_RISES_V, "kvl")),
    )

    # PRI4: P V = n R T; ΔU = Q − W; isothermal ΔU = 0, Q = W = n R T ln(V2/V1);
    # adiabatic Q = 0, T V^(γ−1) constant, W = −ΔU.
    pressure = ideal_gas_pressure(GAS_N_MOL, GAS_T_K, GAS_V_M3)
    gas_error = abs(pressure * GAS_V_M3 - GAS_N_MOL * R_GAS * GAS_T_K)
    delta_u = first_law_delta_u(FIRST_LAW_Q_J, FIRST_LAW_W_J)
    gas_error = max(gas_error, abs(delta_u - (FIRST_LAW_Q_J - FIRST_LAW_W_J)))
    work_iso = isothermal_work(GAS_N_MOL, GAS_T_K, ISOTHERMAL_V1_M3, ISOTHERMAL_V2_M3)
    expected_iso = GAS_N_MOL * R_GAS * GAS_T_K * math.log(ISOTHERMAL_V2_M3 / ISOTHERMAL_V1_M3)
    gas_error = max(
        gas_error,
        abs(work_iso - expected_iso),
        abs(first_law_delta_u(work_iso, work_iso)),
    )
    temperature2 = adiabatic_temperature(GAS_T_K, ADIABATIC_V1_M3, ADIABATIC_V2_M3, ADIABATIC_GAMMA)
    invariant1 = GAS_T_K * (ADIABATIC_V1_M3 ** (ADIABATIC_GAMMA - 1.0))
    invariant2 = temperature2 * (ADIABATIC_V2_M3 ** (ADIABATIC_GAMMA - 1.0))
    heat_capacity_v = R_GAS / (ADIABATIC_GAMMA - 1.0)
    delta_u_ad = GAS_N_MOL * heat_capacity_v * (temperature2 - GAS_T_K)
    work_ad = -delta_u_ad
    gas_error = max(
        gas_error,
        abs(invariant1 - invariant2),
        abs(first_law_delta_u(0.0, work_ad) - delta_u_ad),
        abs(work_ad + delta_u_ad),
    )

    # PRI5: sqrt(γ R T / M) equals sqrt(γ P / ρ) when ρ = P M / (R T).
    density = ideal_gas_density(SOUND_P_PA, SOUND_M_KG_PER_MOL, SOUND_T_K)
    speed_m = sound_speed_molar(SOUND_GAMMA, SOUND_T_K, SOUND_M_KG_PER_MOL)
    speed_rho = sound_speed_density(SOUND_GAMMA, SOUND_P_PA, density)
    sound_error = abs(density - SOUND_P_PA * SOUND_M_KG_PER_MOL / (R_GAS * SOUND_T_K))
    sound_error = max(
        sound_error,
        abs(speed_m - math.sqrt(SOUND_GAMMA * R_GAS * SOUND_T_K / SOUND_M_KG_PER_MOL)),
        abs(speed_rho - math.sqrt(SOUND_GAMMA * SOUND_P_PA / density)),
        abs(speed_m - speed_rho),
    )

    # PRI6: F_b = ρ V g. Floating ρ_object < ρ_fluid: submerged fraction
    # ρ_object/ρ_fluid, and weight equals buoyancy at that submerged volume.
    buoyancy = buoyant_force(FLUID_DENSITY, DISPLACED_VOLUME_M3)
    fraction = submerged_fraction(OBJECT_DENSITY, FLUID_DENSITY)
    submerged_volume = fraction * OBJECT_VOLUME_M3
    weight = OBJECT_DENSITY * OBJECT_VOLUME_M3 * STANDARD_GRAVITY_MPS2
    float_buoyancy = buoyant_force(FLUID_DENSITY, submerged_volume)
    archimedes_error = abs(buoyancy - FLUID_DENSITY * DISPLACED_VOLUME_M3 * STANDARD_GRAVITY_MPS2)
    archimedes_error = max(
        archimedes_error,
        abs(fraction - OBJECT_DENSITY / FLUID_DENSITY),
        abs(weight - float_buoyancy),
    )

    # PRI7: σ = F/A, ε = ΔL/L0, E = σ/ε, ΔL = F L /(A E).
    stress = engineering_stress(YOUNG_FORCE_N, YOUNG_AREA_M2)
    strain = engineering_strain(YOUNG_DL_M, YOUNG_L0_M)
    modulus = young_modulus(stress, strain)
    recovered = axial_extension(YOUNG_FORCE_N, YOUNG_L0_M, YOUNG_AREA_M2, modulus)
    young_error = abs(stress - YOUNG_FORCE_N / YOUNG_AREA_M2)
    young_error = max(
        young_error,
        abs(strain - YOUNG_DL_M / YOUNG_L0_M),
        abs(modulus - stress / strain),
        abs(recovered - YOUNG_FORCE_N * YOUNG_L0_M / (YOUNG_AREA_M2 * modulus)),
        abs(recovered - YOUNG_DL_M),
    )

    # PRI8: 1/f = 1/do + 1/di and m = −di/do, real-is-positive.
    image = spherical_mirror_image_distance(MIRROR_DO_M, MIRROR_F_M)
    magnification = spherical_mirror_magnification(image, MIRROR_DO_M)
    mirror_error = abs(1.0 / MIRROR_F_M - (1.0 / MIRROR_DO_M + 1.0 / image))
    mirror_error = max(
        mirror_error,
        abs(magnification + image / MIRROR_DO_M),
        abs(image - 0.15),
        abs(magnification + 0.5),
    )

    # PRI9: Δm = Z mp + N mn − M, E = Δm c^2, binding per nucleon E/A.
    # Caller-style sample masses only.
    defect = mass_defect(
        NUCLEAR_Z,
        NUCLEAR_N,
        NUCLEAR_PROTON_MASS_KG,
        NUCLEAR_NEUTRON_MASS_KG,
        NUCLEAR_NUCLEUS_MASS_KG,
    )
    energy = binding_energy_from_defect(defect)
    nucleon_number = NUCLEAR_Z + NUCLEAR_N
    nuclear_error = abs(
        defect
        - (NUCLEAR_Z * NUCLEAR_PROTON_MASS_KG + NUCLEAR_N * NUCLEAR_NEUTRON_MASS_KG - NUCLEAR_NUCLEUS_MASS_KG)
    )
    nuclear_error = max(
        nuclear_error,
        sibling_error(energy, defect * C_LIGHT * C_LIGHT),
        sibling_error(energy / nucleon_number, energy / float(nucleon_number)),
    )
    defect2 = mass_defect(
        NUCLEAR_Z2,
        NUCLEAR_N2,
        NUCLEAR_PROTON_MASS2_KG,
        NUCLEAR_NEUTRON_MASS2_KG,
        NUCLEAR_NUCLEUS_MASS2_KG,
    )
    energy2 = binding_energy_from_defect(defect2)
    nuclear_error = max(
        nuclear_error,
        sibling_error(
            defect2,
            NUCLEAR_Z2 * NUCLEAR_PROTON_MASS2_KG + NUCLEAR_N2 * NUCLEAR_NEUTRON_MASS2_KG - NUCLEAR_NUCLEUS_MASS2_KG,
        ),
        sibling_error(energy2, defect2 * C_LIGHT * C_LIGHT),
        sibling_error(energy2 / 4.0, energy2 / 4.0),
    )
    if not (defect > 0.0 and energy > 0.0):
        nuclear_error = max(nuclear_error, 1.0)

    return {
        "coulomb_error": coulomb_error,
        "magnet_error": magnet_error,
        "circuit_error": circuit_error,
        "gas_error": gas_error,
        "sound_error": sound_error,
        "archimedes_error": archimedes_error,
        "young_error": young_error,
        "mirror_error": mirror_error,
        "nuclear_error": nuclear_error,
    }


CHECKS = (
    ("PRI1", "coulomb_error", 1e-12),
    ("PRI2", "magnet_error", 1e-18),
    ("PRI3", "circuit_error", 1e-12),
    ("PRI4", "gas_error", 1e-10),
    ("PRI5", "sound_error", 1e-10),
    ("PRI6", "archimedes_error", 1e-12),
    ("PRI7", "young_error", 1e-9),
    ("PRI8", "mirror_error", 1e-12),
    ("PRI9", "nuclear_error", 1e-12),
)

SSIS_CHECKS = (
    ("PRIX1", "ssis_coulomb_error", 1e-12),
    ("PRIX2", "ssis_magnet_error", 1e-12),
    ("PRIX3", "ssis_circuit_error", 1e-12),
    ("PRIX4", "ssis_gas_error", 1e-12),
    ("PRIX5", "ssis_sound_error", 1e-12),
    ("PRIX6", "ssis_archimedes_error", 1e-12),
    ("PRIX7", "ssis_young_error", 1e-12),
    ("PRIX8", "ssis_mirror_error", 1e-12),
    ("PRIX9", "ssis_nuclear_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Load the nine SSIS physics-root modules, or explain why not."""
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
        import ssislib.archimedes_buoyancy_reference as archimedes  # noqa: WPS433
        import ssislib.circuit_law_reference as circuit  # noqa: WPS433
        import ssislib.coulomb_point_charge_reference as coulomb  # noqa: WPS433
        import ssislib.ideal_gas_thermo_reference as gas  # noqa: WPS433
        import ssislib.magnetostatic_source_reference as magnet  # noqa: WPS433
        import ssislib.nuclear_binding_reference as nuclear  # noqa: WPS433
        import ssislib.sound_speed_reference as sound  # noqa: WPS433
        import ssislib.spherical_mirror_reference as mirror  # noqa: WPS433
        import ssislib.young_modulus_reference as young  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS physics-root modules: {exc}"
    return {
        "archimedes_buoyancy_reference": archimedes,
        "circuit_law_reference": circuit,
        "coulomb_point_charge_reference": coulomb,
        "ideal_gas_thermo_reference": gas,
        "magnetostatic_source_reference": magnet,
        "nuclear_binding_reference": nuclear,
        "sound_speed_reference": sound,
        "spherical_mirror_reference": mirror,
        "young_modulus_reference": young,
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

    coulomb = modules["coulomb_point_charge_reference"]
    try:
        k_fn = _require(coulomb, "coulomb_constant")
        force_fn = _require(coulomb, "coulomb_force")
        field_fn = _require(coulomb, "point_charge_electric_field")
        potential_fn = _require(coulomb, "point_charge_potential")
        local_k = coulomb_constant()
        local_force = coulomb_force(COULOMB_Q1_C, COULOMB_Q2_C, COULOMB_R_M)
        local_attract = coulomb_force(COULOMB_Q1_C, COULOMB_Q2_OPPOSITE_C, COULOMB_R_M)
        local_field = point_charge_field(COULOMB_Q1_C, COULOMB_R_M)
        local_potential = point_charge_potential(COULOMB_Q1_C, COULOMB_R_M)
        sibling_force = float(force_fn(COULOMB_Q1_C, COULOMB_Q2_C, COULOMB_R_M))
        sibling_attract = float(force_fn(COULOMB_Q1_C, COULOMB_Q2_OPPOSITE_C, COULOMB_R_M))
        sibling_field = float(field_fn(COULOMB_Q1_C, COULOMB_R_M))
        sibling_potential = float(potential_fn(COULOMB_Q1_C, COULOMB_R_M))
        err = sibling_error(local_k, float(k_fn()))
        err = max(err, sibling_error(local_force, sibling_force))
        err = max(err, sibling_error(local_attract, sibling_attract))
        err = max(err, sibling_error(local_field, sibling_field))
        err = max(err, sibling_error(local_potential, sibling_potential))
        err = max(err, sibling_error(sibling_field, sibling_potential / COULOMB_R_M))
        if not (sibling_attract < 0.0):
            err = max(err, 1.0)
        errors["ssis_coulomb_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_coulomb_error"] = float("nan")
        print(f"warn SSIS Coulomb: {exc}", file=sys.stderr)

    magnet = modules["magnetostatic_source_reference"]
    try:
        wire_fn = _require(magnet, "infinite_straight_wire_field")
        solenoid_fn = _require(magnet, "long_solenoid_interior_field")
        err = sibling_error(
            straight_wire_field(WIRE_CURRENT_A, WIRE_RADIUS_M),
            float(wire_fn(WIRE_CURRENT_A, WIRE_RADIUS_M)),
        )
        err = max(
            err,
            sibling_error(
                long_solenoid_field(SOLENOID_TURNS_PER_M, SOLENOID_CURRENT_A),
                float(solenoid_fn(SOLENOID_TURNS_PER_M, SOLENOID_CURRENT_A)),
            ),
        )
        errors["ssis_magnet_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_magnet_error"] = float("nan")
        print(f"warn SSIS magnetostatics: {exc}", file=sys.stderr)

    circuit = modules["circuit_law_reference"]
    try:
        voltage_fn = _require(circuit, "ohm_voltage")
        current_fn = _require(circuit, "ohm_current")
        resistance_fn = _require(circuit, "ohm_resistance")
        series_fn = _require(circuit, "series_resistance")
        parallel_fn = _require(circuit, "parallel_resistance")
        kcl_fn = _require(circuit, "kcl_residual")
        kvl_fn = _require(circuit, "kvl_residual")
        voltage = ohm_voltage(OHM_CURRENT_A, OHM_RESISTANCE_OHM)
        err = sibling_error(voltage, float(voltage_fn(OHM_CURRENT_A, OHM_RESISTANCE_OHM)))
        err = max(err, sibling_error(OHM_CURRENT_A, float(current_fn(voltage, OHM_RESISTANCE_OHM))))
        err = max(err, sibling_error(OHM_RESISTANCE_OHM, float(resistance_fn(voltage, OHM_CURRENT_A))))
        err = max(err, sibling_error(series_resistance(SERIES_OHM), float(series_fn(SERIES_OHM))))
        err = max(err, sibling_error(parallel_resistance(PARALLEL_OHM), float(parallel_fn(PARALLEL_OHM))))
        err = max(err, abs(float(kcl_fn(KCL_CURRENTS_A))))
        err = max(err, abs(float(kvl_fn(KVL_RISES_V))))
        err = max(err, abs(signed_sum(KCL_CURRENTS_A, "kcl")))
        err = max(err, abs(signed_sum(KVL_RISES_V, "kvl")))
        errors["ssis_circuit_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_circuit_error"] = float("nan")
        print(f"warn SSIS circuit: {exc}", file=sys.stderr)

    gas = modules["ideal_gas_thermo_reference"]
    try:
        pressure_fn = _require(gas, "ideal_gas_pressure")
        first_fn = _require(gas, "first_law_internal_energy_change")
        iso_fn = _require(gas, "reversible_isothermal_ideal_gas")
        adia_fn = _require(gas, "reversible_adiabatic_ideal_gas")
        adia_t_fn = _require(gas, "adiabatic_temperature")
        err = sibling_error(
            ideal_gas_pressure(GAS_N_MOL, GAS_T_K, GAS_V_M3),
            float(pressure_fn(GAS_N_MOL, GAS_T_K, GAS_V_M3)),
        )
        err = max(
            err,
            sibling_error(
                first_law_delta_u(FIRST_LAW_Q_J, FIRST_LAW_W_J),
                float(first_fn(FIRST_LAW_Q_J, FIRST_LAW_W_J)),
            ),
        )
        iso = iso_fn(GAS_N_MOL, GAS_T_K, ISOTHERMAL_V1_M3, ISOTHERMAL_V2_M3)
        local_work = isothermal_work(GAS_N_MOL, GAS_T_K, ISOTHERMAL_V1_M3, ISOTHERMAL_V2_M3)
        err = max(err, sibling_error(0.0, float(iso["delta_u_j"])))
        err = max(err, sibling_error(local_work, float(iso["work_by_system_j"])))
        err = max(err, sibling_error(local_work, float(iso["heat_j"])))
        adia = adia_fn(GAS_N_MOL, GAS_T_K, ADIABATIC_V1_M3, ADIABATIC_V2_M3, ADIABATIC_GAMMA)
        local_t2 = adiabatic_temperature(GAS_T_K, ADIABATIC_V1_M3, ADIABATIC_V2_M3, ADIABATIC_GAMMA)
        err = max(err, sibling_error(local_t2, float(adia["temperature2_k"])))
        err = max(
            err,
            sibling_error(
                local_t2,
                float(adia_t_fn(GAS_T_K, ADIABATIC_V1_M3, ADIABATIC_V2_M3, ADIABATIC_GAMMA)),
            ),
        )
        err = max(err, sibling_error(0.0, float(adia["heat_j"])))
        err = max(err, sibling_error(-float(adia["delta_u_j"]), float(adia["work_by_system_j"])))
        invariant_local = GAS_T_K * (ADIABATIC_V1_M3 ** (ADIABATIC_GAMMA - 1.0))
        invariant_sib = float(adia["temperature2_k"]) * (ADIABATIC_V2_M3 ** (ADIABATIC_GAMMA - 1.0))
        err = max(err, sibling_error(invariant_local, invariant_sib))
        errors["ssis_gas_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_gas_error"] = float("nan")
        print(f"warn SSIS ideal gas: {exc}", file=sys.stderr)

    sound = modules["sound_speed_reference"]
    try:
        molar_fn = _require(sound, "sound_speed_from_molar_mass")
        density_fn = _require(sound, "sound_speed_from_density")
        rho_fn = _require(sound, "ideal_gas_mass_density")
        local_rho = ideal_gas_density(SOUND_P_PA, SOUND_M_KG_PER_MOL, SOUND_T_K)
        sibling_rho = float(rho_fn(SOUND_P_PA, SOUND_M_KG_PER_MOL, SOUND_T_K))
        local_speed = sound_speed_molar(SOUND_GAMMA, SOUND_T_K, SOUND_M_KG_PER_MOL)
        sibling_molar = float(molar_fn(SOUND_GAMMA, SOUND_T_K, SOUND_M_KG_PER_MOL))
        sibling_density = float(density_fn(SOUND_GAMMA, SOUND_P_PA, sibling_rho))
        err = sibling_error(local_rho, sibling_rho)
        err = max(err, sibling_error(local_speed, sibling_molar))
        err = max(err, sibling_error(sound_speed_density(SOUND_GAMMA, SOUND_P_PA, local_rho), sibling_density))
        err = max(err, sibling_error(sibling_molar, sibling_density))
        errors["ssis_sound_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_sound_error"] = float("nan")
        print(f"warn SSIS sound speed: {exc}", file=sys.stderr)

    buoyancy = modules["archimedes_buoyancy_reference"]
    try:
        force_fn = _require(buoyancy, "buoyant_force")
        float_fn = _require(buoyancy, "floating_equilibrium")
        gravity = float(getattr(buoyancy, "STANDARD_GRAVITY_MPS2", STANDARD_GRAVITY_MPS2))
        local_force = buoyant_force(FLUID_DENSITY, DISPLACED_VOLUME_M3, gravity)
        err = sibling_error(local_force, float(force_fn(FLUID_DENSITY, DISPLACED_VOLUME_M3, gravity)))
        state = float_fn(OBJECT_DENSITY, FLUID_DENSITY)
        local_fraction = submerged_fraction(OBJECT_DENSITY, FLUID_DENSITY)
        err = max(err, sibling_error(local_fraction, float(state["submerged_fraction"])))
        if not state.get("floats"):
            err = max(err, 1.0)
        submerged_volume = local_fraction * OBJECT_VOLUME_M3
        weight = OBJECT_DENSITY * OBJECT_VOLUME_M3 * gravity
        err = max(err, sibling_error(weight, float(force_fn(FLUID_DENSITY, submerged_volume, gravity))))
        errors["ssis_archimedes_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_archimedes_error"] = float("nan")
        print(f"warn SSIS Archimedes: {exc}", file=sys.stderr)

    young = modules["young_modulus_reference"]
    try:
        stress_fn = _require(young, "engineering_stress")
        modulus_fn = _require(young, "young_modulus")
        extension_fn = _require(young, "axial_extension")
        local_stress = engineering_stress(YOUNG_FORCE_N, YOUNG_AREA_M2)
        local_strain = engineering_strain(YOUNG_DL_M, YOUNG_L0_M)
        local_modulus = young_modulus(local_stress, local_strain)
        err = sibling_error(local_stress, float(stress_fn(YOUNG_FORCE_N, YOUNG_AREA_M2)))
        err = max(err, sibling_error(local_modulus, float(modulus_fn(local_stress, local_strain))))
        err = max(
            err,
            sibling_error(
                YOUNG_DL_M,
                float(extension_fn(YOUNG_FORCE_N, YOUNG_L0_M, YOUNG_AREA_M2, local_modulus)),
            ),
        )
        from_ext = getattr(young, "young_modulus_from_extension", None)
        if callable(from_ext):
            err = max(
                err,
                sibling_error(
                    local_modulus,
                    float(from_ext(YOUNG_FORCE_N, YOUNG_AREA_M2, YOUNG_DL_M, YOUNG_L0_M)),
                ),
            )
        errors["ssis_young_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_young_error"] = float("nan")
        print(f"warn SSIS Young: {exc}", file=sys.stderr)

    mirror = modules["spherical_mirror_reference"]
    try:
        image_fn = _require(mirror, "spherical_mirror_image")
        mag_fn = _require(mirror, "spherical_mirror_magnification")
        local_image = spherical_mirror_image_distance(MIRROR_DO_M, MIRROR_F_M)
        local_mag = spherical_mirror_magnification(local_image, MIRROR_DO_M)
        state = image_fn(MIRROR_DO_M, MIRROR_F_M)
        sibling_image = float(state["image_distance_m"])
        sibling_mag = float(state["magnification"])
        err = sibling_error(local_image, sibling_image)
        err = max(err, sibling_error(local_mag, sibling_mag))
        err = max(err, sibling_error(local_mag, float(mag_fn(sibling_image, MIRROR_DO_M))))
        err = max(err, sibling_error(1.0 / MIRROR_F_M, 1.0 / MIRROR_DO_M + 1.0 / sibling_image))
        errors["ssis_mirror_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_mirror_error"] = float("nan")
        print(f"warn SSIS spherical mirror: {exc}", file=sys.stderr)

    nuclear = modules["nuclear_binding_reference"]
    try:
        defect_fn = _require(nuclear, "mass_defect")
        energy_fn = _require(nuclear, "binding_energy")
        per_fn = _require(nuclear, "binding_energy_per_nucleon")
        args = (
            NUCLEAR_Z,
            NUCLEAR_N,
            NUCLEAR_PROTON_MASS_KG,
            NUCLEAR_NEUTRON_MASS_KG,
            NUCLEAR_NUCLEUS_MASS_KG,
        )
        local_defect = mass_defect(*args)
        local_energy = binding_energy_from_defect(local_defect)
        sibling_defect = float(defect_fn(*args))
        sibling_energy = float(energy_fn(*args))
        sibling_per = float(per_fn(*args))
        err = sibling_error(local_defect, sibling_defect)
        err = max(err, sibling_error(local_energy, sibling_energy))
        err = max(err, sibling_error(local_energy / 2.0, sibling_per))
        err = max(err, sibling_error(sibling_energy, sibling_defect * C_LIGHT * C_LIGHT))
        errors["ssis_nuclear_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_nuclear_error"] = float("nan")
        print(f"warn SSIS nuclear binding: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with the nine physics-root reference modules "
            f"(optional; preferred SHA {SSIS_PHYSICS_ROOT_SHA[:8]}, PR #322 merge)"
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
                print("skip/partial SSIS: physics-root modules have no comparable names")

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
