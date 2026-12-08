# Data Sources

Nothing here is integrated yet. Claims marked **unverified** must be checked
before they're relied on.

## 1. MetaTrader 5 (primary)

| Aspect | Notes |
|---|---|
| Access | `MetaTrader5` Python package, **Windows only**, needs a running, logged-in terminal on the same PC. The EDGE backend never imports it. |
| Provides | OHLCV bars (`copy_rates_*`), ticks (`copy_ticks_*`), symbol info/specs, account deal history (`history_deals_get`). |
| Timestamps | Bar times are in the **broker server timezone** (often UTC+2 winter / UTC+3 summer, but broker-specific), returned as epoch seconds as if UTC. Must be converted with a per-broker rule. |
| History depth | Limited by the broker's server history and the terminal's *Max bars in chart* setting. Intraday depth may be only months. **Measure per symbol before planning a backtest.** |
| Volume | Index CFDs typically report tick volume only. |
| Ingestion | Local connector → CSV (Phase 2). Authenticated HTTP upload later if useful. |

The package's current version and Python-version support will be checked when the
connector is written (Phase 2). **Unverified.**

## 2. CSV import

The canonical ingestion format, defined in Phase 2. Every file will declare its
source, broker, symbol, timeframe and the timezone of its timestamps. Imports with
no declared timezone are rejected rather than guessed.

## 3. External market data APIs (to investigate)

Candidates: Twelve Data, Alpha Vantage, others. For each, record free-tier limits,
intraday history depth, index coverage, delay, rate limits and licence/redistribution terms.

Working assumption (**unverified**): free tiers are more likely to offer ETFs
(SPY, QQQ, DIA) or cash indices than broker CFD prices. These are **different
instruments** with different hours, prices and costs, and can only be stored as
separate, clearly labelled sources. EDGE never merges price series from
different sources.

## 4. Economic calendar and news (Phase 6+)

Primary sources first: Federal Reserve (FOMC), BLS (CPI, NFP), BEA (GDP, PCE).
Tavily is used for targeted research only and never for prices. Results are
cached with source URL and retrieval date, and labelled as *official*,
*reporting*, *commentary* or *speculation*.

An event-time dataset (scheduled release times in America/New_York, converted to
UTC) is needed for Workflow B. A reliable, citable source still has to be identified.

## 5. Instruments

| Canonical | Underlying | Priority |
|---|---|---|
| US500 | S&P 500 | Primary |
| USTEC | Nasdaq-100 | Primary |
| US30 | Dow Jones Industrial Average | Primary |
| EURUSD, GBPUSD, USDJPY | FX | Secondary |
| XAUUSD | Gold | Secondary |

Broker symbol names and contract specifications are stored per broker, never hardcoded.
