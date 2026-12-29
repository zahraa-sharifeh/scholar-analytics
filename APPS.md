# Publish on Grok Build Apps

This project deploys as a single Grok Build App on **apps.grok.bot** with Next.js on the public URL, FastAPI serving `/api/*` and `/health` on the same origin, and managed PostgreSQL.

## Platform config in this repo

| File | Purpose |
| --- | --- |
| `cursor-app.json` | Requests managed PostgreSQL (`DATABASE_URL` injected at build and runtime) |
| `migrations/001_schema.sql` | PostgreSQL schema applied during build |
| `scripts/migrate.mjs` | Runs pending `migrations/*.sql` after `next build` when `DATABASE_URL` is set |
| `api/index.py` | Python ASGI entrypoint exposing `backend/app/main.py` (`FastAPI`) |
| `requirements.txt` | Python dependencies for the `/api` runtime |
| `vercel.json` | Routes `/api/*` and `/health` to `api/index.py` on the same origin |
| `next.config.ts` | Optional `API_REWRITE_TARGET` rewrites for local dev and Docker |
| `docker-compose.yml` | Local full stack (Postgres + API + UI) |

## Publishing

1. Confirm the publish proposal in Grok Build and choose your URL slug (for example `scholar-analytics`).
2. Set visibility to **Public** when confirming (or later in the app's Publish Settings).
3. No manual `DATABASE_URL` or `API_REWRITE_TARGET` secrets are needed on Grok Build Apps: managed PostgreSQL injects `DATABASE_URL`, and `vercel.json` serves `/api/*` on the same origin.

## App Secrets

- `ADMIN_PASSWORD` — owner password used to unlock importing, refreshing, and deleting authors in the shared PostgreSQL library (dashboards, search, and CSV export stay public). Set any password you choose in Apps > App Secrets.
- `SERPAPI_API_KEY` — optional SerpApi key for reliable cloud-side Google Scholar Author API lookups when Google Scholar blocks datacenter IPs (falls back to direct Scholar fetch + saved-HTML upload when unset).

## Optional runtime settings

- `SCHOLAR_REQUEST_DELAY` / `SCHOLAR_MAX_PAGES` — optional throttling for live Scholar imports
- `API_REWRITE_TARGET` — only needed for local dev (`next dev` proxying to `uvicorn`) or standalone Docker builds
