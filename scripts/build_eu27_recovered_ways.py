
import sqlite3
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely import wkb


DB_PATH = Path("data/processed/osm/eu27_hiking_ways_250101.sqlite")
COVERAGE_CSV = Path("data/processed/osm/recovered_ways_eu_coverage.csv")
EU_GEOJSON = Path("data/processed/gisco/nuts2_2024_eu27.geojson")

OUTPUT_DIR = Path("data/processed/osm")
OUTPUT_GPKG = OUTPUT_DIR / "eu27_recovered_ways.gpkg"
OUTPUT_CSV = OUTPUT_DIR / "eu27_recovered_ways.csv"

TARGET_IDS = [
    68455822,
    474290548,
    715583470,
    1068821433,
]


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    coverage = pd.read_csv(COVERAGE_CSV)

    selected = coverage[
        coverage["osm_way_id"].isin(TARGET_IDS)
    ].copy()

    if set(selected["osm_way_id"]) != set(TARGET_IDS):
        raise ValueError("Not all four target OSM way IDs were found.")

    regions = gpd.read_file(EU_GEOJSON).to_crs("EPSG:3035")
    eu_geometry = regions.geometry.union_all()

    if not eu_geometry.is_valid:
        eu_geometry = eu_geometry.make_valid()

    con = sqlite3.connect(DB_PATH)

    output_rows = []

    for _, metadata in selected.iterrows():
        way_id = int(metadata["osm_way_id"])

        row = con.execute(
            """
            SELECT
                recovery_country,
                length_km,
                highway,
                surface,
                tracktype,
                name,
                geometry_wkb
            FROM recovered_ways
            WHERE osm_way_id = ?
            ORDER BY recovery_country
            LIMIT 1
            """,
            (way_id,),
        ).fetchone()

        if row is None:
            raise ValueError(f"Geometry not found for OSM way {way_id}")

        (
            recovery_country,
            original_length_km,
            highway,
            surface,
            tracktype,
            name,
            geometry_wkb,
        ) = row

        geometry = wkb.loads(geometry_wkb)

        # Original WKB geometry is in EPSG:4326.
        geometry_gdf = gpd.GeoDataFrame(
            {"osm_way_id": [way_id]},
            geometry=[geometry],
            crs="EPSG:4326",
        ).to_crs("EPSG:3035")

        original_geometry = geometry_gdf.geometry.iloc[0]

        clipped_geometry = original_geometry.intersection(eu_geometry)

        if clipped_geometry.is_empty:
            raise ValueError(f"Way {way_id} has no geometry inside EU-27.")

        if not clipped_geometry.is_valid:
            clipped_geometry = clipped_geometry.make_valid()

        if clipped_geometry.geom_type not in ("LineString", "MultiLineString"):
            raise ValueError(
                f"Unexpected geometry type for {way_id}: "
                f"{clipped_geometry.geom_type}"
            )

        clipped_length_km = clipped_geometry.length / 1000

        if clipped_length_km <= 0:
            raise ValueError(f"Way {way_id} has zero clipped length.")

        output_rows.append({
            "osm_way_id": way_id,
            "recovery_country": recovery_country,
            "relation_source_countries": metadata[
                "relation_source_countries"
            ],
            "original_length_km": original_length_km,
            "inside_eu_ratio": metadata["inside_eu_ratio"],
            "clipped_length_km": clipped_length_km,
            "highway": highway,
            "surface": surface,
            "tracktype": tracktype,
            "name": name,
            "geometry": clipped_geometry,
        })

        print(
            f"{way_id}: {clipped_length_km:.4f} km inside EU-27 "
            f"({metadata['inside_eu_ratio']:.2%})"
        )

    con.close()

    result = gpd.GeoDataFrame(
        output_rows,
        geometry="geometry",
        crs="EPSG:3035",
    )

    if result["osm_way_id"].duplicated().any():
        raise ValueError("Duplicate OSM way IDs found.")

    if not result.geometry.is_valid.all():
        raise ValueError("Invalid clipped geometries found.")

    # Replace the output layer if the script is run again.
    if OUTPUT_GPKG.exists():
        OUTPUT_GPKG.unlink()

    result.to_file(
        OUTPUT_GPKG,
        layer="recovered_ways",
        driver="GPKG",
    )

    result.drop(columns="geometry").to_csv(
        OUTPUT_CSV,
        index=False,
    )

    print("\n========== EU-27 RECOVERED WAYS ==========")
    print(f"Unique ways: {len(result):,}")
    print(f"Total clipped length: {result['clipped_length_km'].sum():.4f} km")
    print(f"All geometries valid: {result.geometry.is_valid.all()}")
    print(f"Output: {OUTPUT_GPKG}")
    print(f"Metadata: {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
