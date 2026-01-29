"""CLI interface for QuantStream pipeline."""

import argparse
import logging
import sys

from market_pipeline.config import DEFAULT_DAYS, SYMBOLS


def setup_logging(verbose: bool = False) -> None:
    """Configure logging based on verbosity."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def cmd_ingest(args: argparse.Namespace) -> int:
    """Run ingestion for specified symbols."""
    from market_pipeline.ingest import ingest_market_data

    symbols = args.symbols if args.symbols else SYMBOLS
    results = ingest_market_data(symbols=symbols, days=args.days)

    success = sum(1 for v in results.values() if v is not None)
    print(f"Ingested {success}/{len(results)} symbols successfully")

    for symbol, path in results.items():
        status = f"✅ {path}" if path else "❌ Failed"
        print(f"  {symbol}: {status}")

    return 0 if success == len(results) else 1


def cmd_transform(args: argparse.Namespace) -> int:
    """Transform raw data for a symbol."""
    from market_pipeline.transform import transform_and_save

    symbols = args.symbols if args.symbols else SYMBOLS

    for symbol in symbols:
        path = transform_and_save(symbol)
        print(f"✅ Transformed {symbol} → {path}")

    return 0


def cmd_check(args: argparse.Namespace) -> int:
    """Run quality checks for a symbol."""
    from market_pipeline.transform import load_processed
    from market_pipeline.quality_checks import run_checks

    symbols = args.symbols if args.symbols else SYMBOLS
    exit_code = 0

    for symbol in symbols:
        df = load_processed(symbol)

        if df.empty:
            print(f"⚠️ No data for {symbol}")
            continue

        results = run_checks(df, symbol)

        print(f"\n{symbol.upper()} Quality Checks:")
        for r in results:
            icon = {"PASS": "✅", "FAIL": "❌", "WARN": "⚠️"}.get(r.status, "")
            print(f"  {icon} [{r.dimension}] {r.name}: {r.details}")

            if r.status == "FAIL":
                exit_code = 1

    return exit_code


def cmd_report(args: argparse.Namespace) -> int:
    """Generate quality report for a symbol."""
    from market_pipeline.transform import load_processed
    from market_pipeline.quality_checks import run_checks
    from market_pipeline.report import generate_report

    symbols = args.symbols if args.symbols else SYMBOLS

    for symbol in symbols:
        df = load_processed(symbol)

        if df.empty:
            print(f"⚠️ No data for {symbol}")
            continue

        results = run_checks(df, symbol)
        report_path = generate_report(symbol, df, results)
        print(f"✅ Report generated: {report_path}")

    return 0


def cmd_run(args: argparse.Namespace) -> int:
    """Run full pipeline: ingest → transform → check → report."""
    from market_pipeline.ingest import ingest_market_data
    from market_pipeline.transform import transform_and_save, load_processed
    from market_pipeline.quality_checks import run_checks
    from market_pipeline.report import generate_report

    symbols = args.symbols if args.symbols else SYMBOLS

    print(f"🚀 Running full pipeline for {symbols}")
    print()

    # Step 1: Ingest
    print("📥 Step 1: Ingesting data...")
    results = ingest_market_data(symbols=symbols, days=args.days)
    for symbol, path in results.items():
        status = "✅" if path else "❌"
        print(f"  {status} {symbol}")

    # Step 2: Transform
    print("\n🔄 Step 2: Transforming data...")
    for symbol in symbols:
        if results.get(symbol):
            path = transform_and_save(symbol)
            print(f"  ✅ {symbol} → {path.name}")

    # Step 3: Check & Report
    print("\n📊 Step 3: Running checks and generating reports...")
    for symbol in symbols:
        df = load_processed(symbol)
        if not df.empty:
            check_results = run_checks(df, symbol)
            report_path = generate_report(symbol, df, check_results)

            passed = sum(1 for r in check_results if r.status == "PASS")
            total = len(check_results)
            print(f"  ✅ {symbol}: {passed}/{total} checks passed → {report_path.name}")

    print("\n✨ Pipeline complete!")
    return 0


def main() -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="quantstream",
        description="Market data pipeline with quality checks",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # Ingest command
    ingest_parser = subparsers.add_parser("ingest", help="Fetch raw market data")
    ingest_parser.add_argument(
        "--symbols",
        nargs="+",
        help="Symbols to fetch (default: btcusdt ethusdt)",
    )
    ingest_parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS,
        help=f"Days of data to fetch (default: {DEFAULT_DAYS})",
    )
    ingest_parser.set_defaults(func=cmd_ingest)

    # Transform command
    transform_parser = subparsers.add_parser("transform", help="Transform raw data")
    transform_parser.add_argument(
        "--symbols",
        nargs="+",
        help="Symbols to transform",
    )
    transform_parser.set_defaults(func=cmd_transform)

    # Check command
    check_parser = subparsers.add_parser("check", help="Run quality checks")
    check_parser.add_argument(
        "--symbols",
        nargs="+",
        help="Symbols to check",
    )
    check_parser.set_defaults(func=cmd_check)

    # Report command
    report_parser = subparsers.add_parser("report", help="Generate quality report")
    report_parser.add_argument(
        "--symbols",
        nargs="+",
        help="Symbols to report on",
    )
    report_parser.set_defaults(func=cmd_report)

    # Run command (full pipeline)
    run_parser = subparsers.add_parser("run", help="Run full pipeline")
    run_parser.add_argument(
        "--symbols",
        nargs="+",
        help="Symbols to process",
    )
    run_parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS,
        help=f"Days of data to fetch (default: {DEFAULT_DAYS})",
    )
    run_parser.set_defaults(func=cmd_run)

    args = parser.parse_args()
    setup_logging(args.verbose)

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
