"""research/physics-root-identities-5: pre-registered joule identity checks."""

from __future__ import annotations

import os, runpy, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/physics-root-identities-5/physics_root_identities_5_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(
    os.environ.get(
        "AOI_C004_SSIS_ROOT",
        os.environ.get("AOI_PHYSICS_ROOT_5_SSIS_ROOT",
                       os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))),
    )
)
SSIS_MODULES = MATH["SSIS_MODULES"]

_STUB_MODULES = {
    "canonical_ensemble_reference.py": textwrap.dedent(
        """\
import math
K = 1.380649e-23
def canonical_probabilities(energies_j, temperature_k, degeneracies=None):
    shift = min(energies_j)
    weights = [math.exp(-(energy - shift) / (K * temperature_k)) for energy in energies_j]
    total = math.fsum(weights)
    return tuple(weight / total for weight in weights)
def two_level_mean_energy(gap_j, temperature_k, ground_degeneracy=1.0, excited_degeneracy=1.0):
    return gap_j / (math.exp(gap_j / (K * temperature_k)) + 1.0)
def gibbs_free_energy(enthalpy_j, temperature_k, entropy_j_per_k):
    return enthalpy_j - temperature_k * entropy_j_per_k
        """
    ),
    "circuit_law_reference.py": textwrap.dedent(
        """\
def joule_heat_energy(current_a, resistance_ohm, time_s):
    return current_a * current_a * resistance_ohm * time_s
def joule_heat_from_voltage(voltage_v, resistance_ohm, time_s):
    return voltage_v * voltage_v * time_s / resistance_ohm
        """
    ),
    "coulomb_point_charge_reference.py": textwrap.dedent(
        """\
import math
EPS = 8.8541878128e-12
def _k():
    return 1.0 / (4.0 * math.pi * EPS)
def point_charge_potential(charge_c, radius_m, epsilon0=EPS):
    return _k() * charge_c / radius_m
def electrostatic_pair_energy(charge1_c, charge2_c, separation_m, epsilon0=EPS):
    return _k() * charge1_c * charge2_c / separation_m
def charge_potential_energy(charge_c, potential_v):
    return charge_c * potential_v
        """
    ),
    "debye_solid_reference.py": textwrap.dedent(
        """\
import math
R = 8.314462618
def debye_low_temperature_heat_capacity(moles, temperature_k, debye_temperature_k):
    return (12.0 / 5.0) * (math.pi ** 4) * moles * R * (temperature_k / debye_temperature_k) ** 3
def debye_low_temperature_energy(moles, temperature_k, debye_temperature_k):
    return (3.0 / 5.0) * (math.pi ** 4) * moles * R * (temperature_k ** 4) / (debye_temperature_k ** 3)
        """
    ),
    "einstein_solid_reference.py": textwrap.dedent(
        """\
import math
def einstein_solid_state(temperature_k, einstein_temp_k=240.0, moles=1.0):
    x = einstein_temp_k / temperature_k
    fraction = (x * x) * math.exp(x) / (math.expm1(x) ** 2)
    return {"dulong_petit_fraction": fraction}
        """
    ),
    "energy_landscape_reference.py": textwrap.dedent(
        """\
def lennard_jones_minimum_separation(sigma_m):
    return sigma_m * (2.0 ** (1.0 / 6.0))
def lennard_jones_potential(separation_m, epsilon_j, sigma_m):
    ratio6 = (sigma_m / separation_m) ** 6
    return 4.0 * epsilon_j * (ratio6 * ratio6 - ratio6)
def double_well_barrier_j(quartic_j_per_m4, well_offset_m):
    return quartic_j_per_m4 * well_offset_m ** 4
        """
    ),
    "faraday_induction_reference.py": textwrap.dedent(
        """\
def inductor_stored_energy(inductance_h, current_a):
    return 0.5 * inductance_h * current_a * current_a
        """
    ),
    "field_energy_reference.py": textwrap.dedent(
        """\
EPS = 8.8541878128e-12
MU = 1.25663706212e-6
def electric_energy_density(field_v_m, epsilon=EPS):
    return 0.5 * epsilon * field_v_m * field_v_m
def magnetic_energy_density(field_t, mu=MU):
    return field_t * field_t / (2.0 * mu)
        """
    ),
    "harmonic_oscillator_reference.py": textwrap.dedent(
        """\
H = 6.62607015e-34
def harmonic_oscillator_energy(quantum_n, frequency_hz):
    return (quantum_n + 0.5) * H * frequency_hz
def harmonic_zero_point_energy(frequency_hz):
    return harmonic_oscillator_energy(0, frequency_hz)
        """
    ),
    "ideal_gas_thermo_reference.py": textwrap.dedent(
        """\
R = 8.314462618
def ideal_gas_molar_cv(gamma):
    return R / (gamma - 1.0)
def mayer_cp_minus_cv(gamma):
    return R
def reversible_isochoric_ideal_gas(n_mol, molar_cv, temperature1_k, temperature2_k):
    heat = n_mol * molar_cv * (temperature2_k - temperature1_k)
    return {"delta_u_j": heat, "work_by_system_j": 0.0, "heat_j": heat}
def reversible_isobaric_ideal_gas(n_mol, gamma, temperature1_k, temperature2_k):
    delta_u = n_mol * ideal_gas_molar_cv(gamma) * (temperature2_k - temperature1_k)
    return {"delta_u_j": delta_u, "work_by_system_j": n_mol * R * (temperature2_k - temperature1_k),
            "heat_j": delta_u + n_mol * R * (temperature2_k - temperature1_k)}
        """
    ),
    "infinite_well_reference.py": textwrap.dedent(
        """\
H = 6.62607015e-34
def infinite_well_energy(quantum_n, well_length_m, mass_kg):
    return (quantum_n * quantum_n * H * H) / (8.0 * mass_kg * well_length_m * well_length_m)
        """
    ),
    "ising_chain_reference.py": textwrap.dedent(
        """\
import math
K = 1.380649e-23
def ising_chain_free_energy_per_spin(coupling_j, temperature_k):
    reduced = abs(coupling_j / (K * temperature_k))
    return -K * temperature_k * (reduced + math.log1p(math.exp(-2.0 * reduced)))
        """
    ),
    "newton_gravitation_reference.py": textwrap.dedent(
        """\
G = 6.67430e-11
def newton_gravitational_pair_energy(mass1_kg, mass2_kg, separation_m, g_grav=G):
    return -g_grav * mass1_kg * mass2_kg / separation_m
def newton_gravitational_binding_energy(mass1_kg, mass2_kg, separation_m, g_grav=G):
    return -newton_gravitational_pair_energy(mass1_kg, mass2_kg, separation_m, g_grav)
        """
    ),
    "orbital_speed_reference.py": textwrap.dedent(
        """\
import math
G = 6.67430e-11
def circular_orbit_total_energy(central_mass_kg, orbiter_mass_kg, radius_m, gravitational_constant=G):
    speed = math.sqrt(gravitational_constant * central_mass_kg / radius_m)
    potential = -gravitational_constant * central_mass_kg * orbiter_mass_kg / radius_m
    return 0.5 * orbiter_mass_kg * speed * speed + potential
        """
    ),
    "relativistic_energy_reference.py": textwrap.dedent(
        """\
import math
C = 299792458.0
def relativistic_kinetic_energy_from_speed(mass_kg, speed_mps):
    gamma = 1.0 / math.sqrt(1.0 - (speed_mps / C) ** 2)
    return mass_kg * speed_mps * speed_mps * gamma * gamma / (gamma + 1.0)
def relativistic_total_energy_from_momentum(momentum_kg_mps, mass_kg):
    rest = mass_kg * C * C
    return math.hypot(rest, momentum_kg_mps * C)
def relativistic_kinetic_energy_from_momentum(momentum_kg_mps, mass_kg):
    rest = mass_kg * C * C
    total = relativistic_total_energy_from_momentum(momentum_kg_mps, mass_kg)
    return (momentum_kg_mps * C) ** 2 / (total + rest)
        """
    ),
    "young_modulus_reference.py": textwrap.dedent(
        """\
def axial_extension(force_n, length_m, area_m2, young_modulus_pa):
    return force_n * length_m / (area_m2 * young_modulus_pa)
def axial_strain_energy(force_n, extension_m):
    return 0.5 * force_n * extension_m
def strain_energy_density_from_strain(young_modulus_pa, strain):
    return 0.5 * young_modulus_pa * strain * strain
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


class PhysicsRootIdentities5Tests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 13):
            self.assertIn(f"OK PR5I{number} ", proc.stdout)

    def test_shifted_probabilities_sum_to_one(self):
        row = MATH["unit_row"]()
        self.assertLess(row["ensemble_error"], 1e-12)

    def test_small_joule_values_use_relative_error(self):
        error = MATH["identity_error"]
        self.assertEqual(error(0.0, 0.0), 0.0)
        self.assertGreaterEqual(error(1.0e-21, 1.0e-13), 1e-12)
        self.assertGreaterEqual(error(1.0e-31, 1.0e-13), 1e-12)
        self.assertLess(abs(1.0e-21 - 1.0e-13), 1e-12)

    def test_wrong_small_or_nonfinite_ssis_value_fails_crosscheck(self):
        cases = [
            ("harmonic_oscillator_reference.py",
             "return harmonic_oscillator_energy(0, frequency_hz)", value, "PR5X7")
            for value in ("1.0e-13", 'float("nan")', 'float("inf")', 'float("-inf")')
        ]
        cases.append((
            "relativistic_energy_reference.py",
            "return (momentum_kg_mps * C) ** 2 / (total + rest)",
            "1.0e-13", "PR5X8",
        ))
        probability_return = "return tuple(weight / total for weight in weights)"
        for value in ("(2, -1)", "(0.9, 0.1)", "(0.6, 0.3, 0.1)", "(True, False)"):
            cases.append((
                "canonical_ensemble_reference.py",
                probability_return,
                value,
                "PR5X10",
            ))
        for module, original, value, proposition in cases:
            with self.subTest(module=module, value=value), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                _write_stub_ssis(root)
                path = root / "ssislib" / module
                source = path.read_text(encoding="utf-8")
                self.assertEqual(source.count(original), 1)
                path.write_text(source.replace(original, "return " + value), encoding="utf-8")
                proc = subprocess.run(
                    [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertIn(f"FAIL {proposition} ", proc.stdout)

    def test_ssis_missing_skips_without_failing_local(self):
        missing = ROOT / "does-not-exist-ssis-5"
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(missing), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)
        self.assertIn("OK PR5I1 ", proc.stdout)

    def test_ssis_partial_module_skips_without_failing_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_stub_ssis(root, skip="ising_chain_reference.py")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)
        self.assertNotIn("OK PR5X1 ", proc.stdout)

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
        self.assertIn("OK PR5X1 ", proc.stdout)
        self.assertIn("OK PR5X12 ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or os.environ.get("AOI_PHYSICS_ROOT_5_REAL_INTEGRATION") == "1"
        or _real_ssis_ready(),
        "SSIS physics-root-5 reference modules not checked out",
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
        for number in range(1, 13):
            self.assertIn(f"OK PR5I{number} ", proc.stdout)
            self.assertIn(f"OK PR5X{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
