"""Quality checks module: Time-series focused data validation."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd

from market_pipeline.config import (
    EXPECTED_FREQUENCY,
    MAX_PRICE,
    MAX_VOLUME,
    OUTLIER_Z_THRESHOLD,
    REQUIRED_COLUMNS,
)

logger = logging.getLogger(__name__)


@dataclass
class CheckResult:
    """Result of a single data quality check."""

    name: str
    status: Literal["PASS", "FAIL", "WARN"]
    dimension: Literal["Completeness", "Validity", "Consistency", "Uniqueness"]
    details: str
    metrics: dict = field(default_factory=dict)


# === Completeness Checks ===


def check_no_nulls(df: pd.DataFrame, columns: list[str] | None = None) -> CheckResult:
    """
    Verify no nulls in key columns.

    Args:
        df: OHLCV DataFrame
        columns: Columns to check (defaults to REQUIRED_COLUMNS)
    """
    if columns is None:
        columns = REQUIRED_COLUMNS

    null_counts = {}
    for col in columns:
        if col in df.columns:
            null_counts[col] = int(df[col].isna().sum())

    total_nulls = sum(null_counts.values())

    if total_nulls == 0:
        return CheckResult(
            name="No Nulls in Key Columns",
            status="PASS",
            dimension="Completeness",
            details="All key columns have no null values",
            metrics={"null_counts": null_counts},
        )
    else:
        return CheckResult(
            name="No Nulls in Key Columns",
            status="FAIL",
            dimension="Completeness",
            details=f"Found {total_nulls} null values in key columns",
            metrics={"null_counts": null_counts},
        )


def check_expected_frequency(
    df: pd.DataFrame,
    freq: str | None = None,
) -> CheckResult:
    """
    Detect gaps larger than expected frequency.

    Args:
        df: OHLCV DataFrame with timestamp column
        freq: Expected frequency (e.g., '1h', '1d')
    """
    if freq is None:
        freq = EXPECTED_FREQUENCY

    if "timestamp" not in df.columns or len(df) < 2:
        return CheckResult(
            name="Expected Frequency",
            status="WARN",
            dimension="Completeness",
            details="Insufficient data to check frequency",
            metrics={"row_count": len(df)},
        )

    # Calculate time differences
    df_sorted = df.sort_values("timestamp")
    time_diffs = df_sorted["timestamp"].diff()

    # Parse expected frequency to timedelta
    freq_td = pd.Timedelta(freq)
    tolerance = freq_td * 1.5  # Allow 50% tolerance

    # Find gaps exceeding tolerance
    gaps = time_diffs[time_diffs > tolerance]
    gap_details = []

    for idx in gaps.index:
        start = df_sorted.loc[idx - 1, "timestamp"] if idx > 0 else None
        end = df_sorted.loc[idx, "timestamp"]
        gap_duration = time_diffs.loc[idx]
        if start is not None:
            gap_details.append({
                "start": start.isoformat(),
                "end": end.isoformat(),
                "duration": str(gap_duration),
            })

    if len(gaps) == 0:
        return CheckResult(
            name="Expected Frequency",
            status="PASS",
            dimension="Completeness",
            details=f"No gaps exceeding {freq} frequency",
            metrics={"gap_count": 0, "expected_freq": freq},
        )
    elif len(gaps) <= 3:
        return CheckResult(
            name="Expected Frequency",
            status="WARN",
            dimension="Completeness",
            details=f"{len(gaps)} gaps exceeding {freq} frequency",
            metrics={
                "gap_count": len(gaps),
                "expected_freq": freq,
                "gaps": gap_details[:10],
            },
        )
    else:
        return CheckResult(
            name="Expected Frequency",
            status="FAIL",
            dimension="Completeness",
            details=f"{len(gaps)} gaps exceeding {freq} frequency",
            metrics={
                "gap_count": len(gaps),
                "expected_freq": freq,
                "gaps": gap_details[:10],
            },
        )


# === Validity Checks ===


def check_ohlc_relationships(df: pd.DataFrame) -> CheckResult:
    """
    Verify OHLC relationships: low <= open, close and high >= open, close.
    """
    required = ["open", "high", "low", "close"]
    if not all(col in df.columns for col in required):
        return CheckResult(
            name="OHLC Relationships",
            status="WARN",
            dimension="Validity",
            details="Missing required OHLC columns",
        )

    # Check: low should be <= min(open, close)
    # Check: high should be >= max(open, close)
    violations = (
        (df["low"] > df["open"])
        | (df["low"] > df["close"])
        | (df["high"] < df["open"])
        | (df["high"] < df["close"])
    )

    violation_count = int(violations.sum())

    if violation_count == 0:
        return CheckResult(
            name="OHLC Relationships",
            status="PASS",
            dimension="Validity",
            details="All bars satisfy OHLC relationships",
            metrics={"violations": 0},
        )
    else:
        return CheckResult(
            name="OHLC Relationships",
            status="FAIL",
            dimension="Validity",
            details=f"{violation_count} bars violate OHLC relationships",
            metrics={"violations": violation_count},
        )


def check_value_ranges(
    df: pd.DataFrame,
    max_price: float | None = None,
    max_volume: float | None = None,
) -> CheckResult:
    """
    Check that prices and volumes are within reasonable bounds.
    """
    if max_price is None:
        max_price = MAX_PRICE
    if max_volume is None:
        max_volume = MAX_VOLUME

    issues = []

    # Check for negative values
    for col in ["open", "high", "low", "close"]:
        if col in df.columns:
            negative_count = int((df[col] < 0).sum())
            if negative_count > 0:
                issues.append(f"{col}: {negative_count} negative values")

    if "volume" in df.columns:
        negative_vol = int((df["volume"] < 0).sum())
        if negative_vol > 0:
            issues.append(f"volume: {negative_vol} negative values")

    # Check for values exceeding max
    for col in ["open", "high", "low", "close"]:
        if col in df.columns:
            exceeds = int((df[col] > max_price).sum())
            if exceeds > 0:
                issues.append(f"{col}: {exceeds} values exceed {max_price}")

    if "volume" in df.columns:
        exceeds_vol = int((df["volume"] > max_volume).sum())
        if exceeds_vol > 0:
            issues.append(f"volume: {exceeds_vol} values exceed {max_volume}")

    if not issues:
        return CheckResult(
            name="Value Ranges",
            status="PASS",
            dimension="Validity",
            details="All values within expected ranges",
            metrics={"max_price": max_price, "max_volume": max_volume},
        )
    else:
        return CheckResult(
            name="Value Ranges",
            status="FAIL",
            dimension="Validity",
            details="; ".join(issues),
            metrics={"issues": issues},
        )


def check_outliers(
    df: pd.DataFrame,
    z_threshold: float | None = None,
) -> CheckResult:
    """
    Flag bars where log return exceeds z_threshold standard deviations.
    """
    if z_threshold is None:
        z_threshold = OUTLIER_Z_THRESHOLD

    if "close" not in df.columns or len(df) < 10:
        return CheckResult(
            name="Outlier Detection",
            status="WARN",
            dimension="Consistency",
            details="Insufficient data for outlier detection",
        )

    # Calculate log returns
    returns = np.log(df["close"] / df["close"].shift(1))
    returns = returns.dropna()

    if len(returns) == 0 or returns.std() == 0:
        return CheckResult(
            name="Outlier Detection",
            status="WARN",
            dimension="Consistency",
            details="Cannot compute z-scores (zero variance)",
        )

    # Compute z-scores
    z_scores = np.abs((returns - returns.mean()) / returns.std())
    outliers = z_scores[z_scores > z_threshold]

    outlier_count = len(outliers)

    if outlier_count == 0:
        return CheckResult(
            name="Outlier Detection",
            status="PASS",
            dimension="Consistency",
            details=f"No outliers beyond {z_threshold} std devs",
            metrics={"z_threshold": z_threshold, "outliers": 0},
        )
    elif outlier_count <= 3:
        return CheckResult(
            name="Outlier Detection",
            status="WARN",
            dimension="Consistency",
            details=f"{outlier_count} outliers beyond {z_threshold} std devs",
            metrics={"z_threshold": z_threshold, "outliers": outlier_count},
        )
    else:
        return CheckResult(
            name="Outlier Detection",
            status="FAIL",
            dimension="Consistency",
            details=f"{outlier_count} outliers beyond {z_threshold} std devs",
            metrics={"z_threshold": z_threshold, "outliers": outlier_count},
        )


# === Uniqueness Checks ===


def check_no_duplicates(df: pd.DataFrame) -> CheckResult:
    """
    Verify no duplicate timestamps.
    """
    if "timestamp" not in df.columns:
        return CheckResult(
            name="No Duplicate Timestamps",
            status="WARN",
            dimension="Uniqueness",
            details="No timestamp column found",
        )

    duplicate_count = int(df["timestamp"].duplicated().sum())

    if duplicate_count == 0:
        return CheckResult(
            name="No Duplicate Timestamps",
            status="PASS",
            dimension="Uniqueness",
            details="All timestamps are unique",
            metrics={"duplicates": 0},
        )
    else:
        return CheckResult(
            name="No Duplicate Timestamps",
            status="FAIL",
            dimension="Uniqueness",
            details=f"{duplicate_count} duplicate timestamps found",
            metrics={"duplicates": duplicate_count},
        )


# === Main Runner ===


def run_checks(df: pd.DataFrame, symbol: str) -> list[CheckResult]:
    """
    Run all data quality checks.

    Args:
        df: OHLCV DataFrame
        symbol: Trading pair symbol (for logging)

    Returns:
        List of CheckResult objects
    """
    logger.info(f"Running quality checks for {symbol} ({len(df)} rows)")

    results = [
        check_no_nulls(df),
        check_expected_frequency(df),
        check_ohlc_relationships(df),
        check_value_ranges(df),
        check_outliers(df),
        check_no_duplicates(df),
    ]

    # Log summary
    passed = sum(1 for r in results if r.status == "PASS")
    failed = sum(1 for r in results if r.status == "FAIL")
    warned = sum(1 for r in results if r.status == "WARN")

    logger.info(f"Check results: {passed} passed, {failed} failed, {warned} warnings")

    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from market_pipeline.transform import load_processed
    from market_pipeline.config import SYMBOLS

    for symbol in SYMBOLS:
        df = load_processed(symbol)
        if not df.empty:
            results = run_checks(df, symbol)
            for r in results:
                print(f"  [{r.status}] {r.name}: {r.details}")
