"""Regression gates for the existing 35 questions and the Aoi source (main).

Unittest is used so this check can run with python -S and no new packages.
The separate evidence workflow supplies ONTO and Aoi at main; normal QueRyu
CI still exercises the pure report helpers when those checkouts are absent.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import ci_checks
from scripts import evaluate_id_transfer as evidence
from _cli import run_cli

ROOT = Path(__file__).resolve().parents[1]
AOI = ROOT / ".test-deps" / "aoi-retention"
ONTO = ROOT / ".test-deps" / "onto-retention"
NAGOYA = ROOT / ".test-deps" / "nagoyaction-retention"
RESULTS = Path(os.environ.get("AOI_ID_TRANSFER_RESULTS", "/__id_transfer_not_configured__"))


class ReportContract(unittest.TestCase):
    def test_help_names_the_pinned_onto_checkout(self):
        evaluation = run_cli(ROOT / "scripts/evaluate_id_transfer.py", "--help",
                             cwd=ROOT, python_options=("-S",), timeout=15)
        self.assertEqual(evaluation.returncode, 0, evaluation.stderr)
        self.assertIn("pinned ONTO checkout", evaluation.stdout)
        self.assertNotIn("ONTO (main)", evaluation.stdout)
        checks = run_cli(ROOT / "scripts/ci_checks.py", "--help",
                         cwd=ROOT, python_options=("-S",), timeout=15)
        self.assertEqual(checks.returncode, 0, checks.stderr)
        collapsed = " ".join(checks.stdout.split())
        self.assertIn("pinned ONTO", collapsed)
        self.assertNotIn("ONTO main", collapsed)

    def test_json_bytes_include_unicode_without_ascii_expansion(self):
        self.assertEqual(evidence.json_bytes({"あ": "い"}), len('{"あ":"い"}'.encode("utf-8")))

    def test_ranker_keeps_missing_targets_distinct_from_unrelated_queries(self):
        docs = {"A", "B"}
        cases = [
            {"q": "first", "expect": "A", "type": "paraphrase"},
            {"q": "second", "expect": "B", "type": "paraphrase"},
            {"q": "absent", "expect": "C", "type": "paraphrase"},
            {"q": "nonsense", "expect": None, "type": "negative"},
        ]
        def rank(query, limit):
            return {"first": [("B", .8), ("A", .7)],
                    "second": [("B", .9)],
                    "nonsense": []}.get(query, [])[:limit]
        got = evidence.score_ranker(rank, cases, docs, repeats=2)
        self.assertEqual((got["eligible"], got["top1"], got["top5"]), (2, 1, 2))
        self.assertEqual(got["ranks"], {"A": 2, "B": 1})
        self.assertEqual((got["unknown_nonempty"], got["unknown_empty"]), (0, 1))
        self.assertEqual(got["query_samples"], 8)

    def test_repetitions_must_be_positive(self):
        with self.assertRaises(ValueError):
            evidence.evaluate(AOI, ONTO, results=RESULTS, repeats=0)

    def test_transport_batches_cover_every_case_once_without_modification(self):
        rows = [{"q": f"質問{i}", "expect": f"P{i}", "top5": [[f"P{i}", 0.5]]}
                for i in range(35)]
        report = {"schema": "queryu-id-transfer-evidence/1",
                  "input": {"questions": 35, "aoi": "a" * 40, "onto": "b" * 40},
                  "gate": {"candidate": "selected"},
                  "onto": {"selected": {"cases": rows},
                           "other": {"cases": []}}}
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "transport"
            evidence.write_transport_inputs(report, dest)
            batches = [json.loads((dest / f"batch-{i}.json").read_bytes())
                       for i in range(1, 4)]
            self.assertEqual([len(row["cases"]) for row in batches], [12, 12, 11])
            self.assertEqual([row["first_case"] for row in batches], [1, 13, 25])
            self.assertEqual([case for batch in batches for case in batch["cases"]], rows)
            self.assertTrue(all(row["input"] == report["input"] and
                                row["candidate"] == "selected" for row in batches))
            with self.assertRaises(FileExistsError):
                evidence.write_transport_inputs(report, dest)
            report["input"]["questions"] = 34
            with self.assertRaises(ValueError):
                evidence.write_transport_inputs(report, Path(folder) / "invalid")
            self.assertFalse((Path(folder) / "invalid").exists())

    def test_existing_workflow_invokes_the_public_session_cli(self):
        workflow = (ROOT / ".github/workflows/id-transfer-evaluation.yml").read_text(encoding="utf-8")
        self.assertIn("repository: myon-bioinformatics/ONTO\n          ref: b8cedd53c6b8a5d5fc56d74dbd7591a3294c7fb9", workflow)
        self.assertIn("repository: myon-bioinformatics/TalkCompress\n          ref: main", workflow)
        # The provider's existing sparse relocation regression uses this exact set.
        checkout = workflow.split("repository: myon-bioinformatics/TalkCompress", 1)[1]
        sparse = checkout.split("sparse-checkout: |", 1)[1].split("sparse-checkout-cone-mode:", 1)[0]
        self.assertEqual(sparse.split(), [
            "talkcompress.py",
            "RulePeerCodec/snapshot_delta.py",
            "RulePeerCodec/json_lexicon.py",
            "RulePeerCodec/session_cost.py",
            "RulePeerCodec/rulebook.py",
            "talklib/compare_spell_alphabets.py",
            "talklib/snapshot_session.py",
            "talklib/tokenizer.py",
        ])
        self.assertIn("talkcompress.py session", workflow)
        self.assertIn("run: python -S scripts/ci_checks.py id-transfer-eval", workflow)
        self.assertEqual(workflow.count('- "scripts/ci_checks.py"'), 2)
        self.assertEqual(workflow.count('- "uv.lock"'), 2)
        self.assertIn("--json-lexicon --tokenizer none", workflow)
        self.assertIn("name: id-transfer-evidence", workflow)
        self.assertIn("name: id-transfer-transport", workflow)
        for i in range(1, 4):
            self.assertIn(f"--input reports/transport-inputs/batch-{i}.json", workflow)
        self.assertNotIn("workflow_dispatch:", workflow)

    def test_delegated_evaluation_passes_inputs_gate_and_transport_to_cli(self):
        results = "/main/aoi/results"
        stop = subprocess.CalledProcessError(1, "evaluate_id_transfer")
        with patch.dict(os.environ, {"AOI_ID_TRANSFER_RESULTS": results}), \
                patch.object(ci_checks, "run_command", side_effect=stop) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                ci_checks.cmd_id_transfer_eval(ROOT)
        run.assert_called_once_with(ci_checks.Command([
            "uv", "run", "--locked", "--group", "suggest", "python", str(ROOT / "scripts/evaluate_id_transfer.py"),
            "--verify-inputs", "--assert-gate", "--results", results,
            "--output", "reports/id-transfer.json",
            "--transport-inputs", "reports/transport-inputs",
        ]), cwd=ROOT, check=True, capture=False)


@unittest.skipUnless((ONTO / "ontolib" / "knowledgegraph.py").is_file() and
                     (RESULTS / "sets.jsonl").is_file(),
                     "Aoi and ONTO (main) are tested by id-transfer-evaluation workflow")
class FixedSourceRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        evidence.verify_inputs(AOI)
        cls.report = evidence.evaluate(AOI, ONTO, results=RESULTS, repeats=1)

    def test_full_original_fixture_is_not_reduced_to_e25(self):
        inp = self.report["input"]
        self.assertEqual((inp["docs"], inp["questions"], inp["comparable_paraphrases"]),
                         (145, 35, 14))
        self.assertEqual(len(inp["missing_expected_ids"]), 9)
        self.assertEqual((inp["explicit_id_correct"], inp["explicit_id_total"]), (4, 4))

    def test_original_baseline_is_reproducible(self):
        base = self.report["onto"]["keep=48,sizes=2,3"]
        self.assertEqual((base["top1"], base["top5"]), (8, 13))
        self.assertEqual(base["missed"], ["E25"])
        self.assertEqual(base["index_utf8_json_bytes"], 163584)
        self.assertEqual(self.report["legacy_svd"]["float"]["top5"], 14)
        self.assertEqual(self.report["legacy_svd"]["binary"]["top5"], 14)

    def test_keep128_has_no_top_five_regressions(self):
        proposed = self.report["onto"]["keep=128,sizes=2,3"]
        self.assertEqual((proposed["top1"], proposed["top5"]), (11, 14))
        self.assertEqual(proposed["e25_full_rank"], 2)
        self.assertEqual(proposed["index_utf8_json_bytes"], 340752)
        self.assertTrue(self.report["gate"]["pass"])
        self.assertEqual(self.report["gate"]["regressed_ids"], [])
        self.assertEqual(proposed["empty_probe"], [])
        self.assertEqual(proposed["unmatched_probe"], [])
        self.assertEqual(proposed["unknown_total"], 7)

    def test_truncation_removes_every_e25_query_feature(self):
        kg = evidence.load_onto(ONTO)
        docs, cases = evidence.read_inputs(RESULTS)
        query = next(c["q"] for c in cases if c["type"] == "paraphrase" and c["expect"] == "E25")
        grams = kg.text_grams(query)
        for keep, shared in ((78, set()), (79, {"点の差"})):
            document = kg.vector_index(dict(docs), keep=keep)["docs"]["E25"]
            self.assertEqual(document.keys() & grams.keys(), shared)
        self.assertEqual(self.report["onto"]["keep=48,sizes=2,3"]["e25_shared_grams"], [])

    def test_bigram_candidate_preserves_individual_ranks_and_size_budget(self):
        rows = self.report["onto"]
        candidate = rows[self.report["gate"]["candidate"]]
        self.assertEqual((candidate["top1"], candidate["top5"], candidate["e25_full_rank"]), (11, 14, 2))
        self.assertEqual(candidate["index_utf8_json_bytes"], 208016)
        self.assertLess(candidate["index_utf8_json_bytes"], rows["keep=128,sizes=2,3"]["index_utf8_json_bytes"])
        for key, pos in rows["keep=48,sizes=2,3"]["ranks"].items():
            if pos is not None:
                self.assertLessEqual(candidate["ranks"][key], pos, key)
        mention, = (c for c in candidate["cases"] if c["type"] == "paraphrase_with_id_mention")
        self.assertEqual(mention["top5"][2][0], mention["expect"])
        self.assertEqual((candidate["unknown_nonempty"], candidate["unknown_total"]), (6, 7))

    def test_missing_target_ablation_never_confuses_candidates_with_a_known_answer(self):
        probe = self.report["missing_target_ablation"]
        self.assertEqual(probe["kind"], "synthetic_source_ablation_not_independent_holdout")
        self.assertEqual(probe["total"], 14)
        self.assertEqual(len(probe["cases"]), 14)
        self.assertEqual(probe["nonempty"], sum(bool(row["top5"]) for row in probe["cases"]))
        kg = evidence.load_onto(ONTO)
        docs, _ = evidence.read_inputs(RESULTS)
        suggest = evidence.suggest
        for row in probe["cases"]:
            with self.subTest(removed=row["removed_target"]):
                remaining = [(key, text) for key, text in docs
                             if key != row["removed_target"]]
                self.assertEqual(len(remaining), 144)
                ids = set(dict(remaining))
                self.assertTrue(all(key in ids and key != row["removed_target"]
                                    for key, _ in row["top5"]))
                index = kg.vector_index(dict(remaining),
                                        keep=suggest.LEXICAL_KEEP,
                                        sizes=suggest.LEXICAL_SIZES)
                hints = suggest.similar_candidates(row["q"], remaining, mode="lexical",
                                                   threshold=None, index=index)
                self.assertEqual((hints["status"], hints["selected"]),
                                 ("判定不能", None))
                self.assertEqual([(c["id"], c["similarity"]) for c in hints["candidates"]],
                                 row["top5"])

    def test_cross_domain_c003_has_no_ground_truth_targets_and_no_selection(self):
        probe = self.report["cross_domain_negative"]
        self.assertEqual(probe["kind"], "cross_domain_c003_not_independent_question_holdout")
        self.assertEqual(probe["corpus_blob"], evidence.CROSS_DOMAIN_BLOB)
        self.assertEqual((probe["docs"], probe["questions"]), (123, 35))
        self.assertEqual(len(probe["cases"]), 35)
        self.assertEqual(probe["nonempty"],
                         sum(bool(row["top5"]) for row in probe["cases"]))
        docs = evidence.suggest.load_docs(AOI / evidence.CROSS_DOMAIN_RESULTS)
        ids = set(dict(docs))
        self.assertTrue(all(key.startswith("O") for key in ids))
        self.assertEqual(len(ids), 123)
        kg = evidence.load_onto(ONTO)
        suggest = evidence.suggest
        index = kg.vector_index(dict(docs), keep=suggest.LEXICAL_KEEP,
                                sizes=suggest.LEXICAL_SIZES)
        for row in probe["cases"]:
            with self.subTest(query=row["q"]):
                self.assertTrue(all(key in ids for key, _ in row["top5"]))
                self.assertNotIn(row["original_expect"], ids)
                hints = suggest.similar_candidates(
                    row["q"], docs, mode="lexical", threshold=None, index=index)
                self.assertEqual((hints["status"], hints["selected"]),
                                 ("判定不能", None))
                # ID mentions are removed by the existing hint path, so
                # raw ranker results need not match that path.
                if suggest.written_id(row["q"]) is None:
                    self.assertEqual(
                        [(item["id"], item["similarity"]) for item in hints["candidates"]],
                        row["top5"])

    def test_pinned_aoi_inbox_call_keeps_suggestions_out_of_answers(self):
        # Import the real NagoyAction consumer in a clean interpreter.
        # Its canonical package imports bind to current QueRyu modules; Aoi data remains pinned.
        docs, cases = evidence.read_inputs(RESULTS)
        selected = [
            next(c["q"] for c in cases if c["type"] == "explicit" and c["expect"] == "E25"),
            next(c["q"] for c in cases if c["type"] == "paraphrase_with_id_mention"),
            next(c["q"] for c in cases if c["type"] == "negative_unregistered"),
            "P999 の判例は？",
        ]
        script = """
