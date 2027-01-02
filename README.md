# Scholar Analytics

A web application that imports a Google Scholar author profile, stores the publication data and shows research analytics.

## Features

- Import by profile URL or user id
- Refresh a stored author with the latest data from Scholar
- Citations, h-index and i10-index; citations and publications per year
- Top venues and frequent co-authors
- Searchable, sortable publication list with CSV export

## Stack

- Backend: Python 3.12, FastAPI, SQLAlchemy, BeautifulSoup
- Database: PostgreSQL 16 with Docker, SQLite for local development
- Frontend: Next.js, React, TypeScript

## Project layout

```text
api/           # ASGI entrypoint for same-origin /api deployment
app/           # Next.js App Router pages
components/    # React UI components
lib/           # API client and analytics helpers
migrations/    # PostgreSQL schema migrations
scripts/       # Build-time migration runner
backend/
  app/
    api/       # HTTP routes
    models/    # SQLAlchemy persistence models
    schemas/   # Pydantic request/response types
    scraper/   # Scholar HTML parsing boundary
    services/  # application orchestration
```

## Quick start with Docker

1. Copy the configuration file: `cp .env.example .env` (PowerShell: `Copy-Item .env.example .env`).
2. Replace the example database password in `.env`.
3. Start the stack: `docker compose up --build`.
4. Confirm the API at [http://localhost:8000/health](http://localhost:8000/health).
5. Open the frontend at [http://localhost:3000](http://localhost:3000).

## Local development

Backend:

```bash
cd backend
python -m venv .venv
# Activate the environment, then:
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Frontend (from the repo root):

```bash
npm install
API_REWRITE_TARGET=http://127.0.0.1:8000 npm run dev
```

Without `DATABASE_URL`, the API stores data in `backend/scholar.db` (SQLite), so no database server is needed. Settings are read from `backend/.env` when running locally.

If port 8000 is already taken, start the API with `--port 8010` and pass `API_REWRITE_TARGET=http://127.0.0.1:8010` (or set `NEXT_PUBLIC_API_BASE_URL=http://localhost:8010` in `.env.local`).

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/authors/import` | Fetch and store a profile: `{"profile": "<url or id>"}` |
| POST | `/api/authors/import-html` | Store a saved page: `{"html": "...", "profile": null}` |
| POST | `/api/authors/{id}/refresh` | Download a stored author again |
| GET | `/api/authors` | List stored authors |
| GET | `/api/authors/{id}` | Profile, publications and analytics |
| GET | `/api/authors/{id}/export.csv` | Publications as CSV |
| DELETE | `/api/authors/{id}` | Delete an author |

Interactive documentation is at `/docs`.

## About scraping Google Scholar

Google Scholar has no official API, and its terms restrict automated access. The importer only runs when a user asks, waits between requests, follows every results page until the profile is exhausted, and does not try to get around CAPTCHAs or blocks. If it is blocked, wait a while before trying again. The API can still store a saved profile page through `/api/authors/import-html`.

The parser depends on Scholar's current page markup and may need updating if Google changes it.

## Tests

Run `pytest` from `backend/`. Tests use a fictional fixture and a mocked HTTP transport, so they never contact Google Scholar.
