"""Independent scalar and partition oracles; frozen native-era evidence, no scientific packages."""
import hashlib, json, operator, os, random, subprocess, sys, tempfile
from pathlib import Path

import pytest

from dragowing import B_COND, default_conditions, load_overlap, parse_cond
from dragowing import read_jsonl

REPO = Path(__file__).resolve().parents[1]
OPS = ('<', '<=', '>', '>=', '==', '!=')


def row(i, **values):
    return dict(team=f't{i}', team_name=f'球団{i}', season=2020, league='C',
                upper_half=bool(i % 2), **values)


def write(path, rows):
    path.write_text(''.join(json.dumps(r, ensure_ascii=False, allow_nan=False) + '\n' for r in rows), encoding='utf-8')
    return path


def payload(result):
    return json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False)


def assert_overlap(path, conds):
    rows = read_jsonl(path)
    result = load_overlap(path, conds)
    # Independently calculate each condition and region directly from original rows.
    operators = dict(zip(OPS, (operator.lt, operator.le, operator.gt, operator.ge, operator.eq, operator.ne)))
    matrix = [[row.get(c['col']) is not None and c['value'] is not None
               and operators[c['op']](row[c['col']], c['value'])
               for row in rows] for c in conds]
    assert result['matrix'] == matrix
    signatures = [tuple(col[i] for col in matrix) for i in range(len(rows))]
    assert [tuple(u['in_set']) for u in result['units']] == signatures
    assert [u['index'] for u in result['units']] == list(range(len(rows)))
    assert len(result['regions']) == 2 ** len(conds)
    for region in result['regions']:
        expected = [i for i, sig in enumerate(signatures) if sig == tuple(region['bits'])]
        assert region['unit_index'] == expected and region['count'] == len(expected)
    assert sum(r['count'] for r in result['regions']) == len(rows)
    return result


def test_c001_bytes_and_numeric_conditions(aoi_root):
    out = aoi_root / 'cycles/c001-chunichi/outputs'
    path = out / 'season.jsonl'
    rows = read_jsonl(path)
    conds = default_conditions(read_jsonl(out / 'propositions.jsonl'), rows)
    result = assert_overlap(path, conds)
    assert len(result['units']) == 168
    assert len(result['regions']) == 8
    # Frozen native/stdlib agreement from the existing benchmark, not a rerun of the retired engine.
    evidence = json.loads((REPO / 'docs/evidence/overlap-stdlib-benchmark.json').read_text())
    for name, digest in evidence['input_sha256'].items():
        assert hashlib.sha256((out / name).read_bytes()).hexdigest() == digest, name
    assert {sample['canonical_sha256'] for sample in evidence['samples']} == {hashlib.sha256(payload(result).encode()).hexdigest()}
    for col in ("rd", "rank_pythag", "wins_vs_pythag", "season", "RF"):
        for op in OPS:
            assert_overlap(path, [{"col": col, "op": op, "value": rows[0][col]}, B_COND])


