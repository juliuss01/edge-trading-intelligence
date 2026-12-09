# Testing Strategy

The goal is to show that numbers are correct, not merely that code runs.

## Test levels

| Level | Tool | What it covers | Where |
|---|---|---|---|
| Unit | pytest | Pure functions: metrics, indicators, validation rules, timezone conversion | `backend/tests/unit/` |
| Integration | pytest + real PostgreSQL | Repositories, migrations, import pipeline, API routes | `backend/tests/integration/` |
| Backtest validation | pytest | Hand-built price series with known correct trades and metrics | `backend/tests/backtesting/` |
| AI evaluation | pytest + recorded fixtures | Prompt/response contracts, no live calls in CI | `backend/tests/agents/` (Phase 7) |
| Frontend | ESLint + `next build` | Type and lint correctness. Component tests when there is real UI logic. | `frontend/` |

All tests live under `backend/tests/` (`unit/`, `integration/`). Integration tests create and
migrate a separate `<db>_test` database; they skip locally if PostgreSQL is down and fail in
CI (`EDGE_REQUIRE_DB=1`). Synthetic data from `edge.market_data.synthetic` drives
end-to-end tests; it is clearly labelled and never stored in a real data source. The root-level `tests/` folder in the original
proposal was dropped to avoid two places for tests. Subfolders are created when first needed.

## Rules

1. **Hand-computed expectations.** Every financial metric (profit factor, expectancy,
   drawdown, Sharpe…) is tested against a small worked example whose answer is
   written down in the test, with the formula documented in code.
2. **Timezone tests at DST boundaries** (US and EU switch on different dates) for
   every conversion path.
3. **Look-ahead guards.** Backtest tests include cases where using a future bar would
   change the result, so leakage makes a test fail.
4. **No live paid API calls in automated tests.** Provider adapters are tested with
   recorded or stubbed responses. Live smoke tests are manual and budget-logged.
5. **Deterministic.** Fixed seeds and fixed fixtures, so the same input always gives the same output.
6. **CI on every push**: ruff (lint + format), pytest with PostgreSQL, frontend lint + build.

## Running locally

See the README *Running the checks* section.
