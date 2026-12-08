"""Research inputs: food-share classification snapshots, recovered input identity checks and the standalone subscription-pack regressions.
"""

import copy
import csv
import hashlib
import importlib.util
import io
import json
import re
import runpy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import research_inputs as saved
from scripts.research_inputs import validate_member_path, validated_zip


# ==== inputs

ROOT = Path(__file__).resolve().parents[1]


spec = importlib.util.spec_from_file_location('food_share_check', ROOT / 'scripts/research_inputs.py')
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class FoodShareTests(unittest.TestCase):
    def setUp(self):
        directory = check.BASE / 'adjacent_food_share_by_income'
        with (directory / 'adjacent_food_share_by_income_vertical.csv').open(newline='') as f:
            self.rows = list(csv.DictReader(f))
        self.manifest = json.loads((directory / 'classification.json').read_text())

    def test_snapshot(self):
        self.assertTrue(check.validate())

    def test_zaf_both_decile_observations_survive(self):
        values = {r['variable']: r['value'] for r in self.rows
                  if r['country'] == 'ZAF' and r['year'] == '2023'}
        self.assertEqual(len(values), 20)
        self.assertEqual(values['engel_share:food_income_decile_1'], '30.5')
        self.assertEqual(values['engel_share:food_expenditure_decile_1'], '32.1')
        self.assertEqual(values['engel_share:food_income_decile_10'], '8.4')
        self.assertEqual(values['engel_share:food_expenditure_decile_10'], '7.9')

    def test_hkg_is_four_quartiles(self):
        rows = [r for r in self.rows if r['country'] == 'HKG']
        self.assertEqual(len(rows), 4)
        self.assertEqual({r['bucket_index'] for r in rows}, {'1', '2', '3', '4'})
        self.assertTrue(all(r['stratifier'] == 'expenditure' and r['bucket_type'] == 'quartile'
                            and r['bucket_count'] == '4' for r in rows))

    def test_consumption_and_expenditure_are_distinct(self):
        for country, expected in [('PAK', 'consumption'), ('MDA', 'expenditure'), ('IDN', 'expenditure')]:
            self.assertEqual({r['stratifier'] for r in self.rows if r['country'] == country}, {expected})

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError, 'duplicate observation'):
            check.validate_rows(self.rows + [self.rows[0]], self.manifest)

    def test_wrong_source_grain_rejected(self):
        for field, value in [('stratifier', 'income'), ('bucket_type', 'quintile'), ('bucket_count', '5')]:
            rows = copy.deepcopy(self.rows)
            next(r for r in rows if r['country'] == 'HKG')[field] = value
            with self.assertRaisesRegex(ValueError, 'source classification mismatch'):
                check.validate_rows(rows, self.manifest)

    def test_missing_quintile_rejected(self):
        rows = [r for r in self.rows if not (r['country'] == 'IDN' and r['year'] == '2022'
                                            and r['bucket_index'] == '5')]
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            check.validate_rows(rows, self.manifest)

    def test_original_value_and_source_preserved(self):
        for field in ('value', 'note'):
            rows = copy.deepcopy(self.rows)
            rows[0][field] += 'changed'
            with self.assertRaisesRegex(ValueError, 'original observations'):
                check.validate_rows(rows, self.manifest)

    def test_readme_country_count_and_year_drift_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp) / 'survey'
            for pack in ('adjacent_food_share_by_income', 'adjacent_food_share_urban_rural'):
                target = base / pack
                target.mkdir(parents=True)
                for path in (check.BASE / pack).iterdir():
                    if path.is_file():
                        shutil.copyfile(path, target / path.name)
            path = base / 'adjacent_food_share_urban_rural/adjacent_food_share_urban_rural_readme.md'
            original = path.read_text()
            for old, new in [('**531 vertical rows**', '**523 vertical rows**'),
                             ('**109 ISO3**', '**107 ISO3**'), ('WSM, XKX, YEM', 'WSM, YEM'),
                             ('**1988–2025**', '**1989–2025**')]:
                self.assertIn(old, original)
                path.write_text(original.replace(old, new))
                with self.assertRaisesRegex(ValueError, 'stale README'):
                    check.validate(base)
            path.write_text(original)
            csvpath = base / 'adjacent_food_share_urban_rural/adjacent_food_share_urban_rural_vertical.csv'
            csvpath.write_bytes(csvpath.read_bytes() + b'\n')
            with self.assertRaisesRegex(ValueError, 'CSV/gzip mismatch'):
                check.validate(base)


