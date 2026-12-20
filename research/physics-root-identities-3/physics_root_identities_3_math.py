#!/usr/bin/env python3
"""Judge twenty-two physics-root identities with a stdlib --check.

Aoi owns the registered propositions and this stdlib check. SciSeqInfSuites
owns the physics closed forms at merge 9f31a5cd (PR #324). Local functions
recompute the same identities for the check; optional --ssis only
cross-checks the sibling values. It does not replace the stdlib --check,
and this package does not export the SSIS public API as Aoi closed forms.

Feature head 797b2ccc is not the pin. First-group Coulomb, wire/solenoid
magnetostatics, Ohm networks, ideal-gas law, and binding defect stay in
research/physics-root-identities. Kirchhoff linear algebra stays in
research/kirchhoff-linear. No animation. No FFSS.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


EPSILON_0 = 8.8541878128e-12
H_PLANCK = 6.62607015e-34
C_LIGHT = 299792458.0
R_GAS = 8.314462618
STANDARD_GRAVITY_MPS2 = 9.80665
MU_0 = 1.25663706212e-6
REFERENCE_INTENSITY_W_M2 = 1.0e-12

# Optional --ssis pin: SciSeqInfSuites PR #324 merge on main.
# Feature head 797b2ccc is not the pin. --ssis still loads whatever checkout is given.
SSIS_PHYSICS_ROOT_3_SHA = "9f31a5cd85095412364dd42c1dd6de08043435bb"

SSIS_MODULES = (
    "calorimetry_reference",
    "thermal_conduction_reference",
    "newton_cooling_reference",
    "resistivity_reference",
    "refraction_reference",
    "photon_reference",
    "friction_reference",
    "work_energy_reference",
    "rotational_dynamics_reference",
    "kinematics_reference",
    "wave_relation_reference",
    "sound_intensity_reference",
    "gauss_symmetry_reference",
    "lc_resonance_reference",
    "uncertainty_reference",
    "capillarity_reference",
    "viscous_shear_reference",
    "entropy_reference",
    "ideal_gas_thermo_reference",
    "circuit_law_reference",
    "magnetostatic_source_reference",
    "nuclear_binding_reference",
)

CAL_M1_KG = 0.50
CAL_C1 = 4200.0
CAL_T1_K = 80.0
CAL_M2_KG = 0.30
CAL_C2 = 900.0
CAL_T2_K = 20.0
CAL_HEAT_J = 2500.0

COND_K = 0.80
COND_A = 0.10
COND_L = 0.050
COND_THOT_K = 350.0
COND_TCOLD_K = 300.0

COOL_T0_K = 90.0
COOL_TENV_K = 25.0
COOL_K = 0.020
COOL_TIMES_S = (0.0, 5.0, 20.0)

RHO_OHM_M = 1.68e-8
RESIST_L_M = 2.0
RESIST_A_M2 = 1.0e-6

REFR_N1 = 1.50
REFR_N2 = 1.00
REFR_INC_RAD = 0.60

PHOTON_F_HZ = 5.0e14
PHOTON_LAMBDA_M = C_LIGHT / PHOTON_F_HZ

FRICTION_MU_K = 0.30
FRICTION_MU_S = 0.45
FRICTION_N = 80.0

WORK_MASS_KG = 3.0
WORK_SPEED = 6.0
WORK_HEIGHT_M = 1.5
WORK_FORCE_N = 40.0
WORK_DISP_M = 2.0
WORK_ANGLE_RAD = 0.25

ROT_LEVER_M = 0.35
ROT_FORCE_N = 12.0
ROT_ANGLE_RAD = 1.10
ROT_MASS_KG = 2.0
ROT_LENGTH_M = 1.2
ROT_RADIUS_M = 0.20
ROT_TORQUE_N_M = 4.5
ROT_I_KG_M2 = 0.08
ROT_OMEGA = 5.0

KIN_V0 = 4.0
KIN_A = -2.0
KIN_T = 3.0
KIN_X0 = 1.0
KIN_DISP = 2.0
PROJ_SPEED = 28.0
PROJ_ANGLE = math.pi / 6.0

WAVE_SPEED = 340.0
WAVE_FREQ = 680.0

SOUND_POWER_W = 2.0
SOUND_RADIUS_M = 1.5

GAUSS_LAMBDA = 2.0e-6
GAUSS_R_M = 0.40
GAUSS_SIGMA = 4.0e-6

LC_L_H = 0.010
LC_C_F = 1.0e-6

UNCERT_DX_M = 1.0e-10

CAP_SIGMA = 0.072
CAP_R_M = 0.001
CAP_RHO = 1000.0
CAP_THETA_WET = 0.35
CAP_THETA_NONWET = 0.95 * math.pi

VISCOUS_ETA = 0.0010
VISCOUS_SHEAR = 120.0

ENTROPY_Q_J = 150.0
ENTROPY_T_K = 300.0
ENTROPY_N = 1.0
ENTROPY_CV = 12.5
ENTROPY_V1 = 0.020
ENTROPY_V2 = 0.040

IDEAL_GAMMA = 5.0 / 3.0
IDEAL_N = 2.0
IDEAL_T_K = 400.0
IDEAL_FREEDOM = 3.0

CIRCUIT_V = 12.0
CIRCUIT_R = 4.0

LOOP_I_A = 5.0
LOOP_R_M = 0.10
LOOP_Z_M = 0.05

NUCLEAR_MASS_KG = 1.0e-27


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


def heat_capacity_energy(
    mass_kg: float,
    specific_heat_j_per_kg_k: float,
    temperature_change_k: float,
) -> float:
    """Q = m c ΔT."""
    return (
        _positive(mass_kg, "mass_kg")
        * _positive(specific_heat_j_per_kg_k, "specific_heat")
        * _finite_real(temperature_change_k, "temperature_change_k")
    )


def temperature_change_from_heat(
    heat_j: float,
    mass_kg: float,
    specific_heat_j_per_kg_k: float,
) -> float:
    """ΔT = Q / (m c)."""
    return _finite_real(heat_j, "heat_j") / (
        _positive(mass_kg, "mass_kg") * _positive(specific_heat_j_per_kg_k, "specific_heat")
    )


def calorimetric_equilibrium_temperature(
    mass1_kg: float,
    specific_heat1_j_per_kg_k: float,
    temperature1_k: float,
    mass2_kg: float,
    specific_heat2_j_per_kg_k: float,
    temperature2_k: float,
) -> float:
    """Heat-capacity-weighted adiabatic mixture temperature."""
    c1 = _positive(mass1_kg, "mass1_kg") * _positive(
        specific_heat1_j_per_kg_k, "specific_heat1"
    )
    c2 = _positive(mass2_kg, "mass2_kg") * _positive(
        specific_heat2_j_per_kg_k, "specific_heat2"
    )
    t1 = _positive(temperature1_k, "temperature1_k")
    t2 = _positive(temperature2_k, "temperature2_k")
    return (c1 * t1 + c2 * t2) / (c1 + c2)


def plane_wall_thermal_resistance(
    conductivity_w_per_m_k: float,
    area_m2: float,
    thickness_m: float,
) -> float:
    """R = L / (k A)."""
    k = _positive(conductivity_w_per_m_k, "conductivity")
    area = _positive(area_m2, "area_m2")
    thickness = _positive(thickness_m, "thickness_m")
    return thickness / (k * area)


def conduction_heat_current(
    conductivity_w_per_m_k: float,
    area_m2: float,
    thickness_m: float,
    temperature_hot_k: float,
    temperature_cold_k: float,
) -> float:
    """H = ΔT / R."""
    resistance = plane_wall_thermal_resistance(conductivity_w_per_m_k, area_m2, thickness_m)
    hot = _positive(temperature_hot_k, "temperature_hot_k")
    cold = _positive(temperature_cold_k, "temperature_cold_k")
    return (hot - cold) / resistance


def newton_cooling_rate(
    temperature_k: float,
    environment_k: float,
    cooling_constant_per_s: float,
) -> float:
    """dT/dt = −k (T − T_env)."""
    temp = _positive(temperature_k, "temperature_k")
    env = _positive(environment_k, "environment_k")
    k = _positive(cooling_constant_per_s, "cooling_constant_per_s")
    return -k * (temp - env)


def newton_cooling_temperature(
    initial_k: float,
    environment_k: float,
    cooling_constant_per_s: float,
    time_s: float,
) -> float:
    """T(t) = T_env + (T_0 − T_env) exp(−k t)."""
    initial = _positive(initial_k, "initial_k")
    env = _positive(environment_k, "environment_k")
    k = _positive(cooling_constant_per_s, "cooling_constant_per_s")
    time = _finite_real(time_s, "time_s")
    if time < 0.0:
        raise ValueError("time_s must be nonnegative")
    return env + (initial - env) * math.exp(-k * time)


def resistance_from_resistivity(
    resistivity_ohm_m: float,
    length_m: float,
    area_m2: float,
) -> float:
    """R = ρ L / A."""
    return (
        _positive(resistivity_ohm_m, "resistivity")
        * _positive(length_m, "length_m")
        / _positive(area_m2, "area_m2")
    )


def resistivity_from_resistance(
    resistance_ohm: float,
    length_m: float,
    area_m2: float,
) -> float:
    """ρ = R A / L."""
    return (
        _positive(resistance_ohm, "resistance_ohm")
        * _positive(area_m2, "area_m2")
        / _positive(length_m, "length_m")
    )


def _angle_rad(value: float, name: str) -> float:
    angle = _finite_real(value, name)
    if angle < 0.0 or angle >= 0.5 * math.pi:
        raise ValueError(f"{name} must lie in [0, pi/2)")
    return angle


def snell_refracted_angle(n1: float, incidence_rad: float, n2: float) -> float:
    """Refracted angle from n1 sin θ1 = n2 sin θ2."""
    index1 = _positive(n1, "n1")
    index2 = _positive(n2, "n2")
    incidence = _angle_rad(incidence_rad, "incidence_rad")
    sine = index1 * math.sin(incidence) / index2
    if sine > 1.0:
        raise ValueError("incidence exceeds the critical angle")
    if sine == 1.0:
        return 0.5 * math.pi
    return math.asin(sine)


def critical_angle(n1: float, n2: float) -> float:
    """θ_c = asin(n2 / n1) for n1 > n2."""
    index1 = _positive(n1, "n1")
    index2 = _positive(n2, "n2")
    if index1 <= index2:
        raise ValueError("critical angle requires n1 > n2")
    return math.asin(index2 / index1)


def is_total_internal_reflection(n1: float, incidence_rad: float, n2: float) -> bool:
    """True strictly above the critical angle."""
    index1 = _positive(n1, "n1")
    index2 = _positive(n2, "n2")
    incidence = _angle_rad(incidence_rad, "incidence_rad")
    if index1 <= index2:
        return False
    return incidence > math.asin(index2 / index1)


def photon_energy_from_frequency(frequency_hz: float) -> float:
    """E = h f."""
    return H_PLANCK * _positive(frequency_hz, "frequency_hz")


def photon_energy_from_wavelength(wavelength_m: float) -> float:
    """E = h c / λ."""
    return H_PLANCK * C_LIGHT / _positive(wavelength_m, "wavelength_m")


def photon_momentum_from_wavelength(wavelength_m: float) -> float:
    """p = h / λ."""
    return H_PLANCK / _positive(wavelength_m, "wavelength_m")


def photon_momentum_from_energy(energy_j: float) -> float:
    """p = E / c."""
    return _positive(energy_j, "energy_j") / C_LIGHT


def kinetic_friction_force(mu_k: float, normal_n: float) -> float:
    """μ_k N."""
    return _finite_real(mu_k, "mu_k") * _finite_real(normal_n, "normal_n")


def static_friction_limit(mu_s: float, normal_n: float) -> float:
    """μ_s N."""
    return _finite_real(mu_s, "mu_s") * _finite_real(normal_n, "normal_n")


def kinetic_energy(mass_kg: float, speed_mps: float) -> float:
    """K = (1/2) m v²."""
    mass = _positive(mass_kg, "mass_kg")
    speed = _finite_real(speed_mps, "speed_mps")
    return 0.5 * mass * speed * speed


def gravitational_potential_energy(
    mass_kg: float,
    height_m: float,
    gravity_mps2: float = STANDARD_GRAVITY_MPS2,
) -> float:
    """U = m g h."""
    return (
        _positive(mass_kg, "mass_kg")
        * _positive(gravity_mps2, "gravity_mps2")
        * _finite_real(height_m, "height_m")
    )


def work_constant_force(force_n: float, displacement_m: float, angle_rad: float) -> float:
    """W = F d cos θ."""
    return (
        _finite_real(force_n, "force_n")
        * _finite_real(displacement_m, "displacement_m")
        * math.cos(_finite_real(angle_rad, "angle_rad"))
    )


def mechanical_power(force_n: float, speed_mps: float, angle_rad: float) -> float:
    """P = F v cos θ."""
    return (
        _finite_real(force_n, "force_n")
        * _finite_real(speed_mps, "speed_mps")
        * math.cos(_finite_real(angle_rad, "angle_rad"))
    )


def torque_from_force(lever_m: float, force_n: float, angle_rad: float) -> float:
    """τ = r F sin θ."""
    return (
        _finite_real(lever_m, "lever_m")
        * _finite_real(force_n, "force_n")
        * math.sin(_finite_real(angle_rad, "angle_rad"))
    )


def moment_of_inertia_point_mass(mass_kg: float, radius_m: float) -> float:
    return _positive(mass_kg, "mass_kg") * _finite_real(radius_m, "radius_m") ** 2


def moment_of_inertia_thin_rod_center(mass_kg: float, length_m: float) -> float:
    mass = _positive(mass_kg, "mass_kg")
    length = _positive(length_m, "length_m")
    return mass * length * length / 12.0


def moment_of_inertia_solid_cylinder(mass_kg: float, radius_m: float) -> float:
    return 0.5 * _positive(mass_kg, "mass_kg") * _positive(radius_m, "radius_m") ** 2


def moment_of_inertia_solid_sphere(mass_kg: float, radius_m: float) -> float:
    return 0.4 * _positive(mass_kg, "mass_kg") * _positive(radius_m, "radius_m") ** 2


def moment_of_inertia_hoop(mass_kg: float, radius_m: float) -> float:
    return _positive(mass_kg, "mass_kg") * _positive(radius_m, "radius_m") ** 2


def angular_acceleration(torque_n_m: float, moment_kg_m2: float) -> float:
    return _finite_real(torque_n_m, "torque") / _positive(moment_kg_m2, "moment")


def angular_momentum(moment_kg_m2: float, omega_rad_s: float) -> float:
    return _positive(moment_kg_m2, "moment") * _finite_real(omega_rad_s, "omega")


def rotational_kinetic_energy(moment_kg_m2: float, omega_rad_s: float) -> float:
    moment = _positive(moment_kg_m2, "moment")
    omega = _finite_real(omega_rad_s, "omega")
    return 0.5 * moment * omega * omega


def constant_acceleration_velocity(
    initial_velocity_mps: float, acceleration_mps2: float, time_s: float
) -> float:
    return _finite_real(initial_velocity_mps, "v0") + _finite_real(
        acceleration_mps2, "a"
    ) * _finite_real(time_s, "time_s")


def constant_acceleration_position(
    initial_position_m: float,
    initial_velocity_mps: float,
    acceleration_mps2: float,
    time_s: float,
) -> float:
    t = _finite_real(time_s, "time_s")
    return (
        _finite_real(initial_position_m, "x0")
        + _finite_real(initial_velocity_mps, "v0") * t
        + 0.5 * _finite_real(acceleration_mps2, "a") * t * t
    )


def constant_acceleration_velocity_squared(
    initial_velocity_mps: float, acceleration_mps2: float, displacement_m: float
) -> float:
    v0 = _finite_real(initial_velocity_mps, "v0")
    a = _finite_real(acceleration_mps2, "a")
    dx = _finite_real(displacement_m, "displacement_m")
    value = v0 * v0 + 2.0 * a * dx
    if value < 0.0:
        raise ValueError("velocity squared must be nonnegative")
    return value


def projectile_range(
    speed_mps: float,
    angle_rad: float,
    gravity_mps2: float = STANDARD_GRAVITY_MPS2,
) -> float:
    speed = _positive(speed_mps, "speed_mps")
    angle = _angle_rad(angle_rad, "angle_rad")
    gravity = _positive(gravity_mps2, "gravity_mps2")
    return speed * speed * math.sin(2.0 * angle) / gravity


def projectile_flight_time(
    speed_mps: float,
    angle_rad: float,
    gravity_mps2: float = STANDARD_GRAVITY_MPS2,
) -> float:
    speed = _positive(speed_mps, "speed_mps")
    angle = _angle_rad(angle_rad, "angle_rad")
    gravity = _positive(gravity_mps2, "gravity_mps2")
    return 2.0 * speed * math.sin(angle) / gravity


def projectile_max_height(
    speed_mps: float,
    angle_rad: float,
    gravity_mps2: float = STANDARD_GRAVITY_MPS2,
) -> float:
    speed = _positive(speed_mps, "speed_mps")
    angle = _angle_rad(angle_rad, "angle_rad")
    gravity = _positive(gravity_mps2, "gravity_mps2")
    vertical = speed * math.sin(angle)
    return vertical * vertical / (2.0 * gravity)


def wave_speed(frequency_hz: float, wavelength_m: float) -> float:
    return _positive(frequency_hz, "frequency_hz") * _positive(wavelength_m, "wavelength_m")


def wave_wavelength(speed_mps: float, frequency_hz: float) -> float:
    return _positive(speed_mps, "speed_mps") / _positive(frequency_hz, "frequency_hz")


def wave_frequency(speed_mps: float, wavelength_m: float) -> float:
    return _positive(speed_mps, "speed_mps") / _positive(wavelength_m, "wavelength_m")


def spherical_sound_intensity(power_w: float, radius_m: float) -> float:
    power = _positive(power_w, "power_w")
    radius = _positive(radius_m, "radius_m")
    return power / (4.0 * math.pi * radius * radius)


def sound_intensity_level(
    intensity_w_m2: float,
    reference_w_m2: float = REFERENCE_INTENSITY_W_M2,
) -> float:
    intensity = _positive(intensity_w_m2, "intensity")
    reference = _positive(reference_w_m2, "reference")
    return 10.0 * math.log10(intensity / reference)


def infinite_line_charge_field(
    linear_density_c_per_m: float,
    radius_m: float,
    epsilon0: float = EPSILON_0,
) -> float:
    density = _finite_real(linear_density_c_per_m, "linear_density")
    radius = _positive(radius_m, "radius_m")
    eps = _positive(epsilon0, "epsilon0")
    return density / (2.0 * math.pi * eps * radius)


def infinite_sheet_electric_field(
    surface_density_c_per_m2: float,
    epsilon0: float = EPSILON_0,
) -> float:
    density = _finite_real(surface_density_c_per_m2, "surface_density")
    eps = _positive(epsilon0, "epsilon0")
    return density / (2.0 * eps)


def lc_angular_frequency(inductance_h: float, capacitance_f: float) -> float:
    return 1.0 / math.sqrt(
        _positive(inductance_h, "inductance_h") * _positive(capacitance_f, "capacitance_f")
    )


def lc_frequency(inductance_h: float, capacitance_f: float) -> float:
    return lc_angular_frequency(inductance_h, capacitance_f) / (2.0 * math.pi)


def reduced_planck_constant() -> float:
    return H_PLANCK / (2.0 * math.pi)


def uncertainty_product_bound() -> float:
    return reduced_planck_constant() / 2.0


def minimum_momentum_uncertainty(position_uncertainty_m: float) -> float:
    return uncertainty_product_bound() / _positive(position_uncertainty_m, "delta_x")


def young_laplace_sphere_pressure(surface_tension_n_m: float, radius_m: float) -> float:
    return 2.0 * _positive(surface_tension_n_m, "sigma") / _positive(radius_m, "radius_m")


def soap_bubble_pressure(surface_tension_n_m: float, radius_m: float) -> float:
    return 4.0 * _positive(surface_tension_n_m, "sigma") / _positive(radius_m, "radius_m")


def capillary_rise(
    surface_tension_n_m: float,
    contact_angle_rad: float,
    density_kg_m3: float,
    radius_m: float,
    gravity_mps2: float = STANDARD_GRAVITY_MPS2,
) -> float:
    tension = _positive(surface_tension_n_m, "sigma")
    angle = _finite_real(contact_angle_rad, "contact_angle_rad")
    density = _positive(density_kg_m3, "density")
    radius = _positive(radius_m, "radius_m")
    gravity = _positive(gravity_mps2, "gravity_mps2")
    return 2.0 * tension * math.cos(angle) / (density * gravity * radius)


def newtonian_shear_stress(viscosity_pa_s: float, shear_rate_per_s: float) -> float:
    return _positive(viscosity_pa_s, "viscosity") * _finite_real(shear_rate_per_s, "shear_rate")


def reversible_entropy_change(heat_j: float, temperature_k: float) -> float:
    return _finite_real(heat_j, "heat_j") / _positive(temperature_k, "temperature_k")


def ideal_gas_entropy_change(
    n_mol: float,
    molar_cv_j_per_mol_k: float,
    temperature1_k: float,
    temperature2_k: float,
    volume1_m3: float,
    volume2_m3: float,
) -> float:
    n = _positive(n_mol, "n_mol")
    cv = _positive(molar_cv_j_per_mol_k, "cv")
    t1 = _positive(temperature1_k, "t1")
    t2 = _positive(temperature2_k, "t2")
    v1 = _positive(volume1_m3, "v1")
    v2 = _positive(volume2_m3, "v2")
    return n * cv * math.log(t2 / t1) + n * R_GAS * math.log(v2 / v1)


def ideal_gas_molar_cv(gamma: float) -> float:
    g = _finite_real(gamma, "gamma")
    if g <= 1.0:
        raise ValueError("gamma must be greater than 1")
    return R_GAS / (g - 1.0)


def ideal_gas_molar_cp(gamma: float) -> float:
    g = _finite_real(gamma, "gamma")
    if g <= 1.0:
        raise ValueError("gamma must be greater than 1")
    return g * R_GAS / (g - 1.0)


def mayer_cp_minus_cv(gamma: float) -> float:
    return ideal_gas_molar_cp(gamma) - ideal_gas_molar_cv(gamma)


def ideal_gas_internal_energy(n_mol: float, temperature_k: float, degrees_of_freedom: float) -> float:
    return (
        0.5
        * _positive(degrees_of_freedom, "f")
        * _positive(n_mol, "n_mol")
        * R_GAS
        * _positive(temperature_k, "temperature_k")
    )


def ohm_current(voltage_v: float, resistance_ohm: float) -> float:
    return _finite_real(voltage_v, "voltage_v") / _positive(resistance_ohm, "resistance_ohm")


def electric_power(voltage_v: float, current_a: float) -> float:
    return _finite_real(voltage_v, "voltage_v") * _finite_real(current_a, "current_a")


def electric_power_from_current(current_a: float, resistance_ohm: float) -> float:
    current = _finite_real(current_a, "current_a")
    resistance = _positive(resistance_ohm, "resistance_ohm")
    return current * current * resistance


def electric_power_from_voltage(voltage_v: float, resistance_ohm: float) -> float:
    voltage = _finite_real(voltage_v, "voltage_v")
    resistance = _positive(resistance_ohm, "resistance_ohm")
    return voltage * voltage / resistance


def circular_loop_axis_field(
    current_a: float,
    radius_m: float,
    axial_m: float,
    mu0: float = MU_0,
) -> float:
    current = _finite_real(current_a, "current_a")
    radius = _positive(radius_m, "radius_m")
    axial = _finite_real(axial_m, "axial_m")
    mu = _positive(mu0, "mu0")
    return mu * current * radius * radius / (2.0 * (radius * radius + axial * axial) ** 1.5)


def circular_loop_center_field(current_a: float, radius_m: float, mu0: float = MU_0) -> float:
    return circular_loop_axis_field(current_a, radius_m, 0.0, mu0=mu0)


def mass_energy(mass_kg: float) -> float:
    mass = _positive(mass_kg, "mass_kg")
    return mass * C_LIGHT * C_LIGHT


def unit_row() -> dict[str, float]:
    # PR3I1: calorimetry
    calorimetry_error = 0.0
    heat = heat_capacity_energy(CAL_M1_KG, CAL_C1, 5.0)
    calorimetry_error = max(calorimetry_error, identity_error(heat, CAL_M1_KG * CAL_C1 * 5.0))
    delta_t = temperature_change_from_heat(CAL_HEAT_J, CAL_M1_KG, CAL_C1)
    round_trip = temperature_change_from_heat(
        heat_capacity_energy(CAL_M1_KG, CAL_C1, delta_t), CAL_M1_KG, CAL_C1
    )
    calorimetry_error = max(calorimetry_error, identity_error(delta_t, round_trip))
    t_eq = calorimetric_equilibrium_temperature(
        CAL_M1_KG, CAL_C1, CAL_T1_K, CAL_M2_KG, CAL_C2, CAL_T2_K
    )
    q1 = heat_capacity_energy(CAL_M1_KG, CAL_C1, t_eq - CAL_T1_K)
    q2 = heat_capacity_energy(CAL_M2_KG, CAL_C2, t_eq - CAL_T2_K)
    heat_balance = abs(math.fsum((q1, q2)))
    calorimetry_error = max(
        calorimetry_error,
        heat_balance / max(abs(q1), abs(q2), 1.0e-30),
    )

    # PR3I2: conduction
    resistance = plane_wall_thermal_resistance(COND_K, COND_A, COND_L)
    conduction_error = identity_error(resistance, COND_L / (COND_K * COND_A))
    heat_current = conduction_heat_current(
        COND_K, COND_A, COND_L, COND_THOT_K, COND_TCOLD_K
    )
    conduction_error = max(
        conduction_error,
        identity_error(heat_current, (COND_THOT_K - COND_TCOLD_K) / resistance),
    )

    # PR3I3: Newton cooling
    cooling_error = 0.0
    for time in COOL_TIMES_S:
        temperature = newton_cooling_temperature(
            COOL_T0_K, COOL_TENV_K, COOL_K, time
        )
        rate = newton_cooling_rate(temperature, COOL_TENV_K, COOL_K)
        cooling_error = max(
            cooling_error, identity_error(rate, -COOL_K * (temperature - COOL_TENV_K))
        )
        if time == 0.0:
            cooling_error = max(cooling_error, identity_error(temperature, COOL_T0_K))
        cooling_error = max(
            cooling_error,
            identity_error(
                temperature,
                COOL_TENV_K + (COOL_T0_K - COOL_TENV_K) * math.exp(-COOL_K * time),
            ),
        )

    # PR3I4: resistivity
    resistance = resistance_from_resistivity(RHO_OHM_M, RESIST_L_M, RESIST_A_M2)
    resistivity_error = identity_error(resistance, RHO_OHM_M * RESIST_L_M / RESIST_A_M2)
    resistivity_error = max(
        resistivity_error,
        identity_error(
            resistivity_from_resistance(resistance, RESIST_L_M, RESIST_A_M2), RHO_OHM_M
        ),
    )

    # PR3I5: refraction
    refraction_error = identity_error(
        REFR_N1 * math.sin(REFR_INC_RAD),
        REFR_N2 * math.sin(snell_refracted_angle(REFR_N1, REFR_INC_RAD, REFR_N2)),
    )
    theta_c = critical_angle(REFR_N1, REFR_N2)
    refracted_at_critical = snell_refracted_angle(REFR_N1, theta_c, REFR_N2)
    refraction_error = max(
        refraction_error, identity_error(refracted_at_critical, 0.5 * math.pi)
    )
    if is_total_internal_reflection(REFR_N1, theta_c, REFR_N2):
        refraction_error = max(refraction_error, 1.0)
    epsilon = 1.0e-6
    if not is_total_internal_reflection(REFR_N1, theta_c + epsilon, REFR_N2):
        refraction_error = max(refraction_error, 1.0)

    # PR3I6: photon
    photon_error = identity_error(H_PLANCK, 6.62607015e-34)
    energy_f = photon_energy_from_frequency(PHOTON_F_HZ)
    energy_l = photon_energy_from_wavelength(PHOTON_LAMBDA_M)
    momentum = photon_momentum_from_wavelength(PHOTON_LAMBDA_M)
    photon_error = max(photon_error, identity_error(energy_f, H_PLANCK * PHOTON_F_HZ))
    photon_error = max(
        photon_error, identity_error(energy_l, H_PLANCK * C_LIGHT / PHOTON_LAMBDA_M)
    )
    photon_error = max(photon_error, identity_error(momentum, H_PLANCK / PHOTON_LAMBDA_M))
    photon_error = max(
        photon_error, identity_error(photon_momentum_from_energy(energy_l), energy_l / C_LIGHT)
    )

    # PR3I7: friction
    kinetic = kinetic_friction_force(FRICTION_MU_K, FRICTION_N)
    static = static_friction_limit(FRICTION_MU_S, FRICTION_N)
    friction_error = identity_error(kinetic, FRICTION_MU_K * FRICTION_N)
    friction_error = max(friction_error, identity_error(static, FRICTION_MU_S * FRICTION_N))
    if not (static > kinetic):
        friction_error = max(friction_error, 1.0)

    # PR3I8: work-energy
    work_energy_error = identity_error(STANDARD_GRAVITY_MPS2, 9.80665)
    ke = kinetic_energy(WORK_MASS_KG, WORK_SPEED)
    pe = gravitational_potential_energy(WORK_MASS_KG, WORK_HEIGHT_M)
    work = work_constant_force(WORK_FORCE_N, WORK_DISP_M, WORK_ANGLE_RAD)
    power = mechanical_power(WORK_FORCE_N, WORK_SPEED, WORK_ANGLE_RAD)
    work_energy_error = max(
        work_energy_error, identity_error(ke, 0.5 * WORK_MASS_KG * WORK_SPEED * WORK_SPEED)
    )
    work_energy_error = max(
        work_energy_error,
        identity_error(pe, WORK_MASS_KG * STANDARD_GRAVITY_MPS2 * WORK_HEIGHT_M),
    )
    work_energy_error = max(
        work_energy_error,
        identity_error(work, WORK_FORCE_N * WORK_DISP_M * math.cos(WORK_ANGLE_RAD)),
    )
    work_energy_error = max(
        work_energy_error,
        identity_error(power, WORK_FORCE_N * WORK_SPEED * math.cos(WORK_ANGLE_RAD)),
    )

    # PR3I9: rotational dynamics
    rotational_error = 0.0
    torque = torque_from_force(ROT_LEVER_M, ROT_FORCE_N, ROT_ANGLE_RAD)
    rotational_error = max(
        rotational_error,
        identity_error(torque, ROT_LEVER_M * ROT_FORCE_N * math.sin(ROT_ANGLE_RAD)),
    )
    moments = (
        moment_of_inertia_point_mass(ROT_MASS_KG, ROT_RADIUS_M),
        moment_of_inertia_thin_rod_center(ROT_MASS_KG, ROT_LENGTH_M),
        moment_of_inertia_solid_cylinder(ROT_MASS_KG, ROT_RADIUS_M),
        moment_of_inertia_solid_sphere(ROT_MASS_KG, ROT_RADIUS_M),
        moment_of_inertia_hoop(ROT_MASS_KG, ROT_RADIUS_M),
    )
    rotational_error = max(
        rotational_error,
        identity_error(moments[0], ROT_MASS_KG * ROT_RADIUS_M**2),
        identity_error(moments[1], ROT_MASS_KG * ROT_LENGTH_M**2 / 12.0),
        identity_error(moments[2], 0.5 * ROT_MASS_KG * ROT_RADIUS_M**2),
        identity_error(moments[3], 0.4 * ROT_MASS_KG * ROT_RADIUS_M**2),
        identity_error(moments[4], ROT_MASS_KG * ROT_RADIUS_M**2),
    )
    alpha = angular_acceleration(ROT_TORQUE_N_M, ROT_I_KG_M2)
    rotational_error = max(
        rotational_error, identity_error(alpha, ROT_TORQUE_N_M / ROT_I_KG_M2)
    )
    momentum = angular_momentum(ROT_I_KG_M2, ROT_OMEGA)
    rke = rotational_kinetic_energy(ROT_I_KG_M2, ROT_OMEGA)
    rotational_error = max(rotational_error, identity_error(momentum, ROT_I_KG_M2 * ROT_OMEGA))
    rotational_error = max(
        rotational_error, identity_error(rke, 0.5 * ROT_I_KG_M2 * ROT_OMEGA * ROT_OMEGA)
    )

    # PR3I10: kinematics
    kinematics_error = 0.0
    v = constant_acceleration_velocity(KIN_V0, KIN_A, KIN_T)
    x = constant_acceleration_position(KIN_X0, KIN_V0, KIN_A, KIN_T)
    v2 = constant_acceleration_velocity_squared(KIN_V0, KIN_A, KIN_DISP)
    kinematics_error = max(kinematics_error, identity_error(v, KIN_V0 + KIN_A * KIN_T))
    kinematics_error = max(
        kinematics_error,
        identity_error(x, KIN_X0 + KIN_V0 * KIN_T + 0.5 * KIN_A * KIN_T * KIN_T),
    )
    kinematics_error = max(
        kinematics_error, identity_error(v2, KIN_V0 * KIN_V0 + 2.0 * KIN_A * KIN_DISP)
    )
    flight = projectile_flight_time(PROJ_SPEED, PROJ_ANGLE)
    range_m = projectile_range(PROJ_SPEED, PROJ_ANGLE)
    height = projectile_max_height(PROJ_SPEED, PROJ_ANGLE)
    kinematics_error = max(
        kinematics_error,
        identity_error(range_m, PROJ_SPEED * math.cos(PROJ_ANGLE) * flight),
    )
    kinematics_error = max(
        kinematics_error,
        identity_error(
            range_m, PROJ_SPEED * PROJ_SPEED * math.sin(2.0 * PROJ_ANGLE) / STANDARD_GRAVITY_MPS2
        ),
    )
    kinematics_error = max(
        kinematics_error,
        identity_error(
            height,
            (PROJ_SPEED * math.sin(PROJ_ANGLE)) ** 2 / (2.0 * STANDARD_GRAVITY_MPS2),
        ),
    )

    # PR3I11: wave
    wavelength = wave_wavelength(WAVE_SPEED, WAVE_FREQ)
    wave_error = identity_error(wave_speed(WAVE_FREQ, wavelength), WAVE_SPEED)
    wave_error = max(wave_error, identity_error(wavelength, WAVE_SPEED / WAVE_FREQ))
    wave_error = max(wave_error, identity_error(wave_frequency(WAVE_SPEED, wavelength), WAVE_FREQ))

    # PR3I12: sound intensity
    intensity = spherical_sound_intensity(SOUND_POWER_W, SOUND_RADIUS_M)
    sound_error = identity_error(
        intensity, SOUND_POWER_W / (4.0 * math.pi * SOUND_RADIUS_M * SOUND_RADIUS_M)
    )
    intensity2 = spherical_sound_intensity(SOUND_POWER_W, 2.0 * SOUND_RADIUS_M)
    sound_error = max(sound_error, identity_error(intensity2, intensity / 4.0))
    sound_error = max(
        sound_error,
        identity_error(sound_intensity_level(REFERENCE_INTENSITY_W_M2), 0.0),
    )

    # PR3I13: Gauss symmetry
    gauss_error = identity_error(EPSILON_0, 8.8541878128e-12)
    line_field = infinite_line_charge_field(GAUSS_LAMBDA, GAUSS_R_M)
    gauss_error = max(
        gauss_error,
        identity_error(line_field, GAUSS_LAMBDA / (2.0 * math.pi * EPSILON_0 * GAUSS_R_M)),
    )
    sheet_field = infinite_sheet_electric_field(GAUSS_SIGMA)
    gauss_error = max(gauss_error, identity_error(sheet_field, GAUSS_SIGMA / (2.0 * EPSILON_0)))

    # PR3I14: LC resonance
    omega = lc_angular_frequency(LC_L_H, LC_C_F)
    frequency = lc_frequency(LC_L_H, LC_C_F)
    lc_error = identity_error(frequency, omega / (2.0 * math.pi))
    lc_error = max(
        lc_error, identity_error(omega, 1.0 / math.sqrt(LC_L_H * LC_C_F))
    )

    # PR3I15: uncertainty
    hbar = reduced_planck_constant()
    bound = uncertainty_product_bound()
    dp = minimum_momentum_uncertainty(UNCERT_DX_M)
    uncertainty_error = identity_error(hbar, H_PLANCK / (2.0 * math.pi))
    uncertainty_error = max(uncertainty_error, identity_error(bound, hbar / 2.0))
    uncertainty_error = max(uncertainty_error, identity_error(dp * UNCERT_DX_M, bound))

    # PR3I16: capillarity
    sphere_p = young_laplace_sphere_pressure(CAP_SIGMA, CAP_R_M)
    bubble_p = soap_bubble_pressure(CAP_SIGMA, CAP_R_M)
    rise_wet = capillary_rise(CAP_SIGMA, CAP_THETA_WET, CAP_RHO, CAP_R_M)
    rise_dry = capillary_rise(CAP_SIGMA, CAP_THETA_NONWET, CAP_RHO, CAP_R_M)
    capillarity_error = identity_error(sphere_p, 2.0 * CAP_SIGMA / CAP_R_M)
    capillarity_error = max(capillarity_error, identity_error(bubble_p, 2.0 * sphere_p))
    capillarity_error = max(
        capillarity_error,
        identity_error(
            rise_wet,
            2.0 * CAP_SIGMA * math.cos(CAP_THETA_WET) / (CAP_RHO * STANDARD_GRAVITY_MPS2 * CAP_R_M),
        ),
    )
    if not (rise_wet > 0.0 and rise_dry < 0.0):
        capillarity_error = max(capillarity_error, 1.0)

    # PR3I17: viscous shear
    stress = newtonian_shear_stress(VISCOUS_ETA, VISCOUS_SHEAR)
    viscous_error = identity_error(stress, VISCOUS_ETA * VISCOUS_SHEAR)

    # PR3I18: entropy
    entropy_error = identity_error(R_GAS, 8.314462618)
    entropy_error = max(
        entropy_error,
        identity_error(reversible_entropy_change(ENTROPY_Q_J, ENTROPY_T_K), ENTROPY_Q_J / ENTROPY_T_K),
    )
    iso_entropy = ideal_gas_entropy_change(
        ENTROPY_N,
        ENTROPY_CV,
        ENTROPY_T_K,
        ENTROPY_T_K,
        ENTROPY_V1,
        ENTROPY_V2,
    )
    entropy_error = max(
        entropy_error,
        identity_error(iso_entropy, ENTROPY_N * R_GAS * math.log(ENTROPY_V2 / ENTROPY_V1)),
    )

    # PR3I19: ideal gas Mayer and monatomic internal energy
    ideal_gas_error = identity_error(mayer_cp_minus_cv(IDEAL_GAMMA), R_GAS)
    cv = ideal_gas_molar_cv(IDEAL_GAMMA)
    cp = ideal_gas_molar_cp(IDEAL_GAMMA)
    ideal_gas_error = max(ideal_gas_error, identity_error(cp - cv, R_GAS))
    internal = ideal_gas_internal_energy(IDEAL_N, IDEAL_T_K, IDEAL_FREEDOM)
    ideal_gas_error = max(
        ideal_gas_error,
        identity_error(internal, 1.5 * IDEAL_N * R_GAS * IDEAL_T_K),
    )
    ideal_gas_error = max(
        ideal_gas_error,
        identity_error(IDEAL_GAMMA, 5.0 / 3.0),
        identity_error(IDEAL_FREEDOM, 3.0),
    )

    # PR3I20: circuit power
    current = ohm_current(CIRCUIT_V, CIRCUIT_R)
    p_vi = electric_power(CIRCUIT_V, current)
    p_i2r = electric_power_from_current(current, CIRCUIT_R)
    p_v2r = electric_power_from_voltage(CIRCUIT_V, CIRCUIT_R)
    circuit_error = identity_error(p_vi, p_i2r)
    circuit_error = max(circuit_error, identity_error(p_vi, p_v2r))
    circuit_error = max(circuit_error, identity_error(p_vi, CIRCUIT_V * CIRCUIT_V / CIRCUIT_R))

    # PR3I21: circular loop field
    magnetostatic_error = identity_error(MU_0, 1.25663706212e-6)
    center = circular_loop_center_field(LOOP_I_A, LOOP_R_M)
    axis = circular_loop_axis_field(LOOP_I_A, LOOP_R_M, LOOP_Z_M)
    magnetostatic_error = max(
        magnetostatic_error, identity_error(center, MU_0 * LOOP_I_A / (2.0 * LOOP_R_M))
    )
    magnetostatic_error = max(
        magnetostatic_error, identity_error(circular_loop_axis_field(LOOP_I_A, LOOP_R_M, 0.0), center)
    )
    magnetostatic_error = max(
        magnetostatic_error,
        identity_error(
            axis,
            MU_0
            * LOOP_I_A
            * LOOP_R_M**2
            / (2.0 * (LOOP_R_M**2 + LOOP_Z_M**2) ** 1.5),
        ),
    )

    # PR3I22: mass-energy
    nuclear_error = identity_error(C_LIGHT, 299792458.0)
    energy = mass_energy(NUCLEAR_MASS_KG)
    nuclear_error = max(
        nuclear_error, identity_error(energy, NUCLEAR_MASS_KG * C_LIGHT * C_LIGHT)
    )

    return {
        "calorimetry_error": calorimetry_error,
        "conduction_error": conduction_error,
        "cooling_error": cooling_error,
        "resistivity_error": resistivity_error,
        "refraction_error": refraction_error,
        "photon_error": photon_error,
        "friction_error": friction_error,
        "work_energy_error": work_energy_error,
        "rotational_error": rotational_error,
        "kinematics_error": kinematics_error,
        "wave_error": wave_error,
        "sound_error": sound_error,
        "gauss_error": gauss_error,
        "lc_error": lc_error,
        "uncertainty_error": uncertainty_error,
        "capillarity_error": capillarity_error,
        "viscous_error": viscous_error,
        "entropy_error": entropy_error,
        "ideal_gas_error": ideal_gas_error,
        "circuit_error": circuit_error,
        "magnetostatic_error": magnetostatic_error,
        "nuclear_error": nuclear_error,
    }


CHECKS = (
    ("PR3I1", "calorimetry_error", 1e-12),
    ("PR3I2", "conduction_error", 1e-12),
    ("PR3I3", "cooling_error", 1e-12),
    ("PR3I4", "resistivity_error", 1e-12),
    ("PR3I5", "refraction_error", 1e-12),
    ("PR3I6", "photon_error", 1e-12),
    ("PR3I7", "friction_error", 1e-12),
    ("PR3I8", "work_energy_error", 1e-12),
    ("PR3I9", "rotational_error", 1e-12),
    ("PR3I10", "kinematics_error", 1e-12),
    ("PR3I11", "wave_error", 1e-12),
    ("PR3I12", "sound_error", 1e-12),
    ("PR3I13", "gauss_error", 1e-12),
    ("PR3I14", "lc_error", 1e-12),
    ("PR3I15", "uncertainty_error", 1e-12),
    ("PR3I16", "capillarity_error", 1e-12),
    ("PR3I17", "viscous_error", 1e-12),
    ("PR3I18", "entropy_error", 1e-12),
    ("PR3I19", "ideal_gas_error", 1e-12),
    ("PR3I20", "circuit_error", 1e-12),
    ("PR3I21", "magnetostatic_error", 1e-12),
    ("PR3I22", "nuclear_error", 1e-12),
)

SSIS_CHECKS = tuple(
    (f"PR3X{index}", f"ssis_{col}", 1e-12)
    for index, (_, col, _) in enumerate(CHECKS, start=1)
)


def try_load_ssis(ssis_root: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Load the twenty-two SSIS physics-root-3 modules, or explain why not."""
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
        import ssislib.calorimetry_reference as calorimetry  # noqa: WPS433
        import ssislib.capillarity_reference as capillarity  # noqa: WPS433
        import ssislib.circuit_law_reference as circuit  # noqa: WPS433
        import ssislib.entropy_reference as entropy  # noqa: WPS433
        import ssislib.friction_reference as friction  # noqa: WPS433
        import ssislib.gauss_symmetry_reference as gauss  # noqa: WPS433
        import ssislib.ideal_gas_thermo_reference as ideal_gas  # noqa: WPS433
        import ssislib.kinematics_reference as kinematics  # noqa: WPS433
        import ssislib.lc_resonance_reference as lc  # noqa: WPS433
        import ssislib.magnetostatic_source_reference as magnetostatic  # noqa: WPS433
        import ssislib.newton_cooling_reference as cooling  # noqa: WPS433
        import ssislib.nuclear_binding_reference as nuclear  # noqa: WPS433
        import ssislib.photon_reference as photon  # noqa: WPS433
        import ssislib.refraction_reference as refraction  # noqa: WPS433
        import ssislib.resistivity_reference as resistivity  # noqa: WPS433
        import ssislib.rotational_dynamics_reference as rotational  # noqa: WPS433
        import ssislib.sound_intensity_reference as sound  # noqa: WPS433
        import ssislib.thermal_conduction_reference as conduction  # noqa: WPS433
        import ssislib.uncertainty_reference as uncertainty  # noqa: WPS433
        import ssislib.viscous_shear_reference as viscous  # noqa: WPS433
        import ssislib.wave_relation_reference as wave  # noqa: WPS433
        import ssislib.work_energy_reference as work_energy  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001
        return None, f"failed to load SSIS physics-root-3 modules: {exc}"
    return {
        "calorimetry_reference": calorimetry,
        "thermal_conduction_reference": conduction,
        "newton_cooling_reference": cooling,
        "resistivity_reference": resistivity,
        "refraction_reference": refraction,
        "photon_reference": photon,
        "friction_reference": friction,
        "work_energy_reference": work_energy,
        "rotational_dynamics_reference": rotational,
        "kinematics_reference": kinematics,
        "wave_relation_reference": wave,
        "sound_intensity_reference": sound,
        "gauss_symmetry_reference": gauss,
        "lc_resonance_reference": lc,
        "uncertainty_reference": uncertainty,
        "capillarity_reference": capillarity,
        "viscous_shear_reference": viscous,
        "entropy_reference": entropy,
        "ideal_gas_thermo_reference": ideal_gas,
        "circuit_law_reference": circuit,
        "magnetostatic_source_reference": magnetostatic,
        "nuclear_binding_reference": nuclear,
    }, None


