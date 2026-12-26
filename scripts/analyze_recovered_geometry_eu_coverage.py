
import sqlite3
from pathlib import Path

import geopandas as gpd
import pandas as pd
from pyproj import Transformer
from shapely import wkb
from shapely.ops import transform


DB_PATH = Path("data/processed/osm/eu27_hiking_ways_250101.sqlite")
EU_GEOJSON = Path("data/processed/gisco/nuts2_2024_eu27.geojson")

OUTPUT_DIR = Path("data/processed/osm")
DETAIL_OUTPUT = OUTPUT_DIR / "recovered_ways_eu_coverage.csv"
SUMMARY_OUTPUT = OUTPUT_DIR / "recovered_ways_eu_coverage_summary.csv"

# OSM WKB geometries use longitude/latitude (EPSG:4326).
# The GISCO NUTS geometry uses EPSG:3035.
TRANSFORMER = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:3035",
    always_xy=True,
)

LENGTH_TOLERANCE = 0.01  # 1%


def load_eu_geometry():
    print("Loading EU-27 boundaries...")

    regions = gpd.read_file(EU_GEOJSON)

    if regions.crs is None:
        raise ValueError("The EU boundaries file has no CRS information.")

    regions = regions.to_crs("EPSG:3035")

    eu_geometry = regions.geometry.union_all()

    if not eu_geometry.is_valid:
        eu_geometry = eu_geometry.make_valid()

    print(f"EU-27 regions loaded: {len(regions)}")
    print(f"EU geometry valid: {eu_geometry.is_valid}")

    return eu_geometry


def classify_geometry(geometry_wkb, eu_geometry):
    geometry = wkb.loads(geometry_wkb)

    if geometry.is_empty:
        return None, None, None, "EMPTY"

    if not geometry.is_valid:
        geometry = geometry.make_valid()

    geometry = transform(TRANSFORMER.transform, geometry)

    total_length = geometry.length

    if total_length == 0:
        return None, None, None, "ZERO_LENGTH"

    inside_geometry = geometry.intersection(eu_geometry)

    inside_length = inside_geometry.length
    outside_length = max(0.0, total_length - inside_length)

    inside_ratio = inside_length / total_length
    outside_ratio = outside_length / total_length

    if outside_ratio <= LENGTH_TOLERANCE:
        classification = "INSIDE_EU"
    elif inside_ratio <= LENGTH_TOLERANCE:
        classification = "OUTSIDE_EU"
    else:
        classification = "CROSSES_EU_BOUNDARY"

    return (
        inside_ratio,
        outside_ratio,
        total_length / 1000,
        classification,
    )


def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(DB_PATH)

    if not EU_GEOJSON.exists():
        raise FileNotFoundError(EU_GEOJSON)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    eu_geometry = load_eu_geometry()

    con = sqlite3.connect(DB_PATH)

    query = """
        SELECT
            rw.osm_way_id,
            rw.recovery_country,
            rw.length_km,
            ws.relation_source_countries,
            ws.relation_source_country_count,
            rw.geometry_wkb
        FROM recovered_ways rw
        JOIN way_sources ws
            ON rw.osm_way_id = ws.osm_way_id
        ORDER BY rw.osm_way_id
    """

    rows = con.execute(query).fetchall()
    con.close()

    print(f"\nRecovered geometries to analyze: {len(rows):,}")

    results = []

    for index, row in enumerate(rows, start=1):
        (
            way_id,
            recovery_country,
            original_length_km,
            relation_countries,
            relation_country_count,
            geometry_wkb,
        ) = row

        try:
            (
                inside_ratio,
                outside_ratio,
                projected_length_km,
                classification,
            ) = classify_geometry(geometry_wkb, eu_geometry)

            error = None

        except Exception as exc:
            inside_ratio = None
            outside_ratio = None
            projected_length_km = None
            classification = "ERROR"
            error = str(exc)

        results.append({
            "osm_way_id": way_id,
            "recovery_country": recovery_country,
            "original_length_km": original_length_km,
            "relation_source_countries": relation_countries,
            "relation_source_country_count": relation_country_count,
            "inside_eu_ratio": inside_ratio,
            "outside_eu_ratio": outside_ratio,
            "projected_length_km": projected_length_km,
            "classification": classification,
            "error": error,
        })

        if index % 2000 == 0:
            print(f"Processed: {index:,}/{len(rows):,}")

    df = pd.DataFrame(results)

    df.to_csv(DETAIL_OUTPUT, index=False)

    summary = (
        df.groupby(
            ["recovery_country", "classification"],
            dropna=False,
        )
        .size()
        .reset_index(name="way_count")
    )

    total_summary = (
        df.groupby("classification", dropna=False)
        .size()
        .reset_index(name="way_count")
    )

    total_summary.insert(0, "recovery_country", "ALL")

    summary = pd.concat(
        [summary, total_summary],
        ignore_index=True,
    )

    summary.to_csv(SUMMARY_OUTPUT, index=False)

    print("\n========== EU GEOGRAPHIC COVERAGE ==========")

    print("\nOverall:")
    print(df["classification"].value_counts(dropna=False))

    print("\nBy recovery country:")
    print(
        df.groupby(
            ["recovery_country", "classification"],
            dropna=False,
        ).size()
    )

    print("\nErrors:")
    print((df["classification"] == "ERROR").sum())

    print("\nOutput files:")
    print(DETAIL_OUTPUT)
    print(SUMMARY_OUTPUT)


if __name__ == "__main__":
    main()
