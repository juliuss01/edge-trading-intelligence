# EDGE Implementation Plan

The roughly 10-week target is a planning estimate. Each phase ends only when its
acceptance criteria are met and reviewed. The next phase starts after approval.

| # | Phase | Status |
|---|---|---|
| 1 | Foundation | **Done, pending your local verification** |
| 2 | Index market data | Next |
| 3 | Analytics engine | Not started |
| 4 | Backtesting engine | Not started |
| 5 | Risk & trader performance (MT5 history) | Not started |
| 6 | AI provider adapters (Nebius, Claude, Tavily) | Not started |
| 7 | Research orchestration | Not started |
| 8 | Frontend pages | Built alongside phases 2–7 |
| 9 | Testing & hardening | Continuous, plus a final pass |
| 10 | Deployment & documentation | Not started |

## Phase 1: Foundation

**Built:** uv-managed backend (`backend/`), FastAPI app factory, settings from `.env`,
lazily created DB engine, `GET /api/v1/health` (returns 503 + `"database":"unavailable"`
when PostgreSQL is down, never crashes), Alembic wired to the app settings,
PostgreSQL via Docker Compose, Next.js status page, GitHub Actions CI, and these docs.

**Acceptance criteria:**

- [x] Backend starts. Health endpoint responds (verified in the cloud dev container).
- [x] Database connection works against real PostgreSQL 16 (verified in the container).
- [x] Health reports DB outage without crashing (verified by test and manually).
- [x] Frontend builds and displays live health status (verified in headless Chromium).
- [x] No secrets committed. `.env` and data files are git-ignored.
- [ ] Verified on your Windows machine following the README.
- [ ] CI passes on GitHub.

## Phase 2: Index market data (next)

Goal: real US500/USTEC/US30 bars in the database, validated and traceable.

Prerequisites from you:
1. Your broker name and the exact symbols for US500, USTEC, US30.
2. Your broker's server timezone (MT5 → Market Watch shows server time; we will verify it).
3. How much M15 / H1 history your terminal holds for each symbol.
4. Contract specs per symbol (MT5 → Market Watch → right-click → Specification).

Planned work, in order:
1. Schema + first migration: `data_sources`, `instruments`, `broker_symbols`,
   `instrument_specs`, `market_bars`, `import_runs`.
2. CSV format specification and importer (the primary path).
3. Validation: missing bars (session-aware), duplicates, OHLC consistency,
   non-positive prices, interval regularity, timezone sanity checks.
4. UTC normalisation using the configured broker timezone rule, with tests around
   DST transitions.
5. Local Windows MT5 connector script (`scripts/mt5_export.py`) that writes the CSV format.
6. `POST /api/v1/market-data/import`, `GET /api/v1/market-data/bars`, `GET /api/v1/instruments`.
7. Research note on external providers (Twelve Data, Alpha Vantage): coverage,
   limits and licensing. Documentation only, no integration unless justified.

## Later phases

These follow the project definition (§15 of the handoff), with these adjustments:
- **Phase 4:** validate the engine first with a trivially defined strategy (e.g. an
  opening-range breakout on US500 M15) before any ICT/SMC strategy. Intrabar
  ambiguity (stop and target both inside one bar) defaults to the conservative
  assumption, stop hit first, and this is documented per run.
- **Phase 3:** write indicators in-house unless a library proves maintained and
  compatible. Each indicator gets unit tests against hand-computed values.

## Open questions

- Exact Tavily vs Claude split of the $25 allocation (needed before Phase 6).
- Whether EDGE will ever be deployed beyond localhost (affects auth, Phase 10).
