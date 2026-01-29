"""Transformation module: Normalize raw data into standardized Parquet format."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from market_pipeline.config import (
    EXPECTED_COLUMNS,
    PROCESSED_DIR,
    RAW_DIR,
)

logger = logging.getLogger(__name__)


def load_raw_files(symbol: str) -> pd.DataFrame:
    """
    Load and concatenate all raw CSV files for a symbol.

    Args:
        symbol: Trading pair symbol

    Returns:
        Combined DataFrame from all raw files
    """
    pattern = f"{symbol.lower()}_*.csv"
    files = list(RAW_DIR.glob(pattern))

    if not files:
        logger.warning(f"No raw files found for {symbol}")
        return pd.DataFrame(columns=EXPECTED_COLUMNS)

    logger.info(f"Loading {len(files)} raw files for {symbol}")

    dfs = []
    for filepath in sorted(files):
        df = pd.read_csv(filepath)

        # Parse timestamp column
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)

        dfs.append(df)

    combined = pd.concat(dfs, ignore_index=True)
    logger.info(f"Loaded {len(combined)} total rows for {symbol}")

    return combined


def handle_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """
    Remove duplicate timestamps, keeping the last occurrence.

    Args:
        df: DataFrame with potential duplicates

    Returns:
        Tuple of (deduplicated DataFrame, count of removed rows)
    """
    original_count = len(df)
    df_deduped = df.drop_duplicates(subset=["timestamp"], keep="last")
    removed_count = original_count - len(df_deduped)

    if removed_count > 0:
        logger.info(f"Removed {removed_count} duplicate timestamps")

    return df_deduped, removed_count


def normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize OHLCV data to standard format.

    Enforces:
    - Sorted, unique timestamps
    - UTC timezone
    - Correct dtypes (datetime, float)

    Args:
        df: Raw OHLCV DataFrame

    Returns:
        Normalized DataFrame
    """
    if df.empty:
        return df

    # Keep only core OHLCV columns
    core_columns = [col for col in EXPECTED_COLUMNS if col in df.columns]
    df_normalized = df[core_columns].copy()

    # Ensure timestamp is datetime with UTC
    if "timestamp" in df_normalized.columns:
        df_normalized["timestamp"] = pd.to_datetime(
            df_normalized["timestamp"], utc=True
        )

    # Convert price/volume columns to float
    numeric_cols = ["open", "high", "low", "close", "volume"]
    for col in numeric_cols:
        if col in df_normalized.columns:
            df_normalized[col] = pd.to_numeric(
                df_normalized[col], errors="coerce"
            )

    # Remove duplicates
    df_normalized, _ = handle_duplicates(df_normalized)

    # Sort by timestamp
    df_normalized = df_normalized.sort_values("timestamp").reset_index(drop=True)

    logger.info(f"Normalized data: {len(df_normalized)} rows")
    return df_normalized


def compute_stats(df: pd.DataFrame) -> dict:
    """
    Compute summary statistics for sanity checking.

    Args:
        df: OHLCV DataFrame

    Returns:
        Dict with min/max/mean for each numeric column
    """
    stats = {}

    numeric_cols = ["open", "high", "low", "close", "volume"]
    for col in numeric_cols:
        if col in df.columns:
            stats[col] = {
                "min": df[col].min(),
                "max": df[col].max(),
                "mean": df[col].mean(),
                "null_count": df[col].isna().sum(),
            }

    if "timestamp" in df.columns and not df.empty:
        stats["timestamp"] = {
            "min": df["timestamp"].min().isoformat(),
            "max": df["timestamp"].max().isoformat(),
            "count": len(df),
        }

    return stats


def transform_and_save(symbol: str) -> Path:
    """
    Main transformation entry point.

    Loads raw files, normalizes, and saves to Parquet.

    Args:
        symbol: Trading pair symbol

    Returns:
        Path to saved Parquet file
    """
    # Load raw data
    df = load_raw_files(symbol)

    if df.empty:
        logger.warning(f"No data to transform for {symbol}")
        filepath = PROCESSED_DIR / f"{symbol.lower()}.parquet"
        df.to_parquet(filepath, engine="pyarrow")
        return filepath

    # Normalize
    df_normalized = normalize_ohlcv(df)

    # Compute and log stats
    stats = compute_stats(df_normalized)
    logger.info(f"Stats for {symbol}: {stats}")

    # Save to Parquet
    filepath = PROCESSED_DIR / f"{symbol.lower()}.parquet"
    df_normalized.to_parquet(filepath, engine="pyarrow", index=False)
    logger.info(f"Saved processed data to {filepath}")

    return filepath


def load_processed(symbol: str) -> pd.DataFrame:
    """
    Load processed Parquet file for a symbol.

    Args:
        symbol: Trading pair symbol

    Returns:
        DataFrame from Parquet file
    """
    filepath = PROCESSED_DIR / f"{symbol.lower()}.parquet"

    if not filepath.exists():
        logger.warning(f"No processed file found for {symbol}")
        return pd.DataFrame(columns=EXPECTED_COLUMNS)

    df = pd.read_parquet(filepath)
    logger.info(f"Loaded {len(df)} rows from {filepath}")

    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from market_pipeline.config import SYMBOLS

    for symbol in SYMBOLS:
        transform_and_save(symbol)
