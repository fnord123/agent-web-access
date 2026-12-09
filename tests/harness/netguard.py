"""Fail-closed network guard for the default test lane.

The lane is hermetic: no DNS, no external socket, no vendor endpoint. This module installs a
CPython audit hook that REFUSES any outbound connection or name resolution that is not
loopback. It is deliberately installed by importing tests.harness, so a test author cannot
silently reach the network by forgetting to opt out.

Audit hooks cannot be removed; that is the point. A future opt-in lane that legitimately
needs the network runs in a separate process that does not import tests.harness.
"""

from __future__ import annotations

import socket
import sys

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", ""})
_INSTALLED = False


def is_loopback(host: object) -> bool:
    """True only for the loopback identities this suite may use."""
    if host is None:
        return True
    if isinstance(host, bytes):
        host = host.decode("ascii", "replace")
    return str(host) in LOOPBACK_HOSTS


def _blocked(host: object) -> RuntimeError:
    return RuntimeError(
        "hermetic test lane: outbound network to %r is blocked by tests/harness/netguard.py; "
        "use tests.harness.origin for a real loopback server" % (host,)
    )


def _hook(event: str, args: tuple) -> None:
    if event == "socket.getaddrinfo":
        host = args[0]
        if not is_loopback(host):
            raise _blocked(host)
    elif event == "socket.gethostbyname":
        host = args[0]
        if not is_loopback(host):
            raise _blocked(host)
    elif event == "socket.connect":
        sock, address = args[0], args[1]
        if sock.family not in (socket.AF_INET, socket.AF_INET6):
            return  # AF_UNIX and friends are local by construction
        host = address[0] if isinstance(address, tuple) else address
        if not is_loopback(host):
            raise _blocked(host)


def install() -> None:
    """Install the guard once per process. Idempotent."""
    global _INSTALLED
    if _INSTALLED:
        return
    sys.addaudithook(_hook)
    _INSTALLED = True


def installed() -> bool:
    return _INSTALLED