RECOVERY = ROOT / "cycles/c001-chunichi/recovered-inputs"
CATALOG = json.loads((RECOVERY / "manifest.json").read_text(encoding="utf-8"))


def _sha(content):
    return hashlib.sha256(content).hexdigest()


def _reject_constant(value):
    raise ValueError(f"Non-standard JSON constant: {value}")


def _json(content):
    return json.loads(content, parse_constant=_reject_constant)


def _rows(content):
    return [_json(line) for line in content.splitlines()]


def test_original_archives_and_supplement_member_manifest():
    for item in CATALOG["archives"]:
        content = (ROOT / item["repository_path"]).read_bytes()
        assert len(content) == item["bytes"]
        assert _sha(content) == item["sha256"]
        with validated_zip(io.BytesIO(content)) as archive:
            assert archive.testzip() is None
            assert len(archive.namelist()) == item["members"]
            assert len(set(archive.namelist())) == len(archive.namelist())
            assert not any("synthetic" in name.lower() for name in archive.namelist())
            if item["classification"] == "real_observation_source_package":
                seen = set()
                for line in archive.read("MANIFEST.sha256").decode().splitlines():
                    match = re.fullmatch(r"([0-9a-f]{64})  (.+)  \((\d+) bytes\)", line)
                    assert match is not None
                    digest, name, size = match.groups()
                    payload = archive.read(name)
                    assert _sha(payload) == digest
                    assert len(payload) == int(size)
                    seen.add(name)
                assert len(seen) == 35
                assert seen == set(archive.namelist()) - {"MANIFEST.sha256"}


def test_preserved_games_are_not_silently_cleaned_or_renamed():
    item = CATALOG["archives"][0]
    selected = item["selected_member"]
    payload = (ROOT / selected["repository_path"]).read_bytes()
    with validated_zip(ROOT / item["repository_path"]) as archive:
        assert payload == archive.read(selected["path"])
    assert len(payload) == selected["bytes"]
    assert _sha(payload) == selected["sha256"]
    records = _json(payload)
    assert isinstance(records, list) and len(records) == 12574
    assert min(row["date"] for row in records) == "20130329"
    assert max(row["date"] for row in records) == "20261003"
    assert len({row["url"] for row in records}) == len(records)
    counts = {status: sum(row["status"] == status for row in records)
              for status in ("final", "cancelled", "noGame")}
    assert counts == {"final": 12111, "cancelled": 389, "noGame": 72}
    assert sum(row["status"].startswith("other:") for row in records) == 2
    assert sum(row["home"] is None or row["away"] is None for row in records) == 420
    assert CATALOG["queryu_observation_games_jsonl_recovered"] is False
    assert CATALOG["game_page_html_cache_recovered"] is False
    assert CATALOG["raw_html_published_by_this_change"] is False
    assert CATALOG["annual_page_html_in_excluded_mixed_archives"] is True


