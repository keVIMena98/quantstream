"""Tests for the transformation module."""

import pandas as pd
import pytest
from unittest.mock import patch

from market_pipeline.transform import (
    handle_duplicates,
    normalize_ohlcv,
    compute_stats,
)


class TestHandleDuplicates:
    """Tests for handle_duplicates function."""

    def test_no_duplicates(self):
        """Data without duplicates is unchanged."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=5, freq="h"),
            "close": [100.0, 101.0, 102.0, 103.0, 104.0],
        })

        result, count = handle_duplicates(df)

        assert len(result) == 5
        assert count == 0

    def test_with_duplicates(self):
        """Duplicate timestamps are removed, keeping last."""
        df = pd.DataFrame({
            "timestamp": [
                pd.Timestamp("2024-01-01 00:00"),
                pd.Timestamp("2024-01-01 00:00"),  # duplicate
                pd.Timestamp("2024-01-01 01:00"),
            ],
            "close": [100.0, 101.0, 102.0],
        })

        result, count = handle_duplicates(df)

        assert len(result) == 2
        assert count == 1
        # Last occurrence should be kept (close=101.0)
        assert result[result["timestamp"] == pd.Timestamp("2024-01-01 00:00")]["close"].iloc[0] == 101.0


class TestNormalizeOHLCV:
    """Tests for normalize_ohlcv function."""

    def test_normalize_sorts_by_timestamp(self):
        """Data should be sorted by timestamp."""
        df = pd.DataFrame({
            "timestamp": [
                pd.Timestamp("2024-01-01 02:00", tz="UTC"),
                pd.Timestamp("2024-01-01 00:00", tz="UTC"),
                pd.Timestamp("2024-01-01 01:00", tz="UTC"),
            ],
            "open": [100.0, 101.0, 102.0],
            "high": [105.0, 106.0, 107.0],
            "low": [95.0, 96.0, 97.0],
            "close": [103.0, 104.0, 105.0],
            "volume": [1000.0, 1100.0, 1200.0],
        })

        result = normalize_ohlcv(df)

        assert result["timestamp"].is_monotonic_increasing

    def test_normalize_converts_numeric(self):
        """Numeric columns should be float type."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=3, freq="h", tz="UTC"),
            "open": ["100.0", "101.0", "102.0"],  # strings
            "high": ["105.0", "106.0", "107.0"],
            "low": ["95.0", "96.0", "97.0"],
            "close": ["103.0", "104.0", "105.0"],
            "volume": ["1000.0", "1100.0", "1200.0"],
        })

        result = normalize_ohlcv(df)

        assert result["close"].dtype == float

    def test_normalize_empty_df(self):
        """Empty DataFrame returns empty DataFrame."""
        df = pd.DataFrame()

        result = normalize_ohlcv(df)

        assert result.empty


class TestComputeStats:
    """Tests for compute_stats function."""

    def test_stats_has_expected_keys(self):
        """Stats dict should have expected structure."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=5, freq="h", tz="UTC"),
            "open": [100.0, 101.0, 102.0, 103.0, 104.0],
            "high": [105.0, 106.0, 107.0, 108.0, 109.0],
            "low": [95.0, 96.0, 97.0, 98.0, 99.0],
            "close": [103.0, 104.0, 105.0, 106.0, 107.0],
            "volume": [1000.0, 1100.0, 1200.0, 1300.0, 1400.0],
        })

        stats = compute_stats(df)

        assert "close" in stats
        assert "min" in stats["close"]
        assert "max" in stats["close"]
        assert "mean" in stats["close"]
        assert stats["close"]["min"] == 103.0
        assert stats["close"]["max"] == 107.0
