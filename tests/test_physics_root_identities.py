"""research/physics-root-identities: pre-registered physics-root identity checks."""

from __future__ import annotations

import math, os, runpy, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/physics-root-identities/physics_root_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))
SSIS_MODULES = MATH["SSIS_MODULES"]

_STUB_MODULES = {
    "coulomb_point_charge_reference.py": textwrap.dedent(
        """\
        import math

        EPSILON_0 = 8.8541878128e-12

        def coulomb_constant(epsilon0=EPSILON_0):
            return 1.0 / (4.0 * math.pi * epsilon0)

        def coulomb_force(q1_c, q2_c, separation_m, epsilon0=EPSILON_0):
            return coulomb_constant(epsilon0) * q1_c * q2_c / (separation_m * separation_m)

        def point_charge_electric_field(charge_c, radius_m, epsilon0=EPSILON_0):
            return coulomb_constant(epsilon0) * charge_c / (radius_m * radius_m)

        def point_charge_potential(charge_c, radius_m, epsilon0=EPSILON_0):
            return coulomb_constant(epsilon0) * charge_c / radius_m
        """
    ),
    "magnetostatic_source_reference.py": textwrap.dedent(
        """\
        import math

        MU_0 = 1.25663706212e-6

        def infinite_straight_wire_field(current_a, radius_m, mu0=MU_0):
            return mu0 * current_a / (2.0 * math.pi * radius_m)

        def long_solenoid_interior_field(turns_per_m, current_a, mu0=MU_0):
            return mu0 * turns_per_m * current_a
        """
    ),
    "circuit_law_reference.py": textwrap.dedent(
        """\
        def ohm_voltage(current_a, resistance_ohm):
            return current_a * resistance_ohm

        def ohm_current(voltage_v, resistance_ohm):
            return voltage_v / resistance_ohm

        def ohm_resistance(voltage_v, current_a):
            return voltage_v / current_a

        def series_resistance(resistances_ohm):
            return sum(resistances_ohm)

        def parallel_resistance(resistances_ohm):
            return 1.0 / sum(1.0 / value for value in resistances_ohm)

        def kcl_residual(currents_into_junction_a):
            return sum(currents_into_junction_a)

        def kvl_residual(voltage_rises_v):
            return sum(voltage_rises_v)
        """
    ),
    "ideal_gas_thermo_reference.py": textwrap.dedent(
        """\
        import math

        R_GAS = 8.314462618

        def ideal_gas_pressure(n_mol, temperature_k, volume_m3):
            return n_mol * R_GAS * temperature_k / volume_m3

        def first_law_internal_energy_change(heat_j, work_by_system_j):
            return heat_j - work_by_system_j

        def reversible_isothermal_ideal_gas(n_mol, temperature_k, volume1_m3, volume2_m3):
            work = n_mol * R_GAS * temperature_k * math.log(volume2_m3 / volume1_m3)
            return {"delta_u_j": 0.0, "work_by_system_j": work, "heat_j": work}

        def adiabatic_temperature(temperature1_k, volume1_m3, volume2_m3, gamma):
            return temperature1_k * (volume1_m3 / volume2_m3) ** (gamma - 1.0)

        def reversible_adiabatic_ideal_gas(n_mol, temperature1_k, volume1_m3, volume2_m3, gamma):
            temperature2 = adiabatic_temperature(temperature1_k, volume1_m3, volume2_m3, gamma)
            delta_u = n_mol * (R_GAS / (gamma - 1.0)) * (temperature2 - temperature1_k)
            return {
                "temperature2_k": temperature2,
                "delta_u_j": delta_u,
                "work_by_system_j": -delta_u,
                "heat_j": 0.0,
                "gamma": gamma,
            }
        """
    ),
    "sound_speed_reference.py": textwrap.dedent(
        """\
        import math

        R_GAS = 8.314462618

        def sound_speed_from_molar_mass(gamma, temperature_k, molar_mass_kg_per_mol):
            return math.sqrt(gamma * R_GAS * temperature_k / molar_mass_kg_per_mol)

        def sound_speed_from_density(gamma, pressure_pa, density_kg_m3):
            return math.sqrt(gamma * pressure_pa / density_kg_m3)

        def ideal_gas_mass_density(pressure_pa, molar_mass_kg_per_mol, temperature_k):
            return pressure_pa * molar_mass_kg_per_mol / (R_GAS * temperature_k)
        """
    ),
    "archimedes_buoyancy_reference.py": textwrap.dedent(
        """\
        STANDARD_GRAVITY_MPS2 = 9.80665

        def buoyant_force(fluid_density_kg_m3, displaced_volume_m3, g_mps2=STANDARD_GRAVITY_MPS2):
            return fluid_density_kg_m3 * displaced_volume_m3 * g_mps2

        def floating_equilibrium(object_density_kg_m3, fluid_density_kg_m3):
            if object_density_kg_m3 < fluid_density_kg_m3:
                return {
                    "floats": True,
                    "submerged_fraction": object_density_kg_m3 / fluid_density_kg_m3,
                }
            return {"floats": False, "submerged_fraction": None}
        """
    ),
    "young_modulus_reference.py": textwrap.dedent(
        """\
        def engineering_stress(force_n, area_m2):
            return force_n / area_m2

        def young_modulus(stress_pa, strain):
            return stress_pa / strain

        def young_modulus_from_extension(force_n, area_m2, length_change_m, original_length_m):
            return young_modulus(engineering_stress(force_n, area_m2), length_change_m / original_length_m)

        def axial_extension(force_n, length_m, area_m2, young_modulus_pa):
            return force_n * length_m / (area_m2 * young_modulus_pa)
        """
    ),
    "spherical_mirror_reference.py": textwrap.dedent(
        """\
        def spherical_mirror_magnification(image_distance_m, object_distance_m):
            return -image_distance_m / object_distance_m

        def spherical_mirror_image(object_distance_m, focal_length_m):
            image = 1.0 / (1.0 / focal_length_m - 1.0 / object_distance_m)
            return {
                "image_distance_m": image,
                "magnification": spherical_mirror_magnification(image, object_distance_m),
                "object_distance_m": object_distance_m,
                "focal_length_m": focal_length_m,
            }
        """
    ),
    "nuclear_binding_reference.py": textwrap.dedent(
        """\
        C_LIGHT = 299792458.0

        def mass_defect(proton_count, neutron_count, proton_mass_kg, neutron_mass_kg, nucleus_mass_kg):
            return proton_count * proton_mass_kg + neutron_count * neutron_mass_kg - nucleus_mass_kg

        def binding_energy(proton_count, neutron_count, proton_mass_kg, neutron_mass_kg, nucleus_mass_kg):
            return mass_defect(
                proton_count, neutron_count, proton_mass_kg, neutron_mass_kg, nucleus_mass_kg
            ) * C_LIGHT * C_LIGHT

        def binding_energy_per_nucleon(
            proton_count, neutron_count, proton_mass_kg, neutron_mass_kg, nucleus_mass_kg
        ):
            energy = binding_energy(
                proton_count, neutron_count, proton_mass_kg, neutron_mass_kg, nucleus_mass_kg
            )
            return energy / (proton_count + neutron_count)
        """
    ),
}


