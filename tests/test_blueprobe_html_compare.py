from hashlib import sha256; from pathlib import Path; from unittest.mock import Mock

import pytest

from blueprobe import HtmlSource
from probelib.npb_calendar import compare_calendar


pytestmark = pytest.mark.usefixtures('no_network')  # conftest.py: no socket for any test here


def test_comparison_uses_original_html_and_reports_missing_adopted_urls():
    parser = Mock(return_value={'records': [{'href': 'https://npb.jp/game'}],
                               'counts': {'cancelled': 1}, 'unknown': []})
    extractor = Mock(return_value={'links': [{'url': 'https://npb.jp/other'}]})
    result = compare_calendar('<table>original</table>', 'https://npb.jp/month',
                              extractor=extractor, semantic_parser=parser)
    parser.assert_called_once_with('<table>original</table>', 'https://npb.jp/month')
    assert result['coverage']['missing_adopted_urls'] == ['https://npb.jp/game']
    assert result['coverage']['complete_for_adopted_games'] is False
    assert result['semantic']['counts']['cancelled'] == 1


def test_css_options_are_delegated_without_loading_assets():
    extractor = Mock(return_value={'links': [], 'css': {'computed_styles': False}})
    result = HtmlSource(include_css=True, stylesheets={'saved.css': '.day{color:#fff}'},
                        extractor=extractor).parse('<main>x</main>', 'https://example.test')
    extractor.assert_called_once_with('<main>x</main>', 'https://example.test', selector=None,
                                      include_css=True, stylesheets={'saved.css': '.day{color:#fff}'})
    assert result['records'][0]['derived']['css']['computed_styles'] is False


def test_real_saved_npb_fixture_coverage_and_css(lab_html_snapshot):
    module = lab_html_snapshot
    fixtures = Path(__file__).parent / 'fixtures'
    html = (fixtures / 'npb_calendar_sample.html').read_text(encoding='utf-8')
    saved_css = (fixtures / 'npb_calendar_sample.css').read_text(encoding='utf-8')
    html = ('<style>.calendar a{color:#123456}.missing:hover{display:none}</style>'
            '<link rel="stylesheet" href="../assets/calendar.css">'
            '<link rel="stylesheet" href="../assets/not-saved.css">' + html)
    url = 'https://npb.jp/bis/2024/calendar/index_04.html'
    stylesheets = {'../assets/calendar.css': saved_css}
    results = [compare_calendar(html, url, extractor=module.extract, include_css=True,
                                stylesheets=stylesheets) for _ in range(2)]
    assert results[0] == results[1]
    result = results[0]
    assert result['coverage']['adopted_games'] == 4
    assert result['coverage']['complete_for_adopted_games']
    assert result['coverage']['missing_adopted_urls'] == []
    assert result['coverage']['duplicate_urls'] == {'https://npb.jp/bis/2024/games/s2024040201097.html': 2}
    assert result['semantic']['counts']['cancelled'] == 1
    assert result['semantic']['counts']['non_regular'] == 1
    structural = result['structural']['records'][0]
    assert structural['raw'] == html
    css = structural['derived']['css']
    assert css['computed_styles'] is False
    assert [source['kind'] for source in css['sources']] == ['embedded', 'supplied']
    assert css['sources'][0]['inspection']['rules'][0]['declarations'][0]['hex_colors'] == ['#123456']
    assert css['selector_matches'][0]['matched'] == result['coverage']['link_occurrences']
    assert css['selector_matches'][1]['status'] == 'unsupported'
    supplied = css['sources'][1]
    assert supplied['url'] == 'https://npb.jp/bis/2024/assets/calendar.css'
    assert supplied['inspection']['content_sha256'] == sha256(saved_css.encode('utf-8')).hexdigest()
    assert supplied['inspection']['computed_styles'] is False
    assert supplied['inspection']['rules'][0]['declarations'][0]['hex_colors'] == ['#abcdef']
    assert supplied['inspection']['rules'][0]['declarations'][1]['value'] == (
        'url("https://example.test/not-loaded.svg")')
    assert supplied['inspection']['unknown'] == [
        {'source': '@font-face', 'reason': 'unsupported at-rule body'}
    ]
    assert css['selector_matches'][2:] == [
        {'source': 1, 'rule': 0, 'selector': '.calendar a',
         'matched': result['coverage']['link_occurrences'], 'contexts': [], 'status': 'matched'},
        {'source': 1, 'rule': 1, 'selector': '.calendar td > a',
         'matched': result['coverage']['link_occurrences'],
         'contexts': ['@media (min-width: 800px)'], 'status': 'matched'},
    ]
    assert css['stylesheet_references'] == [
        'https://npb.jp/bis/2024/assets/calendar.css',
        'https://npb.jp/bis/2024/assets/not-saved.css',
    ]
    assert structural['derived']['stylesheets'] == css['stylesheet_references']
    assert css['unloaded_stylesheets'] == ['https://npb.jp/bis/2024/assets/not-saved.css']
    assert css['unloaded_imports'] == ['@import url("https://example.test/not-loaded.css")']
    assert stylesheets == {'../assets/calendar.css': saved_css}
    drift = compare_calendar(html, url, selector='#changed', extractor=module.extract)
    assert not drift['coverage']['complete_for_adopted_games']
    assert len(drift['coverage']['missing_adopted_urls']) == 4


