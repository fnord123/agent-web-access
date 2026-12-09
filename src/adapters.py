#!/usr/bin/env python3
"""adapters.py — the production implementations of the vendor protocols.

Each adapter is a thin, lazy pass-through: it looks the target function up on
the module at CALL time, so an existing patch of that module global still takes
effect, and swapping in a fake through factory.py needs no change at any call
site.

Two import contexts exist, and every module in the tree handles both the same
way: package-relative when imported as ``web_access.adapters``, bare-name when
the modules are laid flat in the image (``/opt/webaccess``), where ``__package__``
is empty.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import TYPE_CHECKING

if TYPE_CHECKING:                       # type-only: the image ships no interfaces package
    from interfaces.protocols import Document

if __package__:
    from web_access import handlers, rxfetch
else:                                        # flat copy in the image
    import handlers
    import rxfetch


class SearxngSearch:
    """SearchBackend: one query against the self-hosted SearXNG.

    The engine is a website too, so the request walks the same per-host gate as
    every fetch: a burst of queries is exactly the shape of traffic that gets a
    client suspended.
    """

    def search(self, query: str, selector, timeout: float) -> dict:
        params = dict({"q": query, "format": "json"}, **selector)
        url = "%s/search?%s" % (handlers.SEARXNG_URL, urllib.parse.urlencode(params))
        req = urllib.request.Request(url, headers={"User-Agent": rxfetch.UA})
        with rxfetch.host_gate(rxfetch._host_of(handlers.SEARXNG_URL)):
            with urllib.request.urlopen(req, timeout=timeout) as fh:
                return json.loads(fh.read().decode("utf-8", "replace"))


class FirecrawlExtract:
    """ExtractBackend: Firecrawl's JS render, returned as markdown."""

    def extract(self, url: str, timeout: float) -> Document:
        return rxfetch._firecrawl_attempt(url, timeout)


class LocalBrowserRender:
    """RenderBackend: the local browser, for text and for wire bytes."""

    def render_text(self, url: str, timeout: float) -> Document:
        return rxfetch._browser_attempt(url, timeout)

    def render_bytes(self, url: str, timeout: float) -> tuple[Document, bool]:
        return rxfetch._render_bytes_attempt(url, timeout)


class BladebroRender:
    """BladebroBackend: the one-shot stealth container."""

    def render(self, url: str, timeout: float) -> Document:
        return rxfetch._bladebro_attempt(url, timeout)
