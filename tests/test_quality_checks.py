"""Tests for the quality checks module."""

import pandas as pd
import numpy as np
import pytest

from market_pipeline.quality_checks import (
    check_no_nulls,
    check_expected_frequency,
    check_ohlc_relationships,
    check_value_ranges,
    check_outliers,
    check_no_duplicates,
    run_checks,
    CheckResult,
)


class TestCheckNoNulls:
    """Tests for check_no_nulls function."""

    def test_no_nulls_passes(self):
        """Data without nulls should pass."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=5, freq="h"),
            "close": [100.0, 101.0, 102.0, 103.0, 104.0],
        })

        result = check_no_nulls(df)

        assert result.status == "PASS"

    def test_with_nulls_fails(self):
        """Data with nulls should fail."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=5, freq="h"),
            "close": [100.0, None, 102.0, None, 104.0],
        })

        result = check_no_nulls(df)

        assert result.status == "FAIL"
        assert result.metrics["null_counts"]["close"] == 2


class TestCheckExpectedFrequency:
    """Tests for check_expected_frequency function."""

    def test_no_gaps_passes(self):
        """Data without gaps should pass."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=24, freq="h", tz="UTC"),
        })

        result = check_expected_frequency(df, freq="1h")

        assert result.status == "PASS"

    def test_with_gaps_fails(self):
        """Data with significant gaps should fail."""
        # Create data with a 3-hour gap
        timestamps = pd.concat([
            pd.Series(pd.date_range("2024-01-01 00:00", periods=5, freq="h", tz="UTC")),
            pd.Series(pd.date_range("2024-01-01 08:00", periods=5, freq="h", tz="UTC")),
        ])
        df = pd.DataFrame({"timestamp": timestamps})

        result = check_expected_frequency(df, freq="1h")

        assert result.status in ["WARN", "FAIL"]
        assert result.metrics["gap_count"] >= 1


class TestCheckOHLCRelationships:
    """Tests for check_ohlc_relationships function."""

    def test_valid_ohlc_passes(self):
        """Valid OHLC relationships should pass."""
        df = pd.DataFrame({
            "open": [100.0, 101.0],
            "high": [105.0, 106.0],
            "low": [95.0, 96.0],
            "close": [102.0, 103.0],
        })

        result = check_ohlc_relationships(df)

        assert result.status == "PASS"

    def test_invalid_ohlc_fails(self):
        """Invalid OHLC relationships should fail."""
        df = pd.DataFrame({
            "open": [100.0],
            "high": [95.0],  # high < open (invalid)
            "low": [90.0],
            "close": [92.0],
        })

        result = check_ohlc_relationships(df)

        assert result.status == "FAIL"


class TestCheckValueRanges:
    """Tests for check_value_ranges function."""

    def test_valid_ranges_pass(self):
        """Values within reasonable ranges should pass."""
        df = pd.DataFrame({
            "open": [100.0, 200.0],
            "high": [150.0, 250.0],
            "low": [50.0, 150.0],
            "close": [120.0, 220.0],
            "volume": [1000.0, 2000.0],
        })

        result = check_value_ranges(df)

        assert result.status == "PASS"

    def test_negative_values_fail(self):
        """Negative prices should fail."""
        df = pd.DataFrame({
            "open": [-100.0, 200.0],
            "high": [150.0, 250.0],
            "low": [50.0, 150.0],
            "close": [120.0, 220.0],
            "volume": [1000.0, 2000.0],
        })

        result = check_value_ranges(df)

        assert result.status == "FAIL"


class TestCheckOutliers:
    """Tests for check_outliers function."""

    def test_no_outliers_pass(self):
        """Data without outliers should pass."""
        # Gradual price changes
        df = pd.DataFrame({
            "close": [100.0 + i * 0.1 for i in range(100)],
        })

        result = check_outliers(df)

        assert result.status == "PASS"

    def test_with_outliers_warns(self):
        """Data with outliers should warn or fail."""
        # Create data with a massive jump
        closes = [100.0] * 50 + [10000.0] + [100.0] * 49
        df = pd.DataFrame({"close": closes})

        result = check_outliers(df)

        assert result.status in ["WARN", "FAIL"]


class TestCheckNoDuplicates:
    """Tests for check_no_duplicates function."""

    def test_no_duplicates_passes(self):
        """Data without duplicates should pass."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="h"),
        })

        result = check_no_duplicates(df)

        assert result.status == "PASS"

    def test_with_duplicates_fails(self):
        """Data with duplicates should fail."""
        df = pd.DataFrame({
            "timestamp": [
                pd.Timestamp("2024-01-01 00:00"),
                pd.Timestamp("2024-01-01 00:00"),
                pd.Timestamp("2024-01-01 01:00"),
            ],
        })

        result = check_no_duplicates(df)

        assert result.status == "FAIL"


class TestRunChecks:
    """Tests for run_checks function."""

    def test_returns_list_of_results(self):
        """run_checks should return list of CheckResult objects."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="h", tz="UTC"),
            "open": [100.0] * 10,
            "high": [105.0] * 10,
            "low": [95.0] * 10,
            "close": [102.0] * 10,
            "volume": [1000.0] * 10,
        })

        results = run_checks(df, "testcoin")

        assert isinstance(results, list)
        assert len(results) == 6  # 6 checks
        assert all(isinstance(r, CheckResult) for r in results)
