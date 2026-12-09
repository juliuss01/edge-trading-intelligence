from datetime import datetime

import pytest

from edge.market_data.timeframes import Timeframe


@pytest.mark.parametrize(
    ("tf", "time", "ok"),
    [
        (Timeframe.M5, "09:35", True),
        (Timeframe.M5, "09:37", False),
        (Timeframe.M15, "09:45", True),
        (Timeframe.M15, "09:40", False),
        (Timeframe.M30, "09:30", True),
        (Timeframe.H1, "09:00", True),
        (Timeframe.H1, "09:30", False),
        (Timeframe.H4, "08:00", True),
        (Timeframe.H4, "09:00", False),
        (Timeframe.D1, "00:00", True),
        (Timeframe.D1, "01:00", False),
    ],
)
def test_alignment(tf, time, ok):
    h, m = map(int, time.split(":"))
    assert tf.is_aligned(datetime(2026, 1, 15, h, m)) is ok


def test_seconds_are_never_aligned():
    assert not Timeframe.M5.is_aligned(datetime(2026, 1, 15, 9, 35, 10))
