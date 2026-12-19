
"""Tests for the Eurostat population dataset."""

import geopandas as gpd
import pandas as pd

from src.data_collection.population_extractor import (
    GISCO_FILE,
    PROCESSED_DIR,
    YEAR,
)


POPULATION_FILE = (
    PROCESSED_DIR / f"population_{YEAR}.csv"
)


def test_population_dataset_exists():
    assert POPULATION_FILE.exists()


def test_population_columns():
    df = pd.read_csv(POPULATION_FILE)

    expected_columns = {
        "geo",
        "geo_name",
        "year",
        "population",
    }

    assert expected_columns.issubset(df.columns)


def test_population_has_244_regions():
    df = pd.read_csv(POPULATION_FILE)

    assert len(df) == 244
    assert df["geo"].nunique() == 244


def test_population_matches_gisco_regions():
    population = pd.read_csv(POPULATION_FILE)
    gisco = gpd.read_file(GISCO_FILE)

    assert set(population["geo"]) == set(gisco["NUTS_ID"])


def test_population_has_no_missing_values():
    df = pd.read_csv(POPULATION_FILE)

    assert df["population"].notna().all()


def test_population_has_no_duplicates():
    df = pd.read_csv(POPULATION_FILE)

    assert not df.duplicated(
        subset=["geo", "year"]
    ).any()


def test_population_year():
    df = pd.read_csv(POPULATION_FILE)

    assert df["year"].astype(str).eq(YEAR).all()


def test_population_values_are_positive():
    df = pd.read_csv(POPULATION_FILE)

    assert (df["population"] > 0).all()
