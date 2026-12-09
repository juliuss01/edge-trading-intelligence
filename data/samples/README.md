# Sample data: SYNTHETIC ONLY

Every file in this folder is **synthetic**: computer-generated random walks, **not real
market prices**. They exist so you can try the import pipeline without a broker
connection, and they are safe to share publicly.

| File | What it is |
|---|---|
| `SYNTHETIC_US500_M15_NY+7.csv` | 8 weeks of fake US500-like M15 bars in MT5 "Export Bars" format, timestamps in a `NY+7` server clock. Trading hours, daily break and a volatility peak at the 09:30 New York open imitate a US index CFD. |

Regenerate with `uv run edge-data make-synthetic ..\data\samples\SYNTHETIC_US500_M15_NY+7.csv`
(from the `backend` folder).

Rules:
- Import synthetic files only into a data source of kind `synthetic`.
- Real broker exports go in `data/raw/`, which git ignores. Never put them here.