def _write_stub_ssis(root: Path) -> None:
    pkg = root / "ssislib"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    for name, source in _STUB_MODULES.items():
        (pkg / name).write_text(source, encoding="utf-8")


def _real_ssis_ready() -> bool:
    return all((SSIS_ROOT / "ssislib" / f"{name}.py").is_file() for name in SSIS_MODULES)


class PhysicsRootIdentitiesTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 10):
            self.assertIn(f"OK PRI{number} ", proc.stdout)

    def test_coulomb_attraction_and_young_recovery(self):
        force = MATH["coulomb_force"]
        self.assertLess(force(1.0e-6, -1.0e-6, 0.5), 0.0)
        self.assertAlmostEqual(
            MATH["point_charge_field"](1.0e-6, 0.4),
            MATH["point_charge_potential"](1.0e-6, 0.4) / 0.4,
        )
        stress = MATH["engineering_stress"](2500.0, 2.0e-4)
        strain = MATH["engineering_strain"](7.5e-4, 1.5)
        modulus = MATH["young_modulus"](stress, strain)
        self.assertAlmostEqual(
            MATH["axial_extension"](2500.0, 1.5, 2.0e-4, modulus),
            7.5e-4,
        )

    def test_rejects_nonfinite_and_nonpositive_radius(self):
        with self.assertRaises(ValueError):
            MATH["coulomb_force"](1.0e-6, 1.0e-6, float("nan"))
        with self.assertRaises(ValueError):
            MATH["coulomb_force"](1.0e-6, 1.0e-6, 0.0)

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
        self.assertIn("OK PRI1 ", proc.stdout)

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
        self.assertIn("OK PRIX1 ", proc.stdout)
        self.assertIn("OK PRIX9 ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1" or _real_ssis_ready(),
        "SSIS physics-root reference modules not checked out",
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
        self.assertIn("OK PRI1 ", proc.stdout)
        for number in range(1, 10):
            self.assertIn(f"OK PRIX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
