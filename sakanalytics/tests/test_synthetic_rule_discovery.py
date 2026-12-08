"""Semantic checks for an optional analysis, not an acceptance gate on accuracy."""
from copy import deepcopy

import pytest

from sakalib.synthetic_rule_discovery import characterize, discover, features, predictions, score


def test_confusion_counts_and_counterexample_identity():
    rows=[dict(unit_id=str(i),upper_half=upper) for i,upper in enumerate([False,True,False,True])]
    r=score(rows,[True,True,False,False])
    assert (r['tp'],r['fp'],r['fn'],r['tn'])==(1,1,1,1)
    assert r['precision']==r['recall']==.5
    assert r['ids']['fp']==['1'] and r['ids']['fn']==['2']
    with pytest.raises(ValueError):score(rows,[True])
    assert score(rows,[False]*4)['precision'] is None


def test_unknown_feature_refuses_silent_negative():
    with pytest.raises(ValueError,match='undetermined'):
        predictions({'if':[dict(col='x',op='<',value=0)]},[{'x':None}])


def test_discovery_refuses_holdout_or_incomplete_training():
    with pytest.raises(ValueError,match='only batch 0'):
        discover([dict(batch_seed=1,profile='reversed')],{})


def test_witness_tampering_refused_before_measurement(primary_period):
    # The first case fails before the relatively expensive distribution step.
    broken=deepcopy(primary_period)
    broken['cases'][0]['games_sha256']='0'*64
    with pytest.raises(ValueError,match='witness'):
        features(broken)
    broken=deepcopy(primary_period)
    broken['cases'][0]['annual'][0]['W']+=1
    with pytest.raises(ValueError,match='witness'):
        features(broken)


def test_characterization_retains_null_denominator():
    r=characterize([dict(rd=50,wins_vs_pythag=-2,sim_p_upper=.7,alloc_z_strat=None)])
    assert r['n']==1 and r['features']['alloc_z_strat']['n']==0
    assert r['rd_ge_50']==r['sim_ge_half']==r['wins_below_expectation']==1


def test_cli_shares_input_and_definition_digests(tmp_path,monkeypatch):
    import hashlib,json
    from pathlib import Path
    from sakalib import synthetic_rule_discovery as rules
    source,props,registry,out=(tmp_path/name for name in ('input.json','props.toml','registry.json','output.json'))
    source.write_bytes(b'{"synthetic":true,"rows":[{"synthetic":true}]}\r\n')
    props.write_bytes(b'fixture\r\n')
    registry.write_bytes(b'{"rules":[]}\r\n')
    expected={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (source,props,registry)}
    reads=[]
    original=Path.open
    def observed(path,*args,**kwargs):
        if path in expected:reads.append(path)
        return original(path,*args,**kwargs)
    def load(path):
        return [{'id':'P1'}],hashlib.sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(Path,'open',observed)
    monkeypatch.setattr(rules,'load',load)
    monkeypatch.setattr(rules,'evaluate',lambda rows,defs,reg:{'rows':rows,'defs':defs,'registry':reg})
    rules.main(['evaluate','--input',str(source),'--propositions',str(props),'--registry',str(registry),'--out',str(out)])
    result=json.loads(out.read_text())
    assert reads==[source,props,registry]
    assert result['input_sha256']==expected[source]
    assert result['propositions_sha256']==expected[props]
    assert result['registry_sha256']==expected[registry]
    assert result['registry']=={'rules':[]}
