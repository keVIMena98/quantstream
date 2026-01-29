# QuantStream

A Python-based market data pipeline that ingests OHLCV data from crypto exchanges, normalizes it into standardized Parquet datasets, runs time-series data-quality checks, and generates Markdown reports.

## Features

- **Ingestion**: Fetch OHLCV data from Binance API (no auth required)
- **Transformation**: Normalize schema, timezones, and dtypes
- **Validation**: Completeness, validity, and continuity checks
- **Reporting**: Daily Markdown reports with quality metrics

## Installation

```bash
pip install -e .
```

For development:
```bash
pip install -e ".[dev]"
```

## Usage

### CLI

```bash
# Ingest data for symbols
quantstream ingest --symbols btcusdt ethusdt --days 7

# Transform raw data to Parquet
quantstream transform --symbol btcusdt

# Run quality checks
quantstream check --symbol btcusdt

# Generate report
quantstream report --symbol btcusdt

# Run full pipeline
quantstream run --symbols btcusdt ethusdt --days 7
```

### Python API

```python
from market_pipeline import ingest, transform, quality_checks, report

# Fetch and save raw data
paths = ingest.ingest_market_data(["btcusdt"], days=7)

# Transform to Parquet
transform.transform_and_save("btcusdt")

# Run quality checks
df = transform.load_processed("btcusdt")
results = quality_checks.run_checks(df, "btcusdt")

# Generate report
report.generate_report("btcusdt", df, results)
```

## Project Structure

```
quantstream/
├── market_pipeline/     # Python package
│   ├── config.py        # Symbols, venues, schema
│   ├── ingest.py        # Data fetching
│   ├── transform.py     # Schema normalization
│   ├── quality_checks.py # Validation checks
│   ├── report.py        # Report generation
│   └── cli.py           # CLI interface
├── data/
│   ├── raw/             # {symbol}_{date}.csv
│   └── processed/       # {symbol}.parquet
├── reports/             # {symbol}_{date}.md
└── tests/               # Unit tests
```

## Data Quality Checks

| Check | Dimension | Description |
|-------|-----------|-------------|
| No Nulls | Completeness | Key columns have no missing values |
| Expected Frequency | Completeness | No gaps > expected interval |
| OHLC Relationships | Validity | low ≤ open, close ≤ high |
| Value Ranges | Validity | Prices/volumes within bounds |
| Outlier Detection | Consistency | Z-score based anomaly detection |
| No Duplicates | Uniqueness | Unique timestamps |

## License

MIT
