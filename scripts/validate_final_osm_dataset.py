
import sqlite3
from pathlib import Path

import numpy as np
import pyogrio
import shapely


GPKG_PATH = Path(
    "data/processed/osm/eu27_hiking_ways_final.gpkg"
)

LAYER_NAME = "hiking_ways"

EXPECTED_FEATURES = 3_440_360
EXPECTED_RECOVERED = 4

CHUNK_SIZE = 25_000

OUTPUT_DIR = Path("data/processed/osm")
INVALID_GEOMETRIES_CSV = (
    OUTPUT_DIR / "eu27_hiking_ways_invalid_geometries.csv"
)


def check_database_integrity():
    """Check record count, unique IDs and missing IDs using SQLite."""

    connection = sqlite3.connect(GPKG_PATH)

    try:
        result = connection.execute("""
            SELECT
                COUNT(*) AS total,
                COUNT(DISTINCT osm_way_id) AS unique_ids,
                SUM(osm_way_id IS NULL) AS missing_ids
            FROM hiking_ways
        """).fetchone()

        total, unique_ids, missing_ids = result

        print("\n========== DATABASE CHECK ==========")
        print(f"Total records: {total:,}")
        print(f"Unique IDs: {unique_ids:,}")
        print(f"Missing IDs: {missing_ids or 0:,}")
        print(f"Duplicate IDs: {total - unique_ids:,}")

        return total, unique_ids, missing_ids or 0

    finally:
        connection.close()


def check_recovered_ways():
    """Check whether all four recovered ways are present."""

    connection = sqlite3.connect(GPKG_PATH)

    try:
        result = connection.execute("""
            SELECT
                COUNT(*)
            FROM hiking_ways
            WHERE geometry_source =
                'recovered_from_external_extract'
        """).fetchone()

        recovered_count = result[0]

        print("\n========== RECOVERED WAYS CHECK ==========")
        print(f"Recovered ways: {recovered_count:,}")

        return recovered_count

    finally:
        connection.close()


def check_geometries():
    """Validate geometries in chunks to limit memory usage."""

    total_checked = 0
    invalid_count = 0
    empty_count = 0
    missing_count = 0
    wrong_type_count = 0

    invalid_records = []

    print("\n========== GEOMETRY VALIDATION ==========")

    info = pyogrio.read_info(
        GPKG_PATH,
        layer=LAYER_NAME,
    )

    total_features = info["features"]

    for offset in range(0, total_features, CHUNK_SIZE):

        chunk = pyogrio.read_dataframe(
            GPKG_PATH,
            layer=LAYER_NAME,
            columns=["osm_way_id"],
            skip_features=offset,
            max_features=CHUNK_SIZE,
        )

        geometries = chunk.geometry.array

        total_checked += len(chunk)

        missing_mask = chunk.geometry.isna().to_numpy()
        empty_mask = shapely.is_empty(geometries)
        valid_mask = shapely.is_valid(geometries)

        type_mask = np.array([
            geometry.geom_type == "LineString"
            if geometry is not None
            else False
            for geometry in geometries
        ])

        missing_count += int(missing_mask.sum())
        empty_count += int(empty_mask.sum())
        invalid_count += int((~valid_mask & ~missing_mask).sum())
        wrong_type_count += int((~type_mask).sum())

        problem_mask = (
            missing_mask
            | empty_mask
            | ~valid_mask
            | ~type_mask
        )

        if problem_mask.any():

            problem_rows = chunk.loc[
                problem_mask,
                ["osm_way_id"],
            ].copy()

            problem_rows["missing"] = missing_mask[problem_mask]
            problem_rows["empty"] = empty_mask[problem_mask]
            problem_rows["valid"] = valid_mask[problem_mask]
            problem_rows["line_string"] = type_mask[problem_mask]

            invalid_records.append(problem_rows)

        if total_checked % 250_000 == 0:
            print(f"Checked: {total_checked:,}")

    if invalid_records:
        import pandas as pd

        pd.concat(
            invalid_records,
            ignore_index=True,
        ).to_csv(
            INVALID_GEOMETRIES_CSV,
            index=False,
        )

    print("\n========== GEOMETRY RESULTS ==========")
    print(f"Geometries checked: {total_checked:,}")
    print(f"Missing geometries: {missing_count:,}")
    print(f"Empty geometries: {empty_count:,}")
    print(f"Invalid geometries: {invalid_count:,}")
    print(f"Wrong geometry types: {wrong_type_count:,}")

    if invalid_records:
        print(f"\nProblem records saved to: {INVALID_GEOMETRIES_CSV}")

    return {
        "total_checked": total_checked,
        "missing": missing_count,
        "empty": empty_count,
        "invalid": invalid_count,
        "wrong_type": wrong_type_count,
    }


def main():

    if not GPKG_PATH.exists():
        raise FileNotFoundError(GPKG_PATH)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    info = pyogrio.read_info(
        GPKG_PATH,
        layer=LAYER_NAME,
    )

    print("========== DATASET INFORMATION ==========")
    print(f"Layer: {info['layer_name']}")
    print(f"CRS: {info['crs']}")
    print(f"Geometry type: {info['geometry_type']}")
    print(f"Features: {info['features']:,}")

    total, unique_ids, missing_ids = check_database_integrity()

    recovered_count = check_recovered_ways()

    geometry_results = check_geometries()

    checks = {
        "Expected feature count": total == EXPECTED_FEATURES,
        "Unique IDs": total == unique_ids,
        "No missing IDs": missing_ids == 0,
        "Expected recovered ways": recovered_count == EXPECTED_RECOVERED,
        "All geometries checked": (
            geometry_results["total_checked"] == total
        ),
        "No missing geometries": geometry_results["missing"] == 0,
        "No empty geometries": geometry_results["empty"] == 0,
        "No invalid geometries": geometry_results["invalid"] == 0,
        "All geometries are LineString": (
            geometry_results["wrong_type"] == 0
        ),
        "Correct CRS": info["crs"] == "EPSG:3035",
    }

    print("\n========== FINAL VALIDATION ==========")

    for name, passed in checks.items():
        status = "PASS" if passed else "FAIL"
        print(f"{status}: {name}")

    if all(checks.values()):
        print("\nDATASET VALIDATION SUCCESSFUL")
    else:
        print("\nDATASET VALIDATION FAILED")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
