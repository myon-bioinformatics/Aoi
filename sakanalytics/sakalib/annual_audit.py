"""Annual team tables: exact integer checks and equality at published decimal precision.

No neural model and no inferred historical zeroes. All original columns are retained.
A mismatch is evidence to inspect; never repaired to make totals pass.
"""
from __future__ import annotations

import argparse, hashlib, json
from collections import Counter, defaultdict; from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP; from pathlib import Path; from typing import TypedDict


class AuditRules(TypedDict, total=False):
    """League-specific assumptions. The caller (e.g. Aoi for NPB) passes them; none are built in.

    leagues: league codes to check every year (default: those seen in the records)
    detail_from: first year whose 'detail' tables are expected (default: never required)
    winning_percentage_from: first year the modern winning-percentage rule is checked (default: every year)
    fixed_members / fixed_members_from: exact team count per league from that year (default: not checked)
    extended_rounding: 'truncate' or 'half_up' for digits beyond the usual precision (default: 'half_up')
    opponents: head-to-head column header -> team code (default: no head-to-head checks)
    """
    leagues: tuple[str, ...]
    detail_from: int | None
    winning_percentage_from: int | None
    fixed_members: int | None
    fixed_members_from: int | None
    extended_rounding: str
    opponents: dict[str, str]


def load_rules(path) -> AuditRules:
    data=json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data,dict):raise ValueError(f'rules must be a JSON object: {path}')
    if 'leagues' in data:data['leagues']=tuple(data['leagues'])
    return data


