#!/usr/bin/env python3
"""Judge seven physics-root identities with a stdlib --check.

Aoi owns the registered propositions and this stdlib check. SciSeqInfSuites
owns the physics closed forms at merge d371fc5a (PR #325). Local functions
recompute the same identities for the check; optional --ssis only
cross-checks the sibling values. It does not replace the stdlib --check,
and this package does not export the SSIS public API as Aoi closed forms.

Feature head f133e4ec is not the pin. Earlier physics-root groups stay in
research/physics-root-identities{,-2,-3}. No animation. No FFSS.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


G_GRAV = 6.67430e-11
EPSILON_0 = 8.8541878128e-12
E_CHARGE = 1.602176634e-19
H_PLANCK = 6.62607015e-34
C_LIGHT = 299792458.0
RYDBERG_EV = 13.605693122994
M_ELECTRON = 9.1093837015e-31
STEFAN_BOLTZMANN = 5.670374419e-8
WIEN_DISPLACEMENT_M_K = 2.897771955e-3
K_BOLTZMANN = 1.380649e-23
STANDARD_GRAVITY_MPS2 = 9.80665

# Optional --ssis pin: SciSeqInfSuites PR #325 merge on main.
# Feature head f133e4ec is not the pin. --ssis still loads whatever checkout is given.
SSIS_PHYSICS_ROOT_4_SHA = "d371fc5ae5229922124267ee5baefc3548a5e785"

SSIS_MODULES = (
    "blackbody_reference",
    "bohr_hydrogen_reference",
    "charged_sphere_reference",
    "compton_scattering_reference",
    "nonlinear_pendulum_reference",
    "orbital_speed_reference",
    "thin_lens_reference",
)

ORBITAL_MASS_KG = 5.972e24
ORBITAL_RADIUS_M = 6.371e6

BOHR_N_INITIAL = 3
BOHR_N_FINAL = 2

COMPTON_WAVELENGTH_M = 1.0e-10

THIN_LENS_OBJECT_M = 0.3
THIN_LENS_FOCAL_M = 0.1
THIN_LENS_EXPECTED_IMAGE_M = 0.15

SPHERE_CHARGE_C = 1.0e-6
SPHERE_RADIUS_M = 0.50
SPHERE_INTERIOR_R_M = 0.25
SPHERE_EXTERIOR_R_M = 1.20
SPHERE_EPS_R = 1.0

BLACKBODY_T_K = 5500.0
BLACKBODY_T_ENV_K = 5500.0
BLACKBODY_WAVELENGTH_M = 5.0e-7
BLACKBODY_EMISSIVITY = 0.92
BLACKBODY_AREA_M2 = 0.040

PENDULUM_LENGTH_M = 1.0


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


def _positive_int(value: int, name: str) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def identity_error(left: float, right: float) -> float:
    """Relative disagreement, or the absolute gap when both values are near zero."""
    first = float(left)
    second = float(right)
    delta = abs(first - second)
    scale = max(abs(first), abs(second))
    if scale < 1e-12:
        return delta
    return delta / scale


def coulomb_constant(*, epsilon0: float = EPSILON_0) -> float:
    """k = 1 / (4 π ε0). Local check helper only."""
    eps = _positive(epsilon0, "epsilon0")
    return 1.0 / (4.0 * math.pi * eps)


def circular_orbit_speed(
    central_mass_kg: float,
    radius_m: float,
    gravitational_constant: float = G_GRAV,
) -> float:
    mass = _positive(central_mass_kg, "central_mass_kg")
    radius = _positive(radius_m, "radius_m")
    constant = _positive(gravitational_constant, "gravitational_constant")
    return math.sqrt(constant * mass / radius)


def escape_speed(
    central_mass_kg: float,
    radius_m: float,
    gravitational_constant: float = G_GRAV,
) -> float:
    circular = circular_orbit_speed(central_mass_kg, radius_m, gravitational_constant)
    return math.sqrt(2.0) * circular


def bohr_level_energy_ev(principal_n: int) -> float:
    level = _positive_int(principal_n, "principal_n")
    return -RYDBERG_EV / (level * level)


def bohr_transition(n_initial: int, n_final: int) -> dict[str, float]:
    initial = _positive_int(n_initial, "n_initial")
    final = _positive_int(n_final, "n_final")
    if initial == final:
        raise ValueError("n_initial and n_final must differ")
    delta_e_ev = abs(bohr_level_energy_ev(final) - bohr_level_energy_ev(initial))
    delta_e_j = delta_e_ev * E_CHARGE
    wavelength = (H_PLANCK * C_LIGHT) / delta_e_j
    return {
        "photon_energy_ev": delta_e_ev,
        "photon_energy_j": delta_e_j,
        "wavelength_m": wavelength,
    }


def compton_wavelength() -> float:
    return H_PLANCK / (M_ELECTRON * C_LIGHT)


def compton_wavelength_shift(angle_deg: float) -> float:
    angle = _finite_real(angle_deg, "angle_deg")
    if angle < 0.0 or angle > 180.0:
        raise ValueError("angle_deg must lie in [0, 180]")
    return compton_wavelength() * (1.0 - math.cos(math.radians(angle)))


def compton_scattering_state(wavelength_m: float, angle_deg: float) -> dict[str, float]:
    wavelength = _positive(wavelength_m, "wavelength_m")
    shift = compton_wavelength_shift(angle_deg)
    scattered = wavelength + shift
    energy_in = (H_PLANCK * C_LIGHT) / wavelength
    energy_out = (H_PLANCK * C_LIGHT) / scattered
    return {
        "delta_wavelength_m": shift,
        "scattered_wavelength_m": scattered,
        "recoil_electron_energy_j": energy_in - energy_out,
    }


def thin_lens_image(object_dist_m: float, focal_length_m: float) -> dict[str, float]:
    object_distance = _positive(object_dist_m, "object_dist_m")
    focal = _finite_real(focal_length_m, "focal_length_m")
    if focal == 0.0:
        raise ValueError("focal_length_m must be non-zero")
    inverse_image = 1.0 / focal - 1.0 / object_distance
    if abs(inverse_image) < 1e-15:
        raise ValueError("object at focal point produces image at infinity")
    image = 1.0 / inverse_image
    return {
        "image_dist_m": image,
        "magnification": -image / object_distance,
        "is_real_image": 1.0 if image > 0.0 else 0.0,
    }


def uniform_sphere_electrostatics(
    total_charge_c: float,
    sphere_radius_m: float,
    radial_r_m: float,
    relative_permittivity: float = 1.0,
) -> dict[str, float]:
    charge = _finite_real(total_charge_c, "total_charge_c")
    radius = _positive(sphere_radius_m, "sphere_radius_m")
    radial = _finite_real(radial_r_m, "radial_r_m")
    if radial < 0.0:
        raise ValueError("radial_r_m must be nonnegative")
    permittivity = _positive(relative_permittivity, "relative_permittivity")
    coulomb = coulomb_constant()
    if radial <= radius:
        field = (coulomb / permittivity) * (charge * radial) / (radius**3)
        potential = (coulomb * charge / radius) * (
            1.0 + (1.0 / (2.0 * permittivity)) * (1.0 - (radial / radius) ** 2)
        )
    else:
        field = (coulomb * charge) / (radial * radial)
        potential = (coulomb * charge) / radial
    self_energy = (3.0 * coulomb * charge * charge) / (5.0 * permittivity * radius)
    return {
        "electric_field_v_m": field,
        "potential_v": potential,
        "self_energy_j": self_energy,
    }


def stefan_boltzmann_exitance(temperature_k: float) -> float:
    temperature = _positive(temperature_k, "temperature_k")
    return STEFAN_BOLTZMANN * temperature**4


def wien_peak_wavelength(temperature_k: float) -> float:
    temperature = _positive(temperature_k, "temperature_k")
    return WIEN_DISPLACEMENT_M_K / temperature


def planck_spectral_radiance(temperature_k: float, wavelength_m: float) -> float:
    temperature = _positive(temperature_k, "temperature_k")
    wavelength = _positive(wavelength_m, "wavelength_m")
    exponent = (H_PLANCK * C_LIGHT) / (wavelength * K_BOLTZMANN * temperature)
    if exponent > 700.0:
        return 0.0
    return (2.0 * H_PLANCK * C_LIGHT * C_LIGHT) / (
        (wavelength**5) * math.expm1(exponent)
    )


def stefan_boltzmann_net_power(
    emissivity: float,
    area_m2: float,
    temperature_k: float,
    environment_k: float,
) -> float:
    emissivity_value = _finite_real(emissivity, "emissivity")
    if emissivity_value <= 0.0 or emissivity_value > 1.0:
        raise ValueError("emissivity must be in (0, 1]")
    area = _positive(area_m2, "area_m2")
    temperature = _positive(temperature_k, "temperature_k")
    environment = _finite_real(environment_k, "environment_k")
    if environment < 0.0:
        raise ValueError("environment_k must be nonnegative")
    return (
        emissivity_value
        * STEFAN_BOLTZMANN
        * area
        * (temperature**4 - environment**4)
    )


def simple_pendulum_period(
    *,
    length_m: float = 1.0,
    gravity_mps2: float = STANDARD_GRAVITY_MPS2,
) -> float:
    length = _positive(length_m, "length_m")
    gravity = _positive(gravity_mps2, "gravity_mps2")
    return 2.0 * math.pi * math.sqrt(length / gravity)


def unit_row() -> dict[str, float]:
    # PR4I1: orbital speed
    orbital_error = identity_error(G_GRAV, 6.67430e-11)
    circular = circular_orbit_speed(ORBITAL_MASS_KG, ORBITAL_RADIUS_M)
    escape = escape_speed(ORBITAL_MASS_KG, ORBITAL_RADIUS_M)
    orbital_error = max(
        orbital_error,
        identity_error(circular, math.sqrt(G_GRAV * ORBITAL_MASS_KG / ORBITAL_RADIUS_M)),
    )
    orbital_error = max(orbital_error, identity_error(escape, math.sqrt(2.0) * circular))

    # PR4I2: Bohr hydrogen
    bohr_error = identity_error(RYDBERG_EV, 13.605693122994)
    e2 = bohr_level_energy_ev(BOHR_N_FINAL)
    e3 = bohr_level_energy_ev(BOHR_N_INITIAL)
    bohr_error = max(bohr_error, identity_error(e2, -RYDBERG_EV / (BOHR_N_FINAL * BOHR_N_FINAL)))
    bohr_error = max(bohr_error, identity_error(e3, -RYDBERG_EV / (BOHR_N_INITIAL * BOHR_N_INITIAL)))
    transition = bohr_transition(BOHR_N_INITIAL, BOHR_N_FINAL)
    bohr_error = max(
        bohr_error,
        identity_error(transition["photon_energy_ev"], abs(e3 - e2)),
    )
    bohr_error = max(
        bohr_error,
        identity_error(
            transition["wavelength_m"],
            (H_PLANCK * C_LIGHT) / transition["photon_energy_j"],
        ),
    )

    # PR4I3: Compton scattering
    lambda_c = compton_wavelength()
    compton_error = identity_error(lambda_c, H_PLANCK / (M_ELECTRON * C_LIGHT))
    compton_error = max(compton_error, identity_error(M_ELECTRON, 9.1093837015e-31))
    shift_0 = compton_wavelength_shift(0.0)
    shift_180 = compton_wavelength_shift(180.0)
    compton_error = max(compton_error, identity_error(shift_0, 0.0))
    compton_error = max(compton_error, identity_error(shift_180, 2.0 * lambda_c))
    state = compton_scattering_state(COMPTON_WAVELENGTH_M, 90.0)
    compton_error = max(
        compton_error,
        identity_error(state["delta_wavelength_m"], compton_wavelength_shift(90.0)),
    )
    compton_error = max(
        compton_error,
        identity_error(
            state["scattered_wavelength_m"],
            COMPTON_WAVELENGTH_M + state["delta_wavelength_m"],
        ),
    )

    # PR4I4: thin lens
    lens = thin_lens_image(THIN_LENS_OBJECT_M, THIN_LENS_FOCAL_M)
    thin_lens_error = identity_error(
        lens["image_dist_m"],
        1.0 / (1.0 / THIN_LENS_FOCAL_M - 1.0 / THIN_LENS_OBJECT_M),
    )
    thin_lens_error = max(
        thin_lens_error, identity_error(lens["image_dist_m"], THIN_LENS_EXPECTED_IMAGE_M)
    )
    thin_lens_error = max(
        thin_lens_error,
        identity_error(lens["magnification"], -lens["image_dist_m"] / THIN_LENS_OBJECT_M),
    )

    # PR4I5: charged sphere
    charged_sphere_error = identity_error(EPSILON_0, 8.8541878128e-12)
    interior = uniform_sphere_electrostatics(
        SPHERE_CHARGE_C, SPHERE_RADIUS_M, SPHERE_INTERIOR_R_M, SPHERE_EPS_R
    )
    exterior = uniform_sphere_electrostatics(
        SPHERE_CHARGE_C, SPHERE_RADIUS_M, SPHERE_EXTERIOR_R_M, SPHERE_EPS_R
    )
    k = coulomb_constant()
    charged_sphere_error = max(
        charged_sphere_error,
        identity_error(
            exterior["electric_field_v_m"],
            k * SPHERE_CHARGE_C / (SPHERE_EXTERIOR_R_M * SPHERE_EXTERIOR_R_M),
        ),
    )
    charged_sphere_error = max(
        charged_sphere_error,
        identity_error(
            exterior["potential_v"],
            k * SPHERE_CHARGE_C / SPHERE_EXTERIOR_R_M,
        ),
    )
    charged_sphere_error = max(
        charged_sphere_error,
        identity_error(
            interior["electric_field_v_m"],
            (k / SPHERE_EPS_R)
            * (SPHERE_CHARGE_C * SPHERE_INTERIOR_R_M)
            / (SPHERE_RADIUS_M**3),
        ),
    )

    # PR4I6: blackbody
    blackbody_error = identity_error(STEFAN_BOLTZMANN, 5.670374419e-8)
    blackbody_error = max(
        blackbody_error, identity_error(WIEN_DISPLACEMENT_M_K, 2.897771955e-3)
    )
    exitance = stefan_boltzmann_exitance(BLACKBODY_T_K)
    blackbody_error = max(
        blackbody_error,
        identity_error(exitance, STEFAN_BOLTZMANN * BLACKBODY_T_K**4),
    )
    peak = wien_peak_wavelength(BLACKBODY_T_K)
    blackbody_error = max(
        blackbody_error, identity_error(peak, WIEN_DISPLACEMENT_M_K / BLACKBODY_T_K)
    )
    radiance = planck_spectral_radiance(BLACKBODY_T_K, BLACKBODY_WAVELENGTH_M)
    exponent = (H_PLANCK * C_LIGHT) / (
        BLACKBODY_WAVELENGTH_M * K_BOLTZMANN * BLACKBODY_T_K
    )
    expected_radiance = (2.0 * H_PLANCK * C_LIGHT * C_LIGHT) / (
        (BLACKBODY_WAVELENGTH_M**5) * math.expm1(exponent)
    )
    blackbody_error = max(blackbody_error, identity_error(radiance, expected_radiance))
    net_equal = stefan_boltzmann_net_power(
        BLACKBODY_EMISSIVITY,
        BLACKBODY_AREA_M2,
        BLACKBODY_T_ENV_K,
        BLACKBODY_T_ENV_K,
    )
    blackbody_error = max(blackbody_error, identity_error(net_equal, 0.0))

    # PR4I7: simple pendulum
    period = simple_pendulum_period(length_m=PENDULUM_LENGTH_M)
    pendulum_error = identity_error(
        period, 2.0 * math.pi * math.sqrt(PENDULUM_LENGTH_M / STANDARD_GRAVITY_MPS2)
    )

    return {
        "orbital_error": orbital_error,
        "bohr_error": bohr_error,
        "compton_error": compton_error,
        "thin_lens_error": thin_lens_error,
        "charged_sphere_error": charged_sphere_error,
        "blackbody_error": blackbody_error,
        "pendulum_error": pendulum_error,
    }


CHECKS = (
    ("PR4I1", "orbital_error", 1e-12),
    ("PR4I2", "bohr_error", 1e-12),
    ("PR4I3", "compton_error", 1e-12),
    ("PR4I4", "thin_lens_error", 1e-12),
    ("PR4I5", "charged_sphere_error", 1e-12),
    ("PR4I6", "blackbody_error", 1e-12),
    ("PR4I7", "pendulum_error", 1e-12),
)

SSIS_CHECKS = tuple(
    (f"PR4X{index}", f"ssis_{col}", 1e-12)
    for index, (_, col, _) in enumerate(CHECKS, start=1)
)


def try_load_ssis(ssis_root: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Load the seven SSIS physics-root-4 modules, or explain why not."""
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
        import ssislib.blackbody_reference as blackbody  # noqa: WPS433
        import ssislib.bohr_hydrogen_reference as bohr  # noqa: WPS433
        import ssislib.charged_sphere_reference as charged_sphere  # noqa: WPS433
        import ssislib.compton_scattering_reference as compton  # noqa: WPS433
        import ssislib.nonlinear_pendulum_reference as pendulum  # noqa: WPS433
        import ssislib.orbital_speed_reference as orbital  # noqa: WPS433
        import ssislib.thin_lens_reference as thin_lens  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001
        return None, f"failed to load SSIS physics-root-4 modules: {exc}"
    return {
        "blackbody_reference": blackbody,
        "bohr_hydrogen_reference": bohr,
        "charged_sphere_reference": charged_sphere,
        "compton_scattering_reference": compton,
        "nonlinear_pendulum_reference": pendulum,
        "orbital_speed_reference": orbital,
        "thin_lens_reference": thin_lens,
    }, None


