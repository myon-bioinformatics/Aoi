from unittest.mock import Mock

import pytest

from blueprobe import inspect
from blueprobe import HtmlSource


pytestmark = pytest.mark.usefixtures('no_network')  # conftest.py: no socket for any test here


def test_saved_pages_delegate_selector_and_preserve_observations():
    extractor = Mock(return_value={'text': '1日 2日', 'scope_count': 2,
                                  'links': [], 'headings': []})
    source = HtmlSource(selector='#calendar > .day', extractor=extractor)
    records = []
    pages = [('month', 'https://example.test/month', '2026', '<main>saved</main>')]
    for _ in range(2):
        rows = inspect(source, pages, records)
        assert rows[0]['records'] == 1
        assert rows[0]['unknown'] == 0
    assert extractor.call_count == 2
    extractor.assert_called_with('<main>saved</main>', 'https://example.test/month',
                                 selector='#calendar > .day')
    assert records[0]['raw'] == '<main>saved</main>'
    assert records[0]['derived']['scope_count'] == 2


def test_markup_drift_is_unknown_not_empty_success():
    source = HtmlSource(selector='#missing', extractor=Mock(side_effect=ValueError('no match')))
    report = source.parse('<main>changed</main>', 'https://example.test')
    assert report['records'] == []
    assert report['counts']['extraction_failed'] == 1
    assert report['unknown'] == [{'raw': '<main>changed</main>',
                                 'url': 'https://example.test', 'reason': 'no match'}]


def test_transport_or_programming_errors_are_not_reclassified_as_drift():
    source = HtmlSource(extractor=Mock(side_effect=RuntimeError('unexpected failure')))
    with pytest.raises(RuntimeError, match='unexpected failure'):
        source.parse('<main>x</main>', 'https://example.test')


def test_optional_real_lab_extractor_reuses_all_calendar_rows(lab_html_snapshot):
    module = lab_html_snapshot
    html = '<main id="calendar">' + ''.join(
        f'<div class="day"><a href="/d/{i}">{i}日</a></div>' for i in range(1, 32)) + '</main>'
    source = HtmlSource(selector='#calendar > .day', extractor=module.extract)
    observations = []
    for _ in range(2):
        records = []
        rows = inspect(source, [('month', 'https://example.test/month', '2026', html)], records)
        assert rows[0]['unknown'] == 0
        assert records[0]['raw'] == html
        assert records[0]['derived']['scope_count'] == 31
        assert records[0]['derived']['links'] == [
            {'text': f'{day}日', 'url': f'https://example.test/d/{day}'}
            for day in range(1, 32)
        ]
        observations.append(records)
    assert observations[0] == observations[1]
    drift = HtmlSource(selector='#missing', extractor=module.extract).parse(
        html, 'https://example.test/month')
    assert drift['counts']['extraction_failed'] == 1
    assert drift['records'] == []
    unsupported = HtmlSource(selector='.day:hover', extractor=module.extract).parse(
        html, 'https://example.test/month')
    assert unsupported['counts']['extraction_failed'] == 1
    assert unsupported['records'] == []
    assert unsupported['unknown'][0]['reason'] == 'unsupported selector syntax'


def test_cache_snapshot_uses_separate_injected_validator(tmp_path):
    pytest.importorskip("queryu")
    from blueprobe import inspect_queryu_cache
    from queryu import Cache

    cache = Cache(tmp_path)
    entry = cache.put('month', 'https://example.test/month', '2026', 200,
                      '<main>日本語🙂</main>'.encode(), {})
    snapshot = cache.snapshot(entry)
    result = {'snapshot': {key: snapshot[key] for key in
                          ('schema', 'url', 'fetched_at', 'response_sha256',
                           'content_sha256', 'encoding')},
              'extraction': {'text': '日本語🙂', 'links': []}}
    extractor = Mock(return_value=result)
    source = HtmlSource(selector='main', snapshot_extractor=extractor,
                        extractor=Mock(side_effect=AssertionError('raw bypass')),
                        include_css=True, stylesheets={})
    records = []
    rows = inspect_queryu_cache(source, cache, [entry], records)
    extractor.assert_called_once_with(snapshot, selector='main', include_css=True, stylesheets={})
    assert rows[0]['records'] == 1
    assert records[0]['raw'] == snapshot['html']
    assert records[0]['snapshot'] == result['snapshot']
    assert records[0]['cache_entry'] == entry
    assert records[0]['derived'] == result['extraction']


