"""Readers for the CSV formats EDGE accepts. They parse text only; all checks live in validation.py.

Supported formats (detected from the header line):

1. **MT5 "Export Bars"** (View → Symbols → Bars → Export), tab separated::

       <DATE>  <TIME>  <OPEN>  <HIGH>  <LOW>  <CLOSE>  <TICKVOL>  <VOL>  <SPREAD>
       2024.01.02  09:30:00  4745.20  4751.10  4740.00  4749.80  812  0  5

   ``<TIME>`` may be missing for daily bars.

2. **EDGE CSV**, comma separated, for data from other tools::

       time,open,high,low,close,tick_volume,real_volume,spread
       2024-01-02 09:30:00,4745.20,4751.10,4740.00,4749.80,812,0,5

   ``tick_volume``, ``real_volume`` and ``spread`` are optional.

In both formats timestamps are *naive*: their timezone comes from the data source's
timezone rule, never from guessing.

Output: a DataFrame of strings with columns ``line, time, open, high, low, close,
tick_volume, real_volume, spread`` (missing optional values are None). Prices stay as
text so they can be stored exactly as NUMERIC.
"""

import csv
import io
from enum import StrEnum

import pandas as pd

OUTPUT_COLUMNS = [
    "line",
    "time",
    "open",
    "high",
    "low",
    "close",
    "tick_volume",
    "real_volume",
    "spread",
]


class CsvFormat(StrEnum):
    MT5_EXPORT = "mt5_export"
    EDGE = "edge"


class CsvFormatError(ValueError):
    pass


def decode(raw: bytes) -> str:
    """MT5 can write UTF-16 (with BOM) or UTF-8; handle both."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CsvFormatError("File is not valid UTF-8 or UTF-16 text.") from exc


def _sniff_delimiter(header: str) -> str:
    try:
        return csv.Sniffer().sniff(header, delimiters="\t,;").delimiter
    except csv.Error as exc:
        raise CsvFormatError("Could not detect the column separator (tab, comma or ;).") from exc


def read_bars_csv(raw: bytes) -> tuple[CsvFormat, pd.DataFrame]:
    text = decode(raw)
    lines = text.splitlines()
    if not lines or not lines[0].strip():
        raise CsvFormatError("File is empty.")

    header_line = lines[0]
    delimiter = _sniff_delimiter(header_line)
    df = pd.read_csv(
        io.StringIO(text),
        sep=delimiter,
        dtype=str,
        keep_default_na=False,
        skip_blank_lines=True,
    )
    df.columns = [c.strip() for c in df.columns]
    # Line numbers as a person sees them in a text editor (header is line 1).
    df.insert(0, "line", range(2, len(df) + 2))

    if df.columns[1].upper() == "<DATE>":
        return CsvFormat.MT5_EXPORT, _from_mt5(df)
    if "time" in [c.lower() for c in df.columns]:
        return CsvFormat.EDGE, _from_edge(df)
    raise CsvFormatError(
        "Unrecognised header. Expected MT5 'Export Bars' columns (<DATE>, <TIME>, <OPEN>…) "
        "or EDGE columns (time, open, high, low, close)."
    )


def _require(df: pd.DataFrame, cols: list[str], fmt: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise CsvFormatError(f"{fmt} file is missing column(s): {', '.join(missing)}")


def _from_mt5(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns={c: c.upper() for c in df.columns if c != "line"})
    _require(df, ["<DATE>", "<OPEN>", "<HIGH>", "<LOW>", "<CLOSE>"], "MT5 export")
    date = df["<DATE>"].str.strip().str.replace(".", "-", regex=False)
    time = df["<TIME>"].str.strip() if "<TIME>" in df.columns else "00:00:00"
    out = pd.DataFrame(
        {
            "line": df["line"],
            "time": date + " " + time,
            "open": df["<OPEN>"],
            "high": df["<HIGH>"],
            "low": df["<LOW>"],
            "close": df["<CLOSE>"],
            "tick_volume": df.get("<TICKVOL>"),
            "real_volume": df.get("<VOL>"),
            "spread": df.get("<SPREAD>"),
        }
    )
    return _normalise(out)


def _from_edge(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns={c: c.lower() for c in df.columns if c != "line"})
    _require(df, ["time", "open", "high", "low", "close"], "EDGE CSV")
    out = pd.DataFrame({c: df.get(c) for c in OUTPUT_COLUMNS})
    return _normalise(out)


def _normalise(df: pd.DataFrame) -> pd.DataFrame:
    for col in OUTPUT_COLUMNS[1:]:
        if col in df and df[col] is not None:
            df[col] = (
                df[col]
                .astype("object")
                .map(lambda v: v.strip() if isinstance(v, str) and v.strip() else None)
            )
        else:
            df[col] = None
    return df[OUTPUT_COLUMNS].reset_index(drop=True)
