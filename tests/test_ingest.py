"""Tests for the ingestion module."""

import pandas as pd
import pytest
from unittest.mock import patch, MagicMock

from market_pipeline.ingest import (
    fetch_ohlcv,
    validate_raw_data,
    save_raw_data,
)
from market_pipeline.config import EXPECTED_COLUMNS


class TestValidateRawData:
    """Tests for validate_raw_data function."""

    def test_valid_data(self):
        """Valid data should pass validation."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="h"),
            "open": [100.0] * 10,
            "high": [105.0] * 10,
            "low": [95.0] * 10,
            "close": [102.0] * 10,
            "volume": [1000.0] * 10,
        })

        is_valid, errors = validate_raw_data(df)

        assert is_valid is True
        assert len(errors) == 0

    def test_empty_dataframe(self):
        """Empty DataFrame should fail validation."""
        df = pd.DataFrame(columns=EXPECTED_COLUMNS)

        is_valid, errors = validate_raw_data(df)

        assert is_valid is False
        assert "empty" in errors[0].lower()

    def test_missing_columns(self):
        """DataFrame missing required columns should fail."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=10, freq="h"),
            "close": [100.0] * 10,
        })

        is_valid, errors = validate_raw_data(df)

        assert is_valid is False
        assert any("Missing" in e for e in errors)


class TestFetchOHLCV:
    """Tests for fetch_ohlcv function with mocked API."""

    @patch("market_pipeline.ingest.requests.get")
    def test_fetch_returns_dataframe(self, mock_get):
        """Successful API call returns DataFrame with correct columns."""
        # Mock Binance kline response format
        mock_response = MagicMock()
        mock_response.json.return_value = [
            [1704067200000, "42000.00", "42500.00", "41500.00", "42100.00",
             "1000.0", 1704070800000, "42000000", 100, "500.0", "21000000", "0"]
        ]
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        df = fetch_ohlcv("btcusdt", days=1)

        assert isinstance(df, pd.DataFrame)
        assert set(EXPECTED_COLUMNS).issubset(set(df.columns))
        assert len(df) > 0

    @patch("market_pipeline.ingest.requests.get")
    def test_fetch_empty_response(self, mock_get):
        """Empty API response returns empty DataFrame."""
        mock_response = MagicMock()
        mock_response.json.return_value = []
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        df = fetch_ohlcv("btcusdt", days=1)

        assert isinstance(df, pd.DataFrame)
        assert len(df) == 0


class TestSaveRawData:
    """Tests for save_raw_data function."""

    def test_save_creates_file(self, tmp_path):
        """Saving data creates CSV file."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=5, freq="h", tz="UTC"),
            "open": [100.0] * 5,
            "high": [105.0] * 5,
            "low": [95.0] * 5,
            "close": [102.0] * 5,
            "volume": [1000.0] * 5,
        })

        # Patch RAW_DIR
        with patch("market_pipeline.ingest.RAW_DIR", tmp_path):
            filepath = save_raw_data(df, "btcusdt", "20240101")

        assert filepath.exists()
        assert filepath.suffix == ".csv"

        # Verify metadata columns added
        saved_df = pd.read_csv(filepath)
        assert "_symbol" in saved_df.columns
        assert "_venue" in saved_df.columns
        assert "_ingested_at" in saved_df.columns
