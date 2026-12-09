# ADR 0002: CSV-first import, per-source timezone rules, never overwrite

- **Status:** Accepted
- **Date:** 2026-12-09

## Context

MT5 is the main price source, but the `MetaTrader5` Python package needs Windows and a
logged-in terminal, and MT5 timestamps are in the broker's server clock. Wrong time
handling or silently replaced prices would corrupt every later backtest.

## Decision

1. **File import first.** EDGE reads MT5's own *Export Bars* files and a simple EDGE CSV.
   No Python-MT5 dependency is needed to get data in. A connector script may automate
   exports later.
2. **One timezone rule per data source** (`UTC`, `NY+7`, or an IANA zone). Local times
   that are ambiguous or don't exist because of a DST change are rejected, not guessed.
   A heuristic check (volatility peak at the 09:30 New York open) flags likely wrong rules.
3. **Sources never mix.** Bars are unique per (instrument, source, timeframe, open time),
   and every query names its source.
4. **Never overwrite.** Re-imported bars that match are skipped; bars that differ are
   reported as conflicts and the stored values are kept. Correcting data is an explicit,
   separate action (not yet built).
5. **Prices stored exactly** as written in the file (`NUMERIC`), with the original
   source timestamp and the import run kept on every bar.

## Consequences

- Imports are idempotent and auditable. Each quality report is stored with its run.
- A wrong timezone rule means re-importing into a new source. There is no in-place shift,
  by design.
- Gap detection classifies weekends and recurring breaks automatically. Exchange holiday
  calendars aren't modelled yet, so holidays appear as "irregular gaps" for a person to judge.
