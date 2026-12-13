import pytest

from edge.market_data.synthetic import generate_bars, to_mt5_export
from edge.market_data.timezones import TimezoneRule

pytestmark = pytest.mark.integration


def _create_source(client, **overrides):
    body = {"code": "synthetic-demo", "kind": "synthetic", "timezone_rule": "UTC", **overrides}
    return client.post("/api/v1/data-sources", json=body)


def test_instruments_are_seeded_with_indices_first(client):
    r = client.get("/api/v1/instruments")
    assert r.status_code == 200
    assert [i["symbol"] for i in r.json()[:3]] == ["US500", "USTEC", "US30"]


def test_create_source_validates_input(client):
    assert _create_source(client).status_code == 201
    assert _create_source(client).status_code == 400  # duplicate
    bad_tz = _create_source(client, code="x", timezone_rule="GMT+3")
    assert bad_tz.status_code == 400
    assert "NY+7" in bad_tz.json()["detail"]
    assert _create_source(client, code="y", kind="magic").status_code == 400


def test_upload_then_query_bars(client):
    _create_source(client)
    bars = generate_bars("2026-02-02", "2026-02-07")
    raw = to_mt5_export(bars, TimezoneRule.parse("UTC")).encode()
    r = client.post(
        "/api/v1/market-data/import",
        data={"source": "synthetic-demo", "instrument": "US500", "timeframe": "M15"},
        files={"file": ("SYNTHETIC.csv", raw, "text/csv")},
    )
    assert r.status_code == 201, r.text
    run = r.json()
    assert run["rows_inserted"] == len(bars)
    assert run["quality_report"]["rows_valid"] == len(bars)

    detail = client.get(f"/api/v1/market-data/imports/{run['id']}").json()
    assert detail["quality_report"]["gaps"]["weekend_gaps"] == 0
    listing = client.get("/api/v1/market-data/imports").json()
    assert listing[0]["id"] == run["id"] and listing[0]["quality_report"] is None

    got = client.get(
        "/api/v1/market-data/bars",
        params={
            "instrument": "US500",
            "timeframe": "M15",
            "source": "synthetic-demo",
            "start": "2026-02-03T00:00:00Z",
            "limit": 10,
        },
    )
    assert got.status_code == 200
    body = got.json()
    assert len(body) == 10
    assert body[0]["bar_open_utc"].startswith("2026-02-03T00:00:00")


def test_bars_query_rejects_naive_times_and_unknown_names(client):
    _create_source(client)
    base = {"instrument": "US500", "timeframe": "M15", "source": "synthetic-demo"}
    naive = client.get("/api/v1/market-data/bars", params={**base, "start": "2026-02-03T00:00"})
    assert naive.status_code == 400
    assert (
        client.get("/api/v1/market-data/bars", params={**base, "timeframe": "M7"}).status_code
        == 400
    )
    assert (
        client.get("/api/v1/market-data/bars", params={**base, "source": "nope"}).status_code == 404
    )


def test_coverage_imports_listing_and_latest_bars(client):
    _create_source(client)
    bars = generate_bars("2026-02-02", "2026-02-07")
    raw = to_mt5_export(bars, TimezoneRule.parse("UTC")).encode()
    client.post(
        "/api/v1/market-data/import",
        data={"source": "synthetic-demo", "instrument": "US500", "timeframe": "M15"},
        files={"file": ("SYNTHETIC.csv", raw, "text/csv")},
    )
    cov = client.get("/api/v1/market-data/coverage").json()
    assert len(cov) == 1
    assert cov[0]["instrument"] == "US500" and cov[0]["source_kind"] == "synthetic"
    assert cov[0]["bars"] == len(bars)

    run = client.get("/api/v1/market-data/imports").json()[0]
    assert (run["source_code"], run["instrument_symbol"]) == ("synthetic-demo", "US500")

    base = {"instrument": "US500", "timeframe": "M15", "source": "synthetic-demo", "limit": 3}
    latest = client.get("/api/v1/market-data/bars", params={**base, "latest": True}).json()
    times = [b["bar_open_utc"] for b in latest]
    assert times == sorted(times)  # still oldest first
    assert times[-1] == cov[0]["last_bar_utc"]