def test_cache_tamper_stops_before_extractor_and_never_refetches(tmp_path):
    pytest.importorskip("queryu")
    import gzip
    from blueprobe import inspect_queryu_cache
    from queryu import Cache, CacheIntegrityError

    cache = Cache(tmp_path)
    entry = cache.put('month', 'https://example.test/month', '2026', 200, b'original', {})
    (tmp_path / entry['file']).write_bytes(gzip.compress(b'modified'))
    extractor = Mock()
    with pytest.raises(CacheIntegrityError):
        inspect_queryu_cache(HtmlSource(snapshot_extractor=extractor), cache)
    extractor.assert_not_called()


def test_snapshot_extraction_failure_preserves_envelope():
    snapshot = {'schema': 'html-snapshot/1', 'url': 'https://example.test',
                'html': '<main>x</main>', 'cache_entry': {'extra': None}}
    source = HtmlSource(snapshot_extractor=Mock(side_effect=ValueError('snapshot content hash mismatch')))
    report = source.parse_snapshot(snapshot)
    assert report['records'] == []
    assert report['counts']['extraction_failed'] == 1
    assert report['unknown'][0]['snapshot'] == snapshot
    with pytest.raises(RuntimeError, match='unexpected failure'):
        HtmlSource(snapshot_extractor=Mock(side_effect=RuntimeError('unexpected failure'))).parse_snapshot(snapshot)


def test_verified_cache_real_lab_snapshot_replay(tmp_path, lab_source_access):
    import hashlib
    from probelib import npb_calendar
    from pathlib import Path
    from blueprobe import inspect_queryu_cache
    from queryu import Cache

    raw = (Path(__file__).parent / 'fixtures' / 'npb_calendar_sample.html').read_bytes()
    cache = Cache(tmp_path)
    first = cache.put('month', 'https://npb.jp/bis/2024/calendar/index_04.html', '2024', 200, raw, {})
    second = cache.put('month', first['url'], '2024', 200, b'<main>changed</main>', {})
    snapshot = cache.snapshot(first)
    assert snapshot['response_sha256'] == hashlib.sha256(raw).hexdigest()
    assert snapshot['content_sha256'] == hashlib.sha256(snapshot['html'].encode()).hexdigest()
    # Default path must import source_access.extract_snapshot, not the raw adapter.
    source = HtmlSource(selector='.calendar a', include_css=True)
    observations = []
    for _ in range(2):
        records = []
        rows = inspect_queryu_cache(source, cache, [first], records)
        assert rows[0]['unknown'] == 0
        assert records[0]['snapshot']['fetched_at'] == first['fetched_at']
        assert records[0]['cache_entry'] == first
        assert records[0]['raw'].encode() == raw
        assert records[0]['derived']['links']
        observations.append(records)
    assert observations[0] == observations[1]
    assert cache.body(second) == '<main>changed</main>'
    semantic_records = []
    inspect_queryu_cache(npb_calendar, cache, [first], semantic_records)
    assert semantic_records == npb_calendar.parse(snapshot['html'], first['url'])['records']
    assert len(semantic_records) == 4
    invalid = {**snapshot, 'content_sha256': '0' * 64}
    report = source.parse_snapshot(invalid)
    assert report['records'] == []
    assert report['unknown'][0]['reason'] == 'snapshot content hash mismatch'
    for field, value in [('schema', 'unsupported'), ('url', 'file:///tmp/page'),
                         ('html', 'x' * (2 * 1024 * 1024 + 1))]:
        assert source.parse_snapshot({**snapshot, field: value})['counts']['extraction_failed'] == 1


@pytest.mark.parametrize('pattern,selector', [
    (None, None),
    ('github_readme', 'article.markdown-body, .markdown-body'),
    (' PORTFOLIO_PROFILE ', 'section#about, #about, .profile, .portfolio, section.bio, #portfolio'),
])
def test_blueprobe_cache_cli_uses_verified_snapshots(tmp_path, monkeypatch, capsys, pattern, selector):
    pytest.importorskip("queryu")
    import blueprobe
    import blueprobe as html_source  # HtmlSource は blueprobe.py にある
    from queryu import Cache, CacheIntegrityError

    cache = Cache(tmp_path)
    entry = cache.put('page', 'https://example.test', 'g', 200, b'<p>x</p>', {})
    snapshot = cache.snapshot(entry)
    extractor = Mock(return_value={'snapshot': {'schema': 'html-snapshot/1'}, 'extraction': {'text': 'x'}})
    source = HtmlSource(snapshot_extractor=extractor)
    monkeypatch.setattr(blueprobe, 'load_source', lambda name: source)
    monkeypatch.setattr(html_source, 'HtmlSource', lambda **kw: HtmlSource(snapshot_extractor=extractor, **kw))
    args = ['--source', 'html_source', '--cache', str(tmp_path)]
    if pattern is not None:
        args += ['--pattern', pattern]
    assert blueprobe.main(args) == 0
    extractor.assert_called_once_with(snapshot, selector=selector)
    assert 'records' in capsys.readouterr().out
    (tmp_path / entry['file']).unlink()
    with pytest.raises((CacheIntegrityError, FileNotFoundError)):
        blueprobe.main(args)
    assert extractor.call_count == 1


