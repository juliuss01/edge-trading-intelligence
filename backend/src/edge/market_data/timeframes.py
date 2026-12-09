"""Supported bar timeframes and their alignment rules."""

from datetime import datetime, timedelta
from enum import StrEnum


class Timeframe(StrEnum):
    M5 = "M5"
    M15 = "M15"
    M30 = "M30"
    H1 = "H1"
    H4 = "H4"
    D1 = "D1"

    @property
    def duration(self) -> timedelta:
        return _DURATIONS[self]

    @property
    def is_intraday(self) -> bool:
        return self is not Timeframe.D1

    def is_aligned(self, local_open: datetime) -> bool:
        """True if a bar open time (in the *source's* local clock) sits on this timeframe's grid.

        H4 and D1 boundaries are defined by the broker's server clock, which is why
        alignment is checked before converting to UTC.
        """
        if local_open.second or local_open.microsecond:
            return False
        minutes = local_open.hour * 60 + local_open.minute
        step = int(self.duration.total_seconds() // 60)
        if self is Timeframe.D1:
            return minutes == 0
        return minutes % step == 0


_DURATIONS = {
    Timeframe.M5: timedelta(minutes=5),
    Timeframe.M15: timedelta(minutes=15),
    Timeframe.M30: timedelta(minutes=30),
    Timeframe.H1: timedelta(hours=1),
    Timeframe.H4: timedelta(hours=4),
    Timeframe.D1: timedelta(days=1),
}
