
import geopandas as gpd
import numpy as np
import pandas as pd
import pytest

from src.data_integration.regional_integration import (
    BOUNDARIES_FILE,
    EXPECTED_REGIONS,
    INDICATORS_FILE,
    YEAR,
)


@pytest.fixture
def indicators():
    return pd.read_csv(INDICATORS_FILE)


@pytest.fixture
def boundaries():
    return gpd.read_file(BOUNDARIES_FILE)


def test_integrated_indicators_file_exists():
    assert INDICATORS_FILE.exists()


def test_integrated_boundaries_file_exists():
    assert BOUNDARIES_FILE.exists()


def test_indicators_have_expected_columns(indicators):
    expected_columns = {
        "geo",
        "year",
        "population",
        "tourist_nights",
        "tourism_intensity",
    }

    assert expected_columns.issubset(indicators.columns)


def test_integrated_region_count(indicators):
    assert len(indicators) == EXPECTED_REGIONS


def test_integrated_regions_are_unique(indicators):
    assert indicators["geo"].is_unique


def test_integrated_year(indicators):
    assert indicators["year"].eq(YEAR).all()


def test_no_missing_indicator_values(indicators):
    columns = [
        "geo",
        "year",
        "population",
        "tourist_nights",
        "tourism_intensity",
    ]

    assert not indicators[columns].isna().any().any()


def test_population_values_are_positive(indicators):
    assert (indicators["population"] > 0).all()


def test_tourist_nights_are_non_negative(indicators):
    assert (indicators["tourist_nights"] >= 0).all()


def test_tourism_intensity_calculation(indicators):
    expected = (
        indicators["tourist_nights"] / indicators["population"]
    )

    assert np.allclose(
        indicators["tourism_intensity"],
        expected,
    )


def test_boundaries_have_expected_region_count(boundaries):
    assert len(boundaries) == EXPECTED_REGIONS


def test_boundaries_have_unique_region_ids(boundaries):
    assert boundaries["NUTS_ID"].is_unique


def test_boundary_region_ids_match_indicators(indicators, boundaries):
    assert set(indicators["geo"]) == set(boundaries["NUTS_ID"])


def test_boundary_geometries_are_present(boundaries):
    assert boundaries.geometry.notna().all()
    assert (~boundaries.geometry.is_empty).all()


def test_boundary_geometries_are_valid(boundaries):
    assert boundaries.geometry.is_valid.all()


def test_boundary_crs(boundaries):
    assert boundaries.crs is not None
    assert boundaries.crs.to_epsg() == 3035
