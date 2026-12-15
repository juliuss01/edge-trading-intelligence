# Importing market data

This guide gets price bars from MT5 (or any CSV) into EDGE. All commands run in
PowerShell from the `backend` folder, with the database running (`docker compose up -d`).

## Concepts in one minute

| Term | Meaning |
|---|---|
| **Instrument** | EDGE's own name for a market: `US500`, `USTEC`, `US30`, `EURUSD`, `GBPUSD`, `USDJPY`, `XAUUSD`. Run `uv run edge-data instruments`. |
| **Data source** | Where bars come from, e.g. your Exness real server. Bars from different sources are **never mixed**. |
| **Timezone rule** | How a source's timestamps convert to UTC: `UTC`, `NY+7`, or a zone name like `Europe/Athens`. MT5 writes times in the broker's server clock, so this must be right. |
| **Broker symbol** | The broker's own name for the instrument, e.g. Exness may call US500 `US500m`. Recorded for provenance. |
| **Import run** | One file import, with a full data-quality report. |

## 1. Export bars from MT5 (no Python needed)

1. In MT5: **View → Symbols** (Ctrl+U) → **Bars** tab.
2. Pick the symbol (e.g. `US500m`), the timeframe (e.g. `M15`), and a date range, then click **Request**.
   MT5 downloads what your broker has. Check the first and last dates it shows.
3. Click **Export Bars** and save into `C:\dev\edge-trading-intelligence\data\raw\`.
   That folder is ignored by git, so your broker data stays private.

Before step 2, set **Tools → Options → Charts → Max bars in chart** to the highest value,
or MT5 may return less history than your broker has.

## 2. Register the data source (once per broker server)

```powershell
uv run edge-data add-source exness-real --kind mt5 --broker Exness --timezone UTC
```

Choosing `--timezone`:
- **Exness** is widely reported to run its MT5 servers on UTC (GMT+0). **Unverified**: start with `UTC` and let the timezone check confirm it.
- Many other brokers use `NY+7` (UTC+2 in winter, UTC+3 in summer, switching on US dates).
- If unsure, import anyway: the timezone check in the quality report will tell you.

## 3. Import

```powershell
uv run edge-data import ..\data\raw\US500m_M15.csv --source exness-real --instrument US500 --timeframe M15 --broker-symbol US500m
```

Example output:

```text
Import run 1: completed
  read 3684 | inserted 3684 | already stored 0 | conflicting 0 | rejected 0
  timezone check: pass
```

Re-importing the same or an overlapping file is safe: bars already stored are skipped.
If a bar in the file **differs** from the stored one, the stored value is kept and the
difference is listed in the report. Nothing is silently overwritten.

See the full report with `uv run edge-data report 1`.

## 4. Mark the timezone as verified

When an import's timezone check passes, record it as evidence:

```powershell
uv run edge-data verify-source exness-real --run 1
```

This only works with a run from that source whose check passed; otherwise nothing changes.

## 5. Read the quality report

| Section | What it tells you |
|---|---|
| `rejection_counts`, `rejected_examples` | Rows not stored, with CSV line number and reason: bad numbers, impossible OHLC, off-grid times, conflicting duplicates, DST-ambiguous times, future times. |
| `gaps.weekend_gaps` | Normal weekend closures. |
| `gaps.recurring_patterns` | Gaps that repeat at the same time, e.g. the daily trading break. It moves by an hour in UTC when US daylight saving changes; that's expected. |
| `gaps.irregular_*` | Gaps that don't fit a pattern: holidays **or missing data**. Look at these. |
| `price_jumps` | Bars opening more than 2% away from the previous close: bad data, or a futures-CFD rollover. |
| `timezone_check` | For US indices on M5–M30: does volatility peak at the 09:30 New York open? `fail` means the timezone rule is probably wrong. Needs 20+ trading days. |
| `conflicts_with_stored` | Bars that differ from already-stored ones (stored values kept). |

## Try it without MT5

A synthetic (fake) sample is included:

```powershell
uv run edge-data add-source synthetic-demo --kind synthetic --timezone NY+7
```

```powershell
uv run edge-data import ..\data\samples\SYNTHETIC_US500_M15_NY+7.csv --source synthetic-demo --instrument US500 --timeframe M15
```

To see the timezone check catch a mistake, register a second source with `--timezone UTC`
and import the same file into it.

## File formats

- **MT5 "Export Bars"**: tab separated, `<DATE> <TIME> <OPEN> <HIGH> <LOW> <CLOSE> <TICKVOL> <VOL> <SPREAD>`. UTF-8 or UTF-16.
- **EDGE CSV**: comma separated, `time,open,high,low,close[,tick_volume][,real_volume][,spread]`, times as `YYYY-MM-DD HH:MM[:SS]`.

Timestamps in both are in the data source's clock (see timezone rule), never guessed.

## Over the API

The same operations exist at `http://localhost:8000/docs` (interactive):
`GET /api/v1/instruments`, `GET|POST /api/v1/data-sources`,
`POST /api/v1/market-data/import` (file upload, up to 100 MB),
`GET /api/v1/market-data/imports[/{id}]`, `GET /api/v1/market-data/bars`.
