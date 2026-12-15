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
| Ingestion | **Built:** MT5's own *Export Bars* file (View → Symbols → Bars) imported via `edge-data import` or the API. Optional later: a Python connector script that automates exports. |

The package's current version and Python-version support will be checked when the
connector is written (Phase 2). **Unverified.**

## 2. CSV import

Built. See [`data-import.md`](data-import.md) for formats and steps. Every import names
its data source, whose timezone rule converts timestamps to UTC; nothing is guessed.

## 2a. Current broker

**Exness**, server `Exness-MT5Real30`, Standard account in **hedging** mode.

### Symbols (confirmed 2026-12-14 from the terminal)

| EDGE | Exness symbol used | Variant also listed |
|---|---|---|
| US500 | `US500m` (US SPX 500 Index) | `US500_x100m` |
| USTEC | `USTECm` (US Tech 100 Index) | `USTEC_x100m` |
| US30 | `US30m` (US Wall Street 30 Index) | `US30_x10m` |

EDGE uses the plain `m` symbols. The `_x10m` / `_x100m` variants were not inspected and
are not used.

### Contract specifications (as shown 2026-12-14; brokers change these)

| | US500m | USTECm | US30m |
|---|---|---|---|
| Digits | 2 | 2 | 1 |
| Contract size | 1 | 1 | 1 |
| Calculation | CFD Leverage | CFD Leverage | CFD Leverage |
| Chart mode | By bid price | By bid price | By bid price |
| Spread | floating | floating | floating |
| Stops level | 0 | 0 | 0 |
| Volume min / max / step | 0.14 / 1000 / 0.01 | 0.05 / 500 / 0.01 | 0.05 / 500 / 0.01 |
| Swap type | In points | In points | In points |
| Swap long / short | -151 / 0 | -583.2 / 0 | -102.4 / 0 |
| Triple swap day | Friday | Friday | Friday |
| Margin / profit currency | USD / USD | USD / USD | USD / USD |
| Execution / filling | Market / FOK, IOC | Market / FOK, IOC | Market / FOK, IOC |

The terminal displays tick size as `0.00` and tick value as `0`, which are rounded
display values, not usable numbers. Phase 4 will read exact values (via the MT5 Python
package or a reasoned derivation from digits and contract size) before any cost model
uses them. Swap values change over time and must be re-read before use.

### Sessions (server clock, all three symbols identical)

| Day | Quotes and trade |
|---|---|
| Sunday | 23:00–24:00 |
| Monday–Thursday | 00:00–22:00, 23:00–24:00 |
| Friday | 00:00–21:55 |

**Server clock: UTC (verified 2026-12-15).** First real import (US500m M15, 69,517 bars,
2024-01-01 to 2026-12-15): the US-open volatility check passed over 924 trading days, with
peak volatility at 09:30 New York. The daily break appears at 21:00 UTC in US summer and
22:00 UTC in winter, i.e. it stays at 17:00 New York; the server clock itself does not
shift. (The session table in the terminal shows the current, winter, hours.)

**History depth:** M15 for US500m goes back to at least 2024-01-01 (the requested start).
Earlier history not yet tested.

### What the first import showed (US500m M15)

- 0 rejected rows, 0 duplicates.
- 154 weekend closures; daily break as above.
- US holiday early closes at 13:00 New York (17:00/18:00 UTC, 18 times); Christmas Eve and
  3 July early closes at 13:15 New York; Christmas and New Year closures.
- 2025-01-09 from 14:30 UTC: US market closure for the national day of mourning.
- 2025-11-28 02:45 to 13:30 UTC: a gap during the Thanksgiving week, consistent with the
  reported CME outage that day (**not independently confirmed**).
- 4 short gaps of 1 to 2 bars (2024-03-01, 2025-01-03, 2025-10-15, 2026-10-05): missing in
  the broker's data. Too small to matter for M15 research; recorded, not filled.
- 1 price jump: 2025-04-06 22:00 UTC, Sunday open 4.05% below Friday's close, during the
  April 2025 tariff sell-off. A real market move, not bad data.

The installed MT5 build also reports a local MCP server; whether that is useful for
EDGE is **unverified** and not relied on.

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
