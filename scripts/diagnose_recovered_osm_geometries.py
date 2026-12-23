
"""Diagnose the spatial location of recovered OSM hiking ways."""

from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests

from shapely import make_valid
from shapely.ops import unary_union

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_collection.eu_countries import EU_COUNTRIES
from src.data_collection.osm_way_extractor import (
    collect_eu_hiking_way_sources,
    collect_eu_hiking_way_geometries,
)


RAW_GISCO_DIR = PROJECT_ROOT / "data" / "raw" / "gisco"
PROCESSED_GISCO_DIR = PROJECT_ROOT / "data" / "processed" / "gisco"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "osm"

COUNTRIES_URL = (
    "https://gisco-services.ec.europa.eu/distribution/v2/"
    "countries/geojson/CNTR_RG_20M_2024_3035.geojson"
)

COUNTRIES_FILE = RAW_GISCO_DIR / "countries_2024_3035.geojson"
NUTS_FILE = PROCESSED_GISCO_DIR / "nuts2_2024_eu27.geojson"

OUTPUT_FILE = OUTPUT_DIR / "recovered_ways_spatial_diagnostic.csv"

TARGET_CODES = ["BG", "EL", "RO"]

EXISTING_GEOMETRY_COUNTRIES = {
    **{
        code: EU_COUNTRIES[code]
        for code in TARGET_CODES
    },
    "RS": "serbia",
}

NEW_GEOMETRY_COUNTRIES = {
    "MD": "moldova",
    "UA": "ukraine",
    "HU": "hungary",
}

TARGET_CRS = "EPSG:3035"


def download_country_boundaries():
    """Download GISCO world country boundaries if not already available."""

    RAW_GISCO_DIR.mkdir(parents=True, exist_ok=True)

    if COUNTRIES_FILE.exists():
        print(f"Using existing country boundaries: {COUNTRIES_FILE}")
        return

    print("Downloading GISCO country boundaries...")

    response = requests.get(COUNTRIES_URL, timeout=180)
    response.raise_for_status()

    COUNTRIES_FILE.write_bytes(response.content)

    print(f"Saved country boundaries: {COUNTRIES_FILE}")


def build_recovered_geometries():
    """Rebuild the relation IDs and recover missing geometries."""

    source_countries = {
        code: EU_COUNTRIES[code]
        for code in TARGET_CODES
    }

    print("\n========== STEP 1: RELATION WAY SOURCES ==========")

    way_sources = collect_eu_hiking_way_sources(source_countries)
    all_way_ids = set(way_sources)

    print(f"Unique relation way IDs: {len(all_way_ids)}")

    print("\n========== STEP 2: EXISTING GEOMETRIES ==========")

    existing_gdf = collect_eu_hiking_way_geometries(
        countries=EXISTING_GEOMETRY_COUNTRIES,
        selected_way_ids=all_way_ids,
        way_sources=way_sources,
    )

    existing_ids = set(existing_gdf["osm_way_id"])
    missing_ids = all_way_ids - existing_ids

    print(f"Existing geometries: {len(existing_ids)}")
    print(f"Missing geometries: {len(missing_ids)}")

    print("\n========== STEP 3: RECOVERED GEOMETRIES ==========")

    recovered_gdf = collect_eu_hiking_way_geometries(
        countries=NEW_GEOMETRY_COUNTRIES,
        selected_way_ids=missing_ids,
        way_sources=way_sources,
    )

    recovered_ids = set(recovered_gdf["osm_way_id"])

    print(f"Recovered geometries: {len(recovered_ids)}")
    print(f"Still missing: {len(missing_ids - recovered_ids)}")

    if recovered_gdf.empty:
        raise RuntimeError("No recovered geometries were found.")

    return recovered_gdf


def load_country_boundaries():
    """Load world country boundaries and EU NUTS 2 regions."""

    download_country_boundaries()

    countries = gpd.read_file(COUNTRIES_FILE)

    if countries.crs is None:
        raise ValueError("Country boundaries have no CRS.")

    countries = countries.to_crs(TARGET_CRS)

    required_codes = {"HU", "UA"}
    available_codes = set(countries["CNTR_ID"])

    missing_codes = required_codes - available_codes

    if missing_codes:
        raise ValueError(
            f"Missing country codes in GISCO data: {missing_codes}"
        )

    nuts = gpd.read_file(NUTS_FILE)

    if nuts.crs is None:
        raise ValueError("NUTS boundaries have no CRS.")

    nuts = nuts.to_crs(TARGET_CRS)

    return countries, nuts


def get_country_geometry(countries, country_code):
    """Return the dissolved geometry for one country."""

    selected = countries.loc[
        countries["CNTR_ID"] == country_code,
        "geometry",
    ]

    if selected.empty:
        raise ValueError(f"Country not found: {country_code}")

    geometries = [
        make_valid(geometry)
        for geometry in selected
        if geometry is not None and not geometry.is_empty
    ]

    return unary_union(geometries)


def get_eu_geometry(nuts):
    """Build the EU-27 geometry from NUTS 2 regions."""

    geometries = [
        make_valid(geometry)
        for geometry in nuts.geometry
        if geometry is not None and not geometry.is_empty
    ]

    return unary_union(geometries)


