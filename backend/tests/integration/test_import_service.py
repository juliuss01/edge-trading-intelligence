from decimal import Decimal

import pytest
from sqlalchemy import func, select

from edge.market_data import service
from edge.market_data.models import MarketBar
from edge.market_data.synthetic import generate_bars, to_mt5_export
from edge.market_data.timezones import TimezoneRule

pytestmark = pytest.mark.integration


@pytest.fixture
def synthetic_file() -> bytes:
    bars = generate_bars("2026-02-02", "2026-03-30")
    return to_mt5_export(bars, TimezoneRule.parse("NY+7")).encode()


@pytest.fixture
def source(session):
    return service.create_source(
        session, code="synthetic-demo", kind="synthetic", timezone_rule="NY+7"
    )


def _import(session, raw, **kw):
    req = service.ImportRequest(
        raw=raw,
        source_code=kw.get("source", "synthetic-demo"),
        instrument=kw.get("instrument", "US500"),
        timeframe=kw.get("timeframe", "M15"),
        filename="SYNTHETIC_US500_M15.csv",
        broker_symbol=kw.get("broker_symbol"),
    )
    return service.import_bars(session, req)


def _count(session) -> int:
    return session.scalar(select(func.count()).select_from(MarketBar))


def test_import_stores_every_valid_bar_with_provenance(session, source, synthetic_file):
    run = _import(session, synthetic_file, broker_symbol="US500m")
    assert run.status == "completed"
    assert run.rows_inserted == run.rows_read == _count(session)
    assert run.quality_report["timezone_check"]["status"] == "pass"
    bar = session.scalars(select(MarketBar).order_by(MarketBar.bar_open_utc)).first()
    assert bar.import_run_id == run.id
    assert bar.source_id == source.id
    assert bar.source_time.hour == 2  # 19:00 New York Sunday = 02:00 server (NY+7)


def test_reimporting_the_same_file_changes_nothing(session, source, synthetic_file):
    first = _import(session, synthetic_file)
    second = _import(session, synthetic_file)
    assert second.rows_inserted == 0
    assert second.rows_already_stored == first.rows_inserted
    assert _count(session) == first.rows_inserted


def test_conflicting_values_never_overwrite_stored_bars(session, source, synthetic_file):
    _import(session, synthetic_file)
    lines = synthetic_file.decode().splitlines()
    cols = lines[1].split("\t")
    original_close = cols[5]
    cols[5] = f"{float(cols[5]) + 1:.2f}"
    # columns: DATE TIME OPEN HIGH LOW CLOSE ...; keep the row valid (high >= close)
    cols[3] = f"{max(float(cols[3]), float(cols[5])):.2f}"
    changed = "\n".join([lines[0], "\t".join(cols)]) + "\n"

    run = _import(session, changed.encode())
    assert run.rows_conflicting == 1
    assert run.rows_inserted == 0
    assert run.status == "completed_with_warnings"
    stored = session.scalars(select(MarketBar).order_by(MarketBar.bar_open_utc)).first()
    assert stored.close == Decimal(original_close)  # stored value kept
    assert run.quality_report["conflicts_with_stored"][0]["file"]["close"] == cols[5]


def test_unreadable_file_is_recorded_as_a_failed_run(session, source):
    run = _import(session, b"not,a,bar,file\n1,2,3,4\n")
    assert run.status == "failed"
    assert "Unrecognised header" in run.error
    assert _count(session) == 0


def test_unknown_source_or_instrument_is_refused(session, source, synthetic_file):
    with pytest.raises(service.NotFoundError):
        _import(session, synthetic_file, source="nope")
    with pytest.raises(service.NotFoundError):
        _import(session, synthetic_file, instrument="SPX9000")


def test_sources_are_never_mixed(session, source, synthetic_file):
    service.create_source(session, code="other", kind="csv", timezone_rule="NY+7")
    _import(session, synthetic_file)
    _import(session, synthetic_file, source="other")
    a = service.query_bars(
        session, instrument="US500", timeframe="M15", source_code="synthetic-demo"
    )
    b = service.query_bars(session, instrument="US500", timeframe="M15", source_code="other")
    assert len(a) == len(b)
    assert {x.source_id for x in a}.isdisjoint({x.source_id for x in b})


def test_timezone_verified_only_with_a_passing_run_of_that_source(session, source, synthetic_file):
    passing = _import(session, synthetic_file)
    service.create_source(session, code="wrong-clock", kind="synthetic", timezone_rule="UTC")
    failing = _import(session, synthetic_file, source="wrong-clock")
    assert failing.quality_report["timezone_check"]["status"] == "fail"

    with pytest.raises(service.InvalidRequestError, match="did not pass"):
        service.verify_source_timezone(session, "wrong-clock", failing.id)
    with pytest.raises(service.InvalidRequestError, match="not from data source"):
        service.verify_source_timezone(session, "wrong-clock", passing.id)
    with pytest.raises(service.NotFoundError):
        service.verify_source_timezone(session, "synthetic-demo", 999_999)
    assert not service.get_source(session, "wrong-clock").timezone_verified

    src = service.verify_source_timezone(session, "synthetic-demo", passing.id)
    assert src.timezone_verified