def test_current_aoi_overlap_driver_uses_this_provider(tmp_path, aoi_root):
    """Replay the actual consumer with this checkout, not the old Aoi subtree.

    The existing Resolve Aoi job pins the consumer checkout. The disposable
    directory links only this provider and the consumer's recorded inputs;
    neither checkout nor their Git histories is changed.
    """
    script = tmp_path / "scripts/stdlib_min.py"
    script.parent.mkdir()
    script.write_bytes((aoi_root / "scripts/stdlib_min.py").read_bytes())
    (tmp_path / "dragowing").symlink_to(REPO, target_is_directory=True)
    (tmp_path / "cycles").symlink_to(aoi_root / "cycles", target_is_directory=True)
    code = """
import runpy, sys
from pathlib import Path
script, provider = map(Path, sys.argv[1:])
driver = runpy.run_path(str(script))
assert driver["main"](["trace-drivers", "load_overlap"]) == 0
assert Path(sys.modules["dragowing"].__file__).resolve() == (provider / "dragowing.py").resolve()
"""
    result = subprocess.run([sys.executable, "-I", "-S", "-c", code, str(script), str(REPO)],
                            cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    evidence = json.loads((REPO / "docs/evidence/overlap-stdlib-benchmark.json").read_text())
    digests = {sample["canonical_sha256"] for sample in evidence["samples"]}
    assert len(digests) == 1
    assert result.stdout.strip() == f"load_overlap rows=168 regions=8 sha256={next(iter(digests))}"


@pytest.mark.parametrize('n', [1, 7, 8, 9, 99, 100, 101, 255, 256, 257])
@pytest.mark.parametrize('op', OPS)
def test_missing_null_and_byte_boundaries(tmp_path, n, op):
    rows = [row(i, x=[None, -1, 0, 1, 1.5][i % 5]) for i in range(n)]
    for r in rows[::7]:
        r.pop('x')
    if n == 1:
        rows[0]['x'] = None
    path = write(tmp_path / 'season.jsonl', rows)
    # x is absent in some rows but remains a known column; nulls are false even for !=.
    assert_overlap(path, [{'col': 'x', 'op': op, 'value': 0.5}, B_COND])


@pytest.mark.parametrize('values,literal', [
    ([False, True, None], False), (['a', '日本', None, ''], 'a'),
    ([-2**63, 0, 2**63-1], 2**63-1),
    ([-2**53, 0, 2**53], 0.5),
    ([0, -0.0, 1e-300, -1e300], 0.0), ([None, None], None),
    ([None, None], 1), ([1, 2, None], None),
])
@pytest.mark.parametrize('op', OPS)
def test_scalar_edges(tmp_path, values, literal, op):
    path = write(tmp_path / 's.jsonl', [row(i, x=v) for i, v in enumerate(values)])
    assert_overlap(path, [{'col': 'x', 'op': op, 'value': literal}, B_COND])


def test_deterministic_random_masks(tmp_path):
    rng = random.Random(20261021)
    rows = [row(i, x=rng.choice([None, -2, -1, 0, 1, 2]), y=rng.choice([None, 0.0, 0.5, 1.0])) for i in range(257)]
    path = write(tmp_path / 's.jsonl', rows)
    for _ in range(20):
        conds = [{'col': 'x', 'op': rng.choice(OPS), 'value': rng.randint(-2, 2)},
                 {'col': 'y', 'op': rng.choice(OPS), 'value': rng.choice([None, 0.0, 0.5, 1.0])}, B_COND]
        assert_overlap(path, conds)
    assert_overlap(path, [])
    assert_overlap(path, [B_COND, B_COND])


@pytest.mark.parametrize('text', ['', '\n  \n', '{bad', 'null\n'])
def test_empty_and_invalid_are_rejected(tmp_path, text):
    path = tmp_path / 's.jsonl'
    path.write_text(text, encoding='utf-8')
    with pytest.raises(ValueError):
        load_overlap(path, [B_COND])


@pytest.mark.parametrize('values,literal', [
    ([1, '1'], 1), ([True, 1], True), ([[1]], 1), ([{'a': 1}], 1),
    ([2**63], 1), ([1], 2**63), ([2**53+1], 1.0), ([1], True),
    ([True], 'true'), (['a'], 1),
])
def test_unsupported_coercion_fails_explicitly(tmp_path, values, literal):
    path = write(tmp_path / 's.jsonl', [row(i, x=v) for i, v in enumerate(values)])
    with pytest.raises(ValueError, match='stdlib overlap'):
        load_overlap(path, [{'col': 'x', 'op': '==', 'value': literal}])


def test_late_schema_change_and_unknown_column(tmp_path):
    path = write(tmp_path / 's.jsonl', [row(i, x=None) for i in range(100)] + [row(100, x=1)])
    with pytest.raises(ValueError, match='100行'):
        load_overlap(path, [B_COND])
    path = write(path, [row(i, x=1) for i in range(100)] + [row(100, x=1, late=1)])
    with pytest.raises(ValueError, match='100行'):
        load_overlap(path, [B_COND])
    path = write(path, [row(1, x=1)])
    with pytest.raises(ValueError, match='存在しない列'):
        load_overlap(path, [{'col': 'no_such_column', 'op': '==', 'value': 1}])


def test_duplicate_keys_and_nonfinite_are_rejected(tmp_path):
    path = tmp_path / 's.jsonl'
    for text in ['{"team":"a","season":2020,"x":1,"x":2}',
                 '{"team":"a","season":2020,"x":NaN}',
                 '{"team":"a","season":2020,"x":Infinity}']:
        path.write_text(text, encoding='utf-8')
        with pytest.raises(ValueError, match='stdlib overlap'):
            load_overlap(path, [B_COND])


def test_overlap_reports_duplicate_on_physical_line(tmp_path):
    path = tmp_path / 'season.jsonl'
    path.write_bytes(b'{}\n \t\n{"x":{"a":1,"\\u0061":2}}')
    with pytest.raises(ValueError, match=r'stdlib overlap.*season\.jsonl.*line 3.*duplicate'):
        load_overlap(path, [B_COND])


def test_stdlib_in_fresh_process_with_all_third_party_imports_blocked(tmp_path, aoi_root):
    # Use an isolated -S interpreter; block the entire library + engine import graph.
    code = '''
import importlib.abc, json, sys
from pathlib import Path
root, data = map(Path, sys.argv[1:])
sys.path.insert(0, str(root))
blocked = {'numpy', 'polars', 'pythlib', 'propositions', 'rule_search'}
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, *args):
        if fullname.split('.')[0] in blocked:
            raise AssertionError('unexpected import: ' + fullname)
sys.meta_path.insert(0, Block())
from dragowing import default_conditions, finalize_conditions, load_overlap, parse_cond
from dragowing import read_jsonl
from dragowing import build_parser
before = list(sys.path)
rows = read_jsonl(data / 'season.jsonl')
conds = default_conditions(read_jsonl(data / 'propositions.jsonl'), rows)
assert parse_cond('rd,>,0') == {'col': 'rd', 'op': '>', 'value': 0}
assert finalize_conditions(conds, [], rows) == conds
assert build_parser().parse_args([str(data)]).out is None
result = load_overlap(data / 'season.jsonl', conds)
assert sys.path == before
assert not blocked.intersection(sys.modules)
print(json.dumps(result, ensure_ascii=False, sort_keys=True))
'''
    data = aoi_root / 'cycles/c001-chunichi/outputs'
    outputs = [subprocess.run([sys.executable, '-S', '-c', code, str(REPO), str(data)],
               env={**os.environ, 'PYTHONHASHSEED': seed}, capture_output=True, text=True, check=True).stdout
               for seed in ('1', '6789')]
    assert outputs[0] == outputs[1]
    expected = assert_overlap(data / 'season.jsonl', default_conditions(read_jsonl(data / 'propositions.jsonl'), read_jsonl(data / 'season.jsonl')))
    assert outputs[0].rstrip('\n') == payload(expected)


@pytest.mark.parametrize('target', ['value', 'literal', 'key'])
def test_unicode_surrogates_are_outside_supported_domain(tmp_path, target):
    rows = [row(1, x='a')]
    cond = {'col': 'x', 'op': '==', 'value': 'a'}
    if target == 'value':
        rows[0]['x'] = '\ud800'
    elif target == 'literal':
        cond['value'] = '\udfff'
    else:
        rows[0]['\ud800'] = 1
    path = tmp_path / 's.jsonl'
    path.write_text(json.dumps(rows[0], ensure_ascii=True), encoding='utf-8')
    with pytest.raises(ValueError, match='surrogate'):
        load_overlap(path, [cond])


def test_cli_reads_season_once_and_writes_html(tmp_path, aoi_root, monkeypatch):
    import dragowing as cli
    data = aoi_root / 'cycles/c001-chunichi/outputs'
    light = tmp_path / 'report'
    reads = []
    open_file = Path.open
    def tracked(path, *args, **kwargs):
        if path == data / 'season.jsonl':
            reads.append(path)
        return open_file(path, *args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path, 'open', tracked)
        assert cli.main([str(data), '--out', str(light), '--id', 'P1']) == 0
    assert reads == [data / 'season.jsonl']
    for name in ('index.html', 'propositions.html'):
        assert (light / name).read_bytes()



def test_cli_never_imports_numpy_or_polars(tmp_path, aoi_root, sibling_env):
    code = '''
import importlib.abc, sys
from pathlib import Path
root, data, out = map(Path, sys.argv[1:])
sys.path.insert(0, str(root))
blocked = {'numpy', 'polars', 'pythlib', 'propositions', 'rule_search'}
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, *args):
        if fullname.split('.')[0] in blocked:
            raise AssertionError('unexpected import: ' + fullname)
sys.meta_path.insert(0, Block())
from dragowing import main
assert main([str(data), '--out', str(out)]) == 0
'''
    proc = subprocess.run([sys.executable, '-c', code, str(REPO), str(aoi_root / 'cycles/c001-chunichi/outputs'), str(tmp_path)],
                          env=sibling_env, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert (tmp_path / 'index.html').is_file()


def test_cli_without_out_writes_a_new_temp_dir_and_prints_links(tmp_path, monkeypatch, capsys, aoi_root):
    from dragowing import main
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path))
    assert main([str(aoi_root / 'cycles/c001-chunichi/outputs'), '--id', 'P1']) == 0
    [out] = tmp_path.glob('dragowing-*')
    stdout = capsys.readouterr().out
    assert [(out / name).resolve().as_uri() in stdout for name in ('index.html', 'propositions.html')] == [True, True]
    assert 'markdown' in stdout.splitlines()[0]


def test_cli_shares_rows(monkeypatch):
    import dragowing as cli
    class ReachedPartition(Exception):
        pass
    rows = []
    def read(path):
        assert path == Path("data/season.jsonl")
        return rows
    def capture(observed, conditions):
        assert observed is rows
        raise ReachedPartition
    monkeypatch.setattr(cli, "load_items", lambda path: ([], []))
    monkeypatch.setattr(cli, "read_rows", read)
    monkeypatch.setattr(cli, "select_items", lambda *args: [])
    monkeypatch.setattr(cli, "finalize_conditions", lambda *args: [])
    monkeypatch.setattr(cli, "_overlap_from_rows", capture)
    with pytest.raises(ReachedPartition):
        cli.main(["data"])


@pytest.mark.parametrize("args", [[], ["--results", "data"], ["data", "--results", "other"],
                                  ["--results", "data", "--forms"], ["data", "--overlap-backend", "native"],
                                  ["data", "--overlap-backend", "stdlib"]])
def test_cli_rejects_missing_or_retired_results_option(args):
    from dragowing import main
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
