
"""Tests for the processed OpenStreetMap dataset."""

from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = (
    PROJECT_ROOT
    / "data/processed/bulgaria-hiking-routes.csv"
)


def test_osm_dataset_exists():
    """Check that the processed OSM dataset exists."""

    assert DATA_FILE.exists()


def test_osm_dataset_has_expected_columns():
    """Check that the dataset contains the expected fields."""

    df = pd.read_csv(DATA_FILE)

    expected_columns = {
        "length_km",
        "length_complete",
    }

    assert expected_columns.issubset(df.columns)


def test_osm_dataset_has_routes():
    """Check that hiking routes were extracted."""

    df = pd.read_csv(DATA_FILE)

    assert len(df) == 415


def test_osm_route_lengths_are_non_negative():
    """Check that route lengths are valid."""

    df = pd.read_csv(DATA_FILE)

    assert (df["length_km"].dropna() >= 0).all()


def test_osm_complete_routes_count():
    """Check the number of complete routes."""

    df = pd.read_csv(DATA_FILE)

    assert df["length_complete"].sum() == 406
