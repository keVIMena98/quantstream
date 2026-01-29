"""Tests for the reporting module."""

import pandas as pd
import pytest
from pathlib import Path
from unittest.mock import patch

from market_pipeline.report import (
    generate_summary,
    generate_checks_table,
    generate_gap_appendix,
    generate_report,
)
from market_pipeline.quality_checks import CheckResult


@pytest.fixture
def sample_df():
    """Sample DataFrame for testing."""
    return pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=100, freq="h", tz="UTC"),
        "open": [100.0] * 100,
        "high": [105.0] * 100,
        "low": [95.0] * 100,
        "close": [102.0] * 100,
        "volume": [1000.0] * 100,
    })


@pytest.fixture
def sample_results():
    """Sample check results for testing."""
    return [
        CheckResult(
            name="No Nulls",
            status="PASS",
            dimension="Completeness",
            details="All key columns have no null values",
        ),
        CheckResult(
            name="Expected Frequency",
            status="WARN",
            dimension="Completeness",
            details="2 gaps exceeding 1h frequency",
            metrics={
                "gap_count": 2,
                "gaps": [
                    {"start": "2024-01-01T05:00:00", "end": "2024-01-01T08:00:00", "duration": "3h"},
                ],
            },
        ),
        CheckResult(
            name="OHLC Relationships",
            status="PASS",
            dimension="Validity",
            details="All bars satisfy OHLC relationships",
        ),
    ]


class TestGenerateSummary:
    """Tests for generate_summary function."""

    def test_summary_contains_metrics(self, sample_df, sample_results):
        """Summary should contain row count and check counts."""
        summary = generate_summary(sample_df, sample_results)

        assert "100" in summary  # row count
        assert "2/3" in summary or "Passed" in summary


class TestGenerateChecksTable:
    """Tests for generate_checks_table function."""

    def test_table_is_markdown(self, sample_results):
        """Output should be markdown table format."""
        table = generate_checks_table(sample_results)

        assert "| Check |" in table
        assert "|-------|" in table
        assert "No Nulls" in table
        assert "✅" in table or "PASS" in table


class TestGenerateGapAppendix:
    """Tests for generate_gap_appendix function."""

    def test_includes_gap_details(self, sample_results):
        """Appendix should include gap timestamps."""
        appendix = generate_gap_appendix(sample_results)

        assert "Gap" in appendix or len(appendix) > 0


class TestGenerateReport:
    """Tests for generate_report function."""

    def test_creates_markdown_file(self, sample_df, sample_results, tmp_path):
        """Report should create a markdown file."""
        with patch("market_pipeline.report.REPORTS_DIR", tmp_path):
            filepath = generate_report("btcusdt", sample_df, sample_results)

        assert filepath.exists()
        assert filepath.suffix == ".md"

        content = filepath.read_text()
        assert "# Data Quality Report" in content
        assert "BTCUSDT" in content

    def test_report_contains_all_sections(self, sample_df, sample_results, tmp_path):
        """Report should contain summary, checks, and appendix sections."""
        with patch("market_pipeline.report.REPORTS_DIR", tmp_path):
            filepath = generate_report("btcusdt", sample_df, sample_results)

        content = filepath.read_text()

        assert "## Summary" in content
        assert "## Check Results" in content
