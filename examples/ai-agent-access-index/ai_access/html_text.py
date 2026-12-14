"""Visible-text and metadata extraction from raw HTML with the standard library."""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser

_SKIP = {"script", "style", "noscript", "template", "svg", "head"}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth_skip = 0
        self.parts: list[str] = []
        self.title = ""
        self._in_title = False
        self.jsonld: list[str] = []
        self._in_jsonld = False
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self._in_jsonld = True
            self._buf = []
        if tag in _SKIP:
            self.depth_skip += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "script" and self._in_jsonld:
            self.jsonld.append("".join(self._buf))
            self._in_jsonld = False
        if tag in _SKIP and self.depth_skip:
            self.depth_skip -= 1

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_jsonld:
            self._buf.append(data)
        if not self.depth_skip:
            self.parts.append(data)


def _types(obj, out: set):
    if isinstance(obj, dict):
        t = obj.get("@type")
        if isinstance(t, str):
            out.add(t)
        elif isinstance(t, list):
            out.update(x for x in t if isinstance(x, str))
        for v in obj.values():
            _types(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _types(v, out)


def extract(html: str) -> dict:
    p = _Text()
    try:
        p.feed(html or "")
    except Exception:
        pass
    text = re.sub(r"\s+", " ", " ".join(p.parts)).strip()
    words = len(re.findall(r"\w{2,}", text))
    types: set = set()
    for block in p.jsonld:
        try:
            _types(json.loads(block), types)
        except Exception:
            continue
    low = (html or "")[:2_000_000]
    return {
        "title": re.sub(r"\s+", " ", p.title).strip()[:200],
        "words": words,
        "jsonld_types": sorted(types),
        "has_og": bool(re.search(r'<meta[^>]+property=["\']og:', low, re.I)),
        "hydration_data": bool(re.search(r"__NEXT_DATA__|__NUXT__|window\.__INITIAL_STATE__|__APOLLO_STATE__|__PRELOADED_STATE__", low)),
    }
