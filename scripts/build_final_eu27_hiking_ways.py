
import sqlite3
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely import wkb


DB_PATH = Path("data/processed/osm/eu27_hiking_ways_250101.sqlite")
RECOVERED_GPKG = Path("data/processed/osm/eu27_recovered_ways.gpkg")

OUTPUT_DIR = Path("data/processed/osm")
OUTPUT_GPKG = OUTPUT_DIR / "eu27_hiking_ways_final.gpkg"
OUTPUT_CSV = OUTPUT_DIR / "eu27_hiking_ways_final_metadata.csv"
RECOVERED_METADATA_CSV = (
    OUTPUT_DIR / "eu27_recovered_ways_metadata.csv"
)

CHUNK_SIZE = 25_000

# Shared schema for original and recovered ways.
OUTPUT_COLUMNS = [
    "osm_way_id",
    "geometry_source_country",
    "length_km",
    "highway",
    "surface",
    "tracktype",
    "name",
    "relation_source_countries",
    "relation_source_country_count",
    "geometry_source",
    "geometry",
]


def load_original_ways():
    """Stream original EU-27 ways from SQLite in batches."""
    con = sqlite3.connect(DB_PATH)

    try:
        cursor = con.execute("""
            SELECT
                w.osm_way_id,
                w.geometry_source_country,
                w.length_km,
                w.highway,
                w.surface,
                w.tracktype,
                w.name,
                ws.relation_source_countries,
                ws.relation_source_country_count,
                w.geometry_wkb
            FROM ways w
            JOIN way_sources ws
                ON w.osm_way_id = ws.osm_way_id
            ORDER BY w.osm_way_id
        """)

        columns = [
            "osm_way_id",
            "geometry_source_country",
            "length_km",
            "highway",
            "surface",
            "tracktype",
            "name",
            "relation_source_countries",
            "relation_source_country_count",
            "geometry_wkb",
        ]

        while True:
            rows = cursor.fetchmany(CHUNK_SIZE)

            if not rows:
                break

            df = pd.DataFrame(rows, columns=columns)

            geometries = [
                wkb.loads(value) for value in df.pop("geometry_wkb")
            ]

            gdf = gpd.GeoDataFrame(
                df,
                geometry=geometries,
                crs="EPSG:4326",
            ).to_crs("EPSG:3035")

            gdf["osm_way_id"] = gdf["osm_way_id"].astype("int64")
            gdf["relation_source_country_count"] = (
                gdf["relation_source_country_count"].astype("int64")
            )
            gdf["geometry_source"] = "eu27_country_extract"

            yield gdf

    finally:
        con.close()


def load_recovered_ways():
    """Load recovered ways and align their schema with original ways."""
    recovered = gpd.read_file(
        RECOVERED_GPKG,
        layer="recovered_ways",
    )

    # Keep additional recovery information separately.
    recovered_metadata = recovered[
        [
            "osm_way_id",
            "original_length_km",
            "inside_eu_ratio",
        ]
    ].copy()

    recovered = recovered.rename(columns={
        "recovery_country": "geometry_source_country",
        "clipped_length_km": "length_km",
    })

    recovered["osm_way_id"] = recovered["osm_way_id"].astype("int64")

    recovered["relation_source_country_count"] = (
        recovered["relation_source_countries"]
        .fillna("")
        .apply(
            lambda value: len(value.split(","))
            if value else 0
        )
        .astype("int64")
    )

    recovered["geometry_source"] = "recovered_from_external_extract"

    # Ensure all expected columns exist.
    for column in OUTPUT_COLUMNS:
        if column not in recovered.columns and column != "geometry":
            recovered[column] = None

    # Align the schema and column order.
    recovered = recovered[OUTPUT_COLUMNS]

    return recovered, recovered_metadata


def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(DB_PATH)

    if not RECOVERED_GPKG.exists():
        raise FileNotFoundError(RECOVERED_GPKG)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    recovered, recovered_metadata = load_recovered_ways()

    if recovered["osm_way_id"].duplicated().any():
        raise ValueError("Duplicate IDs in recovered dataset.")

    recovered_ids = set(recovered["osm_way_id"])

    # Remove previous outputs so a failed run cannot leave stale data.
    for output_file in [
        OUTPUT_GPKG,
        OUTPUT_CSV,
        RECOVERED_METADATA_CSV,
    ]:
        if output_file.exists():
            output_file.unlink()

    original_ids = set()
    original_count = 0
    first_chunk = True
    metadata_written = False

    print("Writing original EU-27 geometries...")

    for chunk in load_original_ways():
        chunk_ids = set(chunk["osm_way_id"])

        if original_ids.intersection(chunk_ids):
            raise ValueError("Duplicate IDs found in original ways.")

        if chunk_ids.intersection(recovered_ids):
            raise ValueError(
                "Recovered IDs already exist in original ways."
            )

        original_ids.update(chunk_ids)
        original_count += len(chunk)

        chunk.to_file(
            OUTPUT_GPKG,
            layer="hiking_ways",
            driver="GPKG",
            mode="w" if first_chunk else "a",
        )

        first_chunk = False

        chunk.drop(columns="geometry").to_csv(
            OUTPUT_CSV,
            mode="w" if not metadata_written else "a",
            header=not metadata_written,
            index=False,
        )

        metadata_written = True

        print(f"Original ways written: {original_count:,}")

    # Final cross-dataset uniqueness check.
    duplicate_ids = original_ids.intersection(recovered_ids)

    if duplicate_ids:
        raise ValueError(
            f"Duplicate IDs between original and recovered ways: "
            f"{sorted(duplicate_ids)}"
        )

    print("\nAppending recovered EU-27 geometries...")

    recovered.to_file(
        OUTPUT_GPKG,
        layer="hiking_ways",
        driver="GPKG",
        mode="a",
    )

    recovered.drop(columns="geometry").to_csv(
        OUTPUT_CSV,
        mode="a",
        header=False,
        index=False,
    )

    # Save recovery-specific metadata separately.
    recovered_metadata.to_csv(
        RECOVERED_METADATA_CSV,
        index=False,
    )

    total_count = original_count + len(recovered)
    unique_count = len(original_ids | recovered_ids)

    # Final integrity checks.
    if total_count != unique_count:
        raise ValueError(
            f"Count mismatch: total={total_count}, unique={unique_count}"
        )

    print("\n========== FINAL EU-27 DATASET ==========")
    print(f"Original ways: {original_count:,}")
    print(f"Recovered ways: {len(recovered):,}")
    print(f"Total ways: {total_count:,}")
    print(f"Unique IDs: {unique_count:,}")
    print(f"Duplicate IDs: {total_count - unique_count:,}")

    print("\nOutput files:")
    print(OUTPUT_GPKG)
    print(OUTPUT_CSV)
    print(RECOVERED_METADATA_CSV)


if __name__ == "__main__":
    main()