def test_real_saved_stylesheet_relocation_and_stale_references(lab_html_snapshot, tmp_path, record_property):
    """Separate static URL coverage from selector matching; never fetch or compute CSS."""
    import json
    import posixpath
    from urllib.parse import quote

    fixtures = Path(__file__).parent / 'fixtures'
    html_path = fixtures / 'npb_calendar_sample.html'
    css_path = fixtures / 'npb_calendar_sample.css'
    original_html, original_css = html_path.read_bytes(), css_path.read_bytes()
    html = original_html.decode('utf-8')
    css = original_css.decode('utf-8')
    assert html.count('class="calendar"') == 1
    assert css.count('.calendar ') == 2
    origin = 'https://npb.jp/'
    initial_page = 'bis/2024/calendar/index_04.html'
    initial_asset = 'bis/2024/assets/calendar.css'
    moved_page = 'preview/deep/日本語/index.html'
    moved_asset = 'resources/共有 css/renamed.css'
    # Explicit domain cases, not an independent general mutation engine.
    cases = (
        ('baseline', initial_page, initial_asset, False, False, False),
        ('page', moved_page, initial_asset, False, False, False),
        ('asset', initial_page, moved_asset, False, False, False),
        ('class', initial_page, initial_asset, True, False, False),
        ('combined', moved_page, moved_asset, True, False, False),
        ('stale-url', moved_page, moved_asset, True, True, False),
        ('stale-selector', moved_page, moved_asset, True, False, True),
    )
    receipt = []
    baseline = None
    for name, page_name, asset_name, rename, stale_url, stale_selector in cases:
        page_url = origin + quote(page_name)
        asset_url = origin + quote(asset_name)
        href = quote(posixpath.relpath(asset_name, posixpath.dirname(page_name)))
        if stale_url:
            href = '../assets/calendar.css'
        saved_html = html.replace('class="calendar"', 'class="probe-calendar"', 1) if rename else html
        saved_css = css.replace('.calendar ', '.probe-calendar ') if rename and not stale_selector else css
        saved_html = f'<link rel="stylesheet" href="{href}">' + saved_html

        root = tmp_path / name
        for path, content in ((page_name, saved_html), (asset_name, saved_css)):
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding='utf-8')
        assert {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()} == {
            page_name, asset_name}
        stylesheets = {asset_url: (root / asset_name).read_text(encoding='utf-8')}
        source = HtmlSource(extractor=lab_html_snapshot.extract, include_css=True, stylesheets=stylesheets)
        report = source.parse((root / page_name).read_text(encoding='utf-8'), page_url)
        assert not report['unknown'] and not report['counts'], (name, report)
        record, = report['records']
        assert record['raw'] == saved_html and record['url'] == page_url
        derived = record['derived']
        observed = derived['css']
        assert observed['computed_styles'] is False
        assert observed['unloaded_imports'] == ['@import url("https://example.test/not-loaded.css")']
        supplied, = observed['sources']
        assert supplied['kind'] == 'supplied' and supplied['url'] == asset_url
        assert supplied['inspection']['content_sha256'] == sha256(saved_css.encode('utf-8')).hexdigest()
        expected_ref = origin + 'preview/deep/assets/calendar.css' if stale_url else asset_url
        assert derived['stylesheets'] == observed['stylesheet_references'] == [expected_ref]
        assert observed['unloaded_stylesheets'] == ([expected_ref] if stale_url else [])
        matches = observed['selector_matches']
        prefix = '.probe-calendar' if rename and not stale_selector else '.calendar'
        assert [m['selector'] for m in matches] == [prefix + ' a', prefix + ' td > a']
        assert all(m['status'] == ('unmatched' if stale_selector else 'matched') for m in matches)
        assert [m['matched'] for m in matches] == [0 if stale_selector else len(derived['links'])] * 2
        assert len(derived['links']) > 0
        # The actual saved game links are absolute or origin-relative, so their
        # identities and the extracted text remain unchanged in every layout.
        content_observation = (derived['text'], derived['links'])
        if name == 'baseline':
            baseline = content_observation
        else:
            assert content_observation == baseline
        receipt.append({'case': name, 'stylesheet_reference': expected_ref, 'supplied': asset_url,
                        'unloaded_stylesheets': observed['unloaded_stylesheets'],
                        'selector_matches': matches, 'computed_styles': False})
    record_property('saved_stylesheet_relocation', json.dumps(receipt, ensure_ascii=True, sort_keys=True))
    assert html_path.read_bytes() == original_html and css_path.read_bytes() == original_css
