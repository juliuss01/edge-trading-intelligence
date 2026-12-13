from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from edge.core.config import get_settings
from edge.database.session import get_session
from edge.market_data import service
from edge.market_data.models import DataSource, ImportRun, Instrument
from edge.market_data.timezones import InvalidTimezoneRule

router = APIRouter(tags=["market data"])
SessionDep = Annotated[Session, Depends(get_session)]


class InstrumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    symbol: str
    name: str
    asset_class: str
    is_primary: bool
    exchange_timezone: str | None


class DataSourceIn(BaseModel):
    code: str
    kind: str
    timezone_rule: str
    broker: str | None = None
    description: str | None = None


class DataSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    code: str
    kind: str
    broker: str | None
    timezone_rule: str
    timezone_verified: bool
    description: str | None


class ImportRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    source_code: str
    source_kind: str
    instrument_symbol: str
    timeframe: str
    filename: str | None
    file_format: str | None
    broker_symbol: str | None
    rows_read: int
    rows_inserted: int
    rows_already_stored: int
    rows_conflicting: int
    rows_rejected: int
    error: str | None
    started_at: datetime
    finished_at: datetime | None
    quality_report: dict | None = None


class CoverageOut(BaseModel):
    source: str
    source_kind: str
    timezone_rule: str
    timezone_verified: bool
    instrument: str
    timeframe: str
    bars: int
    first_bar_utc: datetime
    last_bar_utc: datetime


class BarOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    bar_open_utc: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    tick_volume: int | None
    real_volume: int | None
    spread: int | None


def _bad_request(exc: Exception) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))


def _not_found(exc: Exception) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/instruments", response_model=list[InstrumentOut])
def list_instruments(session: SessionDep):
    return session.scalars(
        select(Instrument).order_by(Instrument.is_primary.desc(), Instrument.id)
    ).all()


@router.get("/data-sources", response_model=list[DataSourceOut])
def list_sources(session: SessionDep):
    return session.scalars(select(DataSource).order_by(DataSource.id)).all()


@router.post("/data-sources", response_model=DataSourceOut, status_code=201)
def create_source(body: DataSourceIn, session: SessionDep):
    try:
        return service.create_source(session, **body.model_dump())
    except (service.InvalidRequestError, InvalidTimezoneRule) as exc:
        raise _bad_request(exc) from exc


@router.post("/market-data/import", response_model=ImportRunOut, status_code=201)
def import_market_data(
    session: SessionDep,
    file: Annotated[UploadFile, File(description="MT5 'Export Bars' file or EDGE CSV")],
    source: Annotated[str, Form(description="Data source code")],
    instrument: Annotated[str, Form(description="Canonical instrument, e.g. US500")],
    timeframe: Annotated[str, Form(description="M5, M15, M30, H1, H4 or D1")],
    broker_symbol: Annotated[str | None, Form()] = None,
):
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    raw = file.file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            detail=(
                f"File larger than {get_settings().max_upload_mb} MB; "
                "use the command-line importer."
            ),
        )
    req = service.ImportRequest(
        raw=raw,
        source_code=source,
        instrument=instrument,
        timeframe=timeframe,
        filename=file.filename,
        broker_symbol=broker_symbol,
    )
    try:
        return service.import_bars(session, req)
    except service.NotFoundError as exc:
        raise _not_found(exc) from exc
    except service.InvalidRequestError as exc:
        raise _bad_request(exc) from exc


@router.get("/market-data/imports", response_model=list[ImportRunOut])
def list_imports(session: SessionDep, limit: Annotated[int, Query(ge=1, le=200)] = 50):
    runs = session.scalars(
        select(ImportRun)
        .options(selectinload(ImportRun.source), selectinload(ImportRun.instrument))
        .order_by(ImportRun.id.desc())
        .limit(limit)
    ).all()
    # The list stays light; fetch one run for its full quality report.
    return [
        ImportRunOut.model_validate(r).model_copy(update={"quality_report": None}) for r in runs
    ]


@router.get("/market-data/imports/{run_id}", response_model=ImportRunOut)
def get_import(run_id: int, session: SessionDep):
    run = session.get(ImportRun, run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Import run {run_id} not found.")
    return run


@router.get("/market-data/bars", response_model=list[BarOut])
def get_bars(
    session: SessionDep,
    instrument: str,
    timeframe: str,
    source: Annotated[str, Query(description="Data source code; sources are never mixed")],
    start: datetime | None = None,
    end: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=50_000)] = 5000,
    latest: Annotated[bool, Query(description="Return the most recent `limit` bars")] = False,
):
    for name, value in (("start", start), ("end", end)):
        if value is not None and value.tzinfo is None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                detail=f"'{name}' must include a timezone, e.g. 2024-01-02T00:00:00Z",
            )
    try:
        return service.query_bars(
            session,
            instrument=instrument,
            timeframe=timeframe,
            source_code=source,
            start=start,
            end=end,
            limit=limit,
            latest=latest,
        )
    except service.NotFoundError as exc:
        raise _not_found(exc) from exc
    except service.InvalidRequestError as exc:
        raise _bad_request(exc) from exc


@router.get("/market-data/coverage", response_model=list[CoverageOut])
def get_coverage(session: SessionDep):
    """Which bars are stored, per data source, instrument and timeframe."""
    return service.coverage(session)
