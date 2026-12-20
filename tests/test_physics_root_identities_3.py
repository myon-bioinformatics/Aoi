
"""research/physics-root-identities-3: pre-registered physics-root identity checks."""

from __future__ import annotations

import math, os, runpy, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/physics-root-identities-3/physics_root_identities_3_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(
    os.environ.get(
        "AOI_C004_SSIS_ROOT",
        os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites")),
    )
)
SSIS_MODULES = MATH["SSIS_MODULES"]

_STUB_MODULES = {
    "calorimetry_reference.py": textwrap.dedent(
        """\
def heat_capacity_energy(mass_kg, specific_heat_j_per_kg_k, temperature_change_k):
    return mass_kg * specific_heat_j_per_kg_k * temperature_change_k
def temperature_change_from_heat(heat_j, mass_kg, specific_heat_j_per_kg_k):
    return heat_j / (mass_kg * specific_heat_j_per_kg_k)
def calorimetric_equilibrium_temperature(m1, c1, t1, m2, c2, t2):
    cap1, cap2 = m1*c1, m2*c2
    return (cap1*t1 + cap2*t2) / (cap1 + cap2)
        """
    ),
    "capillarity_reference.py": textwrap.dedent(
        """\
import math
STANDARD_GRAVITY_MPS2 = 9.80665
def young_laplace_sphere_pressure(surface_tension_n_m, radius_m):
    return 2.0 * surface_tension_n_m / radius_m
def soap_bubble_pressure(surface_tension_n_m, radius_m):
    return 4.0 * surface_tension_n_m / radius_m
def capillary_rise(surface_tension_n_m, contact_angle_rad, density_kg_m3, radius_m, gravity_mps2=STANDARD_GRAVITY_MPS2):
    return 2.0 * surface_tension_n_m * math.cos(contact_angle_rad) / (density_kg_m3 * gravity_mps2 * radius_m)
        """
    ),
    "circuit_law_reference.py": textwrap.dedent(
        """\
def electric_power(voltage_v, current_a):
    return voltage_v * current_a
def electric_power_from_current(current_a, resistance_ohm):
    return current_a * current_a * resistance_ohm
def electric_power_from_voltage(voltage_v, resistance_ohm):
    return voltage_v * voltage_v / resistance_ohm
        """
    ),
    "entropy_reference.py": textwrap.dedent(
        """\
import math
R_GAS = 8.314462618
def reversible_entropy_change(heat_j, temperature_k):
    return heat_j / temperature_k
def ideal_gas_entropy_change(n_mol, molar_cv_j_per_mol_k, temperature1_k, temperature2_k, volume1_m3, volume2_m3):
    return n_mol * molar_cv_j_per_mol_k * math.log(temperature2_k/temperature1_k) + n_mol * R_GAS * math.log(volume2_m3/volume1_m3)
        """
    ),
    "friction_reference.py": textwrap.dedent(
        """\
def kinetic_friction_force(mu_k, normal_n):
    return mu_k * normal_n
def static_friction_limit(mu_s, normal_n):
    return mu_s * normal_n
        """
    ),
    "gauss_symmetry_reference.py": textwrap.dedent(
        """\
import math
EPSILON_0 = 8.8541878128e-12
def infinite_line_charge_field(linear_density_c_per_m, radius_m, epsilon0=EPSILON_0):
    return linear_density_c_per_m / (2.0 * math.pi * epsilon0 * radius_m)
def infinite_sheet_electric_field(surface_density_c_per_m2, epsilon0=EPSILON_0):
    return surface_density_c_per_m2 / (2.0 * epsilon0)
        """
    ),
    "ideal_gas_thermo_reference.py": textwrap.dedent(
        """\
R_GAS = 8.314462618
def ideal_gas_molar_cv(gamma):
    return R_GAS / (gamma - 1.0)
def ideal_gas_molar_cp(gamma):
    return gamma * R_GAS / (gamma - 1.0)
def mayer_cp_minus_cv(gamma):
    return ideal_gas_molar_cp(gamma) - ideal_gas_molar_cv(gamma)
def ideal_gas_internal_energy(n_mol, temperature_k, degrees_of_freedom):
    return 0.5 * degrees_of_freedom * n_mol * R_GAS * temperature_k
        """
    ),
    "kinematics_reference.py": textwrap.dedent(
        """\
import math
STANDARD_GRAVITY_MPS2 = 9.80665
def constant_acceleration_velocity(initial_velocity_mps, acceleration_mps2, time_s):
    return initial_velocity_mps + acceleration_mps2 * time_s
def constant_acceleration_position(initial_position_m, initial_velocity_mps, acceleration_mps2, time_s):
    return initial_position_m + initial_velocity_mps * time_s + 0.5 * acceleration_mps2 * time_s * time_s
def constant_acceleration_velocity_squared(initial_velocity_mps, acceleration_mps2, displacement_m):
    v2 = initial_velocity_mps**2 + 2*acceleration_mps2*displacement_m
    if v2 < 0: raise ValueError
    return v2
def projectile_range(speed_mps, angle_rad, gravity_mps2=STANDARD_GRAVITY_MPS2):
    return speed_mps**2 * math.sin(2*angle_rad) / gravity_mps2
def projectile_flight_time(speed_mps, angle_rad, gravity_mps2=STANDARD_GRAVITY_MPS2):
    return 2 * speed_mps * math.sin(angle_rad) / gravity_mps2
def projectile_max_height(speed_mps, angle_rad, gravity_mps2=STANDARD_GRAVITY_MPS2):
    v = speed_mps * math.sin(angle_rad)
    return v*v / (2*gravity_mps2)
        """
    ),
    "lc_resonance_reference.py": textwrap.dedent(
        """\
import math
def lc_angular_frequency(inductance_h, capacitance_f):
    return 1.0 / math.sqrt(inductance_h * capacitance_f)
def lc_frequency(inductance_h, capacitance_f):
    return lc_angular_frequency(inductance_h, capacitance_f) / (2.0 * math.pi)
        """
    ),
    "magnetostatic_source_reference.py": textwrap.dedent(
        """\
import math
MU_0 = 1.25663706212e-6
def circular_loop_axis_field(current_a, radius_m, axial_m, mu0=MU_0):
    return mu0 * current_a * radius_m**2 / (2.0 * (radius_m**2 + axial_m**2)**1.5)
def circular_loop_center_field(current_a, radius_m, mu0=MU_0):
    return circular_loop_axis_field(current_a, radius_m, 0.0, mu0=mu0)
        """
    ),
    "newton_cooling_reference.py": textwrap.dedent(
        """\
import math
def newton_cooling_rate(temperature_k, environment_k, cooling_constant_per_s):
    return -cooling_constant_per_s * (temperature_k - environment_k)
def newton_cooling_temperature(initial_k, environment_k, cooling_constant_per_s, time_s):
    return environment_k + (initial_k - environment_k) * math.exp(-cooling_constant_per_s * time_s)
        """
    ),
    "nuclear_binding_reference.py": textwrap.dedent(
        """\
C_LIGHT = 299792458.0
def mass_energy(mass_kg):
    return mass_kg * C_LIGHT * C_LIGHT
        """
    ),
    "photon_reference.py": textwrap.dedent(
        """\
H_PLANCK = 6.62607015e-34
C_LIGHT = 299792458.0
def photon_energy_from_frequency(frequency_hz):
    return H_PLANCK * frequency_hz
def photon_energy_from_wavelength(wavelength_m):
    return H_PLANCK * C_LIGHT / wavelength_m
def photon_momentum_from_wavelength(wavelength_m):
    return H_PLANCK / wavelength_m
        """
    ),
    "refraction_reference.py": textwrap.dedent(
        """\
import math
def snell_refracted_angle(n1, incidence_rad, n2):
    sine = n1 * math.sin(incidence_rad) / n2
    if sine >= 1.0:
        return 0.5 * math.pi
    return math.asin(sine)
def critical_angle(n1, n2):
    return math.asin(n2 / n1)
def is_total_internal_reflection(n1, incidence_rad, n2):
    if n1 <= n2:
        return False
    return incidence_rad > math.asin(n2 / n1)
        """
    ),
    "resistivity_reference.py": textwrap.dedent(
        """\
def resistance_from_resistivity(resistivity_ohm_m, length_m, area_m2):
    return resistivity_ohm_m * length_m / area_m2
def resistivity_from_resistance(resistance_ohm, length_m, area_m2):
    return resistance_ohm * area_m2 / length_m
        """
    ),
    "rotational_dynamics_reference.py": textwrap.dedent(
        """\
import math
def torque_from_force(lever_m, force_n, angle_rad):
    return lever_m * force_n * math.sin(angle_rad)
def angular_acceleration(torque_n_m, moment_kg_m2):
    return torque_n_m / moment_kg_m2
def angular_momentum(moment_kg_m2, omega_rad_s):
    return moment_kg_m2 * omega_rad_s
def rotational_kinetic_energy(moment_kg_m2, omega_rad_s):
    return 0.5 * moment_kg_m2 * omega_rad_s * omega_rad_s
        """
    ),
    "sound_intensity_reference.py": textwrap.dedent(
        """\
import math
REFERENCE_INTENSITY_W_M2 = 1.0e-12
def spherical_sound_intensity(power_w, radius_m):
    return power_w / (4.0 * math.pi * radius_m * radius_m)
def sound_intensity_level(intensity_w_m2, reference_w_m2=REFERENCE_INTENSITY_W_M2):
    return 10.0 * math.log10(intensity_w_m2 / reference_w_m2)
        """
    ),
    "thermal_conduction_reference.py": textwrap.dedent(
        """\
def plane_wall_thermal_resistance(conductivity_w_per_m_k, area_m2, thickness_m):
    return thickness_m / (conductivity_w_per_m_k * area_m2)
def conduction_heat_current(conductivity_w_per_m_k, area_m2, thickness_m, temperature_hot_k, temperature_cold_k):
    r = plane_wall_thermal_resistance(conductivity_w_per_m_k, area_m2, thickness_m)
    return (temperature_hot_k - temperature_cold_k) / r
        """
    ),
    "uncertainty_reference.py": textwrap.dedent(
        """\
import math
H_PLANCK = 6.62607015e-34
def reduced_planck_constant():
    return H_PLANCK / (2.0 * math.pi)
def uncertainty_product_bound():
    return reduced_planck_constant() / 2.0
def minimum_momentum_uncertainty(position_uncertainty_m):
    return uncertainty_product_bound() / position_uncertainty_m
        """
    ),
    "viscous_shear_reference.py": textwrap.dedent(
        """\
def newtonian_shear_stress(viscosity_pa_s, shear_rate_per_s):
    return viscosity_pa_s * shear_rate_per_s
        """
    ),
    "wave_relation_reference.py": textwrap.dedent(
        """\
def wave_speed(frequency_hz, wavelength_m):
    return frequency_hz * wavelength_m
def wave_wavelength(speed_mps, frequency_hz):
    return speed_mps / frequency_hz
def wave_frequency(speed_mps, wavelength_m):
    return speed_mps / wavelength_m
        """
    ),
    "work_energy_reference.py": textwrap.dedent(
        """\
import math
STANDARD_GRAVITY_MPS2 = 9.80665
def kinetic_energy(mass_kg, speed_mps):
    return 0.5 * mass_kg * speed_mps * speed_mps
def gravitational_potential_energy(mass_kg, height_m, gravity_mps2=STANDARD_GRAVITY_MPS2):
    return mass_kg * gravity_mps2 * height_m
def work_constant_force(force_n, displacement_m, angle_rad):
    return force_n * displacement_m * math.cos(angle_rad)
def mechanical_power(force_n, speed_mps, angle_rad):
    return force_n * speed_mps * math.cos(angle_rad)
        """
    ),
}


