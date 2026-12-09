from datetime import UTC, datetime

import pandas as pd

from edge.market_data.csv_formats import read_bars_csv
from edge.market_data.synthetic import generate_bars, to_mt5_export
from edge.market_data.timeframes import Timeframe
from edge.market_data.timezones import TimezoneRule
from edge.market_data.validation import InstrumentContext, analyse_gaps, validate_bars

US500 = InstrumentContext("US500", "index", "America/New_York")
EURUSD = InstrumentContext("EURUSD", "fx", None)
NOW = datetime(2026, 12, 1, tzinfo=UTC)
HEADER = "time,open,high,low,close,tick_volume,real_volume,spread\n"


def run(rows: list[str], tf=Timeframe.M15, rule="UTC", inst=US500):
    _, parsed = read_bars_csv((HEADER + "\n".join(rows) + "\n").encode())
    return validate_bars(parsed, tf, TimezoneRule.parse(rule), inst, now=NOW)


def reasons(result) -> dict[int, str]:
    return dict(zip(result.rejected["line"], result.rejected["reason"], strict=True))


def test_clean_rows_are_converted_to_utc_and_kept_exact():
    r = run(["2026-01-15 16:30,5000.10,5004,4999,5003.25,10,0,5"], rule="NY+7")
    assert r.report["rows_valid"] == 1
    bar = r.bars.iloc[0]
    assert bar["bar_open_utc"] == pd.Timestamp("2026-01-15 14:30", tz="UTC")
    assert bar["source_time"] == pd.Timestamp("2026-01-15 16:30")
    assert bar["open"] == "5000.10"


def test_each_bad_row_is_rejected_with_its_line_and_reason():
    r = run(
        [
            "2026-01-15 10:00,100,101,99,100.5,1,0,1",  # line 2: fine
            "2026-01-15 10:15,100,99,98,100.5,1,0,1",  # line 3: high below open
            "2026-01-15 10:30,0,101,99,100,1,0,1",  # line 4: zero price
            "2026-01-15 10:45,abc,101,99,100,1,0,1",  # line 5: non-numeric
            "2026-01-15 10:50,100,101,99,100,1,0,1",  # line 6: off the M15 grid
            "2026-13-45 10:00,100,101,99,100,1,0,1",  # line 7: impossible date
            "2026-01-15 11:00,100,101,99,100,-5,0,1",  # line 8: negative volume
            "2027-06-01 10:00,100,101,99,100,1,0,1",  # line 9: future
        ]
    )
    assert r.report["rows_valid"] == 1
    got = reasons(r)
    assert got[3].startswith("inconsistent OHLC")
    assert got[4] == "non-positive price"
    assert got[5] == "missing or non-numeric open"
    assert got[6] == "time not on the M15 grid"
    assert got[7] == "unparseable timestamp"
    assert got[8] == "negative tick_volume"
    assert got[9] == "timestamp is in the future"


def test_identical_duplicates_are_dropped_but_conflicting_ones_rejected():
    r = run(
        [
            "2026-01-15 10:00,100,101,99,100.5,1,0,1",
            "2026-01-15 10:00,100,101,99,100.5,1,0,1",  # identical copy
            "2026-01-15 10:15,100,101,99,100.5,1,0,1",
            "2026-01-15 10:15,100,101,99,100.7,1,0,1",  # same time, different close
        ]
    )
    assert r.report["identical_duplicates_dropped"] == 1
    assert r.report["rows_valid"] == 1
    assert set(reasons(r)) == {4, 5}


def test_dst_ambiguous_time_is_rejected():
    r = run(["2026-11-01 08:30,100,101,99,100,1,0,1"], rule="NY+7")
    assert "daylight-saving" in reasons(r)[2]


def test_gap_classification_weekend_recurring_and_irregular():
    times = []
    for day in pd.date_range("2026-01-05", "2026-01-30", freq="D"):  # Mon 5th .. Fri 30th
        if day.weekday() >= 5:
            continue
        for slot in pd.date_range(day, day + pd.Timedelta(hours=23, minutes=45), freq="15min"):
            if slot.hour == 22:  # daily break 22:00–23:00 UTC
                continue
            if day == pd.Timestamp("2026-01-19") and 14 <= slot.hour < 18:  # a holiday gap
                continue
            times.append(slot)
    gaps = analyse_gaps(pd.Series(pd.DatetimeIndex(times).tz_localize("UTC")), Timeframe.M15)
    assert gaps["weekend_gaps"] == 3
    assert gaps["recurring_patterns"][0] == {
        "starts_utc": "22:00",
        "missing_bars": 4,
        "occurrences": 20,  # every weekday, 5 Jan to 30 Jan
    }
    assert gaps["irregular_gap_count"] == 1
    assert gaps["largest_irregular_gaps"][0]["missing_bars"] == 16


def test_large_price_jump_is_flagged():
    r = run(
        [
            "2026-01-15 10:00,100,101,99,100,1,0,1",
            "2026-01-15 10:15,105,106,104,105,1,0,1",  # 5% above the previous close
        ]
    )
    jumps = r.report["price_jumps"]
    assert jumps["count"] == 1
    assert jumps["largest"][0]["change_pct"] == 5.0
    assert any("price jump" in w for w in r.report["warnings"])


def _synthetic(rule_written: str, rule_imported: str):
    bars = generate_bars("2026-02-02", "2026-03-30")
    raw = to_mt5_export(bars, TimezoneRule.parse(rule_written)).encode()
    _, parsed = read_bars_csv(raw)
    return validate_bars(parsed, Timeframe.M15, TimezoneRule.parse(rule_imported), US500, now=NOW)


def test_timezone_check_passes_when_rule_matches_the_file():
    r = _synthetic("NY+7", "NY+7")
    assert r.report["rows_rejected"] == 0
    assert r.report["timezone_check"]["status"] == "pass"


def test_timezone_check_catches_a_wrong_rule():
    # Written in NY+7 server time but imported as if it were UTC: everything is shifted.
    r = _synthetic("NY+7", "UTC")
    check = r.report["timezone_check"]
    assert check["status"] == "fail"
    # Shifted +2 h in winter and +3 h in summer (data spans the US DST change).
    assert any(f"+{h} hour" in check["hint"] for h in (2, 3))
    assert any("Timezone sanity check failed" in w for w in r.report["warnings"])


def test_timezone_check_needs_enough_days_and_only_applies_to_us_indices():
    short = run(["2026-01-15 10:00,100,101,99,100,1,0,1"])
    assert short.report["timezone_check"]["status"] == "insufficient_data"
    fx = run(["2026-01-15 10:00,1.1,1.2,1.0,1.1,1,0,1"], inst=EURUSD)
    assert fx.report["timezone_check"]["status"] == "not_applicable"
