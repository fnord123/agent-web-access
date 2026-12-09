#!/usr/bin/env python3
"""factory.py — the injection seam for the service's vendor backends.

Nothing in the handler core or the fetch ladder names a vendor directly: both
ask this module for the current ``Backends`` set. Production gets adapters over
the code that already does the work; tests inject a fake set and exercise the
real handler and ladder code with no monkeypatching.

The defaults are built on FIRST USE, not at import. The adapters import the
fetcher, the fetcher imports this module, so constructing the default set at
import time would close that cycle.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:                       # type-only: the image ships no interfaces package
    from interfaces.protocols import (
        BladebroBackend,
        ExtractBackend,
        RenderBackend,
        SearchBackend,
    )


@dataclass(frozen=True)
class Backends:
    """The four vendor seams, as one swappable unit."""

    search: SearchBackend
    extract: ExtractBackend
    render: RenderBackend
    bladebro: BladebroBackend


# The one process-wide choice. It is written once by get_backends() and only
# ever replaced by an explicit set_backends()/reset_backends() call.
_CURRENT: Backends | None = None


def default_backends() -> Backends:
    """The production set: adapters over the service's own code."""
    if __package__:
        from web_access import adapters
    else:                                       # flat copy in the image
        import adapters

    return Backends(
        search=adapters.SearxngSearch(),
        extract=adapters.FirecrawlExtract(),
        render=adapters.LocalBrowserRender(),
        bladebro=adapters.BladebroRender(),
    )


def get_backends() -> Backends:
    """The active set; the production defaults are built once, on first call."""
    global _CURRENT
    if _CURRENT is None:
        _CURRENT = default_backends()
    return _CURRENT


def set_backends(backends: Backends) -> None:
    """Install a set: the fake lane's entry point, and nothing else's."""
    global _CURRENT
    _CURRENT = backends


def reset_backends() -> None:
    """Drop the active set, so the next get rebuilds the production defaults."""
    global _CURRENT
    _CURRENT = None