import json, sys
from pathlib import Path
aoi, queryu, nagoya, results = map(Path, sys.argv[1:5])
sys.path[:0] = [str(queryu), str(nagoya), str(aoi)]
from nagoyalib.inbox import ask_question
out = []
for question in sys.argv[5:]:
    response, rendered = ask_question(question, results, suggest_threshold=None)
    out.append({"query": response["query"], "answer": response["result"]["answer"],
                "unread": response["unread"], "status": response["suggestion_status"],
                "suggestions": response["suggestions"], "rendered": rendered})
print(json.dumps(out, ensure_ascii=False))
"""
        rows = json.loads(subprocess.check_output(
            [sys.executable, "-c", script,  # the SVD suggestion needs the environment's numpy
             str(AOI), str(ROOT), str(NAGOYA), str(RESULTS), *selected],
            text=True, timeout=40))
        self.assertEqual(len(rows), len(selected))
        self.assertEqual(rows[0]["query"]["target"], "E25")
        self.assertEqual(rows[1]["query"]["target"], "E25")
        self.assertEqual(rows[1]["answer"], "判定不能")
        self.assertEqual(rows[2]["answer"], "判定不能")
        self.assertEqual(rows[3]["query"]["target"], "P999")
        self.assertEqual(rows[3]["answer"], "判定不能")
        valid_ids = set(dict(docs))
        for row in rows:
            with self.subTest(question=row["query"]):
                self.assertNotIn("selected", row)
                self.assertTrue(all(item["id"] in valid_ids for item in row["suggestions"]))
                if row["suggestions"]:
                    self.assertIn("候補。答えではない", row["rendered"])
                    self.assertEqual(row["status"], "判定不能")

    def test_frozen_c003_probe_has_fixed_labels_without_tuning_retrieval(self):
        probe = self.report["c003_probe"]
        self.assertEqual(probe["kind"], "manually_authored_source_derived_probe_not_blinded_holdout")
        self.assertEqual(probe["questions_blob"], evidence.C003_QUESTIONS_BLOB)
        self.assertEqual((probe["docs"], probe["cases"]), (123, 27))
        self.assertTrue(probe["no_score_threshold_is_adopted"])
        self.assertEqual(set(probe["modes"]), {"svd_float", "svd_binary", "onto_lexical"})
        docs = evidence.suggest.load_docs(AOI / evidence.CROSS_DOMAIN_RESULTS)
        cases = evidence.read_c003_probe(docs)
        self.assertEqual(len(cases), 27)
        for key, result in probe["modes"].items():
            with self.subTest(mode=key):
                self.assertEqual((result["positives"], result["negatives"]), (18, 9))
                self.assertEqual(len(result["cases"]), len(cases))
                self.assertEqual(result["top1"],
                                 sum(row["top1_correct"] for row in result["cases"]))
                self.assertEqual(result["top5"],
                                 sum(row["top5_correct"] for row in result["cases"]))
                self.assertEqual(result["negative_nonempty"], sum(
                    row["type"] == "out_of_scope" and bool(row["top5"])
                    for row in result["cases"]))
                self.assertEqual([row["threshold"] for row in
                                  result["cutoff_diagnostics_not_calibration"]],
                                 list(evidence.PREDECLARED_CUTOFFS))
                self.assertTrue(all(row["expected"] != item[0] if row["expected"] is None
                                    else True for row in result["cases"]
                                    for item in row["top5"]))
        kg = evidence.load_onto(ONTO)
        suggest = evidence.suggest
        index = kg.vector_index(dict(docs), keep=suggest.LEXICAL_KEEP,
                                sizes=suggest.LEXICAL_SIZES)
        for row in probe["modes"]["onto_lexical"]["cases"]:
            with self.subTest(q=row["q"]):
                hint = suggest.similar_candidates(row["q"], docs, mode="lexical",
                                                  threshold=None, index=index)
                self.assertEqual((hint["status"], hint["selected"]),
                                 ("判定不能", None))
                self.assertEqual(
                    [(item["id"], item["similarity"]) for item in hint["candidates"]],
                    row["top5"])

    def test_c003_full_rank_and_feature_overlap_explain_all_new_questions(self):
        probe = self.report["c003_probe"]
        modes = probe["modes"]
        baseline = modes["onto_lexical"]
        positive = [row for row in baseline["cases"] if row["expected"] is not None]
        self.assertEqual(len(positive), 18)
        for name, mode in modes.items():
            with self.subTest(name=name):
                ranks = mode["positive_target_full_ranks"]
                self.assertEqual(set(ranks), {row["expected"] for row in positive})
                self.assertEqual(mode["top5"], sum(
                    rank is not None and rank <= 5 for rank in ranks.values()))
                self.assertEqual(mode["missed_top5_ids"],
                                 sorted(key for key, rank in ranks.items()
                                        if rank is None or rank > 5))
        details = baseline["feature_diagnostics_not_a_tuning_signal"]
        self.assertEqual(len(details), len(positive))
        self.assertEqual({item["expected"] for item in details},
                         set(baseline["positive_target_full_ranks"]))
        for item in details:
            with self.subTest(expected=item["expected"]):
                self.assertEqual(item["shared_gram_count"], len(item["shared_grams"]))
                self.assertLessEqual(item["shared_gram_count"], item["document_grams_kept"])
                self.assertLessEqual(item["shared_gram_count"], item["query_grams"])
                self.assertEqual(item["full_rank"],
                                 baseline["positive_target_full_ranks"][item["expected"]])
                if item["reason"] == "no_shared_feature":
                    self.assertEqual((item["shared_gram_count"], item["full_rank"]), (0, None))
                elif item["reason"] == "below_top5":
                    self.assertGreater(item["shared_gram_count"], 0)
                    self.assertTrue(item["full_rank"] is not None and item["full_rank"] > 5)
                else:
                    self.assertEqual(item["reason"], "top5_hit")
                    self.assertTrue(item["full_rank"] is not None and item["full_rank"] <= 5)

    def test_frozen_probe_curve_is_diagnostic_not_a_score_gate(self):
        rows = [
            {"q": "positive", "type": "paraphrase", "expect": "O1"},
            {"q": "negative", "type": "out_of_scope", "expect": None},
        ]
        def rank(q, k):
            return {"positive": [("O1", 0.25)],
                    "negative": [("O2", 0.4)]}[q][:k]
        got = evidence.score_c003_probe(rank, rows)
        self.assertEqual((got["top1"], got["top5"]), (1, 1))
        self.assertEqual(got["negative_nonempty"], 1)
        bins = got["cutoff_diagnostics_not_calibration"]
        self.assertEqual(bins[0]["negative_candidate_at_or_above"], 1)
        self.assertEqual(bins[-1]["negative_candidate_at_or_above"], 0)
        self.assertEqual(bins[2]["positive_correct_top1_at_or_above"], 0)

    def test_actual_aoi_inbox_lexical_shadow_preserves_deterministic_answers(self):
        # The real Aoi consumer receives its normal SVD result, then a second
        # call routes only the candidate provider through pinned ONTO. There is
        # no production mode selection or change to the Aoi checkout.
        docs, cases = evidence.read_inputs(RESULTS)
        valid_ids = set(dict(docs))
        questions = [
            next(c["q"] for c in cases if c["type"] == "explicit" and c["expect"] == "E25"),
            next(c["q"] for c in cases if c["type"] == "paraphrase_with_id_mention"),
            next(c["q"] for c in cases if c["type"] == "negative_unregistered"),
            next(c["q"] for c in cases if c["type"] == "paraphrase" and c["expect"] == "P178"),
            "P999 の判例は？",
            "E25 に雨の日だけの判例はある？",
        ]
        script = """
