"""Data-quality checks for imported bars.

Two kinds of finding:

* **Rejections**: a row is unusable and is not stored. Examples: unparseable time,
  impossible OHLC values, a time off the timeframe grid, conflicting duplicates.
* **Warnings**: the data is stored but the quality report flags something a person
  should look at. Examples: unexplained gaps, large price jumps, a likely wrong
  timezone rule.

Nothing is silently fixed. Every rejection keeps its CSV line number and reason.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime

import pandas as pd

from edge.market_data.timeframes import Timeframe
from edge.market_data.timezones import NY, TimezoneRule

PRICE_COLUMNS = ["open", "high", "low", "close"]
COUNT_COLUMNS = ["tick_volume", "real_volume", "spread"]

# A bar whose open differs from the previous close by more than this fraction is
# flagged (possible bad data, or a futures-CFD rollover).
DEFAULT_JUMP_THRESHOLD = 0.02
# Intraweek gaps with the same start time and size seen at least this often are
# treated as a recurring schedule (e.g. a daily trading break), not missing data.
RECURRING_MIN_OCCURRENCES = 3
TZ_CHECK_TIMEFRAMES = {Timeframe.M5, Timeframe.M15, Timeframe.M30}
TZ_CHECK_MIN_DAYS = 20
US_CASH_OPEN_MINUTES = 9 * 60 + 30  # 09:30 New York
MAX_LISTED = 20


@dataclass
class InstrumentContext:
    symbol: str
    asset_class: str
    exchange_timezone: str | None


@dataclass
class ValidationResult:
    bars: pd.DataFrame
    rejected: pd.DataFrame  # columns: line, reason
    report: dict = field(default_factory=dict)


def validate_bars(
    parsed: pd.DataFrame,
    timeframe: Timeframe,
    tz_rule: TimezoneRule,
    instrument: InstrumentContext,
    *,
    now: datetime | None = None,
    jump_threshold: float = DEFAULT_JUMP_THRESHOLD,
) -> ValidationResult:
    now = now or datetime.now(UTC)
    df = parsed.copy()
    reason = pd.Series([None] * len(df), index=df.index, dtype="object")

    def reject(mask: pd.Series, why: str) -> None:
        reason.loc[mask & reason.isna()] = why

    # 1. Parse timestamps (naive, in the source's clock).
    df["source_time"] = pd.to_datetime(df["time"], format="ISO8601", errors="coerce")
    reject(df["source_time"].isna(), "unparseable timestamp")

    # 2. Parse numbers.
    for col in PRICE_COLUMNS:
        df[f"{col}_num"] = pd.to_numeric(df[col], errors="coerce")
        reject(df[f"{col}_num"].isna(), f"missing or non-numeric {col}")
    for col in COUNT_COLUMNS:
        num = pd.to_numeric(df[col], errors="coerce")
        reject(df[col].notna() & num.isna(), f"non-numeric {col}")
        reject(num < 0, f"negative {col}")
        reject(num.notna() & (num % 1 != 0), f"non-integer {col}")
        df[col] = num.round().astype("Int64")

    # 3. Price sanity.
    o, h, low, c = (df[f"{p}_num"] for p in PRICE_COLUMNS)
    reject((o <= 0) | (h <= 0) | (low <= 0) | (c <= 0), "non-positive price")
    reject(
        (h < low) | (h < o) | (h < c) | (low > o) | (low > c),
        "inconsistent OHLC (high/low do not contain open/close)",
    )

    # 4. Timeframe grid, checked in the source's own clock.
    aligned = df["source_time"].map(lambda t: pd.notna(t) and timeframe.is_aligned(t))
    reject(df["source_time"].notna() & ~aligned.astype(bool), f"time not on the {timeframe} grid")

    # 5. Convert to UTC. DST-ambiguous or non-existent local times are rejected, not guessed.
    df["bar_open_utc"] = tz_rule.to_utc(df["source_time"])
    reject(
        df["source_time"].notna() & df["bar_open_utc"].isna(),
        "local time is ambiguous or does not exist (daylight-saving change)",
    )
    reject(df["bar_open_utc"] > pd.Timestamp(now), "timestamp is in the future")

    # 6. Duplicate timestamps within the file.
    identical_dupes = 0
    ok = reason.isna()
    key_cols = ["source_time", *PRICE_COLUMNS, *COUNT_COLUMNS]
    dup_groups = df[ok].groupby("source_time")
    for _, group in dup_groups:
        if len(group) < 2:
            continue
        if len(group[key_cols].astype(str).drop_duplicates()) == 1:
            reason.loc[group.index[1:]] = "_identical_duplicate"
            identical_dupes += len(group) - 1
        else:
            reason.loc[group.index] = "conflicting duplicate timestamp (different values)"

    rejected_mask = reason.notna() & (reason != "_identical_duplicate")
    rejected = pd.DataFrame(
        {"line": df.loc[rejected_mask, "line"], "reason": reason[rejected_mask]}
    ).reset_index(drop=True)

    bars = df[reason.isna()].sort_values("bar_open_utc").reset_index(drop=True)

    report: dict = {
        "rows_read": int(len(df)),
        "rows_valid": int(len(bars)),
        "rows_rejected": int(len(rejected)),
        "identical_duplicates_dropped": identical_dupes,
        "rejection_counts": rejected["reason"].value_counts().to_dict(),
        "rejected_examples": rejected.head(MAX_LISTED).to_dict("records"),
        "timezone_rule": tz_rule.rule,
        "first_bar_utc": _iso(bars["bar_open_utc"].min()) if len(bars) else None,
        "last_bar_utc": _iso(bars["bar_open_utc"].max()) if len(bars) else None,
    }
    report["gaps"] = analyse_gaps(bars["bar_open_utc"], timeframe)
    report["price_jumps"] = find_price_jumps(bars, jump_threshold)
    report["timezone_check"] = timezone_sanity_check(bars, timeframe, instrument)
    report["warnings"] = _warnings(report)

    keep = ["bar_open_utc", "source_time", *PRICE_COLUMNS, *COUNT_COLUMNS]
    return ValidationResult(bars=bars[keep], rejected=rejected, report=report)


def analyse_gaps(times: pd.Series, timeframe: Timeframe) -> dict:
    """Classify gaps between consecutive bars: weekend, recurring schedule, or irregular."""
    result = {
        "weekend_gaps": 0,
        "recurring_patterns": [],
        "irregular_gap_count": 0,
        "irregular_missing_bars": 0,
        "largest_irregular_gaps": [],
    }
    if len(times) < 2:
        return result
    step = timeframe.duration
    prev = times.iloc[:-1].reset_index(drop=True)
    nxt = times.iloc[1:].reset_index(drop=True)
    delta = nxt - prev
    is_gap = delta > step
    gaps = pd.DataFrame(
        {
            "first_missing": prev[is_gap] + step,
            "next_bar": nxt[is_gap],
            "missing_bars": (delta[is_gap] / step).astype(int) - 1,
        }
    )
    if gaps.empty:
        return result

    def spans_weekend(row) -> bool:
        days = pd.date_range(row.first_missing.normalize(), row.next_bar, freq="D")
        return any(d.weekday() == 5 for d in days)  # contains a Saturday

    weekend = gaps.apply(spans_weekend, axis=1)
    result["weekend_gaps"] = int(weekend.sum())
    intraweek = gaps[~weekend].copy()
    if intraweek.empty:
        return result

    if timeframe.is_intraday:
        intraweek["start_tod"] = intraweek["first_missing"].dt.strftime("%H:%M")
        counts = intraweek.groupby(["start_tod", "missing_bars"]).size()
        recurring_keys = {k for k, n in counts.items() if n >= RECURRING_MIN_OCCURRENCES}
        result["recurring_patterns"] = [
            {"starts_utc": k[0], "missing_bars": int(k[1]), "occurrences": int(counts[k])}
            for k in sorted(recurring_keys, key=lambda k: -counts[k])
        ]
        is_recurring = intraweek.apply(
            lambda r: (r.start_tod, r.missing_bars) in recurring_keys, axis=1
        )
        irregular = intraweek[~is_recurring]
    else:
        irregular = intraweek

    result["irregular_gap_count"] = int(len(irregular))
    result["irregular_missing_bars"] = int(irregular["missing_bars"].sum())
    result["largest_irregular_gaps"] = [
        {
            "first_missing_utc": _iso(r.first_missing),
            "next_bar_utc": _iso(r.next_bar),
            "missing_bars": int(r.missing_bars),
        }
        for r in irregular.nlargest(MAX_LISTED, "missing_bars").itertuples()
    ]
    return result


def find_price_jumps(bars: pd.DataFrame, threshold: float) -> dict:
    if len(bars) < 2:
        return {"threshold": threshold, "count": 0, "largest": []}
    prev_close = bars["close_num"].shift(1) if "close_num" in bars else None
    opens = bars["open_num"]
    pct = ((opens - prev_close).abs() / prev_close).iloc[1:]
    flagged = pct[pct > threshold].sort_values(ascending=False)
    return {
        "threshold": threshold,
        "count": int(len(flagged)),
        "largest": [
            {
                "bar_open_utc": _iso(bars.at[i, "bar_open_utc"]),
                "previous_close": float(prev_close[i]),
                "open": float(opens[i]),
                "change_pct": round(float(pct[i]) * 100, 3),
            }
            for i in flagged.index[:MAX_LISTED]
        ],
    }


def timezone_sanity_check(
    bars: pd.DataFrame, timeframe: Timeframe, instrument: InstrumentContext
) -> dict:
    """Heuristic: for US indices, average volatility should peak at the 09:30 New York open.

    If the peak appears at another time, the data source's timezone rule is probably
    wrong. This is a plausibility check, not proof.
    """
    if instrument.asset_class != "index" or instrument.exchange_timezone != NY:
        return {"status": "not_applicable", "reason": "only defined for US indices"}
    if timeframe not in TZ_CHECK_TIMEFRAMES:
        return {"status": "not_applicable", "reason": "needs M5, M15 or M30 bars"}
    if bars.empty:
        return {"status": "insufficient_data", "reason": "no valid bars"}

    ny = bars["bar_open_utc"].dt.tz_convert(NY)
    days = ny.dt.date.nunique()
    if days < TZ_CHECK_MIN_DAYS:
        return {
            "status": "insufficient_data",
            "reason": f"needs at least {TZ_CHECK_MIN_DAYS} trading days, got {days}",
        }
    rel_range = (bars["high_num"] - bars["low_num"]) / bars["close_num"]
    minutes = ny.dt.hour * 60 + ny.dt.minute
    mean_by_time = rel_range.groupby(minutes).mean().sort_values(ascending=False)
    peak = int(mean_by_time.index[0])
    expected_lo, expected_hi = US_CASH_OPEN_MINUTES, US_CASH_OPEN_MINUTES + 30
    passed = expected_lo <= peak < expected_hi
    result = {
        "status": "pass" if passed else "fail",
        "peak_volatility_new_york": _hhmm(peak),
        "expected_new_york": "09:30–10:00 (US cash open)",
        "top_times_new_york": [_hhmm(int(m)) for m in mean_by_time.index[:3]],
        "trading_days": int(days),
    }
    if not passed:
        offset_h = round((peak - US_CASH_OPEN_MINUTES) / 60)
        result["hint"] = (
            f"Volatility peaks at {_hhmm(peak)} New York time instead of the 09:30 open. "
            f"The timezone rule may be off by about {offset_h:+d} hour(s)."
        )
    return result


def _warnings(report: dict) -> list[str]:
    w = []
    if report["rows_rejected"]:
        w.append(f"{report['rows_rejected']} row(s) rejected; see rejection_counts.")
    gaps = report["gaps"]
    if gaps["irregular_gap_count"]:
        w.append(
            f"{gaps['irregular_gap_count']} irregular gap(s), {gaps['irregular_missing_bars']} "
            "missing bar(s) (holidays or missing data)."
        )
    if report["price_jumps"]["count"]:
        w.append(
            f"{report['price_jumps']['count']} price jump(s) above "
            f"{report['price_jumps']['threshold']:.0%} between consecutive bars."
        )
    if report["timezone_check"]["status"] == "fail":
        w.append("Timezone sanity check failed: " + report["timezone_check"]["hint"])
    return w


def _iso(ts) -> str | None:
    return None if pd.isna(ts) else pd.Timestamp(ts).isoformat()


def _hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"
