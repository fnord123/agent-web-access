# Test tree

This directory is the test lab. It is hermetic by design: the default lane has no network, no
browser, no vendor credentials, no real Docker container, and no external client package.

## Layout

- `run.sh` — the default entrypoint. Preflight, the regression battery, then the harness
  self-tests. `--contract` adds the opt-in browser-wrapper suite. `COVERAGE=1` wraps the
  regression battery in coverage.
- `check_install.py` — preflight: the suite must import the installed `web_access` package,
  never `src/web_access` from a bare checkout.
- `qa_gate.py` — the approval gate used by the QA workflow.
- `regression/web_access_test.py` — the 215-assertion behavioral baseline. Plain
  `chk(...)` assertions, not unittest; run directly so its output stays the same.
- `browse_task_test.py` — opt-in contract suite for the browser wrapper (`--contract`).
- `harness/` — test equipment, not tests of a specific adapter:
  - `origin.py` — a real HTTP origin bound to `127.0.0.1:0` (`http.server`), with route
    registration, request recording, delays, abrupt closes, and a `refused_url()` helper.
  - `netguard.py` — an audit hook installed by importing `tests.harness`. It refuses any
    outbound socket connect or name resolution that is not loopback. A test cannot forget to
    be offline.
  - `vendor_fakes.py` — `HttpFake` (SearXNG, Firecrawl) and `ProcessFake` (bladebro, Fara).
  - `bin/bladebro`, `bin/fara-cli` — executable shims replaying vendor CLI stdout/stderr/exit
    codes and the Fara output tree. They ignore real argv except `--output_folder`.
  - `test_origin.py`, `test_vendor_fixtures.py`, `test_vendor_fakes.py`, `test_netguard.py` —
    self-tests proving the equipment works and fails for the right reasons.
- `fixtures/` — vendor-shaped payloads plus `catalog.py`, the single source of truth mapping
  each vendor scenario to a status/exit code and fixture file.
- `mocks/` — RESERVED for Phase B adapter fakes that implement `interfaces/` protocols. Do not
  add adapter-shaped fakes here before `interfaces/` lands.

## Scenario matrix

Every vendor covers `success`, `empty`, `malformed`, `http_4xx`, `http_5xx`, `timeout`, and
`transport_failure`. HTTP vendors use status codes; process vendors use exit codes plus
vendor-shaped stderr. Firecrawl and SearXNG also carry a realistic `blocked`/interstitial
payload. Fara adds `waiting` and `no_markdown` because its agent can ask a question or finish
without dumping a document.

Deliberately malformed JSON lives in `*.json.txt` files so editors and serializers do not
"fix" it and so the repository's own JSON validation does not reject a fixture that must be
invalid. The Fara fixture directory is named `fara-agent/`, not `fara/`, because the root
`.gitignore` reserves `fara/` for a build-time asset and would silently drop the fixtures.

## Rules for adding a scenario

1. Add the fixture file under `fixtures/<vendor>/`.
2. Add or update the entry in `fixtures/catalog.py` — never hard-code a filename in a test.
3. Assert the behavior at the wire level (HTTP status/body, CLI stdout/exit code), not against
   an adapter method that does not exist yet.
4. Run `bash tests/run.sh` and `PYTHON=... bash tests/run.sh` on a clean writable checkout.

## Why this equipment is real

The netguard blocks external sockets; the origin is real HTTP; the process fakes are real
subprocesses with real exit codes. These tests are slower than pure-logic assertions by
design, and they fail when the transport fails, not only when an assertion fails.
