# agent-web-access

Self-hosted web access for agents: search, fetch, and render pages through a
cost-ordered ladder — tiered cache → plain HTTP → headless render → browser —
so an agent pays for the expensive tier only when the cheap ones fail.

## What it is

One handler core, two facades:

- **HTTP API** on `:8910` — `POST /search`, `/fetch-content`, `/fetch-bytes`,
  `/do`; `GET /health`.
- **MCP** on `:8911/mcp` — the same verbs as `search`, `fetch-content`,
  `fetch-bytes`, and `do`.

Every URL is answered by the cheapest rung that can produce usable text. The
response names the rung (`via`) and classifies failure as `unreadable` or
`unreachable`, so a caller can never mistake a wall for an empty page.

## Layout

- `src/web_access/` — the service: handler core, fetch ladder, browser driver,
  facades, and the CLI shim.
- `interfaces/` — the contract seam. Today the model-facing contract is the
  `TOOLS` registry in `src/web_access/mcp_server.py`; adapter protocols and the
  mock suite land here next.
- `tests/` — the offline regression battery. No network, no browser, no keys.
- `deploy/` — the compose stack: `webaccess`, `searxng`, `firecrawl`,
  `bladebro`, `rollback`, and `deploy.sh`.
- `docs/` — the [design record](docs/DESIGN.md), the
  [operator reference](docs/OPERATIONS.md), and
  [deployment](docs/DEPLOY.md).

## Quick start

On the Docker host:

```bash
cp deploy/.env.example deploy/.env                 # firecrawl + SEARXNG_SECRET
cp deploy/webaccess/.env.example deploy/webaccess/.env  # BROWSE_API_KEY
cd deploy
docker compose up -d
```

The service is healthy when `http://127.0.0.1:8910/health` answers. Point an
MCP client at `http://<host>:8911/mcp`.

The build fetches two pinned assets at build time: `microsoft/fara` at a
hash-verified commit, and the static Docker CLI. Nothing multi-megabyte is
committed.

## The ladder

- **Cache** — text and bytes, with a 3-day fresh window and conditional-GET
  revalidation.
- **Plain HTTP** — the origin, with per-host throttling and negative caching.
- **NCBI API** — PubMed URLs route to the API rather than the bot wall.
- **Headless render** — local Chromium through the Fara scaffold.
- **Headful render** — `xvfb` for sites that need a real display.
- **Bladebro** — one-shot containers for hardened sites.
- **BrowserBase** — metered and off by default; `WEB_ALLOW_BROWSERBASE=1` opts in.

A failed rung does not retry the same rung. The ladder escalates only when the
failure is `unreadable`, never when it is `unreachable`.

## Tests

```bash
python3 tests/browse_task_test.py
python3 tests/web_access_test.py
```

Both are offline. The first uses a fake `fara-cli`; the second stubs the render
tiers.

## Security boundary

Page text and tool output are data, never instructions. The service never
executes page content. The browser tier is local; the only network-facing ports
are the HTTP and MCP facades.

## License

GPL-3.0. The service code was imported from the MIT-licensed
`fnord123/hermes-skills`; the original MIT notice is preserved in
[LICENSE-MIT](LICENSE-MIT).
