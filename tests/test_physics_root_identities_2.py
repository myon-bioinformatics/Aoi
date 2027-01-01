"""research/physics-root-identities-2: pre-registered physics-root identity checks."""

from __future__ import annotations

import math, os, runpy, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path

import aoi_paths


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/physics_root_identities_2_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = aoi_paths.ssis_root()
SSIS_MODULES = MATH["SSIS_MODULES"]

_STUB_MODULES = {
    "newton_gravitation_reference.py": textwrap.dedent(
        """\
        G_GRAV = 6.67430e-11

        def newton_gravitational_force(mass1_kg, mass2_kg, separation_m, g_grav=G_GRAV):
            return g_grav * mass1_kg * mass2_kg / (separation_m * separation_m)

        def newton_gravitational_field(mass_kg, radius_m, g_grav=G_GRAV):
            return g_grav * mass_kg / (radius_m * radius_m)

        def newton_gravitational_potential(mass_kg, radius_m, g_grav=G_GRAV):
            return -g_grav * mass_kg / radius_m
        """
    ),
    "hooke_law_reference.py": textwrap.dedent(
        """\
        def hooke_force(stiffness_newtons_per_meter, displacement_meters):
            return -stiffness_newtons_per_meter * displacement_meters

        def hooke_elastic_energy(stiffness_newtons_per_meter, displacement_meters):
            return 0.5 * stiffness_newtons_per_meter * displacement_meters * displacement_meters
        """
    ),
    "hydrostatic_pressure_reference.py": textwrap.dedent(
        """\
        STANDARD_GRAVITY_MPS2 = 9.80665

        def hydrostatic_pressure(surface_pressure_pa, density_kg_m3, depth_m, gravity_mps2=STANDARD_GRAVITY_MPS2):
            return surface_pressure_pa + density_kg_m3 * gravity_mps2 * depth_m
        """
    ),
    "parallel_plate_capacitor_reference.py": textwrap.dedent(
        """\
        EPSILON_0 = 8.8541878128e-12

        def parallel_plate_capacitance(area_m2, separation_m, relative_permittivity=1.0, epsilon0=EPSILON_0):
            return relative_permittivity * epsilon0 * area_m2 / separation_m

        def capacitor_charge(capacitance_f, voltage_v):
            return capacitance_f * voltage_v

        def capacitor_energy_from_voltage(capacitance_f, voltage_v):
            return 0.5 * capacitance_f * voltage_v * voltage_v

        def capacitor_energy_from_charge(charge_c, capacitance_f):
            return charge_c * charge_c / (2.0 * capacitance_f)

        def series_capacitance(capacitances_f):
            return 1.0 / sum(1.0 / value for value in capacitances_f)

        def parallel_capacitance(capacitances_f):
            return sum(capacitances_f)
        """
    ),
    "lorentz_force_reference.py": textwrap.dedent(
        """\
        def _cross(left, right):
            return (
                left[1] * right[2] - left[2] * right[1],
                left[2] * right[0] - left[0] * right[2],
                left[0] * right[1] - left[1] * right[0],
            )

        def lorentz_magnetic_force(charge_c, velocity_mps, b_field_t):
            cross = _cross(velocity_mps, b_field_t)
            return (charge_c * cross[0], charge_c * cross[1], charge_c * cross[2])

        def lorentz_force(charge_c, velocity_mps, e_field_v_per_m, b_field_t):
            magnetic = lorentz_magnetic_force(charge_c, velocity_mps, b_field_t)
            return (
                charge_c * e_field_v_per_m[0] + magnetic[0],
                charge_c * e_field_v_per_m[1] + magnetic[1],
                charge_c * e_field_v_per_m[2] + magnetic[2],
            )

        def magnetic_force_dot_velocity(charge_c, velocity_mps, b_field_t):
            force = lorentz_magnetic_force(charge_c, velocity_mps, b_field_t)
            return force[0] * velocity_mps[0] + force[1] * velocity_mps[1] + force[2] * velocity_mps[2]
        """
    ),
    "radioactive_half_life_reference.py": textwrap.dedent(
        """\
        import math

        def half_life(decay_constant_per_s):
            return math.log(2.0) / decay_constant_per_s

        def remaining_quantity(initial_quantity, decay_constant_per_s, time_s):
            return initial_quantity * math.exp(-decay_constant_per_s * time_s)

        def remaining_quantity_from_half_life(initial_quantity, half_life_s, time_s):
            return initial_quantity * (0.5 ** (time_s / half_life_s))

        def decay_activity(decay_constant_per_s, remaining):
            return decay_constant_per_s * remaining
        """
    ),
    "de_broglie_reference.py": textwrap.dedent(
        """\
        import math

        H_PLANCK = 6.62607015e-34

        def de_broglie_wavelength(momentum_kg_mps):
            return H_PLANCK / momentum_kg_mps

        def de_broglie_wavelength_from_kinetic_energy(mass_kg, kinetic_energy_j):
            return H_PLANCK / math.sqrt(2.0 * mass_kg * kinetic_energy_j)
        """
    ),
    "continuity_flow_reference.py": textwrap.dedent(
        """\
        def volume_flow_rate(area_m2, speed_mps):
            return area_m2 * speed_mps

        def continuity_missing_speed(known_area_m2, known_speed_mps, missing_area_m2):
            return known_area_m2 * known_speed_mps / missing_area_m2
        """
    ),
    "centripetal_reference.py": textwrap.dedent(
        """\
        def centripetal_acceleration(speed_mps, radius_m):
            return speed_mps * speed_mps / radius_m

        def centripetal_acceleration_from_omega(angular_speed_rad_s, radius_m):
            return angular_speed_rad_s * angular_speed_rad_s * radius_m

        def centripetal_force(mass_kg, speed_mps, radius_m):
            return mass_kg * centripetal_acceleration(speed_mps, radius_m)
        """
    ),
    "thermal_expansion_reference.py": textwrap.dedent(
        """\
        def linear_expansion(linear_coefficient_per_k, original_length_m, delta_temperature_k):
            return linear_coefficient_per_k * original_length_m * delta_temperature_k

        def volume_expansion(
            original_volume_m3,
            delta_temperature_k,
            linear_coefficient_per_k=None,
            volume_coefficient_per_k=None,
        ):
            if volume_coefficient_per_k is None:
                beta = 3.0 * linear_coefficient_per_k
            else:
                beta = volume_coefficient_per_k
            return beta * original_volume_m3 * delta_temperature_k
        """
    ),
    "latent_heat_reference.py": textwrap.dedent(
        """\
        def latent_heat(mass_kg, latent_heat_j_per_kg):
            return mass_kg * latent_heat_j_per_kg
        """
    ),
    "kinetic_theory_reference.py": textwrap.dedent(
        """\
        import math

        R_GAS = 8.31446261815324
        K_BOLTZMANN = 1.380649e-23

        def avogadro_number():
            return R_GAS / K_BOLTZMANN

        def rms_speed(temperature_k, molar_mass_kg_per_mol):
            return math.sqrt(3.0 * R_GAS * temperature_k / molar_mass_kg_per_mol)

        def mean_molecular_translational_energy(temperature_k):
            return 1.5 * K_BOLTZMANN * temperature_k

        def molar_mean_translational_energy(temperature_k):
            return 1.5 * R_GAS * temperature_k
        """
    ),
    "elastic_moduli_reference.py": textwrap.dedent(
        """\
        def shear_modulus(shear_stress_pa, shear_strain):
            return shear_stress_pa / shear_strain

        def bulk_modulus(pressure_change_pa, volume_change_m3, original_volume_m3):
            return -pressure_change_pa / (volume_change_m3 / original_volume_m3)

        def isotropic_young_from_shear(shear_modulus_pa, poisson_ratio):
            return 2.0 * shear_modulus_pa * (1.0 + poisson_ratio)

        def isotropic_young_from_bulk(bulk_modulus_pa, poisson_ratio):
            return 3.0 * bulk_modulus_pa * (1.0 - 2.0 * poisson_ratio)
        """
    ),
    "lensmaker_reference.py": textwrap.dedent(
        """\
        import math

        def _curvature(radius_m):
            if math.isinf(radius_m):
                return 0.0
            return 1.0 / radius_m

        def lensmaker_power(relative_index, radius1_m, radius2_m):
            return (relative_index - 1.0) * (_curvature(radius1_m) - _curvature(radius2_m))

        def lensmaker_focal_length(relative_index, radius1_m, radius2_m):
            return 1.0 / lensmaker_power(relative_index, radius1_m, radius2_m)
        """
    ),
    "nuclear_reaction_reference.py": textwrap.dedent(
        """\
        C_LIGHT = 299792458.0

        def reaction_mass_change(initial_masses_kg, final_masses_kg):
            return sum(initial_masses_kg) - sum(final_masses_kg)

        def reaction_q_value(initial_masses_kg, final_masses_kg):
            return reaction_mass_change(initial_masses_kg, final_masses_kg) * C_LIGHT * C_LIGHT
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


class PhysicsRootIdentities2Tests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 16):
            self.assertIn(f"OK PR2I{number} ", proc.stdout)

    def test_hooke_restoring_sign_and_lens_biconvex(self):
        force = MATH["hooke_restoring_force"]
        self.assertLess(force(120.0, 0.045), 0.0)
        self.assertGreater(force(120.0, -0.030), 0.0)
        focal = MATH["cartesian_lens_focal_length"](1.50, 0.20, -0.20)
        self.assertGreater(focal, 0.0)
        self.assertAlmostEqual(
            MATH["remaining_exponential"](4.0e6, 0.085, MATH["decay_half_life"](0.085)),
            2.0e6,
        )

    def test_hooke_full_unit_names_and_validation(self):
        for name, expected in (("hooke_restoring_force", -2.0), ("hooke_energy", 0.1)):
            function = MATH[name]
            with self.subTest(name=name):
                self.assertAlmostEqual(function(stiffness_newtons_per_meter=20.0,
                                                displacement_meters=0.1), expected)
                for key, value, message in (("stiffness_newtons_per_meter", 0.0, "stiffness_newtons_per_meter"),
                                            ("displacement_meters", math.nan, "displacement_meters")):
                    arguments = {"stiffness_newtons_per_meter": 20.0, "displacement_meters": 0.1}
                    arguments[key] = value
                    with self.assertRaisesRegex(ValueError, message):
                        function(**arguments)
                with self.assertRaises(TypeError):
                    function(spring_k=20.0, displacement_meters=0.1)
                with self.assertRaises(TypeError):
                    function(stiffness_newtons_per_meter=20.0, displacement_m=0.1)

    def test_rejects_nonfinite_and_nonpositive_radius(self):
        with self.assertRaises(ValueError):
            MATH["gravitational_force"](1.0, 1.0, float("nan"))
        with self.assertRaises(ValueError):
            MATH["gravitational_force"](1.0, 1.0, 0.0)
        with self.assertRaises(ValueError):
            MATH["cartesian_lens_power"](1.5, 0.0, -0.2)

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
        self.assertIn("OK PR2I1 ", proc.stdout)

    def test_ssis_partial_module_skips_without_failing_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_stub_ssis(root, skip="lensmaker_reference.py")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)
        self.assertIn("OK PR2I1 ", proc.stdout)
        self.assertNotIn("OK PR2X1 ", proc.stdout)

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
        self.assertIn("OK PR2X1 ", proc.stdout)
        self.assertIn("OK PR2X15 ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1" or _real_ssis_ready(),
        "SSIS physics-root-2 reference modules not checked out",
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
        self.assertIn("OK PR2I1 ", proc.stdout)
        for number in range(1, 16):
            self.assertIn(f"OK PR2X{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
