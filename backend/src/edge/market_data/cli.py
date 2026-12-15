"""Command-line tool for market data. Run `uv run edge-data --help`.

Examples (PowerShell, from the backend folder):

    uv run edge-data instruments
    uv run edge-data add-source exness-real --kind mt5 --broker Exness --timezone UTC
    uv run edge-data import ..\\data\\raw\\US500m_M15.csv --source exness-real `
        --instrument US500 --timeframe M15 --broker-symbol US500m
    uv run edge-data report 1
    uv run edge-data verify-source exness-real --run 1
    uv run edge-data make-synthetic ..\\data\\samples\\SYNTHETIC_US500_M15_NY+7.csv
"""

import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import select

from edge.database.session import _session_factory
from edge.market_data import service
from edge.market_data.models import DataSource, ImportRun, Instrument
from edge.market_data.timezones import InvalidTimezoneRule


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="edge-data", description="EDGE market data tools")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("instruments", help="List canonical instruments")
    sub.add_parser("sources", help="List data sources")

    p = sub.add_parser("add-source", help="Register a data source")
    p.add_argument("code", help="Short unique name, e.g. exness-real")
    p.add_argument("--kind", required=True, choices=["mt5", "csv", "api", "synthetic"])
    p.add_argument("--timezone", required=True, help="UTC, NY+7, or an IANA zone name")
    p.add_argument("--broker")
    p.add_argument("--description")

    p = sub.add_parser("import", help="Import a bars CSV file")
    p.add_argument("file", type=Path)
    p.add_argument("--source", required=True)
    p.add_argument("--instrument", required=True, help="Canonical symbol, e.g. US500")
    p.add_argument("--timeframe", required=True, help="M5, M15, M30, H1, H4 or D1")
    p.add_argument("--broker-symbol", help="The broker's own name, e.g. US500m")

    p = sub.add_parser("make-synthetic", help="Write a SYNTHETIC (fake) MT5-format file for demos")
    p.add_argument("output", type=Path)
    p.add_argument("--start", default="2026-02-02", help="UTC start date")
    p.add_argument("--end", default="2026-03-30", help="UTC end date (exclusive)")
    p.add_argument("--timezone", default="NY+7", help="Server clock to write timestamps in")

    p = sub.add_parser(
        "verify-source", help="Mark a source's timezone as verified by a passing import run"
    )
    p.add_argument("code")
    p.add_argument("--run", type=int, required=True, help="Import run whose check passed")

    p = sub.add_parser("report", help="Show the quality report of an import run")
    p.add_argument("run_id", type=int)

    args = parser.parse_args(argv)
    if args.command == "make-synthetic":
        return _make_synthetic(args)
    session = _session_factory()()
    try:
        return _run(args, session)
    except (service.NotFoundError, service.InvalidRequestError, InvalidTimezoneRule) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        session.close()


def _run(args, session) -> int:
    if args.command == "instruments":
        for i in session.scalars(select(Instrument).order_by(Instrument.id)):
            flag = "primary" if i.is_primary else "secondary"
            print(f"{i.symbol:8} {i.asset_class:6} {flag:9} {i.name}")
    elif args.command == "sources":
        for s in session.scalars(select(DataSource).order_by(DataSource.id)):
            verified = "verified" if s.timezone_verified else "UNVERIFIED"
            print(f"{s.code:24} {s.kind:9} tz={s.timezone_rule} ({verified}) {s.broker or ''}")
    elif args.command == "add-source":
        src = service.create_source(
            session,
            code=args.code,
            kind=args.kind,
            timezone_rule=args.timezone,
            broker=args.broker,
            description=args.description,
        )
        print(f"Created data source {src.code!r} (timezone rule {src.timezone_rule}).")
    elif args.command == "verify-source":
        src = service.verify_source_timezone(session, args.code, args.run)
        print(
            f"Data source {src.code!r}: timezone rule {src.timezone_rule} marked verified "
            f"(evidence: import run {args.run})."
        )
    elif args.command == "import":
        if not args.file.is_file():
            print(f"Error: file not found: {args.file}", file=sys.stderr)
            return 1
        run = service.import_bars(
            session,
            service.ImportRequest(
                raw=args.file.read_bytes(),
                source_code=args.source,
                instrument=args.instrument,
                timeframe=args.timeframe,
                filename=args.file.name,
                broker_symbol=args.broker_symbol,
            ),
        )
        _print_run(run)
        return 0 if run.status != "failed" else 2
    elif args.command == "report":
        run = session.get(ImportRun, args.run_id)
        if run is None:
            print(f"Error: import run {args.run_id} not found.", file=sys.stderr)
            return 1
        _print_run(run)
        print(json.dumps(run.quality_report, indent=2))
    return 0


def _make_synthetic(args) -> int:
    from edge.market_data.synthetic import generate_bars, to_mt5_export
    from edge.market_data.timezones import TimezoneRule

    if not args.output.name.startswith("SYNTHETIC"):
        print("Error: synthetic files must be named SYNTHETIC_*.", file=sys.stderr)
        return 1
    bars = generate_bars(args.start, args.end)
    args.output.write_text(to_mt5_export(bars, TimezoneRule.parse(args.timezone)), newline="")
    print(f"Wrote {len(bars)} SYNTHETIC bars to {args.output} (server clock {args.timezone}).")
    return 0


def _print_run(run: ImportRun) -> None:
    print(f"Import run {run.id}: {run.status}")
    if run.error:
        print(f"  error: {run.error}")
    print(
        f"  read {run.rows_read} | inserted {run.rows_inserted} | already stored "
        f"{run.rows_already_stored} | conflicting {run.rows_conflicting} | "
        f"rejected {run.rows_rejected}"
    )
    report = run.quality_report or {}
    for w in report.get("warnings", []):
        print(f"  warning: {w}")
    tz = report.get("timezone_check", {})
    if tz:
        print(f"  timezone check: {tz.get('status')}")


if __name__ == "__main__":
    sys.exit(main())
