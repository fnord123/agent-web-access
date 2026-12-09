# webaccess — deployment

One service, two facades: HTTP API `:8910`, MCP `:8911`.

The build context is the repository root; the Dockerfile is
`deploy/webaccess/Dockerfile`. Service source is `src/web_access/`.

```bash
cd deploy
docker compose build webaccess
docker compose up -d webaccess
```

## What lives here

- `Dockerfile` — the image build. Fara and the Docker CLI are fetched at pinned,
  hash-verified coordinates at build time; nothing large is committed.
- `docker-compose.yml` — the service definition, including the webnet
  environment block (`SEARXNG_URL=http://searxng:8080`,
  `FIRECRAWL_API_URL=http://api:3002`).
- `fara-manifest.sha256` — the 174-file manifest for the pinned Fara commit.
- `assets/fara-local-patches.diff` — the load-bearing Fara patches applied
  during the build.
- `.env.example` — the runtime secret shape; copy to `.env`, never commit.

State: one named volume pinned to `webaccess_webaccess-state` (cache, gates,
learned policy, logs). Never re-key it when moving directories.

## Build from zero

1. Clone the repo.
2. `cp deploy/webaccess/.env.example deploy/webaccess/.env`; fill
   `BROWSE_API_KEY`.
3. `cd deploy && docker compose build webaccess`.
4. `docker compose up -d`.
5. `curl -s http://127.0.0.1:8910/health`.
