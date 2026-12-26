
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import shapely


OSM_PATH = Path(
    "data/processed/osm/eu27_hiking_ways_final.gpkg"
)

NUTS_PATH = Path(
    "data/processed/gisco/nuts2_2024_eu27.geojson"
)

INDICATORS_PATH = Path(
    "data/processed/integrated/regional_indicators_2024.csv"
)

OUTPUT_DIR = Path("data/processed/integrated")

OUTPUT_CSV = OUTPUT_DIR / "regional_hiking_indicators_2024.csv"
OUTPUT_GEOJSON = OUTPUT_DIR / "regional_hiking_indicators_2024.geojson"

EXPECTED_REGIONS = 244
EXPECTED_CRS = "EPSG:3035"


def load_input_data():
    print("Loading NUTS 2 regions...")

    regions = gpd.read_file(NUTS_PATH)

    print("Loading existing regional indicators...")

    indicators = pd.read_csv(INDICATORS_PATH)

    if regions.crs is None:
        raise ValueError("NUTS dataset has no CRS.")

    if regions.crs.to_string() != EXPECTED_CRS:
        raise ValueError(
            f"Expected {EXPECTED_CRS}, got {regions.crs}"
        )

    if len(regions) != EXPECTED_REGIONS:
        raise ValueError(
            f"Expected {EXPECTED_REGIONS} regions, "
            f"got {len(regions)}"
        )

    if regions["NUTS_ID"].duplicated().any():
        raise ValueError("Duplicate NUTS_ID values found.")

    if indicators["geo"].duplicated().any():
        raise ValueError("Duplicate geo values found.")

    if set(regions["NUTS_ID"]) != set(indicators["geo"]):
        raise ValueError(
            "NUTS_ID and Eurostat geo codes do not match."
        )

    if not regions.geometry.is_valid.all():
        raise ValueError("Invalid NUTS geometries found.")

    return regions, indicators


def calculate_region_hiking_metrics(region, osm_path):
    region_id = region["NUTS_ID"]
    region_geometry = region.geometry

    # Use the GeoPackage R-tree spatial index to retrieve
    # only features intersecting the region bounding box.
    candidates = pyogrio.read_dataframe(
        osm_path,
        layer="hiking_ways",
        bbox=region_geometry.bounds,
        columns=["osm_way_id"],
        use_arrow=False,
    )

    if candidates.empty:
        return {
            "geo": region_id,
            "hiking_way_count": 0,
            "hiking_trail_length_km": 0.0,
        }

    # Perform exact geometry intersection with the NUTS polygon.
    clipped_geometries = shapely.intersection(
        candidates.geometry.array,
        region_geometry,
    )

    # All measurements are in metres because the data use EPSG:3035.
    lengths_m = shapely.length(clipped_geometries)

    valid_lengths = (
        np.isfinite(lengths_m)
        & (lengths_m > 0)
    )

    total_length_km = float(
        lengths_m[valid_lengths].sum() / 1000
    )

    way_count = int(valid_lengths.sum())

    return {
        "geo": region_id,
        "hiking_way_count": way_count,
        "hiking_trail_length_km": total_length_km,
    }


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    regions, indicators = load_input_data()

    print("\n========== SPATIAL INTEGRATION ==========")
    print(f"Regions: {len(regions)}")
    print(f"OSM CRS: {EXPECTED_CRS}")
    print("Calculating clipped hiking lengths...\n")

    results = []

    for index, (_, region) in enumerate(regions.iterrows(), start=1):
        metrics = calculate_region_hiking_metrics(
            region,
            OSM_PATH,
        )

        results.append(metrics)

        if index % 20 == 0 or index == len(regions):
            print(f"Processed regions: {index}/{len(regions)}")

    hiking_metrics = pd.DataFrame(results)

    # Calculate regional area using the equal-area projection.
    regions["region_area_km2"] = (
        regions.geometry.area / 1_000_000
    )

    # Join OSM metrics and Eurostat indicators.
    result = (
        regions[
            ["NUTS_ID", "NUTS_NAME", "CNTR_CODE", "region_area_km2"]
        ]
        .merge(
            hiking_metrics,
            left_on="NUTS_ID",
            right_on="geo",
            how="left",
            validate="one_to_one",
        )
        .merge(
            indicators,
            on="geo",
            how="left",
            validate="one_to_one",
        )
    )

    # Regions without mapped OSM hiking ways receive zero values.
    result["hiking_way_count"] = (
        result["hiking_way_count"].fillna(0).astype("int64")
    )

    result["hiking_trail_length_km"] = (
        result["hiking_trail_length_km"].fillna(0.0)
    )

    result["hiking_trail_density_km_per_100km2"] = (
        result["hiking_trail_length_km"]
        / result["region_area_km2"]
        * 100
    )

    result["has_hiking_data"] = (
        result["hiking_way_count"] > 0
    )

    # Final validation.
    assert len(result) == EXPECTED_REGIONS
    assert result["geo"].nunique() == EXPECTED_REGIONS
    assert result["region_area_km2"].gt(0).all()
    assert result["hiking_trail_length_km"].ge(0).all()
    assert result["hiking_trail_density_km_per_100km2"].ge(0).all()

    required_columns = [
        "population",
        "tourist_nights",
        "tourism_intensity",
    ]

    if result[required_columns].isna().any().any():
        raise ValueError("Missing Eurostat indicator values.")

    # Save the tabular dataset.
    result.to_csv(OUTPUT_CSV, index=False)

    # Save the spatial dataset.
    spatial_result = regions.merge(
        result.drop(columns=["NUTS_ID", "NUTS_NAME", "CNTR_CODE",
                             "region_area_km2"]),
        left_on="NUTS_ID",
        right_on="geo",
        how="left",
        validate="one_to_one",
    )

    spatial_result.to_file(
        OUTPUT_GEOJSON,
        driver="GeoJSON",
    )

    print("\n========== FINAL REGIONAL DATASET ==========")
    print(f"Regions: {len(result)}")
    print(
        "Regions with hiking data:",
        int(result["has_hiking_data"].sum()),
    )
    print(
        "Regions without hiking data:",
        int((~result["has_hiking_data"]).sum()),
    )
    print(
        "Total regional hiking length:",
        f"{result['hiking_trail_length_km'].sum():,.2f} km",
    )
    print(
        "Mean hiking density:",
        f"{result['hiking_trail_density_km_per_100km2'].mean():.4f}",
    )
    print(
        "Median hiking density:",
        f"{result['hiking_trail_density_km_per_100km2'].median():.4f}",
    )

    print("\nOutput files:")
    print(OUTPUT_CSV)
    print(OUTPUT_GEOJSON)


if __name__ == "__main__":
    main()
