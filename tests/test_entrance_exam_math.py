"""research/entrance-exam-math: known-answer checks against existing APIs."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

from aoi_paths import parse_toon, ssis_root


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/entrance_exam_math.py"
SSIS_ROOT = ssis_root()
ONTO_ROOT = Path(os.environ.get("AOI_ONTO_ROOT", str(ROOT.parent / "ONTO")))


def _real_ssis_ready() -> bool:
    return all((SSIS_ROOT / "ssislib" / f"{name}.py").is_file() for name in ("calculus", "math_primitives"))


class EntranceExamMathTests(unittest.TestCase):
    def test_local_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in (1, 2, 3, 4, 5, 6, 7, 16, 17, 18, 19):
            self.assertIn(f"OK EM{number} ", proc.stdout)
        for pid in (
            "UT24Q2b", "KU23Q1b", "KU24Q1a", "KU24Q1b",
            "UT26Q2", "UT26Q6a", "KU26Q2", "KU26Q3", "KU26Q6",
            "KU25Q1a", "KU25Q2", "KU25Q6",
            "UT25Q1b", "UT25Q1c", "UT25Q4", "UT25Q5",
            "UT22Q2c", "UT22Q6a", "KU22Q1", "KU22Q2", "KU22Q3", "KU22Q4", "KU22Q6",
            "KU21Q1a", "KU21Q1b", "KU21Q2", "KU21Q3", "UT21Q4d",
            "UT20Q2", "UT20Q3b", "UT20Q4", "UT20Q5b",
            "KU20Q1", "KU20Q2b", "KU20Q3", "KU20Q4", "KU20Q5", "KU20Q6",
            "UT19Q4a", "UT19Q5c", "KU19Q1a", "KU19Q2", "KU19Q3", "KU19Q4", "KU19Q5", "KU19Q6",
            "UT18Q2", "KU18Q2", "KU18Q4",
            "UT17Q2", "UT17Q4", "KU17Q3", "KU17Q4a", "KU17Q6", "KU16Q2",
            "IF-EVEN", "IFF-PARITY", "IFF-ODD-SUM", "IF-INDUCTION-STEP",
            "INDUCT-ODD-SUM",
            "IF-SQRT2-DESCENT", "CONTRA-SQRT2", "CONTRA-CBRT2", "CONTRA-TOKYO-2019-SQUARE",
            "UT15Q5", "KU15Q4", "KU14Q1", "KU14Q2", "KU14Q3", "KU14Q5", "KU13Q1",
            "KU12Q1a", "KU12Q3", "IFF-KYOTO-2012-LIMIT",
            "KU11Q1a", "KU11Q2", "UT12Q3a", "UT12Q3b", "KU11Q5", "KU11Q4",
            "CONTRA-TOKYO-2012-POWER",
            "UT10Q1a", "UT10Q1b", "UT10Q2", "UT10Q3", "UT10Q4", "UT10Q5",
            "KU10Q2", "KU10Q3", "KU10Q4", "KU10Q5", "KU10Q6",
            "UT09Q1", "UT09Q3", "KU09Q3",
            "UT08Q2a", "UT08Q2b", "UT08Q4", "UT08Q5",
            "KU08Q1", "KU08Q2", "KU08Q4", "KU08Q6",
            "UT07Q2", "KU07Q1b", "KU06Q2", "KU05Q2", "UT05Q4", "KU04Q1", "UT03Q4",
        ):
            self.assertIn(f"OK {pid} ", proc.stdout)
        self.assertIn("skip SSIS problems:", proc.stdout)
        self.assertNotIn("OK EM8 ", proc.stdout)
        self.assertNotIn("OK UT23Q1a ", proc.stdout)

    def test_missing_ssis_modules_fail_check(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(ROOT / "missing-ssis"), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)

    @unittest.skipUnless(
        (ONTO_ROOT / "ontolib" / "graph_algorithms.py").is_file(),
        "ONTO graph algorithms checkout not available",
    )
    def test_onto_coloring_count_matches_cube(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--onto", str(ONTO_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK KU24Q1a ", proc.stdout)

    def test_wrong_known_answer_fails(self):
        sys.path.insert(0, str(SCRIPT.parent))
        import entrance_exam_math as exam

        row = exam.local_row()
        row["sequence_error"] = exam.identity_error(22.0, 21.0)
        self.assertGreater(row["sequence_error"], 0.0)
        self.assertFalse(row["sequence_error"] <= 0.0)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1" or _real_ssis_ready(),
        "SSIS calculus checkout not available",
    )
    def test_ssis_problems_match_known_answers(self):
        self.assertTrue(_real_ssis_ready(), "required SSIS checkout missing")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 21):
            self.assertIn(f"OK EM{number} ", proc.stdout)
        for pid in (
            "UT24Q2b", "KU23Q1b", "KU24Q1a", "KU24Q1b",
            "UT23Q1a", "UT23Q1b", "UT24Q2c", "UT24Q5", "KU23Q1a",
            "UT26Q1a", "UT26Q1b", "KU26Q5", "UT25Q2", "KU25Q1b",
            "UT22Q1b", "KU22Q5a", "KU21Q4",
            "UT19Q1", "KU19Q1b", "KU12Q1b", "KU11Q1b",
            "KU09Q5", "UT08Q3", "UT08Q6", "KU08Q5", "KU07Q1a",
        ):
            self.assertIn(f"OK {pid} ", proc.stdout)
        self.assertNotIn("skip", proc.stdout)

    def test_imperial_table_is_one_toon_list_with_unique_ids(self):
        # 📜 imperial.toon: summaries and known answers only (no problem text), one row per subproblem
        table = parse_toon((ROOT / "research/entrance-exam-math/imperial.toon").read_bytes())
        rows, graph = table["problem"], table["graph"]
        self.assertEqual(len({row["id"] for row in rows}), len(rows))
        self.assertTrue(all(set(row) == {"id", "university", "year", "paper", "statement", "known", "source"}
                            and row["university"] in ("tokyo", "kyoto") for row in rows))
        # 🕸️ what a column is to a knowledge graph is written once, on columns every row has (ONTO's table_graph reads it)
        self.assertEqual(set(table), {"graph", "problem"})
        columns = [cell for row in graph["nodes"] for cell in (row["id"], row["name"])] + [row["column"] for row in graph["edges"]]
        self.assertTrue(all(row["table"] == "problem" for part in graph.values() for row in part))
        self.assertTrue(all(row[column] for row in rows for column in columns))

    def test_if_and_iff_options(self):
        ok = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "-iff", "n % 2 == 0", "(n * n) % 2 == 0", "--for", "n=-6..6"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("OK -iff ", ok.stdout)
        bad = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "-if", "n >= 1", "n % 2 == 0", "--for", "n=1..4"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        self.assertIn("FAIL -if ", bad.stdout)
        induct = subprocess.run(
            [
                sys.executable, "-S", str(SCRIPT),
                "--induct", "n", "--from", "0", "--to", "20",
                "--claim", "n * n + (2 * n + 1) == (n + 1) * (n + 1)",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(induct.returncode, 0, induct.stdout + induct.stderr)
        self.assertIn("OK --induct ", induct.stdout)
        contra = subprocess.run(
            [
                sys.executable, "-S", str(SCRIPT),
                "--contra", "q >= 1 and gcd(abs(p), q) == 1 and p * p == 2 * q * q",
                "--for", "p=-20..20", "--for", "q=1..20",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(contra.returncode, 0, contra.stdout + contra.stderr)
        self.assertIn("OK --contra ", contra.stdout)


if __name__ == "__main__":
    unittest.main()
