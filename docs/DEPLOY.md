# Deploying the stack (Docker host)

Single compose project for the web-access egress stack.

```bash
cd deploy
docker compose up -d
docker compose ps
curl -s http://127.0.0.1:8910/health
```

## Members

- `webaccess/` — the fetch service (HTTP :8910 + MCP :8911). Build context is the
  repository root; service source is `src/web_access/`.
- `searxng/` — search tier. webnet-only, no published ports. Engine config and
  the `apply-api-engines.sh` installer live here.
- `firecrawl/` — render tier. The file here is the pinned overlay compose
  (image-based, not a vendor checkout); webnet-only, no published ports.
- `bladebro/` — not a compose member. Image source for webaccess's one-shot
  tier: `docker build -t bladebro-mcp:local bladebro/`.
- `rollback/` — previous compose generations. `pre-webnet/` is the full stack
  before the shared-network migration (2026-08-24).

## Invariants

- **webnet** — one shared user-defined bridge. Container DNS gives
  `searxng:8080` / `api:3002` to webaccess; the tiers keep no published ports.
  The only LAN-visible ports are webaccess `:8910`/`:8911`, plus the documented
  loopback binds for the host-local name.
- **Pinned state** — every named volume carries its external name
  (`webaccess_webaccess-state`, `firecrawl_fdb-data`,
  `firecrawl_fdb-cluster-file`) so joining or moving projects never re-keys state.
- **Launch ordering** — `restart: unless-stopped` everywhere, firecrawl's internal
  `depends_on` edges, and webaccess's healthcheck. The fetch tiers are fail-safe
  and degrade until their host ports answer.
- **Out-of-project by design** — litellm `:4000` and loki `:3100` are shared with
  other stacks; webaccess degrades gracefully without either.

## Rebuild webaccess

The only member that builds an image:

```bash
cd deploy
docker compose build webaccess
docker compose up -d webaccess
```

No blobs to manage: Fara is a pinned `microsoft/fara` commit verified against
the 174-file sha256 manifest, and the Docker CLI is the pinned static build.
Both are fetched at build time.

## From a development box

`deploy/deploy.sh` ships a working-tree tarball to the Docker host and rebuilds.
It refuses a dirty tree unless `ALLOW_DIRTY=1`; the deploy lane runs it from a
clean clone.

```bash
deploy/deploy.sh            # sync + build + up + verify
deploy/deploy.sh --no-build # sync only
```

The host-side tree is `~/webstack-repo`; the script extracts there and runs from
`~/webstack-repo/deploy`.

## Secrets

- `deploy/.env` — firecrawl variables and `SEARXNG_SECRET`.
- `deploy/webaccess/.env` — `BROWSE_API_KEY` and optional BrowserBase credentials.
- `deploy/searxng/.env` — `SEARXNG_BRAVE_API_KEY` for the managed engine block.

None are committed. Copy the `.env.example` files and fill them.
