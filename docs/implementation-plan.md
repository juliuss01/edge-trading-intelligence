# EDGE Implementation Plan

The roughly 10-week target is a planning estimate. Each phase ends only when its
acceptance criteria are met and reviewed. The next phase starts after approval.

| # | Phase | Status |
|---|---|---|
| 1 | Foundation | **Done**: verified on Windows, CI green |
| 2 | Index market data | **In progress**: import pipeline built; waiting on real MT5 data |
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
- [x] Verified on your Windows machine following the README.
- [x] CI passes on GitHub.

## Phase 2: Index market data

Goal: real US500/USTEC/US30 bars in the database, validated and traceable.

**Built (step 1):**
- Tables `instruments` (seeded), `data_sources`, `broker_symbols`, `import_runs`, `market_bars` (migration `0001`).
- Importer for MT5 "Export Bars" files and EDGE CSV, with UTC conversion per source timezone rule
  (`UTC`, `NY+7`, IANA zones). DST-ambiguous times are rejected, not guessed.
- Validation and quality report: rejected rows with reasons, identical/conflicting duplicates,
  weekend / recurring / irregular gaps, price jumps, US-open timezone sanity check.
- Never overwrites: conflicts with stored bars are reported, stored values kept.
- API: instruments, data sources, import upload, import runs, bars query. CLI: `edge-data`.
- SYNTHETIC sample + generator for demos and tests. 50 tests (40 unit, 10 integration).
- User guide: `docs/data-import.md`.

**Acceptance criteria:**
- [x] Historical index data can be imported (verified with synthetic data).
- [x] Invalid data is detected, with line numbers and reasons.
- [x] Duplicate records are handled (identical skipped, conflicting reported).
- [x] Timeframes are correctly represented and grid-checked.
- [x] Data source information is preserved on every bar.
- [ ] Real US500 / USTEC / US30 data from Exness imported and timezone check passing.

**Built (step 2):** Market data page at `/market-data`: candlestick chart per instrument,
source and timeframe (latest 2,000 bars, UTC), import history, per-import quality report,
data sources and instruments. Synthetic sources are hatched and labelled everywhere.
Backend additions: `GET /market-data/coverage`, `latest` option on bars, source and
instrument names on import runs.

**Remaining:**
- Import your real Exness exports; confirm the timezone rule; mark the source verified.
- Optional: Python MT5 connector script for automated exports (`scripts/`), once MT5 login works.
- Research note on external providers.

Prerequisites from you:
1. Your broker name and the exact symbols for US500, USTEC, US30.
2. Your broker's server timezone (MT5 → Market Watch shows server time; we will verify it).
3. How much M15 / H1 history your terminal holds for each symbol.
4. Contract specs per symbol (MT5 → Market Watch → right-click → Specification).

Known so far: broker **Exness**, server `Exness-MT5Real30`, a **Standard, hedging** account
(the title bar first showed "Netting" before the real account was connected), logged in
read-only. Symbols seen: `US500m`; `USTEC_x100m` (a variant; whether a plain `USTECm`
exists and which contract size to use is still to be confirmed); US30 not yet located.

Decision: `instrument_specs` (contract size, tick value, costs) moved to Phase 4, where
backtesting first uses them, to avoid building a table nothing reads yet.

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