def audit(records, *, expected_years=(), baseline=(), rules: AuditRules | None = None):
    records=list(records)
    expected_years=tuple(expected_years)
    rules=dict(rules or {})
    unknown=set(rules)-set(AuditRules.__annotations__)
    if unknown:raise ValueError(f'unknown audit rules: {sorted(unknown)}')
    if rules.get('extended_rounding','half_up') not in ('truncate','half_up'):
        raise ValueError("extended_rounding must be 'truncate' or 'half_up'")
    OPPONENTS=dict(rules.get('opponents') or {})
    leagues=tuple(rules.get('leagues') or sorted({r['league'] for r in records}))
    detail_from=rules.get('detail_from')
    pct_from=rules.get('winning_percentage_from')
    fixed=rules.get('fixed_members')
    fixed_from=rules.get('fixed_members_from')
    truncate_extended=rules.get('extended_rounding','half_up')=='truncate'
    checks, units, grouped, seen, identities = [], {}, defaultdict(list), set(), set()
    global_groups, units_by_team = defaultdict(list), {}
    def equal(name, observed, expected, unit):
        checks.append(dict(check=name,unit=unit,observed=observed,expected=expected,ok=observed==expected))
    def rate(name, numerator, denominator, published, digits, unit, raw=None):
        if denominator:
            token=''.join(str(raw if raw is not None else published).split())
            precision=max(digits,len(token.partition('.')[2]))
            # Some sources truncate extended digits instead of rounding (rules: extended_rounding).
            extended=precision>digits
            rounding=ROUND_DOWN if extended and truncate_extended else ROUND_HALF_UP
            expected=Decimal(numerator)/Decimal(denominator)
            expected=expected.quantize(Decimal(10)**-precision,rounding=rounding)
            equal(name, str(Decimal(str(published)).quantize(Decimal(10)**-precision)), str(expected), unit)
            checks[-1].update(precision=precision,display_policy='observed_extended_truncation' if extended and truncate_extended else 'standard_half_up')
    for rec in records:
        if rec['key'] in seen:
            raise ValueError(f"duplicate observation: {rec['key']}")
        seen.add(rec['key'])
        key=(rec['season'],rec['league'],rec['team'])
        identity=(*key,rec['source_kind'],rec['category'])
        if identity in identities:
            raise ValueError(f'duplicate observation identity: {identity}')
        identities.add(identity)
        if key not in units:
            units[key]=dict(season=key[0],league=key[1],team=key[2],team_name=rec['team_name'],tables={},raw_tables={})
            # Preserve the first observed unit when a team ID occurs in multiple leagues.
            units_by_team.setdefault((key[0],key[2]),units[key])
        units[key]['tables'][f"{rec['source_kind']}_{rec['category']}"]=rec['values']
        units[key]['raw_tables'][f"{rec['source_kind']}_{rec['category']}"]=rec.get('raw_values',{})
        grouped[(rec['season'],rec['league'],rec['source_kind'],rec['category'])].append(rec)
        global_groups[(key[0],*identity[3:])].append(rec['values'])
    years=sorted(set(expected_years) or {r['season'] for r in records})
    if expected_years:
        equal('observation_years',sorted({r['season'] for r in records}),years,'dataset')
    for year in years:
        for lg in leagues:
            kinds={'archive':['standings','batting','pitching']}
            if detail_from is not None and year>=detail_from:
                kinds['detail']=['standings','batting','pitching','fielding']
            for source,categories in kinds.items():
                reference={r['team'] for r in grouped[(year,lg,source,'standings')]}
                equal('standings_present',bool(reference),True,f'{year}/{lg}/{source}')
                for cat in categories:
                    teams=[r['team'] for r in grouped[(year,lg,source,cat)]]
                    equal('category_members',sorted(teams),sorted(reference),f'{year}/{lg}/{source}/{cat}')
                    equal('unique_members',len(teams),len(set(teams)),f'{year}/{lg}/{source}/{cat}')
            # Before fixed_members_from, retain the actual historical member count.
            if fixed is not None and fixed_from is not None and year>=fixed_from and 'detail' in kinds:
                equal('six_teams' if fixed==6 else 'fixed_members',len({r['team'] for r in grouped[(year,lg,'detail','standings')]}),fixed,f'{year}/{lg}')
            if 'detail' in kinds:
                equal('cross_source_members',sorted(r['team'] for r in grouped[(year,lg,'archive','standings')]),
                      sorted(r['team'] for r in grouped[(year,lg,'detail','standings')]),f'{year}/{lg}')
            for source in kinds:
                extra=grouped[(year,lg,source,'interleague')]
                if extra:
                    equal('interleague_members',sorted(r['team'] for r in extra),
                          sorted(r['team'] for r in grouped[(year,lg,source,'standings')]),f'{year}/{lg}/{source}')
    for key,unit in sorted(units.items()):
        ident='/'.join(map(str,key))
        tables=unit['tables']
        for source in ('detail','archive'):
            st,bat,pitch,field=[tables.get(source+'_'+cat,{}) for cat in ('standings','batting','pitching','fielding')]
            raw=lambda cat,col:unit['raw_tables'].get(source+'_'+cat,{}).get(col)
            if st:
                equal('G=W+L+T',st['試合'],st['勝利']+st['敗北']+st['引分'],ident+'/'+source)
                # Historical winning-percentage rules varied: no unverified modern rule before winning_percentage_from.
                if pct_from is None or key[0]>=pct_from:
                    rate('winning_percentage',st['勝利'],st['勝利']+st['敗北'],st['勝率'],3,ident+'/'+source,raw('standings','勝率'))
            for cat,table in [('batting',bat),('pitching',pitch),('fielding',field)]:
                if table and st:
                    equal('G:'+cat,table['試合'],st['試合'],ident+'/'+source)
            if pitch and st:
                for col in ('勝利','敗北'):
                    equal('pitching:'+col,pitch[col],st[col],ident+'/'+source)
            if bat:
                rate('batting_average',bat['安打'],bat['打数'],bat['打率'],3,ident+'/'+source,raw('batting','打率'))
                tb=bat['安打']+bat['二塁打']+2*bat['三塁打']+3*bat['本塁打']
                if '塁打' in bat: equal('total_bases',bat['塁打'],tb,ident+'/'+source)
                if '長打率' in bat: rate('slugging',tb,bat['打数'],bat['長打率'],3,ident+'/'+source,raw('batting','長打率'))
                if '出塁率' in bat:
                    rate('onbase',bat['安打']+bat['四球']+bat['死球'],bat['打数']+bat['四球']+bat['死球']+bat['犠飛'],bat['出塁率'],3,ident+'/'+source,raw('batting','出塁率'))
            if pitch and '自責点' in pitch:
                rate('ERA',pitch['自責点']*27,pitch['投球回アウト'],pitch['防御率'],2,ident+'/'+source,raw('pitching','防御率'))
            if field:
                equal('fielding_chances',field['守備機会'],field['刺殺']+field['補殺']+field['失策'],ident+'/'+source)
                rate('fielding_percentage',field['刺殺']+field['補殺'],field['守備機会'],field['守備率'],3,ident+'/'+source,raw('fielding','守備率'))
            # The home/road and head-to-head columns are also observations, not discarded text.
            if st and all(isinstance(st.get(c),dict) for c in ('ホーム','ロード')):
                for col,label in [('W','勝利'),('L','敗北'),('T','引分')]:
                    equal('home_road:'+col,st['ホーム'][col]+st['ロード'][col],st[label],ident+'/'+source)
            inter=tables.get(source+'_interleague',{})
            if inter:
                equal('interleague:G=W+L+T',inter['試合'],sum(inter[k] for k in ('勝利','敗北','引分')),ident+'/'+source)
                rate('interleague:winning_percentage',inter['勝利'],inter['勝利']+inter['敗北'],inter['勝率'],3,ident+'/'+source)
                if isinstance(st.get('交流戦'),dict):
                    for col,label in [('W','勝利'),('L','敗北'),('T','引分')]:
                        equal('interleague:season:'+col,inter[label],st['交流戦'][col],ident+'/'+source)
            for cat,table in [('standings',st),('interleague',inter)]:
                opponents={h:v for h,v in table.items() if h in OPPONENTS and isinstance(v,dict)}
                if not opponents:continue
                for col,label in [('W','勝利'),('L','敗北'),('T','引分')]:
                    total=sum(v[col] for v in opponents.values())
                    if cat=='standings' and isinstance(table.get('交流戦'),dict):total+=table['交流戦'][col]
                    equal('opponent_sum:'+cat+':'+col,total,table[label],ident+'/'+source)
                for header,value in opponents.items():
                    other=units_by_team.get((key[0],OPPONENTS[header]))
                    own=next((h for h,t in OPPONENTS.items() if t==key[2]),None)
                    reverse=other['tables'].get(source+'_'+cat,{}).get(own) if other else None
                    for col,opposite in [('W','L'),('L','W'),('T','T')]:
                        equal('opponent_reciprocal:'+cat+':'+col,value[col],reverse.get(opposite) if isinstance(reverse,dict) else None,ident+'/'+source+'/'+header)
        for cat in ('standings','batting','pitching'):
            a,b=tables.get('archive_'+cat,{}),tables.get('detail_'+cat,{})
            for col in sorted(a.keys() & b.keys()):
                # Literal source precision is preserved; IP outs has an exact integer counterpart.
                if col=='投球回':continue
                if col in {'打率','長打率','出塁率','防御率','勝率','守備率'}:
                    base=2 if col=='防御率' else 3
                    raw_a=unit['raw_tables'].get('archive_'+cat,{}).get(col,str(a[col]))
                    raw_b=unit['raw_tables'].get('detail_'+cat,{}).get(col,str(b[col]))
                    da=max(base,len(''.join(str(raw_a).split()).partition('.')[2]))
                    db=max(base,len(''.join(str(raw_b).split()).partition('.')[2]))
                    precision=min(da,db)
                    qa=Decimal(str(a[col])).quantize(Decimal(10)**-precision,rounding=ROUND_HALF_UP)
                    qb=Decimal(str(b[col])).quantize(Decimal(10)**-precision,rounding=ROUND_HALF_UP)
                    equal('cross_source:'+cat+':'+col,str(qa),str(qb),ident)
                    checks[-1].update(common_precision=precision,raw_observed=raw_a,raw_expected=raw_b)
                else:
                    equal('cross_source:'+cat+':'+col,a[col],b[col],ident)
            if cat=='pitching' and a and b and '自責点' in b:
                rate('cross_source:ERA_from_detail_counts',b['自責点']*27,a['投球回アウト'],a['防御率'],2,ident,
                     unit['raw_tables'].get('archive_pitching',{}).get('防御率'))
        chosen='detail' if 'detail_standings' in tables else 'archive'
        st,bat,pitch=[tables.get(chosen+'_'+cat,{}) for cat in ('standings','batting','pitching')]
        if st and bat and pitch:
            unit.update(G=st['試合'],W=st['勝利'],L=st['敗北'],T=st['引分'],RF=bat['得点'],RA=pitch['失点'])
            den=unit['RF']**1.83+unit['RA']**1.83
            unit['pythag_fixed']=unit['RF']**1.83/den if den else None
            unit['pythag_expected_wins']=(unit['W']+unit['L'])*unit['pythag_fixed'] if den else None
    for year in years:
        for source in ('archive','detail'):
            keys=['standings','batting','pitching','fielding']
            st,bat,pitch,field=[global_groups[(year,source,cat)] for cat in keys]
            if st:
                equal('global_W=L',sum(r['勝利'] for r in st),sum(r['敗北'] for r in st),f'{year}/{source}')
                equal('global_draw_even',sum(r['引分'] for r in st)%2,0,f'{year}/{source}')
            if bat and pitch:
                equal('global_RF=RA',sum(r['得点'] for r in bat),sum(r['失点'] for r in pitch),f'{year}/{source}')
                for col in ('安打','本塁打','四球','死球','三振'):
                    if all(col in r and r[col] is not None for r in bat+pitch):
                        equal('global_bat=pitch:'+col,sum(r[col] for r in bat),sum(r[col] for r in pitch),f'{year}/{source}')
            if field and pitch:
                equal('global_outs',sum(r['刺殺'] for r in field),sum(r['投球回アウト'] for r in pitch),f'{year}/{source}')
    for r in baseline:
        u=units.get((r['season'],r['league'],r['team']))
        if u:
            for col in ('G','W','L','T','RF','RA'):
                equal('existing_season:'+col,u.get(col),r[col],f"{r['season']}/{r['league']}/{r['team']}")
    failures=[c for c in checks if not c['ok']]
    return {'schema':'aoi-annual-audit/1','years':years,'team_seasons':len(units),
            'checks':checks,'passed':len(checks)-len(failures),'failed':len(failures),'failures':failures,
            'annual':list(units.values()),'comparison_policy':'integers exact; normal rate digits ROUND_HALF_UP; observed extended digits truncated to source precision; historical win-percentage rules not guessed'}


