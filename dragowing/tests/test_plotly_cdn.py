"""DRAgoWing Plotly.js CDN adapter (jsDelivr, exact version + SRI sha384)."""
from __future__ import annotations

import base64, hashlib, io, urllib.error
from unittest.mock import patch

import pytest

import dragowing


class Response(io.BytesIO):
    status = 200


@pytest.fixture(autouse=True)
def clear_cache():
    dragowing.reset_plotly_js_cache()
    yield
    dragowing.reset_plotly_js_cache()


def sri(raw: bytes) -> str:
    return 'sha384-' + base64.b64encode(hashlib.sha384(raw).digest()).decode()


@pytest.fixture
def fixture_bytes(monkeypatch):
    raw = b'/* small unit fixture */ window.Plotly={version:"9.9.9"};'
    monkeypatch.setattr(dragowing, 'PLOTLY_JS_SRI', sri(raw))
    return raw


def test_url_pins_the_static_svg_version_with_sri():
    version = dragowing.static_svg().PLOTLY_JS
    assert dragowing.PLOTLY_JS_URL == f'https://cdn.jsdelivr.net/npm/plotly.js-dist-min@{version}/plotly.min.js'
    assert dragowing.PLOTLY_JS_SRI.startswith('sha384-')
    assert len(base64.b64decode(dragowing.PLOTLY_JS_SRI.removeprefix('sha384-'), validate=True)) == 48


def test_bytes_that_do_not_match_the_sri_are_rejected_and_not_cached():
    with patch('urllib.request.urlopen', return_value=Response(b'window.Plotly={version:"9.9.9"};')):
        with pytest.raises(RuntimeError, match='PLOTLY_JS_SRI'):
            dragowing.fetch_plotly_js()
    assert dragowing._PLOTLY_JS_CACHE is None


def test_fetch_and_successful_byte_cache(fixture_bytes):
    with patch('urllib.request.urlopen', return_value=Response(fixture_bytes)) as opener:
        assert dragowing.fetch_plotly_js() == fixture_bytes.decode()
        assert dragowing.fetch_plotly_js() == fixture_bytes.decode()
        opener.assert_called_once()
        assert opener.call_args.args[0].full_url == dragowing.PLOTLY_JS_URL
        assert opener.call_args.kwargs['timeout'] == 60.0
        assert dragowing._PLOTLY_JS_CACHE == fixture_bytes


def test_external_script_with_sri_and_embed_preserves_json(fixture_bytes):
    from dragowing import figure_block, spec_from, standalone
    spec = {'data': [{'type': 'scatter', 'x': [1], 'y': [2]}], 'layout': {'title': {'text': '<exact>'}}}
    body = figure_block(spec, 'g')
    external = standalone('test', body, plotly=True)
    assert dragowing.PLOTLY_JS_URL in external
    assert f'<script src="{dragowing.PLOTLY_JS_URL}" integrity="{dragowing.PLOTLY_JS_SRI}" crossorigin="anonymous">' in external
    with patch('urllib.request.urlopen', return_value=Response(fixture_bytes)):
        embedded = standalone('test', body, plotly=True, embed=True)
    assert fixture_bytes.decode() in embedded
    assert dragowing.PLOTLY_JS_URL not in embedded
    assert spec_from(external, 'g') == spec_from(embedded, 'g') == spec


def test_failed_fetch_does_not_poison_cache(fixture_bytes):
    with patch('urllib.request.urlopen', side_effect=[urllib.error.URLError('offline'), Response(fixture_bytes)]):
        with pytest.raises(RuntimeError, match='request failed'):
            dragowing.fetch_plotly_js()
        assert dragowing._PLOTLY_JS_CACHE is None
        assert dragowing.fetch_plotly_js() == fixture_bytes.decode()


@pytest.mark.parametrize('error', [
    urllib.error.HTTPError(dragowing.PLOTLY_JS_URL, 503, 'Unavailable', None, None),
    urllib.error.URLError('offline'), TimeoutError('timed out'),
])
def test_acquisition_failure_does_not_poison_cache(error, fixture_bytes):
    with patch('urllib.request.urlopen', side_effect=[error, Response(fixture_bytes)]):
        with pytest.raises(RuntimeError, match='request failed|HTTP 503|timed out'):
            dragowing.fetch_plotly_js()
        assert dragowing._PLOTLY_JS_CACHE is None
        assert dragowing.fetch_plotly_js() == fixture_bytes.decode()


def test_oversized_response_is_bounded_and_not_cached():
    class LargeResponse(Response):
        def read(self, size=-1):
            assert size == dragowing.PLOTLY_JS_MAX_BYTES + 1
            return b'x' * size
    with patch('urllib.request.urlopen', return_value=LargeResponse()):
        with pytest.raises(RuntimeError, match='byte limit'):
            dragowing.fetch_plotly_js()
    assert dragowing._PLOTLY_JS_CACHE is None


def test_inline_raw_text_terminator_is_rejected(monkeypatch):
    raw = b'window.Plotly={};/* </script> */'
    monkeypatch.setattr(dragowing, 'PLOTLY_JS_SRI', sri(raw))
    with patch('urllib.request.urlopen', return_value=Response(raw)):
        with pytest.raises(ValueError, match='script end tag'):
            dragowing.fetch_plotly_js()
    assert dragowing._PLOTLY_JS_CACHE is None