def test_annual_panel_reuses_exact_existing_bytes_and_saved_totals_match():
    item = CATALOG["archives"][1]
    selected = item["selected_member"]
    payload = (ROOT / selected["existing_repository_path"]).read_bytes()
    assert _sha(payload) == selected["sha256"]
    assert len(payload) == selected["bytes"]
    with validated_zip(ROOT / item["repository_path"]) as archive:
        for member in selected["paths"]:
            assert archive.read(member) == payload
        original = _json(archive.read("input-manifest.json"))
        assert original["inputs"]["season.jsonl"] == _sha(payload)
        assert original["raw_source_replayed"] is False
        acquisition = _rows(archive.read(item["linescore_provenance_member"]["path"]))
        assert len(acquisition) == 858
        assert all(set(row) == {"url", "status", "bytes", "fetched_at", "key", "group", "sha256"}
                   for row in acquisition)
    rows = _rows(payload)
    assert len(rows) == 168 and all(len(row) == 409 for row in rows)
    index = {(row["season"], row["team"]): row for row in rows}
    assert len(index) == 168
    assert {year for year, _ in index} == set(range(2012, 2026))
    assert all(sum(y == year for y, _ in index) == 12 for year in range(2012, 2026))
    with validated_zip(ROOT / CATALOG["archives"][0]["repository_path"]) as archive:
        summary = csv.DictReader(io.StringIO(
            archive.read("data/part2/team_season_summary.csv").decode("utf-8-sig")))
        comparisons = 0
        for row in summary:
            key = (int(row["year"]), row["team"])
            if key not in index:
                continue
            for source, target in [("G", "G"), ("W", "W"), ("L", "L"), ("T", "T"), ("R", "RF"), ("RA", "RA")]:
                assert int(row[source]) == index[key][target]
                comparisons += 1
        assert comparisons == 936


def test_synthetic_archive_has_only_classified_preserved_synthetic_members():
    item = CATALOG["synthetic_separation"]
    payload = (ROOT / item["repository_path"]).read_bytes()
    assert _sha(payload) == item["sha256"] and len(payload) == item["bytes"]
    with validated_zip(io.BytesIO(payload)) as archive:
        assert archive.testzip() is None
        manifest = _json(archive.read("MANIFEST.json"))
        assert manifest["classification"] == "synthetic_experiments_only_not_observed_NPB_games"
        assert len(manifest["files"]) == 330
        seen = set()
        game_files = game_records = 0
        for entry in manifest["files"]:
            validate_member_path(entry["source_member"])
            validate_member_path(entry["source_archive"])
            assert entry["source_member"].startswith("data/synthetic/")
            assert entry["unchanged_from_source"] is True
            assert entry["path"] == Path(entry["source_archive"]).stem + "/" + entry["source_member"]
            content = archive.read(entry["path"])
            assert len(content) == entry["bytes"] and _sha(content) == entry["sha256"]
            seen.add(entry["path"])
            if entry["path"].endswith(".games.jsonl"):
                game_files += 1
                rows = _rows(content)
                assert all(row["synthetic"] is True for row in rows)
                game_records += len(rows)
            elif entry["path"].endswith(".json"):
                parsed = _json(content)
                if entry["path"].endswith(".annual.json"):
                    assert parsed["synthetic"] is True
        assert seen == set(archive.namelist()) - {"README.txt", "MANIFEST.json"}
        assert game_files == 162 and game_records == 110016


_PACK = (Path(__file__).resolve().parents[1] / 'research' / 'staple-price-survey'
         / 'adjacent_subscription_engel_shares')
EvidenceTests = runpy.run_path(str(_PACK / 'test_subscription_engel_shares.py'))['EvidenceTests']


# ==== saved

class SavedInputTests(unittest.TestCase):
    def test_saved_inputs_replay_without_network(self):
        with patch('socket.socket', side_effect=AssertionError('network forbidden')):
            result = saved.check()
        self.assertEqual(result['annual_units'], 168)
        self.assertEqual(result['annual_values_matched'], 72)
        self.assertFalse(result['raw_source_replayed'])

    def test_missing_input_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                saved.verify_payload(Path(directory) / 'missing', {})

    def test_corrupt_input_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'saved.json'
            path.write_bytes(b'{}')
            expected = {'bytes': 2, 'sha256': hashlib.sha256(b'[]').hexdigest()}
            with self.assertRaises(ValueError):
                saved.verify_payload(path, expected)

    def test_stale_outputs_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'output'
            path.write_text('stale')
            with patch.object(saved, 'outputs', return_value={path: 'expected'}):
                with self.assertRaisesRegex(ValueError, 'Stale'):
                    saved.check()


