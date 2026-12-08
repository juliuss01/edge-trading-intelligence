# EDGE — Trading Intelligence Platform

EDGE is an AI-powered trading research, strategy evaluation, and performance analytics platform.

## Primary Focus

Stock indices:
- US500
- USTEC
- US30

Secondary Markets:
- Forex
- Gold

## Core Capabilities

- Historical market data acquisition and validation
- Market research and economic event analysis
- Rule-based strategy development and backtesting
- Risk and trading performance analytics
- AI-assisted research and independent evaluation
- Evidence-based reporting

## Technology Stack

- Python
- FastAPI
- Next.js
- TypeScript
- PostgreSQL
- Nebius Token Factory
- Claude API
- Tavily
- MetaTrader 5

## Important

EDGE is initially a research and decision-support platform. Automated live trade execution is outside the initial project scope.

Python does every calculation. AI (added in later phases) only interprets results
that Python has already computed.

## Project Status

> **Status:** Phase 1 (foundation). There is a FastAPI backend with a health endpoint,
> a PostgreSQL database, and a Next.js status page. No market data, analytics or AI yet.
> See [`docs/implementation-plan.md`](docs/implementation-plan.md).

## Repository layout

```text
backend/            Python API (FastAPI), managed with uv
  src/edge/         Application code (api/, core/, database/)
  migrations/       Alembic database migrations
  tests/            pytest tests
frontend/           Next.js + TypeScript + Tailwind dashboard
docs/               Architecture, plan, data sources, testing strategy, decisions
docker-compose.yml  PostgreSQL for local development
.env.example        Template for your local .env (copy it; never commit .env)
```

## Prerequisites (Windows)

| Tool | Why | Check in PowerShell |
|---|---|---|
| Git | Version control | `git --version` |
| uv | Installs Python and the backend's packages | `uv --version` |
| Node.js 22 LTS | Runs the frontend | `node --version` |
| Docker Desktop (with WSL2) | Runs PostgreSQL | `docker --version` |

Install uv (official installer, run in PowerShell):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Close and reopen PowerShell afterwards so `uv` is on your PATH. uv downloads the
right Python version (3.12) automatically, so it doesn't matter which Python you
already have installed.

## First-time setup

Run these from the repository root (the folder containing this README).

**1. Create your local settings file**

```powershell
Copy-Item .env.example .env
```

Open `.env` and change `change_me_local_dev_password` to a password of your choice.
It appears **twice** (`POSTGRES_PASSWORD` and inside `DATABASE_URL`), and both must match.

**2. Start PostgreSQL** (Docker Desktop must be running)

```powershell
docker compose up -d
```

```powershell
docker compose ps
```

The `db` service should show `healthy` after a few seconds.

**3. Install and run the backend** (new PowerShell window)

```powershell
cd backend
```

```powershell
uv sync
```

```powershell
uv run uvicorn edge.main:app --reload
```

Open <http://localhost:8000/api/v1/health>. You should see:

```json
{"status":"ok","database":"ok","version":"0.1.0"}
```

Interactive API docs are at <http://localhost:8000/docs>.

**4. Install and run the frontend** (another PowerShell window)

```powershell
cd frontend
```

```powershell
npm install
```

```powershell
npm run dev
```

Open <http://localhost:3000>. The *System status* card should show API `ok` and Database `ok`.

## Running the checks

```powershell
cd backend
```

```powershell
uv run pytest
```

```powershell
uv run ruff check .
```

```powershell
cd ..\frontend
```

```powershell
npm run lint
```

GitHub Actions runs the same checks on every push (`.github/workflows/ci.yml`).

## Troubleshooting

- **Health shows `"database":"unavailable"` (HTTP 503):** PostgreSQL isn't reachable.
  Check `docker compose ps`, and make sure the password in `DATABASE_URL` matches
  `POSTGRES_PASSWORD`. If you changed the password *after* the first `docker compose up`,
  the old one is still stored in the data volume. Reset it with `docker compose down -v`
  (this **deletes** the local database) and then `docker compose up -d`.
- **Port 5432 already in use:** another PostgreSQL is installed on Windows. Stop that
  service, or change the left-hand port in `docker-compose.yml` (e.g. `"5433:5432"`)
  and the port in `DATABASE_URL`.
- **Frontend says "Cannot reach the backend":** the backend isn't running on port 8000.

## Project principles

Accuracy over appearance · deterministic calculations · indices first ·
no fabricated results · budget-aware AI use · reproducible backtests ·
honest limitations. See [`docs/architecture.md`](docs/architecture.md).
