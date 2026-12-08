"""Join real annual audit and explicitly separate synthetic model-check evidence."""
from __future__ import annotations
import argparse, hashlib, json
from collections import Counter, defaultdict; from pathlib import Path
# SakAnalytics の synthetic_league・annual_audit と、Aoi の annual_scope・aoi_npb は名前で import する。
# 場所は Aoi の aoi.py が入れる（python aoi.py nagoyaction/nagoyalib/annual_history_report.py …）
import synthetic_league
from synthetic_league import PRIMARY_YEARS, validate_period, calibration_mean
from annual_audit import audit_files as _audit_files
from annual_scope import verify_observations
from aoi_npb import ANNUAL_AUDIT_RULES


def audit_files(observations, expected_years, baseline=None):
    """annual_audit.audit_files with the NPB annual-table assumptions from Aoi."""
    return _audit_files(observations, expected_years, baseline, ANNUAL_AUDIT_RULES)


def require_primary_years(years):
    if set(years) != set(PRIMARY_YEARS):
        raise ValueError('primary report requires exactly 2013-2026; keep earlier data in references')


def summary(observations,audit_file,annual_file,experiment_files,cache_manifest,baseline_file=None):
    def read_jsonl(path):
        raw=path.read_bytes()
        return [json.loads(s) for s in raw.decode('utf-8').splitlines() if s.strip()],hashlib.sha256(raw).hexdigest()
    audit=json.loads(audit_file.read_text(encoding='utf-8'))
    rows,observations_sha=read_jsonl(observations)
    if audit['source_sha256']!=observations_sha:raise ValueError('audit refers to a different observation dataset')
    cache=[json.loads(s) for s in cache_manifest.read_text(encoding='utf-8').splitlines() if s.strip()]
    annual,annual_sha=read_jsonl(annual_file)
    require_primary_years([r['season'] for r in rows])
    require_primary_years([r['season'] for r in annual])
    require_primary_years(audit['years'])
    require_primary_years([int(r['group']) for r in cache])
    source_replay=verify_observations(cache_manifest.parent,observations)  # the live parser must reproduce every saved record
    replay=audit_files(observations,PRIMARY_YEARS,baseline_file)
    expected_audit={k:v for k,v in replay.items() if k!='annual'}
    if replay['failed'] or audit!=expected_audit:
        raise ValueError('saved audit does not match complete replay; rerun audit with the same baseline')
    key=lambda r:(r['season'],r['league'],r['team'])
    if sorted(annual,key=key)!=sorted(replay['annual'],key=key) or audit['team_seasons']!=len(annual):
        raise ValueError('annual table differs from audited observations')
    mean_runs=calibration_mean(annual)
    inventory=defaultdict(set)
    derived=defaultdict(set)
    for r in rows:
        key=r['source_kind']+'/'+r['category']
        inventory[key].update(set(r['raw_values'])-{'チーム'})
        derived[key].update(set(r['values'])-set(r['raw_values']))
    checks=defaultdict(Counter)
    for c in audit['checks']:checks[c['check']]['passed' if c['ok'] else 'failed']+=1
    synthetic=[]
    generator_sha=hashlib.sha256(Path(synthetic_league.__file__).resolve().read_bytes()).hexdigest() if experiment_files else None
    for path in experiment_files:
        raw=path.read_bytes()
        e=json.loads(raw.decode('utf-8'))
        experiment_sha=hashlib.sha256(raw).hexdigest()
        del raw
        if e.get('synthetic') is not True:raise ValueError('experiment must declare synthetic identity')
        if not e.get('calibration') or e['calibration']['sha256']!=annual_sha:raise ValueError('experiment calibration does not match the audited annual table')
        if e['calibration'].get('years')!=[2013,2026] or e['calibration'].get('units')!=168 or e['mean_runs']!=mean_runs or e['leagues']!=2:
            raise ValueError('experiment calibration/scope mismatch')
        validate_period(e)
        controls=e['negative_controls']
        synthetic.append(dict(leagues=e['leagues'],years=e['years'],period_batches=len(e['batch_seeds'])*3,
                              passed_period_batches=sum(g['period_passed'] for g in e['groups']),
                              cases=len(e['cases']),groups=e['groups'],
                              games=sum(c['games'] for c in e['cases']),negative_controls=len(controls),
                              rejected_controls=sum(c['rejected'] for c in controls),
                              control_types=dict(Counter(c['kind'] for c in controls)),
                              calibration=e['calibration'],generator_sha256=e['generator_sha256'],
                              replay_generator_sha256=generator_sha,
                              python_version=e['python_version'],sha256=experiment_sha)))
    return dict(schema='aoi-annual-history-validation/2',
                scope=dict(primary_years=list(PRIMARY_YEARS), acceptance='2013-2026 only; all 14 years required',
                           reference_policy='Pre-2013 observations are optional reference only, excluded from ordinary analysis, calibration and acceptance.',
                           reference_location='data/reference/annual_history_1950_2026/'),
                real=dict(years=audit['years'],team_seasons=audit['team_seasons'],records=len(rows),
                          cached_pages=len({r['key'] for r in cache}),acquisition_events=len(cache),
                          checks_passed=audit['passed'],checks_failed=audit['failed'],
                          failures=audit['failures'],checks_by_kind=dict(checks),
                          observed_columns={k:sorted(v) for k,v in sorted(inventory.items())},
                          derived_columns={k:sorted(v) for k,v in sorted(derived.items()) if v},
                          observations_sha256=observations_sha,annual_sha256=annual_sha,
                          baseline_sha256=audit['baseline_sha256'],
                          source_replay=source_replay,
                          parser_sha256=audit['source_parser_sha256'],comparison_policy=audit['comparison_policy']),
                synthetic=synthetic,
                interpretation='Synthetic success counts are model-conditional consistency checks, not additional observed NPB samples or a causal verdict about Chunichi.')


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--observations',type=Path,required=True)
    p.add_argument('--audit',type=Path,required=True)
    p.add_argument('--baseline',type=Path,help='same baseline used by annual_audit.py')
    p.add_argument('--annual',type=Path,required=True)
    p.add_argument('--experiment',type=Path,action='append',required=True)
    p.add_argument('--cache-manifest',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(argv)
    result=summary(a.observations,a.audit,a.annual,a.experiment,a.cache_manifest,a.baseline)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('real',result['real']['checks_passed'],'passed',result['real']['checks_failed'],'failed')
    print('synthetic',sum(s['cases'] for s in result['synthetic']),'cases',sum(s['games'] for s in result['synthetic']),'games')
    return int(bool(result['real']['checks_failed']))


if __name__=='__main__':raise SystemExit(main())