class FrozenExperimentProvenanceTests(unittest.TestCase):
    """Test actual audit() through its historical-reader boundary, without replay."""

    specs = (
        ('league-laboratory', 'results.json', 'npb/league_laboratory.py', 'inputs.analysis_sha256'),
        ('proposition-evaluation', 'seed-evaluation.json', 'core/proposition_seed_audit.py', 'analysis_sha256'),
    )
    generator = 'sakanalytics/npb/synthetic_league.py'
    generator_new = 'sakanalytics/sakalib/synthetic_league.py'

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.history = {}
        self.old_generator = b'original generator\n'
        self.freeze(saved.EXPERIMENT_REF, self.generator, self.old_generator)
        self.predicate_original = b'original predicate\n'
        self.predicate_old = 'pythdragoras/core/propositions.py'
        self.predicate_new = 'pythdragoras/pythlib/propositions.py'
        self.history[saved.EXPERIMENT_REF, self.predicate_old] = self.predicate_original
        self.write(self.predicate_new, self.predicate_original)
        holdout = dict(schema='littlebit-holdout-provenance/1', source_reference=saved.HOLDOUT_REF, source_sha256={},
                       inputs_sha256={}, artifacts_sha256={})
        self.write(f'{saved.OUT}/littlebit-holdout/holdout.provenance.json',
                   json.dumps(holdout).encode())
        for folder, artifact, source, field in self.specs:
            old = f'sakanalytics/{source}'
            original = f'# historical {source}\n'.encode()
            self.freeze(saved.EXPERIMENT_REF, old, original)
            hashes = dict(analysis_sha256=_sha(original),
                          generator_sha256=_sha(self.old_generator))
            report = dict(inputs=hashes) if field.startswith('inputs.') else hashes
            if folder == 'proposition-evaluation':
                report['predicate_code_sha256'] = _sha(self.predicate_original)
            self.freeze(saved.EXPERIMENT_REF, f'{saved.OUT}/{folder}/{artifact}',
                        json.dumps(report).encode())
        self.move_sources()
        for target in self.root.rglob('*'):
            if target.is_file():
                self.history[saved.REVIEW_REF, target.relative_to(self.root).as_posix()] = target.read_bytes()

    def write(self, path, data):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def freeze(self, ref, path, data):
        self.history[ref, path] = data
        self.write(path, data)

    def read_history(self, root, ref, path):
        self.assertEqual(root, self.root)
        return self.history[ref, path]

    def audit(self):
        return saved.audit(self.root, read_history=self.read_history)

    def move_sources(self):
        self.write(self.generator_new, self.old_generator)
        (self.root / self.generator).unlink()
        for folder, artifact, source, field in self.specs:
            old = f'sakanalytics/{source}'
            new = f'sakanalytics/sakalib/{Path(source).name}'
            original = self.history[saved.EXPERIMENT_REF, old]
            current = original + b'# package import changed\n'
            self.write(new, current)
            (self.root / old).unlink()
            sidecar = dict(schema='aoi-source-divergence/1', artifact=artifact,
                           source_relocations={old: new, self.generator: self.generator_new},
                           source_divergence=[dict(
                               path=new, field=field, evidence_sha256=_sha(original),
                               current_sha256=_sha(current), artifacts_regenerated=False,
                               inputs_regenerated=False, reason='Reviewed package import change')])
            self.write(f'{saved.OUT}/{folder}/source-divergence.json',
                       json.dumps(sidecar).encode())

    def write_review(self, path, sidecar):
        self.freeze(saved.REVIEW_REF, path, json.dumps(sidecar).encode())

    def test_historical_sources_and_reviews_verify_without_rewriting_evidence(self):
        before = {path: path.read_bytes() for path in self.root.rglob('*') if path.is_file()}
        self.assertEqual(self.audit()['frozen_experiments'], 2)
        self.assertEqual(self.audit()['verified_sources'], 5)
        self.assertEqual(self.audit()['review_reference'], saved.REVIEW_REF)
        self.assertEqual(before, {path: path.read_bytes() for path in self.root.rglob('*') if path.is_file()})

    def test_holdout_review_uses_historical_sources_and_keeps_frozen_evidence(self):
        old = 'pythdragoras/propositions.py'
        new = self.predicate_new
        original, current = b'original proposition engine', self.predicate_original
        self.history[saved.HOLDOUT_REF, old] = original
        artifact, input_path = 'holdout-result.json', 'holdout-input.json'
        self.write(artifact, b'frozen result')
        self.write(input_path, b'frozen input')
        manifest = dict(schema='littlebit-holdout-provenance/1', source_reference=saved.HOLDOUT_REF,
                        source_sha256={old: _sha(original)}, source_relocations={old: new},
                        inputs_sha256={input_path: _sha(b'frozen input')},
                        artifacts_sha256={artifact: _sha(b'frozen result')},
                        source_divergence=[dict(path=old, evidence_sha256=_sha(original),
                            current_sha256=_sha(current), artifacts_regenerated=False,
                            inputs_regenerated=False, reason='reviewed package import')])
        path = f'{saved.OUT}/littlebit-holdout/holdout.provenance.json'
        self.write_review(path, manifest)
        self.assertEqual(self.audit()['verified_sources'], 6)
        self.write(new, b'changed live predicate')
        self.assertEqual(self.audit()['verified_sources'], 6)
        (self.root / new).unlink()
        self.write('pythdragoras/newlib/propositions.py', b'changed live predicate')
        self.assertEqual(self.audit()['verified_sources'], 6)
        self.history[saved.REVIEW_REF, new] = b'wrong reviewed source'
        with self.assertRaisesRegex(ValueError, 'invalid divergence'):
            self.audit()
        self.history[saved.REVIEW_REF, new] = current
        self.history[saved.HOLDOUT_REF, old] = b'wrong historical source'
        with self.assertRaisesRegex(ValueError, 'recorded hash does not match pinned history'):
            self.audit()
        self.history[saved.HOLDOUT_REF, old] = original
        for target, original_bytes in ((artifact, b'frozen result'), (input_path, b'frozen input')):
            self.write(target, b'changed evidence')
            with self.assertRaisesRegex(ValueError, 'frozen input/artifact changed'):
                self.audit()
            self.write(target, original_bytes)
        self.write(path, b'{}')
        with self.assertRaisesRegex(ValueError, 'frozen review bytes differ'):
            self.audit()
        for bad in ({'unknown.py': new}, {old: old}):
            self.write_review(path, dict(manifest, source_relocations=bad))
            with self.assertRaisesRegex(ValueError, 'invalid reviewed holdout relocation'):
                self.audit()
        self.write_review(path, dict(manifest, source_divergence=manifest['source_divergence'] * 2))
        with self.assertRaisesRegex(ValueError, 'duplicate holdout divergence'):
            self.audit()


    def test_seed_predicate_review_requires_pinned_history_and_exact_coverage(self):
        folder = self.specs[1][0]
        path = f'{saved.OUT}/{folder}/source-divergence.json'
        current = b'canonical predicate using the shared Wilson helper\\n'
        self.history[saved.REVIEW_REF, self.predicate_new] = current
        with self.assertRaisesRegex(ValueError, 'missing or duplicate divergence'):
            self.audit()
        row = dict(path=self.predicate_new, field='predicate_code_sha256',
                   evidence_sha256=_sha(self.predicate_original), current_sha256=_sha(current),
                   artifacts_regenerated=False, inputs_regenerated=False, reason='reviewed relocation')
        sidecar = json.loads((self.root / path).read_bytes())
        original_rows = sidecar['source_divergence']
        sidecar['source_divergence'] = [*original_rows, row]
        self.write_review(path, sidecar)
        self.assertEqual(self.audit()['verified_sources'], 5)
        for invalid in (dict(row, field='generator_sha256'), dict(row, path=self.predicate_old)):
            sidecar['source_divergence'] = [*original_rows, invalid]
            self.write_review(path, sidecar)
            with self.assertRaisesRegex(ValueError, 'incorrect divergence coverage'):
                self.audit()
        sidecar['source_divergence'] = [*original_rows, row, row]
        self.write_review(path, sidecar)
        with self.assertRaisesRegex(ValueError, 'incorrect divergence coverage'):
            self.audit()
        sidecar['source_divergence'] = [*original_rows, row]
        self.write_review(path, sidecar)
        self.history[saved.EXPERIMENT_REF, self.predicate_old] = b'wrong historical source'
        with self.assertRaisesRegex(ValueError, 'recorded hash does not match pinned history'):
            self.audit()

    def test_live_generator_and_analysis_are_not_historical_sources(self):
        self.write(self.generator_new, b'changed live generator')
        self.write('sakanalytics/sakalib/league_laboratory.py', b'changed live analysis')
        self.assertEqual(self.audit()['verified_sources'], 5)
        # A later layout change is also independent of historical review paths.
        (self.root / self.generator_new).unlink()
        self.write('sakanalytics/newlib/generator.py', b'changed live generator')
        self.assertEqual(self.audit()['verified_sources'], 5)

    def test_changed_reviewed_generator_rejected(self):
        self.history[saved.REVIEW_REF, self.generator_new] = b'wrong reviewed generator'
        with self.assertRaisesRegex(ValueError, 'missing or duplicate divergence'):
            self.audit()

    def test_historical_generator_mismatch_rejected(self):
        self.history[saved.EXPERIMENT_REF, self.generator] = b'wrong history'
        with self.assertRaisesRegex(ValueError, 'recorded hash does not match pinned history'):
            self.audit()

    def test_missing_reviewed_generator_relocation_rejected(self):
        folder = self.specs[0][0]
        path = f'{saved.OUT}/{folder}/source-divergence.json'
        sidecar = json.loads((self.root / path).read_bytes())
        del sidecar['source_relocations'][self.generator]
        self.write_review(path, sidecar)
        with self.assertRaisesRegex(ValueError, 'incorrect reviewed relocation coverage'):
            self.audit()

    def test_changed_reviewed_analysis_rejected(self):
        self.history[saved.REVIEW_REF, 'sakanalytics/sakalib/league_laboratory.py'] = b'wrong reviewed analysis'
        with self.assertRaisesRegex(ValueError, 'invalid divergence'):
            self.audit()

    def test_frozen_artifact_change_rejected(self):
        folder, artifact, _, _ = self.specs[0]
        self.write(f'{saved.OUT}/{folder}/{artifact}', b'{}')
        with self.assertRaisesRegex(ValueError, 'frozen experiment bytes differ'):
            self.audit()

    def test_frozen_review_change_rejected(self):
        folder = self.specs[0][0]
        path = f'{saved.OUT}/{folder}/source-divergence.json'
        self.write(path, b'{}')
        with self.assertRaisesRegex(ValueError, 'frozen review bytes differ'):
            self.audit()

    def test_undeclared_reviewed_analysis_change_rejected(self):
        folder = self.specs[0][0]
        path = f'{saved.OUT}/{folder}/source-divergence.json'
        sidecar = json.loads((self.root / path).read_bytes())
        sidecar['source_divergence'] = []
        self.write_review(path, sidecar)
        with self.assertRaisesRegex(ValueError, 'missing or duplicate divergence'):
            self.audit()


if __name__ == "__main__":
    unittest.main()