import json, sys
from pathlib import Path
aoi, queryu, nagoya, onto, results = map(Path, sys.argv[1:6])
sys.path[:0] = [str(queryu), str(nagoya), str(aoi), str(onto)]
from queryulib import suggest
from ontolib import knowledgegraph as kg
from nagoyalib.inbox import ask_question
docs = suggest.load_docs(results)
lexical_index = kg.vector_index(dict(docs), keep=suggest.LEXICAL_KEEP,
                                sizes=suggest.LEXICAL_SIZES)
original = suggest.similar_candidates
def lexical_shadow(*args, **kwargs):
    kwargs.pop("mode", None)
    kwargs.pop("index", None)
    return original(*args, mode="lexical", index=lexical_index, **kwargs)
out = []
for question in sys.argv[6:]:
    before, before_render = ask_question(question, results, suggest_threshold=None)
    suggest.similar_candidates = lexical_shadow
    try:
        after, after_render = ask_question(question, results, suggest_threshold=None)
    finally:
        suggest.similar_candidates = original
    out.append({"question": question, "before": before, "after": after,
                "before_render": before_render, "after_render": after_render})
print(json.dumps(out, ensure_ascii=False))
"""
        run = subprocess.check_output(
            [sys.executable, "-c", script, str(AOI), str(ROOT), str(NAGOYA),
             str(ONTO), str(RESULTS), *questions], text=True, timeout=90)
        rows = json.loads(run)
        self.assertEqual(len(rows), len(questions))
        for row in rows:
            with self.subTest(q=row["question"]):
                before, after = row["before"], row["after"]
                for key in ("query", "unread", "result", "reader"):
                    self.assertEqual(before[key], after[key], key)
                self.assertIn(after["suggestion_status"], ("判定不能", None))
                self.assertTrue(all(item["id"] in valid_ids for item in after["suggestions"]))
                if after["suggestions"]:
                    self.assertIn("候補。答えではない", row["after_render"])
                    self.assertEqual(after["suggestion_status"], "判定不能")
                if before["result"]["answer"] == "判定不能":
                    self.assertEqual(after["result"]["answer"], "判定不能")
        self.assertEqual(rows[4]["after"]["query"]["target"], "P999")
        self.assertEqual(rows[4]["after"]["result"]["answer"], "判定不能")

    def test_caller_preserves_explicit_ids_and_unconfirmed_candidates(self):
        kg = evidence.load_onto(ONTO)
        docs, cases = evidence.read_inputs(RESULTS)
        suggest = evidence.suggest
        index = kg.vector_index(dict(docs), keep=suggest.LEXICAL_KEEP, sizes=suggest.LEXICAL_SIZES)
        for case in cases:
            with self.subTest(query=case["q"]):
                got = suggest.suggest(case["q"], docs, mode="lexical", threshold=1.1, index=index)
                if case["type"] in ("explicit", "paraphrase_with_id_mention"):
                    named = "E25" if case["type"] == "paraphrase_with_id_mention" else case["expect"]
                    self.assertEqual((got["selected"], got["known"]), (named, named in index["docs"]))
                else:
                    self.assertEqual((got["selected"], got["status"]), (None, "判定不能"))
                    expected = kg.search(index, case["q"])
                    self.assertEqual([(c["id"], c["similarity"]) for c in got["candidates"]], expected)
                if case["expect"] not in index["docs"] or case["type"] == "paraphrase_with_id_mention":
                    hints = suggest.similar_candidates(case["q"], docs, mode="lexical", threshold=None, index=index)
                    self.assertEqual((hints["selected"], hints["status"]), (None, "判定不能"))
                    if case["type"] == "paraphrase_with_id_mention":
                        self.assertEqual(hints["written_id"], "E25")
                        stripped = suggest._ID.sub(" ", case["q"]).strip()
                        self.assertEqual([c["id"] for c in hints["candidates"]],
                                         [key for key, _ in kg.search(index, stripped)])
        for query in ("", "🦄🛸🦄"):
            got = suggest.suggest(query, docs, mode="lexical", threshold=0, index=index)
            self.assertEqual((got["status"], got["candidates"]), ("判定不能", []))
        query = next(c["q"] for c in cases if c["type"] == "paraphrase" and c["expect"] == "E25")
        score = kg.search(index, query)[0][1]
        got = suggest.suggest(query, docs, mode="lexical", threshold=score, index=index)
        self.assertEqual((got["status"], got["selected"]), ("要確認", None))

    def test_lexical_cli_builds_the_candidate_index(self):
        row = self.report["onto"][self.report["gate"]["candidate"]]
        case = next(c for c in row["cases"] if c["type"] == "paraphrase" and c["expect"] == "E25")
        output = run_cli(ROOT / "queryu.py", "suggest", case["q"], "--mode", "lexical",
                         "--results", RESULTS, "--threshold", "1.1",
                         python_options=("-S",), cwd=ROOT,
                         env={**os.environ, "PYTHONPATH": str(ONTO)}, timeout=90)
        self.assertEqual(output.returncode, 0, output.stderr)
        candidates = json.loads(output.stdout)["candidates"]
        self.assertEqual([[c["id"], c["similarity"]] for c in candidates],
                         [list(item) for item in case["top5"]])
        retired = run_cli(ROOT / "queryu.py", "suggest", case["q"], "--mode", "lexical",
                          "--results", RESULTS, "--threshold", "1.1",
                          python_options=("-S",), cwd=ROOT,
                          env={**os.environ, "PYTHONPATH": str(ONTO / "ontolib")}, timeout=90)
        self.assertEqual(retired.returncode, 1)
        self.assertIn("ONTO's checkout root", retired.stderr)

    def test_no_global_ngrams_or_keep_default_changed(self):
        kg = evidence.load_onto(ONTO)
        from ontolib import knowledgegraph
        self.assertIs(kg, knowledgegraph)
        self.assertIs(kg, evidence.load_onto(ONTO))
        self.assertEqual(Path(kg.__file__).resolve(), ONTO.resolve() / "ontolib/knowledgegraph.py")
        self.assertNotIn("onto_retention_knowledgegraph", sys.modules)
        self.assertNotIn("knowledgegraph", sys.modules)
        sample = {"A": "星の色と大きさ", "B": "空の色と天気"}
        self.assertEqual(kg.vector_index(sample), kg.vector_index(sample, keep=48, sizes=(2, 3)))
        self.assertEqual(kg.search(kg.vector_index(sample), "zzzz qqqq"), [])
        index = kg.vector_index(sample, keep=128)
        self.assertEqual(json.loads(json.dumps(index, ensure_ascii=False)), index)


if __name__ == "__main__":
    unittest.main()
