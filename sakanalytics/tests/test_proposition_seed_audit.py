import hashlib, json, os, shutil
from pathlib import Path

import pytest

from sakalib import proposition_seed_audit as audit

from sakanalytics_test_evidence import CYCLE, ROOT, aoi_copy, verify_source_sha

OUT=CYCLE/'outputs/exploratory/proposition-evaluation'


def _recorded_source_sha(out, artifact, field, recorded, source):
    verify_source_sha(out, artifact, field, recorded, source,
                      report_only=os.environ.get('SOURCE_HASH_CHECK') == 'report')


def _divergence_row(source, recorded, current):
    return {
        'source_divergence': [{
            'path': source.relative_to(ROOT).as_posix(),
            'field': 'analysis_sha256',
            'evidence_sha256': recorded,
            'current_sha256': current,
            'artifacts_regenerated': False,
            'inputs_regenerated': False,
            'reason': 'explained drift',
        }],
    }


def test_source_hash_check_fails_closed_unless_report(tmp_path, monkeypatch):
    source = aoi_copy('sakalib/proposition_seed_audit.py')
    recorded = '0' * 64
    monkeypatch.delenv('SOURCE_HASH_CHECK', raising=False)
    with pytest.raises(AssertionError, match='SHA-256 drift'):
        _recorded_source_sha(tmp_path, 'seed-evaluation.json', 'analysis_sha256', recorded, source)
    monkeypatch.setenv('SOURCE_HASH_CHECK', 'strict')
    with pytest.raises(AssertionError, match='SHA-256 drift'):
        _recorded_source_sha(tmp_path, 'seed-evaluation.json', 'analysis_sha256', recorded, source)
    monkeypatch.setenv('SOURCE_HASH_CHECK', 'warn')
    with pytest.raises(AssertionError, match='SHA-256 drift'):
        _recorded_source_sha(tmp_path, 'seed-evaluation.json', 'analysis_sha256', recorded, source)
    monkeypatch.setenv('SOURCE_HASH_CHECK', 'report')
    with pytest.warns(UserWarning, match='SHA-256 drift'):
        _recorded_source_sha(tmp_path, 'seed-evaluation.json', 'analysis_sha256', recorded, source)


def test_source_hash_check_accepts_recorded_divergence_and_quiet_match(tmp_path, monkeypatch, recwarn):
    source = aoi_copy('sakalib/proposition_seed_audit.py')
    current = hashlib.sha256(source.read_bytes()).hexdigest()
    recorded = 'ab' * 32
    explained = tmp_path / 'explained'
    explained.mkdir()
    (explained / 'source-divergence.json').write_text(
        json.dumps(_divergence_row(source, recorded, current)), encoding='utf-8')
    monkeypatch.delenv('SOURCE_HASH_CHECK', raising=False)
    _recorded_source_sha(explained, 'seed-evaluation.json', 'analysis_sha256', recorded, source)
    assert recwarn.list == []
    quiet = tmp_path / 'quiet'
    quiet.mkdir()
    monkeypatch.setenv('SOURCE_HASH_CHECK', 'report')
    _recorded_source_sha(quiet, 'seed-evaluation.json', 'analysis_sha256', current, source)
    assert recwarn.list == []


def test_ci_resolves_aoi_at_runtime_and_sets_source_hash_mode():
    root = Path(__file__).resolve().parents[1]
    text = (root / '.github/workflows/ci.yml').read_text(encoding='utf-8')
    helper = (root / 'scripts/ci_checks.py').read_text(encoding='utf-8')
    assert 'AOI_SHA' not in text
    assert 'e43f7d2087f3928e3e55908b03ae2554879990e1' not in text
    assert 'scripts/ci_checks.py resolve-repo --repo myon-bioinformatics/Aoi --repo-id 1402862784 --ref refs/heads/main --heading Aoi' in text
    assert 'ref: ${{ needs.resolve-vendor.outputs.sha }}' in text
    assert '084e009d5b7b089b316e0aee531486a0f935bc8c' not in text
    assert "ghi.verified_repo_ref(" in helper
    assert 'expected_id=args.repo_id, expected_branch="main"' in helper
    assert 'ghi["repo_identity"]' not in helper
    assert "ghi.repo_identity(" not in helper
    assert '"git", "ls-remote"' not in helper
    assert 'https://github.com/' in helper
    assert 'SOURCE_HASH_CHECK' in text
    assert "github.event_name == 'pull_request' && 'report' || 'strict'" in text
    assert 'schedule:' in text
    assert 'actions/setup-python' not in text
    assert 'astral-sh/setup-uv@2a39bcff78b189a5800d31cfcf0205c7a3e8381e # v10.4.1' in text
    assert 'rev-parse' not in text


