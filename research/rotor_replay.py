"""Small Aoi integration fixtures for an explicitly idealized axial rotor.

SSIS owns inertia and the closed-form angle/loss. FFSS owns numerical
integration of angular velocity/energy. This module only joins their records
at the same times; it does not implement another solver or browser clock.
"""
from __future__ import annotations

import math

from fluidlib.rotational_drag_sim import simulate_rotational_drag
from ssislib.rigid_rotor_linear_drag_reference import rigid_rotor_linear_drag_rotation
from ssislib.rotational_dynamics_reference import (
    moment_of_inertia_point_mass, moment_of_inertia_solid_sphere,
)


def replay_case(inertia, drag, omega0=12.0, *, duration=3.0, steps=2400, sample_count=61):
    numerical = simulate_rotational_drag(
        inertia_kg_m2=inertia, drag_b=drag, omega0_rad_s=omega0,
        duration_s=duration, steps=steps, sample_count=sample_count,
    )
    if not numerical["energy_matches_closed"]:
        raise ValueError("FFSS energy acceptance failed")
    rows = []
    for observed in numerical["samples"]:
        exact = rigid_rotor_linear_drag_rotation(
            observed["time_s"], inertia_kg_m2=inertia, drag_b=drag, omega0_rad_s=omega0,
        )
        # RK4 owns omega/kinetic energy; SSIS owns signed angle and stable loss.
        if not math.isclose(observed["omega_rad_s"], exact["omega_rad_s"], rel_tol=1e-8, abs_tol=1e-12):
            raise ValueError("FFSS/SSIS angular velocity disagreement")
        if not math.isclose(observed["kinetic_energy_j"], exact["kinetic_energy_j"], rel_tol=1e-8, abs_tol=1e-15):
            raise ValueError("FFSS/SSIS kinetic energy disagreement")
        rows.append({
            "time_s": observed["time_s"],
            "omega_rad_s": observed["omega_rad_s"],
            "kinetic_energy_j": observed["kinetic_energy_j"],
            "angle_rad": exact["angle_rad"],
            "energy_lost_j": exact["energy_lost_j"],
            "loss_power_w": exact["loss_power_w"],
        })
    return {
        "inertia_kg_m2": inertia, "drag_b": drag, "omega0_rad_s": omega0,
        "duration_s": duration, "steps": steps,
        "energy0_j": numerical["energy0_j"],
        "max_omega_abs_err": numerical["max_omega_abs_err"],
        "max_energy_rel_err": numerical["max_energy_rel_err"],
        "rows": rows,
    }


def build_cases():
    # Hypothetical dimensional inputs, not measured masses/bearing constants.
    sphere = {"id": "ball", "mass_kg": 0.10, "radius_m": 0.025,
              "inertia_kg_m2": moment_of_inertia_solid_sphere(0.10, 0.025)}
    spinner = {"id": "spinner", "lobe_mass_kg": 0.02, "radius_m": 0.03, "lobes": 3,
               "inertia_kg_m2": 3 * moment_of_inertia_point_mass(0.02, 0.03)}
    arbitrary = {"id": "custom", "inertia_kg_m2": 5e-5}
    drag_rates = {"ideal": 0.0, "near": 0.001, "damped": 0.4, "fast": 2.0}
    models = []
    for assumptions in (sphere, spinner, arbitrary):
        inertia = assumptions["inertia_kg_m2"]
        models.append({"assumptions": assumptions, "cases": [
            {"id": key, "drag_rate_s_inv": rate, **replay_case(inertia, inertia * rate)}
            for key, rate in drag_rates.items()
        ]})
    return {
        "schema": "aoi-rotor-replay/1",
        "scope": "idealized_fixed_axis_linear_drag_finite_observation",
        "units": {"time": "s", "angle": "rad", "omega": "rad/s", "inertia": "kg m^2",
                  "drag": "kg m^2/s", "energy": "J", "power": "W"},
        "models": models,
    }
