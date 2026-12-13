# EDGE Architecture

Status: **living document**, reflecting what is built *and* what is planned. Planned
items are marked *(planned)*.

## 1. Purpose and scope

EDGE is a research, backtesting and trader-performance evaluation platform. Its
primary market is US stock-index CFDs: **US500, USTEC, US30**. Forex (EURUSD,
GBPUSD, USDJPY) and gold (XAUUSD) are supported by the design but are not
implementation priorities.

Out of scope for the initial version: live order execution, trading signals,
claims of guaranteed profitability, and automatic interpretation of discretionary
concepts (sweeps, MSS, FVG, SMT…) without precise, user-approved rule definitions.

## 2. Guiding principles

1. **Deterministic core, AI at the edge.** Python computes every number: metrics,
   backtests, statistics. AI models only interpret structured results and may never
   be the source of a financial figure.
2. **Works with zero AI credits.** Import, validation, analytics, backtesting and
   charts must function with every AI provider switched off.
3. **Provenance everywhere.** Every bar records its source; every backtest records
   its strategy version, data source, instrument, timeframe and execution assumptions.
4. **Honest limitations.** Missing data, small samples and unverified assumptions are
   reported, not hidden.
5. **Modular monolith.** One backend process with clear internal modules. No
   microservices or multi-agent frameworks without demonstrated need (see ADR 0001).

## 3. System context

```text
  Windows PC (yours)                         EDGE application
 ┌──────────────────────┐   CSV / HTTP    ┌───────────────────────────────────┐
 │ MT5 terminal         │ ─────────────▶  │ FastAPI backend (modular monolith) │
 │ + local connector    │                 │   ├─ market_data    (Phase 2)     │
 │   (Python, MetaTrader5│                │   ├─ analytics      (Phase 3)     │
 │    package, Windows) │                 │   ├─ backtesting    (Phase 4)     │
 └──────────────────────┘                 │   ├─ journal / risk (Phase 5)     │
                                          │   ├─ providers      (Phase 6)     │──▶ Nebius / Claude / Tavily
  Browser ──────────── HTTP ────────────▶ │   └─ research       (Phase 7)     │
  (Next.js dashboard)                     └──────────────┬────────────────────┘
                                                         │ SQLAlchemy
                                                  ┌──────▼──────┐
                                                  │ PostgreSQL  │
                                                  └─────────────┘
```

**Key decision: MT5 is reached only through a local connector.** The `MetaTrader5`
Python package runs only on Windows beside an installed, logged-in terminal. The
backend never imports it. A small connector script on your PC exports data (CSV
first, later an authenticated HTTP upload). CSV import is therefore the *primary*
ingestion path, not just a fallback.

## 4. Layers and modules

| Layer / module | Responsibility | Status |
|---|---|---|
| Frontend (Next.js, TS, Tailwind) | Dashboard, charts, strategy lab, reports | Status page, market data page (chart, imports, quality reports) |
| API (`edge.api`) | HTTP routes under `/api/v1`, validation, error mapping | Health, instruments, data sources, market data |
| Config (`edge.core.config`) | Settings from env / `.env` via pydantic-settings | Built |
| Database (`edge.database`) | Engine, sessions, ORM base, Alembic migrations | Built |
| `market_data` | Import, validate, normalise to UTC, store bars with provenance | Built (CSV/MT5-export import, CLI `edge-data`) |
| `analytics` | Returns, volatility, sessions, indicators | *(planned, Phase 3)* |
| `strategies` / `backtesting` | Versioned strategy specs; deterministic simulator | *(planned, Phase 4)* |
| `journal` / `risk` | MT5 trade-history import; performance and risk metrics | *(planned, Phase 5)* |
| `providers` | Thin adapters for Nebius, Claude, Tavily with usage/cost logging, caching, budgets | *(planned, Phase 6)* |
| `research` | Single orchestrator using deterministic tools; optional Claude review | *(planned, Phase 7)* |

Folders are created only when their phase starts, so there are no empty placeholder modules.

## 5. Data model principles

- **Time:** all stored timestamps are UTC (`timestamptz`). The original provider
  timestamp and the source's timezone rule are kept alongside.
- **MT5 server time:** MT5 returns bar times in the *broker server's* timezone
  (commonly UTC+2/UTC+3 with a DST switch), encoded as if it were UTC. Each broker
  gets a configured timezone rule, checked against a known anchor such as the US
  cash open at 09:30 America/New_York. Getting this wrong shifts every session
  analysis by hours, which makes it the single highest data risk.
- **Bar identity:** unique on `(instrument_id, timeframe, bar_open_utc, source_id)`.
  Sources are never silently merged.
- **Instruments vs broker symbols:** a canonical instrument (e.g. `US500`) maps to
  per-broker symbols (`US500`, `US500.cash`, `SPX500`…) and per-broker contract specs
  (contract size, tick size, tick value, typical spread, commission, swap).
- **Prices** stored as `NUMERIC` (exact). Calculations use float64 in pandas.
- **Volume:** `tick_volume` and `real_volume` are separate columns. Index CFDs
  usually have only tick volume.

Tables (Phase 2): `instruments`, `data_sources`, `broker_symbols`, `import_runs`
(with JSON data-quality report), `market_bars`. `instrument_specs` arrives in Phase 4.
Re-imports never overwrite stored bars; differences are reported (ADR 0002).
Others (`strategies`, `strategy_versions`, `backtest_runs`, `backtest_trades`,
`journal_trades`, `model_usage`, …) are added when their phase needs them.

## 6. AI design summary *(planned, Phases 6–7)*

- One orchestrator (Nebius) with a small set of deterministic tools. Iteration
  caps, timeouts and limited retries.
- Claude is used as an independent *reviewer* for selected reports, receiving
  concise structured summaries rather than raw data.
- Tavily is for news and economic research only, never price data. Results are
  cached and stored with URL and retrieval date.
- Every call is logged in `model_usage`: provider, model, purpose, tokens,
  cost estimate, latency, errors. Internal budget limits are enforced in code.
- Model IDs, endpoints and SDK versions are verified against current provider
  documentation at integration time, not assumed.

## 7. Security

- Secrets only in `.env` (git-ignored). `.env.example` holds placeholders.
- Market data and trade exports are git-ignored (`data/raw`, `data/processed`, `*.csv`).
- CORS restricted to the local frontend origin.
- No execution of AI-generated code.
- Authentication: not needed while EDGE runs only on localhost. **Required before
  any deployment** that exposes account data.

## 8. Technology versions (as installed, Phase 1)

Backend: Python 3.12 · FastAPI · Uvicorn · SQLAlchemy 2.x · Alembic · psycopg 3 ·
pydantic-settings · pytest · ruff, all pinned in `backend/uv.lock`.
Frontend: Next.js 16 · React 19 · Tailwind CSS 4 · TypeScript 5, pinned in
`frontend/package-lock.json`. Database: PostgreSQL 16 (Docker image `postgres:16`).
