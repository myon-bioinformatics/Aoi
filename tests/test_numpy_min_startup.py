"""Check the standalone NumPy replacement in a fresh interpreter."""

import os
from pathlib import Path
import subprocess
import sys
import unittest


NUMPY_MIN = Path(__file__).resolve().parents[1] / "shrink" / "numpy_min.py"


class NumpyMinStartupTests(unittest.TestCase):
    def test_pure_backend_avoids_native_library_discovery(self):
        code = """\
import runpy
import sys

module = runpy.run_path(sys.argv[1])
print(module['BACKEND'])
print(module['linalg'].norm(module['asarray']([3.0, 4.0])))
print('ctypes.util' in sys.modules)
"""
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-c", code, str(NUMPY_MIN)],
            env={**os.environ, "NUMPY_MIN_PURE": "1"},
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["stdlib", "5.0", "False"])
