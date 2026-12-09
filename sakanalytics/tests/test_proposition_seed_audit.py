import hashlib, json, shutil
from pathlib import Path

import pytest

from sakalib import proposition_seed_audit as audit

from sakanalytics_test_evidence import CYCLE

OUT=CYCLE/'outputs/exploratory/proposition-evaluation'


def assert_replay_matches(actual, saved, sources):
    """Only historical source identities may differ; runtime identities must be exact."""
    assert set(sources) == {'analysis_sha256', 'generator_sha256', 'predicate_code_sha256'}
    assert set(sources) <= saved.keys()
    for field, path in sources.items():
        assert actual[field] == hashlib.sha256(path.read_bytes()).hexdigest(), field
    assert {k: v for k, v in actual.items() if k not in sources} == {
        k: v for k, v in saved.items() if k not in sources
    }


def test_replay_allows_source_only_changes_but_not_changed_results(tmp_path):
    sources = {field: tmp_path / field for field in
               ('analysis_sha256', 'generator_sha256', 'predicate_code_sha256')}
    for path in sources.values():
        path.write_bytes(b'"""Python 3.11+."""\n')
    saved = {field: hashlib.sha256(path.read_bytes()).hexdigest()
             for field, path in sources.items()} | {'plan_count': 2, 'values': [1, 2]}
    sources['generator_sha256'].write_bytes(b'"""Python 3.12+."""\n')
    actual = dict(saved, generator_sha256=hashlib.sha256(
        sources['generator_sha256'].read_bytes()).hexdigest())
    assert_replay_matches(actual, saved, sources)
    with pytest.raises(AssertionError):
        assert_replay_matches(saved, saved, sources)  # stale runtime digest
    with pytest.raises(AssertionError):
        assert_replay_matches(dict(actual, values=[1, 3]), saved, sources)
    with pytest.raises(AssertionError):
        assert_replay_matches(dict(actual, extra=1), saved, sources)
    missing = dict(actual)
    del missing['values']
    with pytest.raises(AssertionError):
        assert_replay_matches(missing, saved, sources)


def test_ci_resolves_aoi_at_runtime_without_source_hash_mode():
    root = Path(__file__).resolve().parents[1]
    text = (root / '.github/workflows/ci.yml').read_text(encoding='utf-8')
    assert 'AOI_SHA' not in text
    assert 'e43f7d2087f3928e3e55908b03ae2554879990e1' not in text
    # gh_identity's strict repo-identity resolves Aoi's main (id and default branch verified) into a step output.
    assert 'python3 -S vendor/gh_identity.py repo-identity myon-bioinformatics/Aoi --expected-id 1402862784 --expected-branch main --head-only --github-output "$GITHUB_OUTPUT"' in text
    assert 'ref: ${{ needs.resolve-vendor.outputs.sha }}' in text
    assert '084e009d5b7b089b316e0aee531486a0f935bc8c' not in text
    assert 'resolve-repo' not in text
    assert 'SOURCE_HASH_CHECK' not in text
    assert 'schedule:' in text
    assert 'actions/setup-python' not in text
    assert 'astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2' in text
    assert 'rev-parse' not in text


def test_replay_seed_registry_from_all_2240_plans(monkeypatch):
    plans = OUT/'skill-seed-plans.jsonl.gz'
    inputs = {CYCLE/'league-laboratory.toml', CYCLE/'outputs/synthetic_p96_units.jsonl', plans}
    expected = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    reads = []
    original = Path.open
    def observed(path, *args, **kwargs):
        if path in inputs:
            reads.append(path)
        return original(path, *args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path, 'open', observed)
        actual=audit.build(CYCLE,plans)
    assert set(reads) == inputs and len(reads) == len(inputs)
    assert actual['inputs']['settings_sha256'] == expected[CYCLE/'league-laboratory.toml']
    assert actual['inputs']['annual_features_sha256'] == expected[CYCLE/'outputs/synthetic_p96_units.jsonl']
    assert actual['inputs']['skill_plans_sha256'] == expected[plans]
    saved=json.loads((OUT/'seed-evaluation.json').read_text())
    own = Path(__file__).resolve().parents[1] / 'sakalib'
    sources = {
        'analysis_sha256': Path(audit.__file__).resolve(),
        'generator_sha256': Path(audit.lab.sl.__file__).resolve(),
        'predicate_code_sha256': Path(audit.pr.__file__).resolve(),
    }
    assert sources['analysis_sha256'].parent == own
    assert sources['generator_sha256'].parent == own
    assert_replay_matches(actual, saved, sources)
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
    text = Path(audit.__file__).read_text(encoding='utf-8')
    assert 'aoi_layout' not in text and 'aoi_paths' not in text
    with pytest.raises(SystemExit) as caught:
        audit.main([])
    assert caught.value.code == 2


def test_missing_features_and_real_team_scope_are_explicit():
    p=dict(scope=dict(team='d'),then=[dict(col='inning_size',op='<',value=0)])
    got=audit.support(p,{'RF','RA','upper_half'})
    assert got['missing_features']==['inning_size'] and got['needs_identity_adapter']
    assert not got['supported']


@pytest.mark.parametrize('payload', [b'not gzip', b'\x1f\x8b\x08'])
def test_invalid_plan_stream_is_not_accepted(annual_input, tmp_path, payload):
    import gzip
    plans = tmp_path/'bad-plans.jsonl.gz'
    plans.write_bytes(payload)
    with pytest.raises((gzip.BadGzipFile, EOFError)):
        audit.build(annual_input, plans)