def _require(module: Any, name: str) -> Any:
    fn = getattr(module, name, None)
    if not callable(fn):
        raise RuntimeError(f"SSIS module is missing comparable function {name}")
    return fn


def ssis_crosscheck_row(modules: dict[str, Any]) -> dict[str, float]:
    """Compare local identities with SSIS closed forms."""
    errors: dict[str, float] = {}

    cal = modules["calorimetry_reference"]
    try:
        heat_fn = _require(cal, "heat_capacity_energy")
        dt_fn = _require(cal, "temperature_change_from_heat")
        eq_fn = _require(cal, "calorimetric_equilibrium_temperature")
        err = identity_error(
            heat_capacity_energy(CAL_M1_KG, CAL_C1, 5.0),
            float(heat_fn(CAL_M1_KG, CAL_C1, 5.0)),
        )
        local_dt = temperature_change_from_heat(CAL_HEAT_J, CAL_M1_KG, CAL_C1)
        err = max(err, identity_error(local_dt, float(dt_fn(CAL_HEAT_J, CAL_M1_KG, CAL_C1))))
        local_eq = calorimetric_equilibrium_temperature(
            CAL_M1_KG, CAL_C1, CAL_T1_K, CAL_M2_KG, CAL_C2, CAL_T2_K
        )
        err = max(
            err,
            identity_error(
                local_eq,
                float(eq_fn(CAL_M1_KG, CAL_C1, CAL_T1_K, CAL_M2_KG, CAL_C2, CAL_T2_K)),
            ),
        )
        errors["ssis_calorimetry_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_calorimetry_error"] = float("nan")
        print(f"warn SSIS calorimetry: {exc}", file=sys.stderr)

    cond = modules["thermal_conduction_reference"]
    try:
        r_fn = _require(cond, "plane_wall_thermal_resistance")
        h_fn = _require(cond, "conduction_heat_current")
        local_r = plane_wall_thermal_resistance(COND_K, COND_A, COND_L)
        err = identity_error(local_r, float(r_fn(COND_K, COND_A, COND_L)))
        err = max(
            err,
            identity_error(
                conduction_heat_current(COND_K, COND_A, COND_L, COND_THOT_K, COND_TCOLD_K),
                float(h_fn(COND_K, COND_A, COND_L, COND_THOT_K, COND_TCOLD_K)),
            ),
        )
        errors["ssis_conduction_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_conduction_error"] = float("nan")
        print(f"warn SSIS conduction: {exc}", file=sys.stderr)

    cool = modules["newton_cooling_reference"]
    try:
        rate_fn = _require(cool, "newton_cooling_rate")
        temp_fn = _require(cool, "newton_cooling_temperature")
        err = 0.0
        for time in COOL_TIMES_S:
            local_t = newton_cooling_temperature(COOL_T0_K, COOL_TENV_K, COOL_K, time)
            err = max(
                err,
                identity_error(
                    local_t,
                    float(temp_fn(COOL_T0_K, COOL_TENV_K, COOL_K, time)),
                ),
            )
            err = max(
                err,
                identity_error(
                    newton_cooling_rate(local_t, COOL_TENV_K, COOL_K),
                    float(rate_fn(local_t, COOL_TENV_K, COOL_K)),
                ),
            )
        errors["ssis_cooling_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_cooling_error"] = float("nan")
        print(f"warn SSIS cooling: {exc}", file=sys.stderr)

    resist = modules["resistivity_reference"]
    try:
        r_fn = _require(resist, "resistance_from_resistivity")
        rho_fn = _require(resist, "resistivity_from_resistance")
        local_r = resistance_from_resistivity(RHO_OHM_M, RESIST_L_M, RESIST_A_M2)
        err = identity_error(local_r, float(r_fn(RHO_OHM_M, RESIST_L_M, RESIST_A_M2)))
        err = max(
            err,
            identity_error(
                resistivity_from_resistance(local_r, RESIST_L_M, RESIST_A_M2),
                float(rho_fn(local_r, RESIST_L_M, RESIST_A_M2)),
            ),
        )
        errors["ssis_resistivity_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_resistivity_error"] = float("nan")
        print(f"warn SSIS resistivity: {exc}", file=sys.stderr)

    refr = modules["refraction_reference"]
    try:
        snell_fn = _require(refr, "snell_refracted_angle")
        crit_fn = _require(refr, "critical_angle")
        tir_fn = _require(refr, "is_total_internal_reflection")
        err = identity_error(
            snell_refracted_angle(REFR_N1, REFR_INC_RAD, REFR_N2),
            float(snell_fn(REFR_N1, REFR_INC_RAD, REFR_N2)),
        )
        theta_c = critical_angle(REFR_N1, REFR_N2)
        err = max(err, identity_error(theta_c, float(crit_fn(REFR_N1, REFR_N2))))
        err = max(
            err,
            identity_error(
                is_total_internal_reflection(REFR_N1, theta_c + 1e-6, REFR_N2),
                bool(tir_fn(REFR_N1, theta_c + 1e-6, REFR_N2)),
            ),
        )
        errors["ssis_refraction_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_refraction_error"] = float("nan")
        print(f"warn SSIS refraction: {exc}", file=sys.stderr)

    phot = modules["photon_reference"]
    try:
        ef_fn = _require(phot, "photon_energy_from_frequency")
        el_fn = _require(phot, "photon_energy_from_wavelength")
        pm_fn = _require(phot, "photon_momentum_from_wavelength")
        err = identity_error(float(getattr(phot, "H_PLANCK", H_PLANCK)), H_PLANCK)
        err = max(
            err,
            identity_error(
                photon_energy_from_frequency(PHOTON_F_HZ),
                float(ef_fn(PHOTON_F_HZ)),
            ),
        )
        err = max(
            err,
            identity_error(
                photon_energy_from_wavelength(PHOTON_LAMBDA_M),
                float(el_fn(PHOTON_LAMBDA_M)),
            ),
        )
        err = max(
            err,
            identity_error(
                photon_momentum_from_wavelength(PHOTON_LAMBDA_M),
                float(pm_fn(PHOTON_LAMBDA_M)),
            ),
        )
        errors["ssis_photon_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_photon_error"] = float("nan")
        print(f"warn SSIS photon: {exc}", file=sys.stderr)

    fric = modules["friction_reference"]
    try:
        kin_fn = _require(fric, "kinetic_friction_force")
        stat_fn = _require(fric, "static_friction_limit")
        err = identity_error(
            kinetic_friction_force(FRICTION_MU_K, FRICTION_N),
            float(kin_fn(FRICTION_MU_K, FRICTION_N)),
        )
        err = max(
            err,
            identity_error(
                static_friction_limit(FRICTION_MU_S, FRICTION_N),
                float(stat_fn(FRICTION_MU_S, FRICTION_N)),
            ),
        )
        errors["ssis_friction_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_friction_error"] = float("nan")
        print(f"warn SSIS friction: {exc}", file=sys.stderr)

    work = modules["work_energy_reference"]
    try:
        ke_fn = _require(work, "kinetic_energy")
        pe_fn = _require(work, "gravitational_potential_energy")
        w_fn = _require(work, "work_constant_force")
        p_fn = _require(work, "mechanical_power")
        err = identity_error(
            float(getattr(work, "STANDARD_GRAVITY_MPS2", STANDARD_GRAVITY_MPS2)),
            STANDARD_GRAVITY_MPS2,
        )
        err = max(
            err,
            identity_error(kinetic_energy(WORK_MASS_KG, WORK_SPEED), float(ke_fn(WORK_MASS_KG, WORK_SPEED))),
        )
        err = max(
            err,
            identity_error(
                gravitational_potential_energy(WORK_MASS_KG, WORK_HEIGHT_M),
                float(pe_fn(WORK_MASS_KG, WORK_HEIGHT_M)),
            ),
        )
        err = max(
            err,
            identity_error(
                work_constant_force(WORK_FORCE_N, WORK_DISP_M, WORK_ANGLE_RAD),
                float(w_fn(WORK_FORCE_N, WORK_DISP_M, WORK_ANGLE_RAD)),
            ),
        )
        err = max(
            err,
            identity_error(
                mechanical_power(WORK_FORCE_N, WORK_SPEED, WORK_ANGLE_RAD),
                float(p_fn(WORK_FORCE_N, WORK_SPEED, WORK_ANGLE_RAD)),
            ),
        )
        errors["ssis_work_energy_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_work_energy_error"] = float("nan")
        print(f"warn SSIS work-energy: {exc}", file=sys.stderr)

    rot = modules["rotational_dynamics_reference"]
    try:
        torque_fn = _require(rot, "torque_from_force")
        alpha_fn = _require(rot, "angular_acceleration")
        lm_fn = _require(rot, "angular_momentum")
        rke_fn = _require(rot, "rotational_kinetic_energy")
        err = identity_error(
            torque_from_force(ROT_LEVER_M, ROT_FORCE_N, ROT_ANGLE_RAD),
            float(torque_fn(ROT_LEVER_M, ROT_FORCE_N, ROT_ANGLE_RAD)),
        )
        err = max(
            err,
            identity_error(
                angular_acceleration(ROT_TORQUE_N_M, ROT_I_KG_M2),
                float(alpha_fn(ROT_TORQUE_N_M, ROT_I_KG_M2)),
            ),
        )
        err = max(
            err,
            identity_error(
                angular_momentum(ROT_I_KG_M2, ROT_OMEGA),
                float(lm_fn(ROT_I_KG_M2, ROT_OMEGA)),
            ),
        )
        err = max(
            err,
            identity_error(
                rotational_kinetic_energy(ROT_I_KG_M2, ROT_OMEGA),
                float(rke_fn(ROT_I_KG_M2, ROT_OMEGA)),
            ),
        )
        errors["ssis_rotational_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_rotational_error"] = float("nan")
        print(f"warn SSIS rotational: {exc}", file=sys.stderr)

    kin = modules["kinematics_reference"]
    try:
        v_fn = _require(kin, "constant_acceleration_velocity")
        x_fn = _require(kin, "constant_acceleration_position")
        vs_fn = _require(kin, "constant_acceleration_velocity_squared")
        r_fn = _require(kin, "projectile_range")
        t_fn = _require(kin, "projectile_flight_time")
        h_fn = _require(kin, "projectile_max_height")
        err = identity_error(
            constant_acceleration_velocity(KIN_V0, KIN_A, KIN_T),
            float(v_fn(KIN_V0, KIN_A, KIN_T)),
        )
        err = max(
            err,
            identity_error(
                constant_acceleration_position(KIN_X0, KIN_V0, KIN_A, KIN_T),
                float(x_fn(KIN_X0, KIN_V0, KIN_A, KIN_T)),
            ),
        )
        err = max(
            err,
            identity_error(
                constant_acceleration_velocity_squared(KIN_V0, KIN_A, KIN_DISP),
                float(vs_fn(KIN_V0, KIN_A, KIN_DISP)),
            ),
        )
        err = max(
            err,
            identity_error(projectile_range(PROJ_SPEED, PROJ_ANGLE), float(r_fn(PROJ_SPEED, PROJ_ANGLE))),
        )
        err = max(
            err,
            identity_error(
                projectile_flight_time(PROJ_SPEED, PROJ_ANGLE),
                float(t_fn(PROJ_SPEED, PROJ_ANGLE)),
            ),
        )
        err = max(
            err,
            identity_error(
                projectile_max_height(PROJ_SPEED, PROJ_ANGLE),
                float(h_fn(PROJ_SPEED, PROJ_ANGLE)),
            ),
        )
        errors["ssis_kinematics_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_kinematics_error"] = float("nan")
        print(f"warn SSIS kinematics: {exc}", file=sys.stderr)

    wav = modules["wave_relation_reference"]
    try:
        s_fn = _require(wav, "wave_speed")
        w_fn = _require(wav, "wave_wavelength")
        f_fn = _require(wav, "wave_frequency")
        wl = wave_wavelength(WAVE_SPEED, WAVE_FREQ)
        err = identity_error(wave_speed(WAVE_FREQ, wl), float(s_fn(WAVE_FREQ, wl)))
        err = max(err, identity_error(wl, float(w_fn(WAVE_SPEED, WAVE_FREQ))))
        err = max(err, identity_error(wave_frequency(WAVE_SPEED, wl), float(f_fn(WAVE_SPEED, wl))))
        errors["ssis_wave_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_wave_error"] = float("nan")
        print(f"warn SSIS wave: {exc}", file=sys.stderr)

    snd = modules["sound_intensity_reference"]
    try:
        i_fn = _require(snd, "spherical_sound_intensity")
        b_fn = _require(snd, "sound_intensity_level")
        err = identity_error(
            float(getattr(snd, "REFERENCE_INTENSITY_W_M2", REFERENCE_INTENSITY_W_M2)),
            REFERENCE_INTENSITY_W_M2,
        )
        err = max(
            err,
            identity_error(
                spherical_sound_intensity(SOUND_POWER_W, SOUND_RADIUS_M),
                float(i_fn(SOUND_POWER_W, SOUND_RADIUS_M)),
            ),
        )
        err = max(
            err,
            identity_error(
                sound_intensity_level(REFERENCE_INTENSITY_W_M2),
                float(b_fn(REFERENCE_INTENSITY_W_M2)),
            ),
        )
        errors["ssis_sound_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_sound_error"] = float("nan")
        print(f"warn SSIS sound: {exc}", file=sys.stderr)

    gau = modules["gauss_symmetry_reference"]
    try:
        line_fn = _require(gau, "infinite_line_charge_field")
        sheet_fn = _require(gau, "infinite_sheet_electric_field")
        err = identity_error(float(getattr(gau, "EPSILON_0", EPSILON_0)), EPSILON_0)
        err = max(
            err,
            identity_error(
                infinite_line_charge_field(GAUSS_LAMBDA, GAUSS_R_M),
                float(line_fn(GAUSS_LAMBDA, GAUSS_R_M)),
            ),
        )
        err = max(
            err,
            identity_error(
                infinite_sheet_electric_field(GAUSS_SIGMA),
                float(sheet_fn(GAUSS_SIGMA)),
            ),
        )
        errors["ssis_gauss_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_gauss_error"] = float("nan")
        print(f"warn SSIS Gauss: {exc}", file=sys.stderr)

    lc_mod = modules["lc_resonance_reference"]
    try:
        o_fn = _require(lc_mod, "lc_angular_frequency")
        f_fn = _require(lc_mod, "lc_frequency")
        err = identity_error(lc_angular_frequency(LC_L_H, LC_C_F), float(o_fn(LC_L_H, LC_C_F)))
        err = max(err, identity_error(lc_frequency(LC_L_H, LC_C_F), float(f_fn(LC_L_H, LC_C_F))))
        errors["ssis_lc_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_lc_error"] = float("nan")
        print(f"warn SSIS LC: {exc}", file=sys.stderr)

    unc = modules["uncertainty_reference"]
    try:
        hbar_fn = _require(unc, "reduced_planck_constant")
        bound_fn = _require(unc, "uncertainty_product_bound")
        dp_fn = _require(unc, "minimum_momentum_uncertainty")
        err = identity_error(reduced_planck_constant(), float(hbar_fn()))
        err = max(err, identity_error(uncertainty_product_bound(), float(bound_fn())))
        err = max(
            err,
            identity_error(
                minimum_momentum_uncertainty(UNCERT_DX_M),
                float(dp_fn(UNCERT_DX_M)),
            ),
        )
        errors["ssis_uncertainty_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_uncertainty_error"] = float("nan")
        print(f"warn SSIS uncertainty: {exc}", file=sys.stderr)

    cap = modules["capillarity_reference"]
    try:
        y_fn = _require(cap, "young_laplace_sphere_pressure")
        s_fn = _require(cap, "soap_bubble_pressure")
        r_fn = _require(cap, "capillary_rise")
        err = identity_error(
            young_laplace_sphere_pressure(CAP_SIGMA, CAP_R_M),
            float(y_fn(CAP_SIGMA, CAP_R_M)),
        )
        err = max(
            err,
            identity_error(soap_bubble_pressure(CAP_SIGMA, CAP_R_M), float(s_fn(CAP_SIGMA, CAP_R_M))),
        )
        err = max(
            err,
            identity_error(
                capillary_rise(CAP_SIGMA, CAP_THETA_WET, CAP_RHO, CAP_R_M),
                float(r_fn(CAP_SIGMA, CAP_THETA_WET, CAP_RHO, CAP_R_M)),
            ),
        )
        errors["ssis_capillarity_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_capillarity_error"] = float("nan")
        print(f"warn SSIS capillarity: {exc}", file=sys.stderr)

    vis = modules["viscous_shear_reference"]
    try:
        stress_fn = _require(vis, "newtonian_shear_stress")
        err = identity_error(
            newtonian_shear_stress(VISCOUS_ETA, VISCOUS_SHEAR),
            float(stress_fn(VISCOUS_ETA, VISCOUS_SHEAR)),
        )
        errors["ssis_viscous_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_viscous_error"] = float("nan")
        print(f"warn SSIS viscous shear: {exc}", file=sys.stderr)

    ent = modules["entropy_reference"]
    try:
        rev_fn = _require(ent, "reversible_entropy_change")
        gas_fn = _require(ent, "ideal_gas_entropy_change")
        err = identity_error(
            reversible_entropy_change(ENTROPY_Q_J, ENTROPY_T_K),
            float(rev_fn(ENTROPY_Q_J, ENTROPY_T_K)),
        )
        err = max(
            err,
            identity_error(
                ideal_gas_entropy_change(
                    ENTROPY_N,
                    ENTROPY_CV,
                    ENTROPY_T_K,
                    ENTROPY_T_K,
                    ENTROPY_V1,
                    ENTROPY_V2,
                ),
                float(
                    gas_fn(
                        ENTROPY_N,
                        ENTROPY_CV,
                        ENTROPY_T_K,
                        ENTROPY_T_K,
                        ENTROPY_V1,
                        ENTROPY_V2,
                    )
                ),
            ),
        )
        errors["ssis_entropy_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_entropy_error"] = float("nan")
        print(f"warn SSIS entropy: {exc}", file=sys.stderr)

    gas = modules["ideal_gas_thermo_reference"]
    try:
        cv_fn = _require(gas, "ideal_gas_molar_cv")
        cp_fn = _require(gas, "ideal_gas_molar_cp")
        mayer_fn = _require(gas, "mayer_cp_minus_cv")
        u_fn = _require(gas, "ideal_gas_internal_energy")
        err = identity_error(ideal_gas_molar_cv(IDEAL_GAMMA), float(cv_fn(IDEAL_GAMMA)))
        err = max(err, identity_error(ideal_gas_molar_cp(IDEAL_GAMMA), float(cp_fn(IDEAL_GAMMA))))
        err = max(err, identity_error(mayer_cp_minus_cv(IDEAL_GAMMA), float(mayer_fn(IDEAL_GAMMA))))
        err = max(
            err,
            identity_error(
                ideal_gas_internal_energy(IDEAL_N, IDEAL_T_K, IDEAL_FREEDOM),
                float(u_fn(IDEAL_N, IDEAL_T_K, IDEAL_FREEDOM)),
            ),
        )
        errors["ssis_ideal_gas_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_ideal_gas_error"] = float("nan")
        print(f"warn SSIS ideal gas: {exc}", file=sys.stderr)

    circ = modules["circuit_law_reference"]
    try:
        p_fn = _require(circ, "electric_power")
        pi_fn = _require(circ, "electric_power_from_current")
        pv_fn = _require(circ, "electric_power_from_voltage")
        current = ohm_current(CIRCUIT_V, CIRCUIT_R)
        err = identity_error(electric_power(CIRCUIT_V, current), float(p_fn(CIRCUIT_V, current)))
        err = max(
            err,
            identity_error(
                electric_power_from_current(current, CIRCUIT_R),
                float(pi_fn(current, CIRCUIT_R)),
            ),
        )
        err = max(
            err,
            identity_error(
                electric_power_from_voltage(CIRCUIT_V, CIRCUIT_R),
                float(pv_fn(CIRCUIT_V, CIRCUIT_R)),
            ),
        )
        errors["ssis_circuit_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_circuit_error"] = float("nan")
        print(f"warn SSIS circuit power: {exc}", file=sys.stderr)

    mag = modules["magnetostatic_source_reference"]
    try:
        axis_fn = _require(mag, "circular_loop_axis_field")
        center_fn = _require(mag, "circular_loop_center_field")
        err = identity_error(float(getattr(mag, "MU_0", MU_0)), MU_0)
        err = max(
            err,
            identity_error(
                circular_loop_center_field(LOOP_I_A, LOOP_R_M),
                float(center_fn(LOOP_I_A, LOOP_R_M)),
            ),
        )
        err = max(
            err,
            identity_error(
                circular_loop_axis_field(LOOP_I_A, LOOP_R_M, LOOP_Z_M),
                float(axis_fn(LOOP_I_A, LOOP_R_M, LOOP_Z_M)),
            ),
        )
        errors["ssis_magnetostatic_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_magnetostatic_error"] = float("nan")
        print(f"warn SSIS loop field: {exc}", file=sys.stderr)

    nuc = modules["nuclear_binding_reference"]
    try:
        me_fn = _require(nuc, "mass_energy")
        err = identity_error(float(getattr(nuc, "C_LIGHT", C_LIGHT)), C_LIGHT)
        err = max(
            err,
            identity_error(mass_energy(NUCLEAR_MASS_KG), float(me_fn(NUCLEAR_MASS_KG))),
        )
        errors["ssis_nuclear_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_nuclear_error"] = float("nan")
        print(f"warn SSIS mass-energy: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with the twenty-two physics-root-3 reference modules "
            f"(optional; preferred SHA {SSIS_PHYSICS_ROOT_3_SHA[:8]}, PR #324 merge)"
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
                print("skip/partial SSIS: physics-root-3 modules have no comparable names")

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