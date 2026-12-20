
"""Tests for the processed GISCO regional boundaries."""

from pathlib import Path
from src.data_collection.gisco_extractor import PROCESSED_FILE

import geopandas as gpd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = (
    PROJECT_ROOT
    / "data/processed/gisco/nuts2_2024_eu27.geojson"
)


def test_gisco_dataset_exists():
    """Check that the processed GISCO dataset exists."""

    assert DATA_FILE.exists()


def test_gisco_has_expected_regions():
    """Check that all 244 EU-27 NUTS 2 regions are present."""

    gdf = gpd.read_file(DATA_FILE)

    assert len(gdf) == 244
    assert gdf["NUTS_ID"].nunique() == 244


def test_gisco_has_expected_crs():
    """Check that the dataset uses EPSG:3035."""

    gdf = gpd.read_file(DATA_FILE)

    assert gdf.crs.to_epsg() == 3035


def test_gisco_has_no_missing_geometries():
    """Check that all regions have geometries."""

    gdf = gpd.read_file(DATA_FILE)

    assert gdf.geometry.notna().all()


def test_gisco_has_expected_geometry_types():
    """Check that all geometries are multipolygons."""

    gdf = gpd.read_file(DATA_FILE)

    assert set(gdf.geometry.geom_type) == {"MultiPolygon"}


def test_gisco_has_only_valid_geometries():
    gdf = gpd.read_file(PROCESSED_FILE)

    assert gdf.geometry.is_valid.all()


def test_gisco_has_no_empty_geometries():
    gdf = gpd.read_file(PROCESSED_FILE)

    assert not gdf.geometry.is_empty.any()