def test_replay_seed_registry_from_all_2240_plans():
    actual=audit.build(CYCLE,OUT/'skill-seed-plans.jsonl.gz')
    saved=json.loads((OUT/'seed-evaluation.json').read_text())
    # 生成元のハッシュは Aoi の source-divergence.json だけが説明する。ローカルな上書きはしない。
    source = aoi_copy('sakalib/proposition_seed_audit.py')
    replay_source = Path(__file__).resolve().parents[1] / 'sakalib/proposition_seed_audit.py'
    _recorded_source_sha(OUT, 'seed-evaluation.json', 'analysis_sha256', saved['analysis_sha256'], source)
    assert actual['analysis_sha256'] == hashlib.sha256(replay_source.read_bytes()).hexdigest()
    # The saved run used Aoi's generator. The replay uses the SakAnalytics checkout.
    archived_generator = aoi_copy('sakalib/synthetic_league.py')
    replay_generator = Path(__file__).resolve().parents[1] / 'sakalib/synthetic_league.py'
    assert saved['generator_sha256'] == hashlib.sha256(archived_generator.read_bytes()).hexdigest()
    assert actual['generator_sha256'] == hashlib.sha256(replay_generator.read_bytes()).hexdigest()
    predicate = Path(audit.pr.__file__).resolve()
    assert actual['predicate_code_sha256'] == hashlib.sha256(predicate.read_bytes()).hexdigest()
    # A changed predicate source requires a matching Aoi provenance record even
    # when replay produces identical results. Do not waive this check on PRs.
    verify_source_sha(OUT, 'seed-evaluation.json', 'predicate_code_sha256',
                      saved['predicate_code_sha256'], predicate)
    provenance = {'analysis_sha256', 'generator_sha256', 'predicate_code_sha256'}
    assert {k: v for k, v in actual.items() if k not in provenance} == {
        k: v for k, v in saved.items() if k not in provenance
    }
    assert actual['plan_count']==2240 and len(actual['propositions'])==114
    assert sum(v['groups'] is not None for v in actual['propositions'].values())==13
    for item in actual['propositions'].values():
        for group in item['groups'] or []:
            condition=group['condition']
            if condition['dataset']=='annual-score-witness':
                expected=[0,1,2] if condition['conversion']==1 else [3]
            else:
                expected=list(range(10))
            assert group['expected_seeds']==expected
            assert [run['seed'] for run in group['runs']]==expected


@pytest.fixture
def annual_input(tmp_path):
    (tmp_path/'outputs').mkdir()
    for name in ('league-laboratory.toml','propositions.toml',
                 'outputs/synthetic_p96_units.jsonl','outputs/synthetic_p96_provenance.json'):
        shutil.copyfile(CYCLE/name,tmp_path/name)
    return tmp_path


def rewrite_annual(cycle, rows):
    """Keep the file SHA valid so coverage checks, rather than hashes, must fail."""
    units=cycle/'outputs/synthetic_p96_units.jsonl'
    units.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    provenance_path=cycle/'outputs/synthetic_p96_provenance.json'
    provenance=json.loads(provenance_path.read_text())
    provenance['files'][units.name]=hashlib.sha256(units.read_bytes()).hexdigest()
    provenance_path.write_text(json.dumps(provenance))


@pytest.mark.parametrize('seed,conversion',[(0,1.),(1,1.),(2,1.),(3,.5)])
@pytest.mark.parametrize('profile',['aligned','same_totals','reversed'])
def test_whole_annual_cohort_missing_with_valid_sha_fails(annual_input,seed,conversion,profile):
    rows=list(map(json.loads,(annual_input/'outputs/synthetic_p96_units.jsonl').read_text().splitlines()))
    remaining=[r for r in rows if (r['batch_seed'],r['profile'],r['conversion'])!=(seed,profile,conversion)]
    assert len(rows)-len(remaining)==168
    rewrite_annual(annual_input,remaining)
    with pytest.raises(ValueError,match='missing or unexpected annual cohorts'):
        audit.build(annual_input,OUT/'skill-seed-plans.jsonl.gz')


@pytest.mark.parametrize('field,value',[('batch_seed',4),('profile','unknown'),('conversion',.5)])
def test_replaced_annual_cohort_with_same_total_and_valid_sha_fails(annual_input,field,value):
    rows=list(map(json.loads,(annual_input/'outputs/synthetic_p96_units.jsonl').read_text().splitlines()))
    changed=0
    for row in rows:
        if (row['batch_seed'],row['profile'],row['conversion'])==(0,'aligned',1.):
            row[field]=value
            changed+=1
    assert changed==168 and len(rows)==2016
    rewrite_annual(annual_input,rows)
    with pytest.raises(ValueError,match='missing or unexpected annual cohorts'):
        audit.build(annual_input,OUT/'skill-seed-plans.jsonl.gz')


@pytest.mark.parametrize('units',[None,0,1848,2016.,True])
def test_provenance_must_declare_fixed_2016_units(annual_input,units):
    path=annual_input/'outputs/synthetic_p96_provenance.json'
    provenance=json.loads(path.read_text())
    provenance['units']=units
    path.write_text(json.dumps(provenance))
    with pytest.raises(ValueError,match='annual provenance must declare exactly 2016 units'):
        audit.build(annual_input,OUT/'skill-seed-plans.jsonl.gz')


@pytest.mark.parametrize('change',['missing','duplicate'])
def test_annual_row_count_matches_declared_units(annual_input,change):
    rows=list(map(json.loads,(annual_input/'outputs/synthetic_p96_units.jsonl').read_text().splitlines()))
    if change=='missing':
        rows.pop()
    else:
        rows.append(rows[0].copy())
    rewrite_annual(annual_input,rows)
    with pytest.raises(ValueError,match='annual unit count differs from declared provenance'):
        audit.build(annual_input,OUT/'skill-seed-plans.jsonl.gz')


def test_cli_takes_cycle_dir_without_resolving_aoi_paths():
    text = aoi_copy('sakalib/proposition_seed_audit.py').read_text(encoding='utf-8')
    assert 'aoi_layout' not in text and 'aoi_paths' not in text
    with pytest.raises(SystemExit) as caught:
        audit.main([])
    assert caught.value.code == 2


def test_missing_features_and_real_team_scope_are_explicit():
    p=dict(scope=dict(team='d'),then=[dict(col='inning_size',op='<',value=0)])
    got=audit.support(p,{'RF','RA','upper_half'})
    assert got['missing_features']==['inning_size'] and got['needs_identity_adapter']
    assert not got['supported']