def _write_stub_ssis(root: Path, *, skip: str | None = None) -> None:
    pkg = root / "ssislib"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    for name, source in _STUB_MODULES.items():
        if skip is not None and name == skip:
            continue
        (pkg / name).write_text(source, encoding="utf-8")


def _real_ssis_ready() -> bool:
    return all((SSIS_ROOT / "ssislib" / f"{name}.py").is_file() for name in SSIS_MODULES)


class PhysicsRootIdentities3Tests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 23):
            self.assertIn(f"OK PR3I{number} ", proc.stdout)

    def test_projectile_range_matches_cos_times_flight_time(self):
        flight = MATH["projectile_flight_time"](28.0, math.pi / 6.0)
        range_m = MATH["projectile_range"](28.0, math.pi / 6.0)
        self.assertAlmostEqual(range_m, 28.0 * math.cos(math.pi / 6.0) * flight)

    def test_rejects_invalid_kinematics_velocity_squared(self):
        with self.assertRaises(ValueError):
            MATH["constant_acceleration_velocity_squared"](4.0, -2.0, 5.0)

    def test_ssis_missing_skips_without_failing_local(self):
        missing = ROOT / "does-not-exist-ssis"
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(missing), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)
        self.assertIn("OK PR3I1 ", proc.stdout)

    def test_ssis_partial_module_skips_without_failing_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_stub_ssis(root, skip="lc_resonance_reference.py")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)
        self.assertNotIn("OK PR3X1 ", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_stub_ssis(root)
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK PR3X1 ", proc.stdout)
        self.assertIn("OK PR3X22 ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1" or _real_ssis_ready(),
        "SSIS physics-root-3 reference modules not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        self.assertTrue(_real_ssis_ready(), "required SSIS checkout missing")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 23):
            self.assertIn(f"OK PR3I{number} ", proc.stdout)
            self.assertIn(f"OK PR3X{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
