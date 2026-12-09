import pytest

from edge.market_data.csv_formats import CsvFormat, CsvFormatError, read_bars_csv

MT5 = (
    "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n"
    "2026.01.15\t16:30:00\t5000.10\t5004.00\t4999.00\t5003.25\t812\t0\t5\n"
)


def test_mt5_export_is_detected_and_normalised():
    fmt, df = read_bars_csv(MT5.encode())
    assert fmt is CsvFormat.MT5_EXPORT
    row = df.iloc[0].to_dict()
    assert row == {
        "line": 2,
        "time": "2026-01-15 16:30:00",
        "open": "5000.10",  # kept as text so it can be stored exactly
        "high": "5004.00",
        "low": "4999.00",
        "close": "5003.25",
        "tick_volume": "812",
        "real_volume": "0",
        "spread": "5",
    }


def test_mt5_export_in_utf16_with_bom():
    _, df = read_bars_csv(MT5.encode("utf-16"))
    assert df.iloc[0]["close"] == "5003.25"


def test_mt5_daily_export_without_time_column():
    raw = "<DATE>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\n2026.01.15\t1\t2\t0.5\t1.5\n"
    _, df = read_bars_csv(raw.encode())
    assert df.iloc[0]["time"] == "2026-01-15 00:00:00"
    assert df.iloc[0]["tick_volume"] is None


def test_edge_csv_with_optional_columns_missing():
    fmt, df = read_bars_csv(b"time,open,high,low,close\n2026-01-15 16:30,1,2,0.5,1.5\n")
    assert fmt is CsvFormat.EDGE
    assert df.iloc[0]["spread"] is None
    assert df.iloc[0]["line"] == 2


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (b"", "empty"),
        (b"a,b,c\n1,2,3\n", "Unrecognised header"),
        (b"time,open,high,low\n2026-01-15 16:30,1,2,0.5\n", "missing column"),
    ],
)
def test_bad_files_raise_clear_errors(raw, message):
    with pytest.raises(CsvFormatError, match=message):
        read_bars_csv(raw)
