
"""Analyze recovered OSM hiking ways by EU country."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import geopandas as gpd
import pandas as pd

from shapely import make_valid
from shapely.ops import unary_union


COUNTRIES_FILE = (
    PROJECT_ROOT
    / "data/raw/gisco/countries_2024_3035.geojson"
)

DIAGNOSTIC_FILE = (
    PROJECT_ROOT
    / "data/processed/osm/recovered_ways_spatial_diagnostic.csv"
)

OUTPUT_FILE = (
    PROJECT_ROOT
    / "data/processed/osm/recovered_ways_by_country.csv"
)

CRS = "EPSG:3035"

EU27 = {
    "AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE",
    "EL", "ES", "FI", "FR", "HR", "HU", "IE", "IT",
    "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO",
    "SE", "SI", "SK",
}


def main():
    print("Loading recovered way geometries...")

    ways = gpd.read_file(
        PROJECT_ROOT
        / "data/raw/osm/ukraine-250101.osm.pbf"
    ) if False else None

    # The diagnostic CSV contains attributes only.
    # Rebuild the geometries from the existing PBF files.
    from src.data_collection.osm_way_extractor import (
        collect_eu_hiking_way_sources,
        collect_eu_hiking_way_geometries,
    )

    from src.data_collection.eu_countries import EU_COUNTRIES

    source_countries = {
        code: EU_COUNTRIES[code]
        for code in ["BG", "EL", "RO"]
    }

    way_sources = collect_eu_hiking_way_sources(source_countries)
    all_ids = set(way_sources)

    existing = collect_eu_hiking_way_geometries(
        countries={
            **source_countries,
            "RS": "serbia",
        },
        selected_way_ids=all_ids,
        way_sources=way_sources,
    )

    missing_ids = all_ids - set(existing["osm_way_id"])

    recovered = collect_eu_hiking_way_geometries(
        countries={
            "MD": "moldova",
            "UA": "ukraine",
            "HU": "hungary",
        },
        selected_way_ids=missing_ids,
        way_sources=way_sources,
    )

    if recovered.crs is None:
        raise ValueError("Recovered geometries have no CRS.")

    recovered = recovered.to_crs(CRS)

    print(f"Recovered ways: {len(recovered)}")

    print("Loading GISCO country boundaries...")

    countries = gpd.read_file(COUNTRIES_FILE).to_crs(CRS)

    countries = countries[
        countries["CNTR_ID"].isin(EU27)
    ].copy()

    countries["geometry"] = countries.geometry.apply(make_valid)

    results = []

    for _, country in countries.iterrows():
        code = country["CNTR_ID"]
        polygon = country.geometry

        intersections = recovered.geometry.intersection(polygon)
        lengths_km = intersections.length / 1000

        affected = lengths_km > 0

        results.append({
            "country_code": code,
            "way_count": int(affected.sum()),
            "length_km": lengths_km.sum(),
        })

    summary = pd.DataFrame(results)

    summary = summary.sort_values(
        "length_km",
        ascending=False,
    )

    summary["length_km"] = summary["length_km"].round(2)

    print("\n========== EU-27 COUNTRY SUMMARY ==========")
    print(summary.to_string(index=False))

    print("\n========== TOTAL ==========")
    print(f"Countries: {len(summary)}")
    print(f"Unique recovered ways: {recovered['osm_way_id'].nunique()}")
    print(
        "Sum of country intersection lengths:",
        f"{summary['length_km'].sum():,.2f} km",
    )

    print("\n========== HU-SOURCED WAYS OUTSIDE HUNGARY ==========")

    hu_ways = recovered[
        recovered["geometry_source_country"] == "HU"
    ].copy()

    hungary = countries[
        countries["CNTR_ID"] == "HU"
    ].geometry.union_all()

    hu_outside = hu_ways[
        ~hu_ways.geometry.intersects(hungary)
    ]

    print(f"HU-sourced ways: {len(hu_ways)}")
    print(f"Not intersecting Hungary: {len(hu_outside)}")
    print(
        "Their total length:",
        f"{hu_outside.geometry.length.sum() / 1000:.2f} km",
    )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(OUTPUT_FILE, index=False)

    print(f"\nSaved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
