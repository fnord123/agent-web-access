"""Single source of truth for the external-wire scenario matrix.

Every vendor must cover: success, empty payload, malformed payload, 4xx, 5xx, timeout, and
transport failure. HTTP vendors express 4xx/5xx as status codes; process vendors (bladebro,
fara) express them as exit codes plus vendor-shaped stderr, because that is how their
failures reach the caller.

The fakes in tests/harness/vendor_fakes.py and the executable shims in tests/harness/bin/
read this catalog, so a new scenario is added in exactly one place.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent

REQUIRED_SCENARIOS = (
    "success",
    "empty",
    "malformed",
    "http_4xx",
    "http_5xx",
    "timeout",
    "transport_failure",
)


@dataclass(frozen=True)
class HttpScenario:
    status: int = 200
    fixture: str = ""
    content_type: str = "application/json"
    headers: dict[str, str] = field(default_factory=dict)
    delay: float = 0.0
    abrupt: bool = False
    refused: bool = False


@dataclass(frozen=True)
class ProcessScenario:
    exit_code: int = 0
    stdout: str = ""
    stderr: str = ""
    hang: float = 0.0
    # fara-cli only: materialize the rung's output tree (data_point/solver trace/markdown).
    writes: bool = False
    data_point: str = ""
    events: str = ""
    markdown: str = ""
    landed_url: str = ""


HTTP_SCENARIOS: dict[str, dict[str, HttpScenario]] = {
    "searxng": {
        "success": HttpScenario(200, "searxng/success.json"),
        "empty": HttpScenario(200, "searxng/empty.json"),
        "malformed": HttpScenario(200, "searxng/malformed.json.txt"),
        "http_4xx": HttpScenario(
            429,
            "searxng/rate_limited.json",
            headers={"Retry-After": "120"},
        ),
        "http_5xx": HttpScenario(502, "searxng/upstream_error.html", "text/html; charset=utf-8"),
        "timeout": HttpScenario(200, "searxng/success.json", delay=5.0),
        "transport_failure": HttpScenario(refused=True),
    },
    "firecrawl": {
        "success": HttpScenario(
            200,
            "firecrawl/success.json",
            headers={"X-Firecrawl-Version": "1.0.0"},
        ),
        "empty": HttpScenario(200, "firecrawl/empty.json"),
        "blocked": HttpScenario(200, "firecrawl/blocked.json"),
        "malformed": HttpScenario(200, "firecrawl/malformed.json.txt"),
        "http_4xx": HttpScenario(400, "firecrawl/bad_request.json"),
        "http_5xx": HttpScenario(502, "firecrawl/upstream_error.json"),
        "timeout": HttpScenario(200, "firecrawl/success.json", delay=5.0),
        "transport_failure": HttpScenario(refused=True),
    },
}

PROCESS_SCENARIOS: dict[str, dict[str, ProcessScenario]] = {
    "bladebro": {
        "success": ProcessScenario(stdout="bladebro/success.txt"),
        "empty": ProcessScenario(stdout="bladebro/empty.txt"),
        "malformed": ProcessScenario(stdout="bladebro/malformed.txt"),
        "http_4xx": ProcessScenario(4, stderr="bladebro/forbidden.txt"),
        "http_5xx": ProcessScenario(5, stderr="bladebro/bad_gateway.txt"),
        "timeout": ProcessScenario(hang=5.0),
        "transport_failure": ProcessScenario(255, stderr="bladebro/transport.txt"),
    },
    "fara": {
        "success": ProcessScenario(
            stdout="fara-agent/stdout_complete.txt",
            writes=True,
            data_point="fara-agent/data_point_complete.json",
            events="fara-agent/events.jsonl",
            markdown="fara-agent/page.md",
            landed_url="https://example.com/product",
        ),
        "waiting": ProcessScenario(stdout="fara-agent/stdout_waiting.txt"),
        "empty": ProcessScenario(),
        "malformed": ProcessScenario(
            stdout="fara-agent/stdout_complete.txt",
            writes=True,
            data_point="fara-agent/data_point_malformed.json.txt",
        ),
        "http_4xx": ProcessScenario(4, stderr="fara-agent/forbidden.txt"),
        "http_5xx": ProcessScenario(5, stderr="fara-agent/bad_gateway.txt"),
        "timeout": ProcessScenario(hang=5.0),
        "transport_failure": ProcessScenario(127, stderr="fara-agent/transport.txt"),
        "no_markdown": ProcessScenario(stdout="fara-agent/stdout_complete.txt"),
    },
}


def fixture_path(name: str) -> Path:
    if not name:
        return HERE / "_none_"
    return HERE / name


def fixture_bytes(name: str) -> bytes:
    return fixture_path(name).read_bytes()


def fixture_text(name: str) -> str:
    return fixture_path(name).read_text(encoding="utf-8")