def calculate_intersection_length(lines, polygon):
    """Calculate the length of each line inside a polygon, in km."""

    intersections = lines.intersection(polygon)

    return intersections.length / 1000


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    recovered_gdf = build_recovered_geometries()
    countries, nuts = load_country_boundaries()

    print("\n========== SPATIAL DATA VALIDATION ==========")

    print(f"Recovered ways: {len(recovered_gdf)}")
    print(f"Original CRS: {recovered_gdf.crs}")

    if recovered_gdf.crs is None:
        raise ValueError("Recovered OSM geometries have no CRS.")

    recovered_gdf = recovered_gdf.to_crs(TARGET_CRS)

    print(f"Analysis CRS: {recovered_gdf.crs}")
    print(f"Geometry types:\n{recovered_gdf.geom_type.value_counts()}")

    if recovered_gdf.geometry.isna().any():
        raise ValueError("Recovered geometries contain null values.")

    if recovered_gdf.geometry.is_empty.any():
        raise ValueError("Recovered geometries contain empty values.")

    recovered_gdf["geometry"] = recovered_gdf.geometry.apply(make_valid)

    # Build the country and EU geometries.
    hungary = get_country_geometry(countries, "HU")
    ukraine = get_country_geometry(countries, "UA")
    eu27 = get_eu_geometry(nuts)

    # Calculate original line lengths.
    recovered_gdf["total_length_km"] = (
        recovered_gdf.geometry.length / 1000
    )

    # Calculate the portion of each way inside each area.
    recovered_gdf["length_in_hungary_km"] = (
        calculate_intersection_length(recovered_gdf.geometry, hungary)
    )

    recovered_gdf["length_in_ukraine_km"] = (
        calculate_intersection_length(recovered_gdf.geometry, ukraine)
    )

    recovered_gdf["length_in_eu27_km"] = (
        calculate_intersection_length(recovered_gdf.geometry, eu27)
    )

    recovered_gdf["length_outside_eu27_km"] = (
        recovered_gdf["total_length_km"]
        - recovered_gdf["length_in_eu27_km"]
    ).clip(lower=0)

    # Determine whether each way intersects each country.
    recovered_gdf["intersects_hungary"] = (
        recovered_gdf.geometry.intersects(hungary)
    )

    recovered_gdf["intersects_ukraine"] = (
        recovered_gdf.geometry.intersects(ukraine)
    )

    recovered_gdf["intersects_eu27"] = (
        recovered_gdf.geometry.intersects(eu27)
    )

    # Classify each way by the country where its geometry was recovered.
    recovered_gdf["geometry_source_country"] = (
        recovered_gdf["geometry_source_country"].fillna("UNKNOWN")
    )

    print("\n========== OVERALL LENGTH SUMMARY ==========")

    total_length = recovered_gdf["total_length_km"].sum()
    hungary_length = recovered_gdf["length_in_hungary_km"].sum()
    ukraine_length = recovered_gdf["length_in_ukraine_km"].sum()
    eu_length = recovered_gdf["length_in_eu27_km"].sum()
    outside_eu_length = recovered_gdf["length_outside_eu27_km"].sum()

    print(f"Total recovered length: {total_length:,.2f} km")
    print(f"Length inside Hungary: {hungary_length:,.2f} km")
    print(f"Length inside Ukraine: {ukraine_length:,.2f} km")
    print(f"Length inside EU-27: {eu_length:,.2f} km")
    print(f"Length outside EU-27: {outside_eu_length:,.2f} km")

    if total_length > 0:
        print(
            "EU-27 share: "
            f"{eu_length / total_length * 100:.2f}%"
        )

    print("\n========== WAY INTERSECTION COUNTS ==========")

    print(
        "Ways intersecting Hungary:",
        recovered_gdf["intersects_hungary"].sum(),
    )
    print(
        "Ways intersecting Ukraine:",
        recovered_gdf["intersects_ukraine"].sum(),
    )
    print(
        "Ways intersecting EU-27:",
        recovered_gdf["intersects_eu27"].sum(),
    )

    print("\n========== GEOMETRY SOURCE DISTRIBUTION ==========")

    print(
        recovered_gdf["geometry_source_country"]
        .value_counts()
        .to_string()
    )

    print("\n========== LENGTH BY GEOMETRY SOURCE ==========")

    source_summary = (
        recovered_gdf
        .groupby("geometry_source_country")
        .agg(
            way_count=("osm_way_id", "nunique"),
            total_length_km=("total_length_km", "sum"),
            eu27_length_km=("length_in_eu27_km", "sum"),
            hungary_length_km=("length_in_hungary_km", "sum"),
            ukraine_length_km=("length_in_ukraine_km", "sum"),
        )
        .round(2)
    )

    print(source_summary.to_string())

    # Save one row per recovered OSM way.
    output_columns = [
        "osm_way_id",
        "geometry_source_country",
        "relation_source_countries",
        "total_length_km",
        "length_in_hungary_km",
        "length_in_ukraine_km",
        "length_in_eu27_km",
        "length_outside_eu27_km",
        "intersects_hungary",
        "intersects_ukraine",
        "intersects_eu27",
    ]

    recovered_gdf[output_columns].to_csv(
        OUTPUT_FILE,
        index=False,
    )

    print("\n========== OUTPUT ==========")
    print(f"Saved diagnostic CSV: {OUTPUT_FILE}")
    print(f"Rows: {len(recovered_gdf)}")
    print(
        "Unique way IDs:",
        recovered_gdf["osm_way_id"].nunique(),
    )
    print(
        "Duplicate way IDs:",
        recovered_gdf["osm_way_id"].duplicated().sum(),
    )
    print("============================")


if __name__ == "__main__":
    main()
