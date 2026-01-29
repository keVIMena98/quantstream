"""Configuration for market data pipeline."""

from __future__ import annotations

from pathlib import Path

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"

# Ensure directories exist
for dir_path in [RAW_DIR, PROCESSED_DIR, REPORTS_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)

# Default symbols to track
SYMBOLS: list[str] = ["btcusdt", "ethusdt"]

# Data source configuration
VENUE = "binance"
BINANCE_BASE_URL = "https://api.binance.com/api/v3"

# Expected OHLCV schema
EXPECTED_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]
REQUIRED_COLUMNS = ["timestamp", "close"]  # Must not have nulls

# Data quality thresholds
MAX_PRICE = 1_000_000  # Maximum reasonable price
MAX_VOLUME = 1_000_000_000  # Maximum reasonable volume
OUTLIER_Z_THRESHOLD = 5.0  # Z-score threshold for outlier detection
EXPECTED_FREQUENCY = "1h"  # Expected bar frequency

# Ingestion settings
DEFAULT_INTERVAL = "1h"  # Binance kline interval
DEFAULT_DAYS = 7  # Default number of days to fetch
