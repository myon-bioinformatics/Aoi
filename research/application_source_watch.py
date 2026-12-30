"""Deterministic, public-source revision comparison; no taxpayer input.

The monitor fetches official source bytes outside this module. Preserve text,
links and image labels inside the known source content region, ignore script /
style and harmless whitespace; fail closed on missing regions or decoding.
"""
from hashlib import sha256
from html.parser import HTMLParser
import json

_VOID = frozenset('area base br col embed hr img input link meta param source track wbr'.split())


class _Content(HTMLParser):
    def __init__(self, region):
        super().__init__(convert_charrefs=True)
        self.region, self.started, self.stack, self.tokens = region, False, [], []
        self.closed = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if not self.started:
            if a.get('id') == self.region:
                self.started = True; self.stack = [tag]
            return
        if self.closed: return
        if not any(t in ('script','style') for t in self.stack):
            if tag == 'a' and a.get('href'): self.tokens.append(['link', a['href']])
            if tag == 'img' and a.get('alt'): self.tokens.append(['image', a['alt']])
        if tag not in _VOID: self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID: self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if not self.started or self.closed or tag in _VOID: return
        if tag in self.stack:
            while self.stack:
                if self.stack.pop() == tag: break
        if not self.stack: self.closed = True

    def handle_data(self, data):
        if self.started and not self.closed and not any(t in ('script','style') for t in self.stack):
            value = ' '.join(data.split())
            if value: self.tokens.append(['text', value])


def fingerprint(html, region):
    if not isinstance(html, bytes) or not isinstance(region,str) or not region or len(html) > 8*1024*1024:
        raise ValueError('invalid official content')
    parser = _Content(region); parser.feed(html.decode('utf-8-sig')); parser.close()
    if not parser.started or not parser.closed or not any(t[0]=='text' for t in parser.tokens):
        raise ValueError('official content region missing or incomplete')
    return sha256(json.dumps(parser.tokens,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def compare_sources(rule, contents):
    """Return only source IDs and observed digests; missing is not unchanged."""
    results=[]
    for source in rule['sources']:
        try:
            digest = fingerprint(contents.get(source['id']),source['region'])
        except (ValueError,UnicodeError,TypeError):
            results.append({'id':source['id'],'status':'unavailable','sha256':None}); continue
        results.append({'id':source['id'],'status':'unchanged' if digest==source['sha256'] else 'changed','sha256':digest})
    return {'status':'unchanged' if all(r['status']=='unchanged' for r in results) else 'needs-review','sources':results}
