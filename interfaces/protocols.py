"""The vendor protocols the service's handler core and fetch ladder talk through.

Each protocol is the *whole* contract for one external surface: what the
service may ask of it, and what shape the answer arrives in. Nothing here
imports the service — a fake that satisfies these protocols is a valid
backend, and the production adapters satisfy them by wrapping the code that
already does the work.

The four surfaces are the mocked vendors named in the design:

    SearchBackend    SearXNG (self-hosted search)
    ExtractBackend   Firecrawl (self-hosted JS render -> markdown)
    RenderBackend    the local browser render (text and network-layer bytes)
    BladebroBackend  bladebro's one-shot stealth container

The browser *agent* used by `do` is deliberately absent: it is a subprocess
whose contract is its own argv and one JSON object on stdout, and a protocol
nobody implements is not a contract.
"""

from typing import Any, Mapping, Protocol, runtime_checkable


@runtime_checkable
class Document(Protocol):
    """What a text fetch produced, and — when it failed — which failure it was.

    `outcome` is exactly one of "ok", "unreadable" (the server answered and
    withheld the document) or "unreachable" (no usable response at all).
    `ok` is the "ok" test in boolean form, because every call site asks it.
    """

    text: str
    outcome: str
    detail: str
    meta: dict[str, Any]
    attempts: list[dict[str, Any]]
    age_hours: float | None
    data: bytes | None

    @property
    def ok(self) -> bool:
        """True when usable text (or bytes) was obtained."""
        ...


@runtime_checkable
class SearchBackend(Protocol):
    """A search engine answering with its own result pages."""

    def search(self, query: str, selector: Mapping[str, str],
               timeout: float) -> Mapping[str, Any]:
        """Run one query and return the backend's parsed response body.

        Args:
          query: The query string, in the caller's words.
          selector: Engine or category narrowing, passed through verbatim.
          timeout: Seconds to wait for the backend.

        Returns:
          The parsed JSON body of the backend's answer.
        """
        ...


@runtime_checkable
class ExtractBackend(Protocol):
    """A renderer that returns a page as extracted text."""

    def extract(self, url: str, timeout: float) -> Document:
        """Extract one URL's document text, or an honest failure.

        Args:
          url: The page to extract.
          timeout: Seconds to wait; implementations may raise their own floor.

        Returns:
          A Document whose `outcome` says whether text was obtained.
        """
        ...


@runtime_checkable
class RenderBackend(Protocol):
    """The local browser: rendered text, and rendered network-layer bytes."""

    def render_text(self, url: str, timeout: float) -> Document:
        """Render a page in a local browser and return its text."""
        ...

    def render_bytes(self, url: str, timeout: float) -> tuple[Document, bool]:
        """Render a page and capture its main-document wire bytes.

        Returns:
          (result, retryable): the bytes ride `result.data`; `retryable` is the
          render tier's own verdict on whether asking again could help.
        """
        ...


@runtime_checkable
class BladebroBackend(Protocol):
    """The bladebro one-shot container: a stealth render of last resort."""

    def render(self, url: str, timeout: float) -> Document:
        """Render a hardened page through bladebro, or an honest failure."""
        ...


__all__ = [
    "BladebroBackend",
    "Document",
    "ExtractBackend",
    "RenderBackend",
    "SearchBackend",
]