def audit_files(observations, expected_years, baseline=None, rules: AuditRules | None = None):
    """Recompute the complete saved audit, including optional baseline evidence."""
    def read(path):
        raw=path.read_bytes()
        return [json.loads(s) for s in raw.decode('utf-8').splitlines() if s.strip()],hashlib.sha256(raw).hexdigest()
    rows,digest=read(observations)
    baseline_rows,baseline_digest=read(baseline) if baseline else ([],None)
    r=audit(rows,expected_years=expected_years,baseline=baseline_rows,rules=rules)
    manifest=observations.with_suffix('.manifest.json')
    extras=[]
    if not manifest.exists():
        extras.append(dict(check='source_manifest_present',unit=str(observations),observed=False,expected=True,ok=False))
    else:
        metadata=json.loads(manifest.read_text(encoding='utf-8'))
        value=metadata.get('unknown')
        extras.append(dict(check='source_unknown_zero',unit=str(observations),observed=value,expected=0,ok=type(value) is int and value==0))
        extras.append(dict(check='source_dataset_sha256',unit=str(observations),observed=digest,expected=metadata.get('sha256'),ok=digest==metadata.get('sha256')))
        r['source_parser_sha256']=metadata.get('source_code_sha256')
    for extra in extras:
        r['checks'].append(extra)
        if extra['ok']:r['passed']+=1
        else:r['failed']+=1;r['failures'].append(extra)
    r['source_sha256']=digest
    r['baseline_sha256']=baseline_digest
    return r


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--observations',type=Path,required=True)
    p.add_argument('--years',required=True)
    p.add_argument('--baseline',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--annual-out',type=Path,required=True)
    p.add_argument('--rules',type=Path,help='league assumptions as JSON (AuditRules); omitted means none')
    a=p.parse_args(argv)
    start,end=map(int,a.years.split('-'))
    r=audit_files(a.observations,range(start,end+1),a.baseline,load_rules(a.rules) if a.rules else None)
    for path in (a.out,a.annual_out):path.parent.mkdir(parents=True,exist_ok=True)
    a.annual_out.write_text(''.join(json.dumps(s,ensure_ascii=False)+'\n' for s in r.pop('annual')),encoding='utf-8')
    a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f"annual audit: {r['team_seasons']} team-seasons, {r['passed']} passed, {r['failed']} failed")
    return int(bool(r['failed']))


if __name__=='__main__':
    raise SystemExit(main())
