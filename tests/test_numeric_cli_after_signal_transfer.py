"""Keep numeric CLI assertions that formerly lived in audio CLI tests."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from sakanalytics import main


class NumericCliAfterSignalTransfer(unittest.TestCase):
    def test_numeric_commands_still_work(self):
        script = Path(__file__).resolve().parents[1] / "sakanalytics.py"
        def call(*args):
            result = subprocess.run([sys.executable, "-I", str(script), *args],
                                    capture_output=True, text=True, check=True)
            return json.loads(result.stdout)
        data = call("describe", "1", "2", "3")
        self.assertEqual((data["count"], data["mean"]), (3, 2.0))
        self.assertTrue(call("0", "--lo", "0")["boundary"])
        self.assertFalse(hasattr(__import__("sakanalytics"), "read_wav"))
