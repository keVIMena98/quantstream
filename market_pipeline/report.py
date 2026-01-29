"""Reporting module: Generate human-readable Markdown reports."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from market_pipeline.config import REPORTS_DIR
from market_pipeline.quality_checks import CheckResult

logger = logging.getLogger(__name__)


def generate_summary(df: pd.DataFrame, results: list[CheckResult]) -> str:
    """
    Generate summary section of the report.

    Args:
        df: OHLCV DataFrame
        results: List of check results

    Returns:
        Markdown string for summary section
    """
    passed = sum(1 for r in results if r.status == "PASS")
    failed = sum(1 for r in results if r.status == "FAIL")
    warned = sum(1 for r in results if r.status == "WARN")
    total = len(results)

    # Time range
    if "timestamp" in df.columns and not df.empty:
        min_ts = df["timestamp"].min()
        max_ts = df["timestamp"].max()
        time_range = f"{min_ts.strftime('%Y-%m-%d %H:%M')} → {max_ts.strftime('%Y-%m-%d %H:%M')} UTC"
    else:
        time_range = "N/A"

    lines = [
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| **Rows** | {len(df):,} |",
        f"| **Time Range** | {time_range} |",
        f"| **Checks Passed** | {passed}/{total} |",
        f"| **Checks Failed** | {failed}/{total} |",
        f"| **Warnings** | {warned} |",
        "",
    ]

    return "\n".join(lines)


def generate_checks_table(results: list[CheckResult]) -> str:
    """
    Generate markdown table of check results.

    Args:
        results: List of check results

    Returns:
        Markdown table string
    """
    STATUS_ICONS = {
        "PASS": "✅",
        "FAIL": "❌",
        "WARN": "⚠️",
    }

    lines = [
        "## Check Results",
        "",
        "| Check | Dimension | Status | Details |",
        "|-------|-----------|--------|---------|",
    ]

    for r in results:
        icon = STATUS_ICONS.get(r.status, "")
        status_text = f"{icon} {r.status}"
        # Truncate details if too long
        details = r.details[:80] + "..." if len(r.details) > 80 else r.details
        lines.append(f"| {r.name} | {r.dimension} | {status_text} | {details} |")

    lines.append("")
    return "\n".join(lines)


def generate_gap_appendix(results: list[CheckResult]) -> str:
    """
    Generate appendix with gap and outlier details.

    Args:
        results: List of check results

    Returns:
        Markdown string for appendix
    """
    appendix_parts = []

    # Find frequency check result
    freq_check = next(
        (r for r in results if r.name == "Expected Frequency"),
        None,
    )

    if freq_check and freq_check.metrics.get("gaps"):
        gaps = freq_check.metrics["gaps"]
        gap_lines = ["## Appendix: Gap Details", ""]
        for gap in gaps[:20]:  # Limit to 20 gaps
            gap_lines.append(f"- {gap['start']} → {gap['end']} ({gap['duration']})")
        gap_lines.append("")
        appendix_parts.append("\n".join(gap_lines))

    # Find outlier check result
    outlier_check = next(
        (r for r in results if r.name == "Outlier Detection"),
        None,
    )

    if outlier_check and outlier_check.status != "PASS":
        outlier_count = outlier_check.metrics.get("outliers", 0)
        if outlier_count > 0:
            appendix_parts.append(
                f"## Appendix: Outliers\n\n"
                f"Detected {outlier_count} outlier(s) with returns beyond "
                f"{outlier_check.metrics.get('z_threshold', 5)} standard deviations.\n"
            )

    return "\n".join(appendix_parts) if appendix_parts else ""


def generate_report(
    symbol: str,
    df: pd.DataFrame,
    results: list[CheckResult],
    date: str | None = None,
) -> Path:
    """
    Generate full Markdown report.

    Args:
        symbol: Trading pair symbol
        df: OHLCV DataFrame
        results: List of check results
        date: Date for filename (defaults to today)

    Returns:
        Path to saved report file
    """
    if date is None:
        date = datetime.now(timezone.utc).strftime("%Y%m%d")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # Build report content
    lines = [
        f"# Data Quality Report: {symbol.upper()}",
        "",
        f"**Generated**: {now}",
        "",
        generate_summary(df, results),
        generate_checks_table(results),
    ]

    # Add appendix if there are issues
    appendix = generate_gap_appendix(results)
    if appendix:
        lines.append(appendix)

    content = "\n".join(lines)

    # Save report
    filename = f"{symbol.lower()}_{date}.md"
    filepath = REPORTS_DIR / filename
    filepath.write_text(content)

    logger.info(f"Generated report: {filepath}")
    return filepath


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from market_pipeline.transform import load_processed
    from market_pipeline.quality_checks import run_checks
    from market_pipeline.config import SYMBOLS

    for symbol in SYMBOLS:
        df = load_processed(symbol)
        if not df.empty:
            results = run_checks(df, symbol)
            report_path = generate_report(symbol, df, results)
            print(f"Report saved to: {report_path}")
