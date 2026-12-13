"""Database tables for market data.

Provenance rules:
* every bar belongs to exactly one data source, and sources are never merged;
* a bar is unique on (instrument, source, timeframe, bar_open_utc);
* every bar records the import run that created it and its original source timestamp;
* prices are NUMERIC, stored exactly as written in the source file.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from edge.database.base import Base

TIMEFRAMES = ("M5", "M15", "M30", "H1", "H4", "D1")
SOURCE_KINDS = ("mt5", "csv", "api", "synthetic")
ASSET_CLASSES = ("index", "fx", "metal")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


class Instrument(Base):
    """A canonical instrument (e.g. US500), independent of any broker's naming."""

    __tablename__ = "instruments"
    __table_args__ = (CheckConstraint(_in("asset_class", ASSET_CLASSES), name="asset_class"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    asset_class: Mapped[str] = mapped_column(String(10))
    is_primary: Mapped[bool]
    # Timezone of the underlying market's sessions (America/New_York for US indices).
    exchange_timezone: Mapped[str | None] = mapped_column(String(64))


class DataSource(Base):
    """Where bars come from: one broker server, one external API, or synthetic test data."""

    __tablename__ = "data_sources"
    __table_args__ = (CheckConstraint(_in("kind", SOURCE_KINDS), name="kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    kind: Mapped[str] = mapped_column(String(16))
    broker: Mapped[str | None] = mapped_column(String(100))
    # How this source's timestamps map to UTC: 'UTC', 'NY+7' or an IANA zone name.
    timezone_rule: Mapped[str] = mapped_column(String(64))
    timezone_verified: Mapped[bool] = mapped_column(default=False)
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BrokerSymbol(Base):
    """A source's own name for a canonical instrument (e.g. Exness 'US500m' → US500)."""

    __tablename__ = "broker_symbols"
    __table_args__ = (UniqueConstraint("source_id", "broker_symbol"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"))
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    broker_symbol: Mapped[str] = mapped_column(String(64))


class ImportRun(Base):
    """One file import, with its full data-quality report."""

    __tablename__ = "import_runs"
    __table_args__ = (CheckConstraint(_in("timeframe", TIMEFRAMES), name="timeframe"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"))
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    timeframe: Mapped[str] = mapped_column(String(3))
    broker_symbol: Mapped[str | None] = mapped_column(String(64))
    filename: Mapped[str | None] = mapped_column(String(255))
    file_sha256: Mapped[str] = mapped_column(String(64))
    file_format: Mapped[str | None] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(32))
    rows_read: Mapped[int] = mapped_column(default=0)
    rows_inserted: Mapped[int] = mapped_column(default=0)
    rows_already_stored: Mapped[int] = mapped_column(default=0)
    rows_conflicting: Mapped[int] = mapped_column(default=0)
    rows_rejected: Mapped[int] = mapped_column(default=0)
    quality_report: Mapped[dict | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    source: Mapped[DataSource] = relationship()
    instrument: Mapped[Instrument] = relationship()

    @property
    def source_code(self) -> str:
        return self.source.code

    @property
    def source_kind(self) -> str:
        return self.source.kind

    @property
    def instrument_symbol(self) -> str:
        return self.instrument.symbol


class MarketBar(Base):
    __tablename__ = "market_bars"
    __table_args__ = (
        UniqueConstraint("instrument_id", "source_id", "timeframe", "bar_open_utc"),
        CheckConstraint(_in("timeframe", TIMEFRAMES), name="timeframe"),
        CheckConstraint("high >= low AND high >= open AND high >= close", name="high_bounds"),
        CheckConstraint("low <= open AND low <= close AND low > 0", name="low_bounds"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"))
    timeframe: Mapped[str] = mapped_column(String(3))
    bar_open_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The timestamp exactly as the source wrote it, in the source's own clock.
    source_time: Mapped[datetime] = mapped_column(DateTime(timezone=False))
    open: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    high: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    low: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    close: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    # Index CFDs usually only have tick volume (number of price updates), not traded volume.
    tick_volume: Mapped[int | None] = mapped_column(BigInteger)
    real_volume: Mapped[int | None] = mapped_column(BigInteger)
    # MT5 spread in points, as reported per bar by the broker.
    spread: Mapped[int | None] = mapped_column(Integer)
    import_run_id: Mapped[int] = mapped_column(ForeignKey("import_runs.id"))
