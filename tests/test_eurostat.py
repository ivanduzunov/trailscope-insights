
"""Tests for the processed Eurostat tourism dataset."""

from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = (
    PROJECT_ROOT
    / "data/processed/eurostat/tourism_nights_2024.csv"
)


def test_eurostat_dataset_exists():
    """Check that the processed dataset exists."""

    assert DATA_FILE.exists()


def test_eurostat_dataset_has_expected_columns():
    """Check that all required columns are present."""

    df = pd.read_csv(DATA_FILE)

    expected_columns = {
        "geo",
        "geo_name",
        "year",
        "month",
        "month_name",
        "tourist_nights",
    }

    assert expected_columns.issubset(df.columns)


def test_eurostat_has_expected_regions():
    """Check that all 244 EU-27 NUTS 2 regions are present."""

    df = pd.read_csv(DATA_FILE)

    assert df["geo"].nunique() == 244


def test_eurostat_has_expected_observations():
    """Check monthly and annual observation counts."""

    df = pd.read_csv(DATA_FILE)

    monthly = df[df["month"] != "TOTAL"]
    annual = df[df["month"] == "TOTAL"]

    assert len(monthly) == 2928
    assert len(annual) == 244
    assert len(df) == 3172


def test_eurostat_has_no_missing_values():
    """Check that tourist nights are available for all observations."""

    df = pd.read_csv(DATA_FILE)

    assert df["tourist_nights"].notna().all()


def test_eurostat_has_no_duplicate_observations():
    """Check uniqueness of region, year and month."""

    df = pd.read_csv(DATA_FILE)

    assert not df.duplicated(
        subset=["geo", "year", "month"]
    ).any()
