
"""Build a combined dataset of unique hiking ways from OSM extracts."""

import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_collection.eu_countries import EU_COUNTRIES, OSM_SNAPSHOT
from src.data_collection.osm_way_extractor import (
    collect_eu_hiking_way_geometries,
    collect_eu_hiking_way_sources,
)


OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "osm"

OUTPUT_GEOJSON = (
    OUTPUT_DIR / f"eu_hiking_ways_partial_{OSM_SNAPSHOT}.geojson"
)

OUTPUT_MISSING = (
    OUTPUT_DIR / f"eu_hiking_ways_missing_ids_{OSM_SNAPSHOT}.csv"
)


def validate_dataset(gdf: gpd.GeoDataFrame) -> None:
    """Validate the combined hiking ways dataset."""

    print("\n========== DATASET VALIDATION ==========")

    if gdf.empty:
        raise ValueError("The combined GeoDataFrame is empty.")

    if "osm_way_id" not in gdf.columns:
        raise ValueError("Missing osm_way_id column.")

    null_ids = gdf["osm_way_id"].isna().sum()
    duplicate_ids = gdf["osm_way_id"].duplicated().sum()

    null_geometries = gdf.geometry.isna().sum()
    empty_geometries = gdf.geometry.is_empty.sum()
    invalid_geometries = (~gdf.geometry.is_valid).sum()

    print(f"Total rows: {len(gdf):,}")
    print(f"Unique OSM way IDs: {gdf['osm_way_id'].nunique():,}")
    print(f"Null IDs: {null_ids}")
    print(f"Duplicate IDs: {duplicate_ids}")
    print(f"Null geometries: {null_geometries}")
    print(f"Empty geometries: {empty_geometries}")
    print(f"Invalid geometries: {invalid_geometries}")
    print(f"CRS: {gdf.crs}")
    print(f"Geometry types: {gdf.geom_type.value_counts().to_dict()}")

    if null_ids or duplicate_ids:
        raise ValueError("OSM way ID validation failed.")

    if null_geometries or empty_geometries or invalid_geometries:
        raise ValueError("Geometry validation failed.")

    if gdf.crs is None:
        raise ValueError("Dataset has no CRS.")

    if gdf.crs.to_epsg() != 4326:
        raise ValueError(
            f"Expected EPSG:4326, got {gdf.crs}"
        )

    print("All validation checks passed.")
    print("========================================")


def save_missing_ids(
    missing_way_ids: set[int],
    way_sources: dict[int, set[str]],
) -> None:
    """Save unresolved OSM way IDs with their relation source countries."""

    records = [
        {
            "osm_way_id": way_id,
            "relation_source_countries": ",".join(
                sorted(way_sources.get(way_id, set()))
            ),
        }
        for way_id in sorted(missing_way_ids)
    ]

    missing_df = pd.DataFrame(
        records,
        columns=[
            "osm_way_id",
            "relation_source_countries",
        ],
    )

    missing_df.to_csv(OUTPUT_MISSING, index=False)

    print(f"\nMissing IDs saved to: {OUTPUT_MISSING}")
    print(f"Missing IDs: {len(missing_df):,}")


def main() -> None:
    """Build and save the combined OSM hiking ways dataset."""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Step 1: Collect relation way IDs from the original seed countries.
    source_countries = {
        code: EU_COUNTRIES[code]
        for code in ["BG", "EL", "RO"]
    }

    print("\n========== STEP 1: COLLECT WAY IDs ==========")

    way_sources = collect_eu_hiking_way_sources(
        countries=source_countries,
    )

    all_way_ids = set(way_sources)

    print(f"\nTotal unique relation way IDs: {len(all_way_ids):,}")

    # Step 2: Collect geometries from the original countries and Serbia.
    existing_geometry_countries = {
        **source_countries,
        "RS": "serbia",
    }

    print("\n========== STEP 2: ORIGINAL GEOMETRIES ==========")

    existing_gdf = collect_eu_hiking_way_geometries(
        countries=existing_geometry_countries,
        selected_way_ids=all_way_ids,
        way_sources=way_sources,
    )

    existing_ids = set(existing_gdf["osm_way_id"])

    missing_before_recovery = all_way_ids - existing_ids

    print(
        f"\nGeometries found in original scan: "
        f"{len(existing_gdf):,}"
    )
    print(
        f"IDs still missing: "
        f"{len(missing_before_recovery):,}"
    )

    # Step 3: Recover missing geometries from neighboring country extracts.
    recovery_countries = {
        "MD": "moldova",
        "UA": "ukraine",
        "HU": "hungary",
    }

    print("\n========== STEP 3: RECOVER MISSING GEOMETRIES ==========")

    recovered_gdf = collect_eu_hiking_way_geometries(
        countries=recovery_countries,
        selected_way_ids=missing_before_recovery,
        way_sources=way_sources,
    )

    # Step 4: Combine both GeoDataFrames.
    print("\n========== STEP 4: COMBINE DATASETS ==========")

    if recovered_gdf.crs != existing_gdf.crs:
        recovered_gdf = recovered_gdf.to_crs(existing_gdf.crs)

    combined_gdf = gpd.GeoDataFrame(
        pd.concat(
            [existing_gdf, recovered_gdf],
            ignore_index=True,
        ),
        geometry="geometry",
        crs=existing_gdf.crs,
    )

    found_ids = set(combined_gdf["osm_way_id"])
    missing_way_ids = all_way_ids - found_ids

    print(f"Original geometries: {len(existing_gdf):,}")
    print(f"Recovered geometries: {len(recovered_gdf):,}")
    print(f"Combined geometries: {len(combined_gdf):,}")
    print(f"Unresolved IDs: {len(missing_way_ids):,}")

    # Step 5: Validate the combined dataset.
    validate_dataset(combined_gdf)

    coverage = (
        len(found_ids) / len(all_way_ids) * 100
        if all_way_ids
        else 0
    )

    print(f"\nGeometry coverage: {coverage:.2f}%")

    print("\nGeometry source distribution:")
    print(
        combined_gdf["geometry_source_country"]
        .value_counts(dropna=False)
        .to_string()
    )

    # Step 6: Save outputs.
    print("\n========== STEP 5: SAVE OUTPUTS ==========")

    combined_gdf.to_file(
        OUTPUT_GEOJSON,
        driver="GeoJSON",
    )

    save_missing_ids(
        missing_way_ids=missing_way_ids,
        way_sources=way_sources,
    )

    print(f"\nGeoJSON saved to: {OUTPUT_GEOJSON}")
    print("\n========== BUILD COMPLETED ==========")


if __name__ == "__main__":
    main()
