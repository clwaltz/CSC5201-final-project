# Book Tracker and Recommendation Platform

CSC 5201 final project. A reading tracker with personal analytics and personalized recommendations, built as a set of containerized services behind one API gateway.

This repository is a Phase 0 skeleton. Each service answers `GET /health`. Catalog search, accounts, the library, recommendations, and the Streamlit screens are not built yet.

## Description

Users will search for books, keep a personal library, track reading progress, rate and review books, set reading goals, and view statistics about their history. Recommendations will come from a separate machine learning service. Book records come from Open Library and are cached in PostgreSQL.

The Streamlit client talks only to the gateway. The gateway routes to the auth, catalog, library, and recommendation services, checks access, and records per-endpoint usage.

## Installation

[uv](https://docs.astral.sh/uv/) installs and runs Python. A system Python is not required. Each service is its own project, pinned to 3.12 in `.python-version`. `uv sync` downloads that interpreter into the service's `.venv`. Docker runs the full stack.

```powershell
copy .env.example .env
docker compose --project-directory . -f deploy/docker-compose.yml up --build
```

| Service | Host URL |
| --- | --- |
| Gateway | http://localhost:8000 |
| Auth | http://localhost:8001 |
| Catalog | http://localhost:8002 |
| Library | http://localhost:8003 |
| Recommendations | http://localhost:8004 |
| Client | http://localhost:8501 |
| Postgres | localhost:5432 |

Check a service:

```powershell
curl http://localhost:8000/health
```

Run one service on the host instead of in Docker. `uv sync` creates `.venv` and installs Python 3.12 into it:

```powershell
cd gateway
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

Use the matching port from the table for the other services. From `client/`, run `uv sync` once, then `uv run streamlit run app.py`.

## API

Public gateway paths. Protected routes are not implemented yet.

| Method | Path | Notes |
| --- | --- | --- |
| `GET` | `/health` | Each service. Returns `{"status": "ok", "service": "<name>"}`. |

Errors use FastAPI's default JSON body, `{"detail": "..."}`.

Planned routes (search, auth, library, recommendations, admin usage) are listed in `documents/PROJECT_ROADMAP.md`.

## Use cases

No product use case runs on this skeleton yet. The first one is book search through the gateway, then the same book served from Postgres on the second request.

## Layout

```text
gateway/                      public API entry
services/auth/                accounts and JWT
services/catalog/             Open Library search and book cache
services/library/             shelves, progress, ratings, goals, reading stats
services/recommendations/     suggestion model
client/                       Streamlit app
deploy/docker-compose.yml     Postgres and every service
tests/                        service tests
loadtest/                     latency-under-load script
```

Each service has its own `pyproject.toml` and `Dockerfile`. The compose file in `deploy/` builds those Dockerfiles. Local secrets stay in `.env`, which is not committed. Copy `.env.example` to start.
