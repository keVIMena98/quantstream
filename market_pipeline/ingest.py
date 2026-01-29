"""Ingestion module: Fetch and save raw OHLCV data from Binance API."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from market_pipeline.config import (
    BINANCE_BASE_URL,
    DEFAULT_DAYS,
    DEFAULT_INTERVAL,
    EXPECTED_COLUMNS,
    RAW_DIR,
    VENUE,
)

logger = logging.getLogger(__name__)


def fetch_ohlcv(
    symbol: str,
    interval: str = DEFAULT_INTERVAL,
    days: int = DEFAULT_DAYS,
) -> pd.DataFrame:
    """
    Fetch OHLCV data from Binance API.

    Args:
        symbol: Trading pair symbol (e.g., 'btcusdt')
        interval: Kline interval (e.g., '1h', '1d')
        days: Number of days of data to fetch

    Returns:
        DataFrame with columns: timestamp, open, high, low, close, volume
    """
    # Calculate time range
    end_time = int(datetime.now(timezone.utc).timestamp() * 1000)
    start_time = end_time - (days * 24 * 60 * 60 * 1000)

    # Binance klines endpoint
    url = f"{BINANCE_BASE_URL}/klines"
    params = {
        "symbol": symbol.upper(),
        "interval": interval,
        "startTime": start_time,
        "endTime": end_time,
        "limit": 1000,  # Max per request
    }

    logger.info(f"Fetching {symbol} data from Binance ({days} days, {interval} interval)")

    all_data = []
    current_start = start_time

    while current_start < end_time:
        params["startTime"] = current_start
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()

        data = response.json()
        if not data:
            break

        all_data.extend(data)

        # Move to next batch (last timestamp + 1ms)
        current_start = data[-1][0] + 1

        if len(data) < 1000:
            break

    if not all_data:
        logger.warning(f"No data returned for {symbol}")
        return pd.DataFrame(columns=EXPECTED_COLUMNS)

    # Parse Binance kline format:
    # [open_time, open, high, low, close, volume, close_time, ...]
    df = pd.DataFrame(
        all_data,
        columns=[
            "timestamp",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "close_time",
            "quote_volume",
            "trades",
            "taker_buy_base",
            "taker_buy_quote",
            "ignore",
        ],
    )

    # Keep only OHLCV columns
    df = df[EXPECTED_COLUMNS].copy()

    # Convert types
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    logger.info(f"Fetched {len(df)} rows for {symbol}")
    return df


def validate_raw_data(df: pd.DataFrame) -> tuple[bool, list[str]]:
    """
    Validate raw data meets minimum requirements.

    Args:
        df: Raw OHLCV DataFrame

    Returns:
        Tuple of (is_valid, list of error messages)
    """
    errors = []

    # Check row count
    if len(df) == 0:
        errors.append("DataFrame is empty (row_count = 0)")

    # Check required columns exist
    missing_cols = set(EXPECTED_COLUMNS) - set(df.columns)
    if missing_cols:
        errors.append(f"Missing required columns: {missing_cols}")

    is_valid = len(errors) == 0
    return is_valid, errors


def save_raw_data(df: pd.DataFrame, symbol: str, date: str | None = None) -> Path:
    """
    Save raw data to CSV with metadata.

    Args:
        df: OHLCV DataFrame to save
        symbol: Trading pair symbol
        date: Date string for filename (defaults to today)

    Returns:
        Path to saved file
    """
    if date is None:
        date = datetime.now(timezone.utc).strftime("%Y%m%d")

    filename = f"{symbol.lower()}_{date}.csv"
    filepath = RAW_DIR / filename

    # Add metadata columns
    df_with_meta = df.copy()
    df_with_meta["_symbol"] = symbol.lower()
    df_with_meta["_venue"] = VENUE
    df_with_meta["_ingested_at"] = datetime.now(timezone.utc).isoformat()

    df_with_meta.to_csv(filepath, index=False)
    logger.info(f"Saved raw data to {filepath}")

    return filepath


def ingest_market_data(
    symbols: list[str] | None = None,
    interval: str = DEFAULT_INTERVAL,
    days: int = DEFAULT_DAYS,
) -> dict[str, Path | None]:
    """
    Main ingestion entry point.

    Args:
        symbols: List of symbols to fetch (defaults to config.SYMBOLS)
        interval: Kline interval
        days: Number of days to fetch

    Returns:
        Dict mapping symbol -> file path (or None if failed)
    """
    from market_pipeline.config import SYMBOLS

    if symbols is None:
        symbols = SYMBOLS

    results: dict[str, Path | None] = {}

    for symbol in symbols:
        try:
            df = fetch_ohlcv(symbol, interval=interval, days=days)

            is_valid, errors = validate_raw_data(df)
            if not is_valid:
                logger.error(f"Validation failed for {symbol}: {errors}")
                results[symbol] = None
                continue

            filepath = save_raw_data(df, symbol)
            results[symbol] = filepath

        except requests.RequestException as e:
            logger.error(f"API request failed for {symbol}: {e}")
            results[symbol] = None
        except Exception as e:
            logger.error(f"Unexpected error ingesting {symbol}: {e}")
            results[symbol] = None

    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    results = ingest_market_data()
    print(f"Ingestion complete: {results}")
