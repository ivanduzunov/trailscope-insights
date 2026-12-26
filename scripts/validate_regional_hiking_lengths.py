
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio
import shapely


OSM_PATH = Path(
    "data/processed/osm/eu27_hiking_ways_final.gpkg"
)

NUTS_PATH = Path(
    "data/processed/gisco/nuts2_2024_eu27.geojson"
)

REGIONAL_CSV = Path(
    "data/processed/integrated/regional_hiking_indicators_2024.csv"
)

CHUNK_SIZE = 25_000


def main():
    print("Loading EU-27 regional boundaries...")

    regions = gpd.read_file(NUTS_PATH)

    eu_geometry = shapely.union_all(
        regions.geometry.array
    )

    print("Loading regional results...")

    regional = pd.read_csv(REGIONAL_CSV)

    regional_total_km = (
        regional["hiking_trail_length_km"].sum()
    )

    print("\n========== REGIONAL TOTAL ==========")
    print(f"Regional length: {regional_total_km:,.3f} km")

    print("\n========== GLOBAL SPATIAL VALIDATION ==========")

    info = pyogrio.read_info(
        OSM_PATH,
        layer="hiking_ways",
    )

    total_features = info["features"]

    global_length_m = 0.0
    intersecting_ways = 0
    processed = 0

    for offset in range(0, total_features, CHUNK_SIZE):
        chunk = pyogrio.read_dataframe(
            OSM_PATH,
            layer="hiking_ways",
            skip_features=offset,
            max_features=CHUNK_SIZE,
            columns=["osm_way_id"],
            use_arrow=False,
        )

        clipped = shapely.intersection(
            chunk.geometry.array,
            eu_geometry,
        )

        lengths = shapely.length(clipped)

        valid = lengths > 0

        global_length_m += lengths[valid].sum()
        intersecting_ways += int(valid.sum())

        processed += len(chunk)

        print(
            f"Processed: {processed:,}/{total_features:,}"
        )

    global_length_km = global_length_m / 1000

    difference_km = (
        regional_total_km - global_length_km
    )

    difference_percent = (
        difference_km / global_length_km * 100
        if global_length_km
        else float("nan")
    )

    print("\n========== VALIDATION RESULTS ==========")
    print(f"Total OSM features: {total_features:,}")
    print(f"Intersecting unique ways: {intersecting_ways:,}")

    print(
        f"Regional sum: {regional_total_km:,.3f} km"
    )

    print(
        f"Global EU intersection: {global_length_km:,.3f} km"
    )

    print(
        f"Difference: {difference_km:,.3f} km"
    )

    print(
        f"Difference percentage: {difference_percent:.6f}%"
    )


if __name__ == "__main__":
    main()
