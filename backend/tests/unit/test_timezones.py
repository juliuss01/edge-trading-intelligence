"""Timezone rules, especially around daylight-saving changes (US: 2026-03-08 and 2026-11-01;
EU: 2026-03-29 and 2026-10-25)."""

import pandas as pd
import pytest

from edge.market_data.timezones import InvalidTimezoneRule, TimezoneRule


def utc(rule: str, *local: str) -> list:
    out = TimezoneRule.parse(rule).to_utc(pd.Series(pd.to_datetime(list(local))))
    return [None if pd.isna(t) else t.strftime("%Y-%m-%d %H:%M") for t in out]


def test_utc_rule_is_identity():
    assert utc("UTC", "2026-01-15 14:30") == ["2026-01-15 14:30"]


def test_ny_plus_7_winter_and_summer():
    # 16:30 server = 09:30 New York (the US cash open) in both seasons.
    assert utc("NY+7", "2026-01-15 16:30") == ["2026-01-15 14:30"]  # EST, UTC-5
    assert utc("NY+7", "2026-07-15 16:30") == ["2026-07-15 13:30"]  # EDT, UTC-4


def test_ny_plus_7_dst_gap_and_overlap_are_rejected_not_guessed():
    # 2026-03-08 02:30 New York does not exist; 2026-11-01 01:30 happens twice.
    assert utc("NY+7", "2026-03-08 09:30", "2026-11-01 08:30") == [None, None]


def test_ny_plus_7_switches_on_us_dates_not_eu_dates():
    # Between the US (Mar 8) and EU (Mar 29) switches, NY is already on EDT.
    assert utc("NY+7", "2026-03-16 16:30") == ["2026-03-16 13:30"]


def test_iana_zone_follows_its_own_dst():
    assert utc("Europe/Athens", "2026-01-15 12:00") == ["2026-01-15 10:00"]  # UTC+2
    assert utc("Europe/Athens", "2026-07-15 12:00") == ["2026-07-15 09:00"]  # UTC+3
    assert utc("Europe/Athens", "2026-03-29 03:30") == [None]  # skipped hour


def test_from_utc_round_trips():
    rule = TimezoneRule.parse("NY+7")
    original = pd.Series(pd.to_datetime(["2026-01-15 16:30", "2026-07-15 16:30"]))
    assert rule.from_utc(rule.to_utc(original)).tolist() == original.tolist()


@pytest.mark.parametrize("bad", ["GMT+3", "Mars/Olympus", ""])
def test_unknown_rules_are_refused(bad):
    with pytest.raises(InvalidTimezoneRule):
        TimezoneRule.parse(bad)
