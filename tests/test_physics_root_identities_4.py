"""research/physics-root-identities-4: pre-registered physics-root identity checks."""

from __future__ import annotations

import math, os, runpy, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/physics-root-identities-4/physics_root_identities_4_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(
    os.environ.get(
        "AOI_C004_SSIS_ROOT",
        os.environ.get("AOI_PHYSICS_ROOT_4_SSIS_ROOT",
                       os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))),
    )
)
SSIS_MODULES = MATH["SSIS_MODULES"]

_STUB_MODULES = {
    "blackbody_reference.py": textwrap.dedent(
        """\
H_PLANCK = 6.62607015e-34
C_LIGHT = 299792458.0
K_BOLTZMANN = 1.380649e-23
STEFAN_BOLTZMANN = 5.670374419e-8
WIEN_DISPLACEMENT_M_K = 2.897771955e-3
import math
def stefan_boltzmann_exitance(temperature_k):
    return STEFAN_BOLTZMANN * temperature_k**4
def wien_peak_wavelength(temperature_k):
    return WIEN_DISPLACEMENT_M_K / temperature_k
def planck_spectral_radiance(temperature_k, wavelength_m):
    exponent = (H_PLANCK * C_LIGHT) / (wavelength_m * K_BOLTZMANN * temperature_k)
    if exponent > 700.0:
        return 0.0
    return (2.0 * H_PLANCK * C_LIGHT * C_LIGHT) / ((wavelength_m**5) * math.expm1(exponent))
def stefan_boltzmann_net_power(emissivity, area_m2, temperature_k, environment_k):
    return emissivity * STEFAN_BOLTZMANN * area_m2 * (temperature_k**4 - environment_k**4)
        """
    ),
    "bohr_hydrogen_reference.py": textwrap.dedent(
        """\
C_LIGHT = 299792458.0
E_CHARGE = 1.602176634e-19
H_PLANCK = 6.62607015e-34
RYDBERG_EV = 13.605693122994
def bohr_level_energy_ev(principal_n):
    return -RYDBERG_EV / (principal_n * principal_n)
def bohr_transition(n_initial, n_final):
    if n_initial == n_final:
        raise ValueError
    delta_e_ev = abs(bohr_level_energy_ev(n_final) - bohr_level_energy_ev(n_initial))
    delta_e_j = delta_e_ev * E_CHARGE
    return {"photon_energy_ev": delta_e_ev, "photon_energy_j": delta_e_j,
            "wavelength_m": (H_PLANCK * C_LIGHT) / delta_e_j}
        """
    ),
    "charged_sphere_reference.py": textwrap.dedent(
        """\
import math
EPSILON_0 = 8.8541878128e-12
def _k():
    return 1.0 / (4.0 * math.pi * EPSILON_0)
def uniform_sphere_electrostatics(total_charge_c, sphere_radius_m, radial_r_m, relative_permittivity=1.0):
    k = _k()
    if radial_r_m <= sphere_radius_m:
        field = (k / relative_permittivity) * (total_charge_c * radial_r_m) / (sphere_radius_m**3)
        potential = (k * total_charge_c / sphere_radius_m) * (
            1.0 + (1.0 / (2.0 * relative_permittivity)) * (1.0 - (radial_r_m / sphere_radius_m)**2))
    else:
        field = (k * total_charge_c) / (radial_r_m * radial_r_m)
        potential = (k * total_charge_c) / radial_r_m
    self_energy = (3.0 * k * total_charge_c * total_charge_c) / (5.0 * relative_permittivity * sphere_radius_m)
    return {"electric_field_v_m": field, "potential_v": potential, "self_energy_j": self_energy}
        """
    ),
    "compton_scattering_reference.py": textwrap.dedent(
        """\
import math
H_PLANCK = 6.62607015e-34
C_LIGHT = 299792458.0
M_ELECTRON = 9.1093837015e-31
def compton_wavelength():
    return H_PLANCK / (M_ELECTRON * C_LIGHT)
def compton_wavelength_shift(angle_deg):
    return compton_wavelength() * (1.0 - math.cos(math.radians(angle_deg)))
def compton_scattering_state(wavelength_m, angle_deg):
    shift = compton_wavelength_shift(angle_deg)
    scattered = wavelength_m + shift
    energy_in = (H_PLANCK * C_LIGHT) / wavelength_m
    energy_out = (H_PLANCK * C_LIGHT) / scattered
    return {"delta_wavelength_m": shift, "scattered_wavelength_m": scattered,
            "recoil_electron_energy_j": energy_in - energy_out}
        """
    ),
    "nonlinear_pendulum_reference.py": textwrap.dedent(
        """\
import math
STANDARD_GRAVITY = 9.80665
def simple_pendulum_period(*, length_m=1.0, gravity_mps2=STANDARD_GRAVITY):
    return 2.0 * math.pi * math.sqrt(length_m / gravity_mps2)
        """
    ),
    "orbital_speed_reference.py": textwrap.dedent(
        """\
import math
G_GRAV = 6.67430e-11
def circular_orbit_speed(central_mass_kg, radius_m, gravitational_constant=G_GRAV):
    return math.sqrt(gravitational_constant * central_mass_kg / radius_m)
def escape_speed(central_mass_kg, radius_m, gravitational_constant=G_GRAV):
    return math.sqrt(2.0) * circular_orbit_speed(central_mass_kg, radius_m, gravitational_constant)
        """
    ),
    "thin_lens_reference.py": textwrap.dedent(
        """\
def thin_lens_image(object_dist_m, focal_length_m):
    inverse_image = 1.0 / focal_length_m - 1.0 / object_dist_m
    if abs(inverse_image) < 1e-15:
        raise ValueError
    image = 1.0 / inverse_image
    return {"image_dist_m": image, "magnification": -image / object_dist_m,
            "is_real_image": 1.0 if image > 0.0 else 0.0}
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


class PhysicsRootIdentities4Tests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 8):
            self.assertIn(f"OK PR4I{number} ", proc.stdout)

    def test_thin_lens_numeric_example(self):
        lens = MATH["thin_lens_image"](0.3, 0.1)
        self.assertAlmostEqual(lens["image_dist_m"], 0.15)
        self.assertAlmostEqual(lens["magnification"], -0.5)

    def test_compton_shift_endpoints(self):
        lambda_c = MATH["compton_wavelength"]()
        self.assertAlmostEqual(MATH["compton_wavelength_shift"](0.0), 0.0)
        self.assertAlmostEqual(MATH["compton_wavelength_shift"](180.0), 2.0 * lambda_c)

    def test_ssis_missing_skips_without_failing_local(self):
        missing = ROOT / "does-not-exist-ssis-4"
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(missing), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)
        self.assertIn("OK PR4I1 ", proc.stdout)

    def test_ssis_partial_module_skips_without_failing_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_stub_ssis(root, skip="thin_lens_reference.py")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)
        self.assertNotIn("OK PR4X1 ", proc.stdout)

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
        self.assertIn("OK PR4X1 ", proc.stdout)
        self.assertIn("OK PR4X7 ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or os.environ.get("AOI_PHYSICS_ROOT_4_REAL_INTEGRATION") == "1"
        or _real_ssis_ready(),
        "SSIS physics-root-4 reference modules not checked out",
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
        for number in range(1, 8):
            self.assertIn(f"OK PR4I{number} ", proc.stdout)
            self.assertIn(f"OK PR4X{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()