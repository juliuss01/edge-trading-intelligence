# ADR 0001: Modular monolith, local-only infrastructure for Phase 1

- **Status:** Accepted
- **Date:** 2026-12-08

## Context

EDGE is built by one developer with limited budget. It needs a Python analytics
core, a web UI and a database. MT5 data is only reachable from a Windows PC.

## Decision

1. One FastAPI backend process with internal modules (market_data, analytics,
   backtesting, …), not microservices.
2. Next.js frontend as a separate app talking to the backend over HTTP.
3. PostgreSQL in Docker Compose. In Phase 1 the backend and frontend run natively for
   easier debugging. Full containerisation is deferred to Phase 10.
4. Python dependencies managed by **uv** (`pyproject.toml` + `uv.lock`), Python 3.12.
5. Schema changes only through **Alembic** migrations.
6. MT5 access only via a local Windows connector that exports data, never from the backend.

## Consequences

- Simple to run, test and debug on one machine. One deployable backend.
- Module boundaries must be enforced by convention and code review rather than by separate services.
- Adopting uv adds one tool to learn, but removes manual virtual-environment and Python-version handling.