def _require(module: Any, name: str) -> Any:
    fn = getattr(module, name, None)
    if not callable(fn):
        raise RuntimeError(f"SSIS module is missing comparable function {name}")
    return fn


def ssis_crosscheck_row(modules: dict[str, Any]) -> dict[str, float]:
    """Compare local identities with SSIS closed forms."""
    errors: dict[str, float] = {}

    orb = modules["orbital_speed_reference"]
    try:
        circ_fn = _require(orb, "circular_orbit_speed")
        esc_fn = _require(orb, "escape_speed")
        local_circ = circular_orbit_speed(ORBITAL_MASS_KG, ORBITAL_RADIUS_M)
        local_esc = escape_speed(ORBITAL_MASS_KG, ORBITAL_RADIUS_M)
        err = identity_error(local_circ, float(circ_fn(ORBITAL_MASS_KG, ORBITAL_RADIUS_M)))
        err = max(err, identity_error(local_esc, float(esc_fn(ORBITAL_MASS_KG, ORBITAL_RADIUS_M))))
        err = max(
            err,
            identity_error(
                escape_speed(ORBITAL_MASS_KG, ORBITAL_RADIUS_M),
                math.sqrt(2.0) * local_circ,
            ),
        )
        errors["ssis_orbital_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_orbital_error"] = float("nan")
        print(f"warn SSIS orbital: {exc}", file=sys.stderr)

    bohr_mod = modules["bohr_hydrogen_reference"]
    try:
        level_fn = _require(bohr_mod, "bohr_level_energy_ev")
        trans_fn = _require(bohr_mod, "bohr_transition")
        err = identity_error(
            bohr_level_energy_ev(BOHR_N_FINAL),
            float(level_fn(BOHR_N_FINAL)),
        )
        local_trans = bohr_transition(BOHR_N_INITIAL, BOHR_N_FINAL)
        ssis_trans = trans_fn(BOHR_N_INITIAL, BOHR_N_FINAL)
        err = max(
            err,
            identity_error(local_trans["photon_energy_ev"], float(ssis_trans["photon_energy_ev"])),
        )
        err = max(
            err,
            identity_error(local_trans["wavelength_m"], float(ssis_trans["wavelength_m"])),
        )
        errors["ssis_bohr_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_bohr_error"] = float("nan")
        print(f"warn SSIS Bohr: {exc}", file=sys.stderr)

    comp = modules["compton_scattering_reference"]
    try:
        wl_fn = _require(comp, "compton_wavelength")
        shift_fn = _require(comp, "compton_wavelength_shift")
        state_fn = _require(comp, "compton_scattering_state")
        err = identity_error(compton_wavelength(), float(wl_fn()))
        err = max(err, identity_error(compton_wavelength_shift(0.0), float(shift_fn(0.0))))
        err = max(
            err,
            identity_error(compton_wavelength_shift(180.0), float(shift_fn(180.0))),
        )
        local_state = compton_scattering_state(COMPTON_WAVELENGTH_M, 90.0)
        ssis_state = state_fn(COMPTON_WAVELENGTH_M, 90.0)
        err = max(
            err,
            identity_error(
                local_state["scattered_wavelength_m"],
                float(ssis_state["scattered_wavelength_m"]),
            ),
        )
        errors["ssis_compton_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_compton_error"] = float("nan")
        print(f"warn SSIS Compton: {exc}", file=sys.stderr)

    lens = modules["thin_lens_reference"]
    try:
        image_fn = _require(lens, "thin_lens_image")
        local_lens = thin_lens_image(THIN_LENS_OBJECT_M, THIN_LENS_FOCAL_M)
        ssis_lens = image_fn(THIN_LENS_OBJECT_M, THIN_LENS_FOCAL_M)
        err = identity_error(local_lens["image_dist_m"], float(ssis_lens["image_dist_m"]))
        err = max(
            err,
            identity_error(local_lens["magnification"], float(ssis_lens["magnification"])),
        )
        errors["ssis_thin_lens_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_thin_lens_error"] = float("nan")
        print(f"warn SSIS thin lens: {exc}", file=sys.stderr)

    sphere = modules["charged_sphere_reference"]
    try:
        sphere_fn = _require(sphere, "uniform_sphere_electrostatics")
        local_ext = uniform_sphere_electrostatics(
            SPHERE_CHARGE_C, SPHERE_RADIUS_M, SPHERE_EXTERIOR_R_M, SPHERE_EPS_R
        )
        ssis_ext = sphere_fn(
            SPHERE_CHARGE_C, SPHERE_RADIUS_M, SPHERE_EXTERIOR_R_M, SPHERE_EPS_R
        )
        err = identity_error(
            local_ext["electric_field_v_m"], float(ssis_ext["electric_field_v_m"])
        )
        err = max(
            err,
            identity_error(local_ext["potential_v"], float(ssis_ext["potential_v"])),
        )
        local_int = uniform_sphere_electrostatics(
            SPHERE_CHARGE_C, SPHERE_RADIUS_M, SPHERE_INTERIOR_R_M, SPHERE_EPS_R
        )
        ssis_int = sphere_fn(
            SPHERE_CHARGE_C, SPHERE_RADIUS_M, SPHERE_INTERIOR_R_M, SPHERE_EPS_R
        )
        err = max(
            err,
            identity_error(
                local_int["electric_field_v_m"], float(ssis_int["electric_field_v_m"])
            ),
        )
        errors["ssis_charged_sphere_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_charged_sphere_error"] = float("nan")
        print(f"warn SSIS charged sphere: {exc}", file=sys.stderr)

    bb = modules["blackbody_reference"]
    try:
        exit_fn = _require(bb, "stefan_boltzmann_exitance")
        wien_fn = _require(bb, "wien_peak_wavelength")
        planck_fn = _require(bb, "planck_spectral_radiance")
        net_fn = _require(bb, "stefan_boltzmann_net_power")
        err = identity_error(float(getattr(bb, "STEFAN_BOLTZMANN", STEFAN_BOLTZMANN)), STEFAN_BOLTZMANN)
        err = max(
            err,
            identity_error(
                float(getattr(bb, "WIEN_DISPLACEMENT_M_K", WIEN_DISPLACEMENT_M_K)),
                WIEN_DISPLACEMENT_M_K,
            ),
        )
        err = max(
            err,
            identity_error(
                stefan_boltzmann_exitance(BLACKBODY_T_K),
                float(exit_fn(BLACKBODY_T_K)),
            ),
        )
        err = max(
            err,
            identity_error(
                wien_peak_wavelength(BLACKBODY_T_K),
                float(wien_fn(BLACKBODY_T_K)),
            ),
        )
        err = max(
            err,
            identity_error(
                planck_spectral_radiance(BLACKBODY_T_K, BLACKBODY_WAVELENGTH_M),
                float(planck_fn(BLACKBODY_T_K, BLACKBODY_WAVELENGTH_M)),
            ),
        )
        err = max(
            err,
            identity_error(
                stefan_boltzmann_net_power(
                    BLACKBODY_EMISSIVITY,
                    BLACKBODY_AREA_M2,
                    BLACKBODY_T_ENV_K,
                    BLACKBODY_T_ENV_K,
                ),
                float(
                    net_fn(
                        BLACKBODY_EMISSIVITY,
                        BLACKBODY_AREA_M2,
                        BLACKBODY_T_ENV_K,
                        BLACKBODY_T_ENV_K,
                    )
                ),
            ),
        )
        errors["ssis_blackbody_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_blackbody_error"] = float("nan")
        print(f"warn SSIS blackbody: {exc}", file=sys.stderr)

    pend = modules["nonlinear_pendulum_reference"]
    try:
        period_fn = _require(pend, "simple_pendulum_period")
        err = identity_error(
            simple_pendulum_period(length_m=PENDULUM_LENGTH_M),
            float(period_fn(length_m=PENDULUM_LENGTH_M)),
        )
        errors["ssis_pendulum_error"] = err
    except Exception as exc:  # noqa: BLE001
        errors["ssis_pendulum_error"] = float("nan")
        print(f"warn SSIS pendulum: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with the seven physics-root-4 reference modules "
            f"(optional; preferred SHA {SSIS_PHYSICS_ROOT_4_SHA[:8]}, PR #325 merge)"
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
                print("skip/partial SSIS: physics-root-4 modules have no comparable names")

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