"""Script diagnosis joins observation, propositions and counted share."""
import importlib.util
import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("script_diagnosis", ROOT / "scripts" / "script_diagnosis.py")
diagnosis = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(diagnosis)

BLUEPROBE = Path(os.environ.get("AOI_BLUEPROBE", ROOT.parent / "BlueProbe" / "blueprobe.py"))
HTML = '<script src="a.js"></script><script src="a.js"></script><script>x=1</script>'


def _have_scripts():
    if not BLUEPROBE.is_file():
        return False
    spec = importlib.util.spec_from_file_location("_probe_scripts", BLUEPROBE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return callable(getattr(getattr(module, "scripts", None), "observe", None))


class ScriptFactTests(unittest.TestCase):
    def test_missing_rendered_count_stays_unset(self):
        facts = diagnosis.facts_from(
            {"scripts": 3, "duplicate_src_extra": 1, "inline_bytes": 4}, None)
        self.assertIsNone(facts["rendered_script_count"])
        self.assertIsNone(facts["added_after_script"])
        declared = diagnosis.propositions(None, None)
        self.assertEqual(set(declared), {"no_duplicate_src"})


@unittest.skipUnless(_have_scripts(), "provider BlueProbe checkout with scripts.observe")
class ScriptDiagnosisTests(unittest.TestCase):
    def test_duplicate_src_fails_the_declared_proposition(self):
        report = diagnosis.diagnose(HTML, blueprobe=BLUEPROBE, max_scripts=8, max_inline_bytes=100)
        self.assertEqual(report["facts"]["duplicate_src_extra"], 1)
        self.assertIs(report["verdicts"]["no_duplicate_src"], False)
        self.assertIs(report["verdicts"]["script_count_within_limit"], True)
        self.assertEqual(report["duplicate_share"]["numerator"], 1)
        self.assertEqual(report["duplicate_share"]["denominator"], 3)
        self.assertIsNone(report["facts"]["added_after_script"])

    def test_rendered_count_stays_unknown_until_supplied(self):
        report = diagnosis.diagnose(HTML, blueprobe=BLUEPROBE, rendered={"scripts": 4})
        self.assertEqual(report["facts"]["added_after_script"], 1)
        self.assertNotIn("script_count_within_limit", report["verdicts"])
