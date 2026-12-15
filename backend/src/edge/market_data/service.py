"""Import and query market data. Used by both the API and the command-line tool."""

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from edge.market_data.csv_formats import CsvFormatError, read_bars_csv
from edge.market_data.models import (
    SOURCE_KINDS,
    BrokerSymbol,
    DataSource,
    ImportRun,
    Instrument,
    MarketBar,
)
from edge.market_data.timeframes import Timeframe
from edge.market_data.timezones import TimezoneRule
from edge.market_data.validation import InstrumentContext, validate_bars

INSERT_CHUNK = 5000
MAX_CONFLICT_EXAMPLES = 20


class NotFoundError(LookupError):
    pass


class InvalidRequestError(ValueError):
    pass


# ---------- lookups ----------


def get_instrument(session: Session, symbol: str) -> Instrument:
    inst = session.scalar(select(Instrument).where(Instrument.symbol == symbol.upper()))
    if inst is None:
        raise NotFoundError(f"Unknown instrument {symbol!r}.")
    return inst


def get_source(session: Session, code: str) -> DataSource:
    src = session.scalar(select(DataSource).where(DataSource.code == code))
    if src is None:
        raise NotFoundError(f"Unknown data source {code!r}. Create it first.")
    return src


def parse_timeframe(value: str) -> Timeframe:
    try:
        return Timeframe(value.upper())
    except ValueError as exc:
        allowed = ", ".join(t.value for t in Timeframe)
        raise InvalidRequestError(f"Unknown timeframe {value!r}. Use one of: {allowed}.") from exc


def create_source(
    session: Session,
    *,
    code: str,
    kind: str,
    timezone_rule: str,
    broker: str | None = None,
    description: str | None = None,
) -> DataSource:
    if kind not in SOURCE_KINDS:
        raise InvalidRequestError(f"kind must be one of {', '.join(SOURCE_KINDS)}.")
    rule = TimezoneRule.parse(timezone_rule)  # raises InvalidTimezoneRule (a ValueError)
    if session.scalar(select(DataSource).where(DataSource.code == code)):
        raise InvalidRequestError(f"Data source {code!r} already exists.")
    src = DataSource(
        code=code, kind=kind, timezone_rule=rule.rule, broker=broker, description=description
    )
    session.add(src)
    session.commit()
    return src


def verify_source_timezone(session: Session, code: str, run_id: int) -> DataSource:
    """Mark a source's timezone rule as verified, backed by a passing import run.

    Only an import of this source whose timezone check passed counts as evidence.
    """
    src = get_source(session, code)
    run = session.get(ImportRun, run_id)
    if run is None:
        raise NotFoundError(f"Import run {run_id} not found.")
    if run.source_id != src.id:
        raise InvalidRequestError(f"Import run {run_id} is not from data source {code!r}.")
    check = (run.quality_report or {}).get("timezone_check", {})
    if check.get("status") != "pass":
        raise InvalidRequestError(
            f"Import run {run_id} did not pass the timezone check "
            f"(status: {check.get('status', 'none')}); nothing was changed."
        )
    src.timezone_verified = True
    session.commit()
    return src


# ---------- import ----------


@dataclass
class ImportRequest:
    raw: bytes
    source_code: str
    instrument: str
    timeframe: str
    filename: str | None = None
    broker_symbol: str | None = None


def import_bars(session: Session, req: ImportRequest, *, now: datetime | None = None) -> ImportRun:
    source = get_source(session, req.source_code)
    instrument = get_instrument(session, req.instrument)
    timeframe = parse_timeframe(req.timeframe)
    tz_rule = TimezoneRule.parse(source.timezone_rule)

    run = ImportRun(
        source_id=source.id,
        instrument_id=instrument.id,
        timeframe=timeframe.value,
        broker_symbol=req.broker_symbol,
        filename=req.filename,
        file_sha256=hashlib.sha256(req.raw).hexdigest(),
        status="running",
    )
    session.add(run)
    session.flush()

    try:
        fmt, parsed = read_bars_csv(req.raw)
    except CsvFormatError as exc:
        return _finish(session, run, status="failed", error=str(exc))
    run.file_format = fmt.value

    result = validate_bars(
        parsed,
        timeframe,
        tz_rule,
        InstrumentContext(instrument.symbol, instrument.asset_class, instrument.exchange_timezone),
        now=now,
    )
    report = result.report
    run.rows_read = report["rows_read"]
    run.rows_rejected = report["rows_rejected"]

    new_rows, already, conflicts = _split_against_stored(
        session, result.bars, instrument.id, source.id, timeframe
    )
    for start in range(0, len(new_rows), INSERT_CHUNK):
        chunk = new_rows[start : start + INSERT_CHUNK]
        for row in chunk:
            row["import_run_id"] = run.id
        session.execute(insert(MarketBar).values(chunk).on_conflict_do_nothing())

    run.rows_inserted = len(new_rows)
    run.rows_already_stored = already
    run.rows_conflicting = len(conflicts)
    if conflicts:
        report["conflicts_with_stored"] = conflicts[:MAX_CONFLICT_EXAMPLES]
        report["warnings"].append(
            f"{len(conflicts)} bar(s) differ from bars already stored for this source; "
            "the stored values were kept (never silently overwritten)."
        )
    run.quality_report = report

    if req.broker_symbol:
        session.execute(
            insert(BrokerSymbol)
            .values(
                source_id=source.id, instrument_id=instrument.id, broker_symbol=req.broker_symbol
            )
            .on_conflict_do_nothing()
        )

    if report["rows_valid"] == 0:
        status = "failed"
        error = "No valid bars in file."
    else:
        status = "completed_with_warnings" if report["warnings"] else "completed"
        error = None
    return _finish(session, run, status=status, error=error)


