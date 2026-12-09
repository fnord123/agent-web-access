"""Vendor-shaped local fakes: HTTP endpoints for SearXNG/Firecrawl, process shims for
bladebro/Fara.

Phase A boundary: these speak the vendors' EXTERNAL protocols (HTTP status/body, CLI argv,
stdout JSON, exit code). They do not implement, import, or assume any web_access adapter
interface. Phase B wires them through interfaces/ once Marcus publishes it.

    with HttpFake("searxng", "success") as fake:
        body = urllib.request.urlopen(fake.url("/search?q=x&format=json")).read()

    shim = ProcessFake("bladebro", "transport_failure")
    proc = shim.run(["see", "content", "https://example.com/a", "--no-daemon", "--json"])
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from tests.fixtures import catalog
from tests.harness.origin import Origin, Request, refused_url

BIN = Path(__file__).resolve().parent / "bin"

# The argv the real code passes to each executable. The shims ignore every argument except
# --output_folder (fara) and print/emit the selected fixture.
BLADEBRO_ARGV = ["see", "content", "{url}", "--no-daemon", "--json"]
FARA_ARGV = [
    "--task",
    "Make THIS page's main content visible, then stop.",
    "--start_page",
    "{url}",
    "--output_folder",
    "{output_folder}",
    "--base_url",
    "http://127.0.0.1:1/v1",
    "--api_key",
    "none",
    "--model",
    "fake-model",
    "--max_rounds",
    "2",
]


class HttpFake:
    """A loopback HTTP endpoint replaying one vendor scenario."""

    def __init__(self, vendor: str, scenario: str = "success") -> None:
        if vendor not in catalog.HTTP_SCENARIOS:
            raise KeyError("unknown HTTP vendor %r" % (vendor,))
        try:
            self.spec = catalog.HTTP_SCENARIOS[vendor][scenario]
        except KeyError:
            raise KeyError("unknown scenario %r for %s" % (scenario, vendor)) from None
        self.vendor = vendor
        self.scenario = scenario
        self._origin: Origin | None = None
        self._refused: str | None = None
        if self.spec.refused:
            self._refused = refused_url()
        else:
            self._origin = Origin()
            self._install()

    def _install(self) -> None:
        assert self._origin is not None
        body = catalog.fixture_bytes(self.spec.fixture)
        if self.vendor == "searxng":
            self._origin.respond("GET", "/search", status=self.spec.status, body=body,
                                 content_type=self.spec.content_type,
                                 headers=dict(self.spec.headers), delay=self.spec.delay,
                                 abrupt=self.spec.abrupt)
        elif self.vendor == "firecrawl":
            self._origin.respond("POST", "/v1/scrape", status=self.spec.status, body=body,
                                 content_type=self.spec.content_type,
                                 headers=dict(self.spec.headers), delay=self.spec.delay,
                                 abrupt=self.spec.abrupt)
            # Protocol shape: scrape is POST-only. A GET is answered 405, not routed to scrape.
            self._origin.respond("GET", "/v1/scrape", status=405,
                                 body=b'{"error": "Method Not Allowed"}',
                                 content_type="application/json")
        else:  # pragma: no cover - catalog has only HTTP vendors above
            raise AssertionError("no HTTP route defined for %r" % (self.vendor,))

    def __enter__(self) -> "HttpFake":
        if self._origin is not None:
            self._origin.start()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        if self._origin is not None:
            self._origin.close()

    def url(self, path: str = "/") -> str:
        if self._origin is not None:
            return self._origin.url(path)
        assert self._refused is not None
        return self._refused + ("" if path == "/" else path)

    @property
    def requests(self) -> tuple[Request, ...]:
        if self._origin is None:
            return ()
        return self._origin.requests

    def wait_requests(self, count: int, timeout: float = 5.0) -> bool:
        if self._origin is None:
            return False
        return self._origin.wait_requests(count, timeout)


class ProcessFake:
    """An executable shim replaying one process-vendor scenario."""

    def __init__(self, vendor: str, scenario: str = "success") -> None:
        if vendor not in catalog.PROCESS_SCENARIOS:
            raise KeyError("unknown process vendor %r" % (vendor,))
        try:
            self.spec = catalog.PROCESS_SCENARIOS[vendor][scenario]
        except KeyError:
            raise KeyError("unknown scenario %r for %s" % (scenario, vendor)) from None
        self.vendor = vendor
        self.scenario = scenario
        name = "bladebro" if vendor == "bladebro" else "fara-cli"
        self.executable = BIN / name
        if not self.executable.exists():
            raise FileNotFoundError(self.executable)

    @property
    def env(self) -> dict[str, str]:
        key = "BLADE_BRO_FIXTURE" if self.vendor == "bladebro" else "FARA_FIXTURE"
        return {key: self.scenario}

    def run(self, argv: list[str], timeout: float = 10.0,
            extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env.update(self.env)
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            [sys.executable, str(self.executable), *argv],
            capture_output=True, text=True, timeout=timeout, env=env,
        )
