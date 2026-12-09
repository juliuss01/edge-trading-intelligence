"""SYNTHETIC bar generator, for tests and demos only. Its output is NOT market data.

It produces a random walk shaped like a US index CFD so the import pipeline can be
exercised without real data:

* trades Sunday 18:00 to Friday 17:00 New York time, with a daily break 17:00–18:00;
* volatility peaks at the 09:30 New York cash open (so the timezone check can pass);
* output is in MT5 "Export Bars" format, written in a chosen server clock.

Files made from it must be named SYNTHETIC_* and imported into a data source of
kind 'synthetic', so they can never be mistaken for or mixed with broker data.
"""

import numpy as np
import pandas as pd

from edge.market_data.timeframes import Timeframe
from edge.market_data.timezones import NY, TimezoneRule


def _is_trading(ny: pd.DatetimeIndex) -> np.ndarray:
    wd, minutes = ny.day_of_week, ny.hour * 60 + ny.minute
    in_break = (minutes >= 17 * 60) & (minutes < 18 * 60)
    saturday = wd == 5
    friday_after_close = (wd == 4) & (minutes >= 17 * 60)
    sunday_before_open = (wd == 6) & (minutes < 18 * 60)
    return ~(in_break | saturday | friday_after_close | sunday_before_open)


def _vol_multiplier(ny: pd.DatetimeIndex) -> np.ndarray:
    m = ny.hour * 60 + ny.minute
    mult = np.where((m >= 8 * 60) & (m < 16 * 60), 1.0, 0.45)
    mult = np.where((m >= 10 * 60) & (m < 11 * 60 + 30), 1.6, mult)
    return np.where((m >= 9 * 60 + 30) & (m < 10 * 60), 3.0, mult)


def generate_bars(
    start_utc: str,
    end_utc: str,
    timeframe: Timeframe = Timeframe.M15,
    *,
    seed: int = 7,
    start_price: float = 5000.0,
    bar_vol: float = 0.0008,
) -> pd.DataFrame:
    """Return SYNTHETIC bars: bar_open_utc, open, high, low, close, tick_volume, spread."""
    rng = np.random.default_rng(seed)
    grid = pd.date_range(start_utc, end_utc, freq=timeframe.duration, tz="UTC", inclusive="left")
    ny = grid.tz_convert(NY)
    grid = grid[_is_trading(ny)]
    ny = grid.tz_convert(NY)
    sigma = bar_vol * _vol_multiplier(ny)

    n = len(grid)
    returns = rng.normal(0.0, sigma)
    close = start_price * np.exp(np.cumsum(returns))
    open_ = np.concatenate([[start_price], close[:-1]]) * (1 + rng.normal(0, sigma / 10))
    wick = np.abs(rng.normal(0, sigma, size=(2, n))) * close
    high = np.maximum(open_, close) + wick[0]
    low = np.minimum(open_, close) - wick[1]
    return pd.DataFrame(
        {
            "bar_open_utc": grid,
            "open": np.round(open_, 2),
            "high": np.round(high, 2),
            "low": np.round(low, 2),
            "close": np.round(close, 2),
            "tick_volume": (200 + 4000 * sigma / bar_vol * rng.uniform(0.6, 1.4, n)).astype(int),
            "spread": rng.integers(4, 9, n),
        }
    )


def to_mt5_export(bars: pd.DataFrame, tz_rule: TimezoneRule) -> str:
    """Render bars as an MT5 'Export Bars' file, timestamps in the given server clock."""
    local = tz_rule.from_utc(bars["bar_open_utc"])
    out = pd.DataFrame(
        {
            "<DATE>": local.dt.strftime("%Y.%m.%d"),
            "<TIME>": local.dt.strftime("%H:%M:%S"),
            "<OPEN>": bars["open"].map("{:.2f}".format),
            "<HIGH>": bars["high"].map("{:.2f}".format),
            "<LOW>": bars["low"].map("{:.2f}".format),
            "<CLOSE>": bars["close"].map("{:.2f}".format),
            "<TICKVOL>": bars["tick_volume"],
            "<VOL>": 0,
            "<SPREAD>": bars["spread"],
        }
    )
    return out.to_csv(sep="\t", index=False, lineterminator="\n")
