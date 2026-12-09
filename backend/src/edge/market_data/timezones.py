"""Timezone rules for converting a source's timestamps to UTC.

MT5 reports bar times in the broker's *server* clock, not UTC. Each data source
declares one rule:

* ``UTC`` – timestamps are already UTC.
* An IANA zone name such as ``Europe/Athens`` – the server follows that zone,
  including its daylight-saving changes.
* ``NY+7`` – the common "New York close" convention: server time is always
  New York time plus 7 hours (UTC+2 in winter, UTC+3 in summer, switching on
  US daylight-saving dates). Many MT5 brokers use this.

Local times that are ambiguous or do not exist (inside a DST change) are never
guessed: they come back as NaT and the importer rejects those rows.
"""

from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pandas as pd

NY = "America/New_York"


class InvalidTimezoneRule(ValueError):
    pass


@dataclass(frozen=True)
class TimezoneRule:
    rule: str

    @classmethod
    def parse(cls, rule: str) -> "TimezoneRule":
        rule = rule.strip()
        if rule.upper() == "UTC":
            return cls("UTC")
        if rule.upper() == "NY+7":
            return cls("NY+7")
        try:
            ZoneInfo(rule)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise InvalidTimezoneRule(
                f"Unknown timezone rule {rule!r}. Use 'UTC', 'NY+7' or an IANA zone "
                "name such as 'Europe/Athens'."
            ) from exc
        return cls(rule)

    def to_utc(self, local: pd.Series) -> pd.Series:
        """Convert naive source-local timestamps to tz-aware UTC. Invalid ones become NaT."""
        local = pd.to_datetime(local)
        if self.rule == "UTC":
            return local.dt.tz_localize("UTC")
        if self.rule == "NY+7":
            ny = (local - pd.Timedelta(hours=7)).dt.tz_localize(
                NY, ambiguous="NaT", nonexistent="NaT"
            )
            return ny.dt.tz_convert("UTC")
        return local.dt.tz_localize(self.rule, ambiguous="NaT", nonexistent="NaT").dt.tz_convert(
            "UTC"
        )

    def from_utc(self, utc: pd.Series) -> pd.Series:
        """Inverse of to_utc: tz-aware UTC to naive timestamps in the source's clock."""
        utc = pd.to_datetime(utc, utc=True)
        if self.rule == "UTC":
            return utc.dt.tz_localize(None)
        if self.rule == "NY+7":
            return utc.dt.tz_convert(NY).dt.tz_localize(None) + pd.Timedelta(hours=7)
        return utc.dt.tz_convert(self.rule).dt.tz_localize(None)