def test_empty_404_cache_is_counted_without_parsing(tmp_path):
    pytest.importorskip("queryu")
    from blueprobe import inspect_queryu_cache
    from queryu import Cache

    cache = Cache(tmp_path)
    cache.put('absent', 'https://example.test/absent', 'g', 404, b'', {})
    source = HtmlSource(snapshot_extractor=Mock(side_effect=AssertionError('empty page')))
    rows = inspect_queryu_cache(source, cache)
    assert rows[0]['empty_pages'] == 1
    assert rows[0]['pages'] == rows[0]['records'] == rows[0]['unknown'] == 0
    source.snapshot_extractor.assert_not_called()


@pytest.mark.parametrize('pattern,html', [
    ('github_readme', '<article class="markdown-body">Saved README</article>'),
    ('portfolio_profile', '<section id="about">Saved README</section>'),
    ('article_body', '<article>Saved README</article>'),
    ('documentation_main', '<div role="main">Saved README</div>'),
    ('reader_page', '<div class="reader-view">Saved README</div>'),
    ('npb_calendar', '<div id="calendar">Saved README</div>'),
    ('npb_linescore', '<div class="linescore">Saved README</div>'),
    ('generic_main', '<div id="content">Saved README</div>'),
])
def test_pattern_cli_replays_real_saved_html(tmp_path, monkeypatch, capsys, lab_source_access, pattern, html):
    import blueprobe
    from queryu import Cache

    raw = '<nav>Excluded navigation</nav>' + html
    cache = Cache(tmp_path)
    entry = cache.put('page', 'https://example.test', 'g', 200, raw.encode(), {})
    extract = lab_source_access.extract_snapshot
    observations = []

    def observe(snapshot, **options):
        result = extract(snapshot, **options)
        observations.append(result)
        return result

    monkeypatch.setattr(lab_source_access, 'extract_snapshot', observe)
    if pattern.startswith('npb_'):
        from probelib.npb_patterns import DOM_PATTERNS
        monkeypatch.setitem(blueprobe.DOM_PATTERNS, pattern, DOM_PATTERNS[pattern])
    args = ['--source', 'html_source', '--pattern', pattern, '--cache', str(tmp_path), '--strict']
    for _ in range(2):
        assert blueprobe.main(args) == 0
        assert capsys.readouterr().err == ''
    assert len(observations) == 2
    assert observations[0] == observations[1]
    assert observations[0]['extraction']['text'] == 'Saved README'
    assert observations[0]['snapshot']['content_sha256'] == cache.snapshot(entry)['content_sha256']


def test_default_extractors_are_imported_from_the_makimono_package(monkeypatch):
    import sys
    import types
    html_snapshot = types.ModuleType('makimono.adapters.html_snapshot')
    html_snapshot.extract = Mock(return_value={'text': 't', 'scope_count': 1, 'links': [], 'headings': []})
    source_access = types.ModuleType('makimono.source_access')
    source_access.extract_snapshot = Mock(return_value={'extraction': {'text': 's'}, 'snapshot': {'url': 'https://example.test/'}})
    for name, module in (('makimono', types.ModuleType('makimono')), ('makimono.adapters', types.ModuleType('makimono.adapters')),
                         ('makimono.adapters.html_snapshot', html_snapshot), ('makimono.source_access', source_access)):
        monkeypatch.setitem(sys.modules, name, module)
    report = HtmlSource(selector='main').parse('<main>x</main>', 'https://example.test/')
    assert report['records'][0]['derived']['text'] == 't'
    html_snapshot.extract.assert_called_once()
    snapshot = {'html': '<main>x</main>', 'url': 'https://example.test/'}
    report = HtmlSource(selector='main').parse_snapshot(snapshot)
    assert report['records'][0]['derived'] == {'text': 's'}
    source_access.extract_snapshot.assert_called_once()


@pytest.mark.parametrize('call, module', [
    (lambda source: source.parse('<main>x</main>', 'https://example.test/'), 'makimono.adapters.html_snapshot'),
    (lambda source: source.parse_snapshot({'html': '<main>x</main>', 'url': 'https://example.test/'}), 'makimono.source_access'),
])
def test_missing_default_extractor_names_the_makimono_package(monkeypatch, call, module):
    import sys
    monkeypatch.setitem(sys.modules, 'makimono', None)
    monkeypatch.setitem(sys.modules, module, None)
    with pytest.raises(RuntimeError, match='MAKIMONO'):
        call(HtmlSource(selector='main'))