def _finish(session: Session, run: ImportRun, *, status: str, error: str | None) -> ImportRun:
    run.status = status
    run.error = error
    run.finished_at = datetime.now(UTC)
    session.commit()
    return run


def _split_against_stored(
    session: Session, bars: pd.DataFrame, instrument_id: int, source_id: int, tf: Timeframe
) -> tuple[list[dict], int, list[dict]]:
    """Separate new bars from ones already stored (identical) or conflicting (different values)."""
    if bars.empty:
        return [], 0, []
    stored = {
        row.bar_open_utc: row
        for row in session.execute(
            select(
                MarketBar.bar_open_utc,
                MarketBar.open,
                MarketBar.high,
                MarketBar.low,
                MarketBar.close,
            ).where(
                MarketBar.instrument_id == instrument_id,
                MarketBar.source_id == source_id,
                MarketBar.timeframe == tf.value,
                MarketBar.bar_open_utc >= bars["bar_open_utc"].min().to_pydatetime(),
                MarketBar.bar_open_utc <= bars["bar_open_utc"].max().to_pydatetime(),
            )
        )
    }
    new_rows, conflicts, already = [], [], 0
    for b in bars.itertuples(index=False):
        ts = b.bar_open_utc.to_pydatetime()
        prices = {p: Decimal(getattr(b, p)) for p in ("open", "high", "low", "close")}
        existing = stored.get(ts)
        if existing is None:
            new_rows.append(
                {
                    "instrument_id": instrument_id,
                    "source_id": source_id,
                    "timeframe": tf.value,
                    "bar_open_utc": ts,
                    "source_time": b.source_time.to_pydatetime(),
                    **prices,
                    "tick_volume": _int_or_none(b.tick_volume),
                    "real_volume": _int_or_none(b.real_volume),
                    "spread": _int_or_none(b.spread),
                }
            )
        elif all(getattr(existing, p) == v for p, v in prices.items()):
            already += 1
        else:
            conflicts.append(
                {
                    "bar_open_utc": ts.isoformat(),
                    "stored": {p: str(getattr(existing, p)) for p in prices},
                    "file": {p: str(v) for p, v in prices.items()},
                }
            )
    return new_rows, already, conflicts


def _int_or_none(v) -> int | None:
    return None if pd.isna(v) else int(v)


# ---------- queries ----------


def query_bars(
    session: Session,
    *,
    instrument: str,
    timeframe: str,
    source_code: str,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 5000,
    latest: bool = False,
) -> list[MarketBar]:
    """Bars in time order. With latest=True, the most recent `limit` bars (still oldest first)."""
    inst = get_instrument(session, instrument)
    src = get_source(session, source_code)
    tf = parse_timeframe(timeframe)
    stmt = select(MarketBar).where(
        MarketBar.instrument_id == inst.id,
        MarketBar.source_id == src.id,
        MarketBar.timeframe == tf.value,
    )
    if start:
        stmt = stmt.where(MarketBar.bar_open_utc >= start)
    if end:
        stmt = stmt.where(MarketBar.bar_open_utc < end)
    if latest:
        rows = session.scalars(stmt.order_by(MarketBar.bar_open_utc.desc()).limit(limit))
        return list(reversed(list(rows)))
    return list(session.scalars(stmt.order_by(MarketBar.bar_open_utc).limit(limit)))


def coverage(session: Session) -> list[dict]:
    """What is stored: one row per (source, instrument, timeframe) with count and date range."""
    stmt = (
        select(
            DataSource.code,
            DataSource.kind,
            DataSource.timezone_rule,
            DataSource.timezone_verified,
            Instrument.symbol,
            MarketBar.timeframe,
            func.count(),
            func.min(MarketBar.bar_open_utc),
            func.max(MarketBar.bar_open_utc),
        )
        .join(DataSource, DataSource.id == MarketBar.source_id)
        .join(Instrument, Instrument.id == MarketBar.instrument_id)
        .group_by(
            DataSource.id,
            Instrument.id,
            MarketBar.timeframe,
        )
        .order_by(Instrument.id, DataSource.code, MarketBar.timeframe)
    )
    return [
        {
            "source": code,
            "source_kind": kind,
            "timezone_rule": tz,
            "timezone_verified": verified,
            "instrument": symbol,
            "timeframe": tf,
            "bars": n,
            "first_bar_utc": first,
            "last_bar_utc": last,
        }
        for code, kind, tz, verified, symbol, tf, n, first, last in session.execute(stmt)
    ]
