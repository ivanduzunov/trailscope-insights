
"""Download and process Eurostat GISCO NUTS 2 boundaries."""

from pathlib import Path

import geopandas as gpd
import requests
import shapely


PROJECT_ROOT = Path(__file__).resolve().parents[2]

BASE_URL = (
    "https://gisco-services.ec.europa.eu/"
    "distribution/v2/nuts/geojson"
)

FILENAME = "NUTS_RG_01M_2024_3035_LEVL_2.geojson"

RAW_DIR = PROJECT_ROOT / "data/raw/gisco"
PROCESSED_DIR = PROJECT_ROOT / "data/processed/gisco"

RAW_FILE = RAW_DIR / "nuts2_2024.geojson"
PROCESSED_FILE = (
    PROCESSED_DIR / "nuts2_2024_eu27.geojson"
)

EU27_COUNTRIES = {
    "AT", "BE", "BG", "CY", "CZ", "DE", "DK",
    "EE", "EL", "ES", "FI", "FR", "HR", "HU",
    "IE", "IT", "LT", "LU", "LV", "MT", "NL",
    "PL", "PT", "RO", "SE", "SI", "SK",
}

EXPECTED_REGIONS = 244


def download_gisco_data(force: bool = False) -> Path:
    """Download the original GISCO GeoJSON dataset."""

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    if RAW_FILE.exists() and not force:
        print(f"GISCO source already exists: {RAW_FILE}")
        return RAW_FILE

    url = f"{BASE_URL}/{FILENAME}"
    temporary_file = RAW_FILE.with_suffix(".geojson.part")

    print(f"Downloading GISCO data: {url}")

    try:
        with requests.get(
            url,
            stream=True,
            timeout=(30, 120),
        ) as response:
            response.raise_for_status()

            total_size = int(
                response.headers.get("content-length", 0)
            )
            downloaded = 0

            with temporary_file.open("wb") as file:
                for chunk in response.iter_content(
                    chunk_size=1024 * 1024
                ):
                    if not chunk:
                        continue

                    file.write(chunk)
                    downloaded += len(chunk)

                    if total_size:
                        progress = downloaded / total_size * 100
                        print(
                            f"\rProgress: {progress:.1f}%",
                            end="",
                        )

        temporary_file.replace(RAW_FILE)
        print("\nGISCO download completed.")

    except Exception:
        temporary_file.unlink(missing_ok=True)
        raise

    print(f"GISCO source saved: {RAW_FILE}")

    return RAW_FILE



def process_gisco_data(input_file: Path) -> Path:
    """Filter and validate GISCO EU-27 NUTS 2 boundaries."""

    print("\nProcessing GISCO boundaries...")

    gdf = gpd.read_file(input_file)

    required_columns = {
        "NUTS_ID",
        "LEVL_CODE",
        "CNTR_CODE",
        "NAME_LATN",
        "geometry",
    }

    missing_columns = required_columns - set(gdf.columns)

    if missing_columns:
        raise ValueError(
            f"Missing GISCO columns: {sorted(missing_columns)}"
        )

    gdf = gdf[
        (gdf["LEVL_CODE"] == 2)
        & (gdf["CNTR_CODE"].isin(EU27_COUNTRIES))
    ].copy()

    if gdf["NUTS_ID"].duplicated().any():
        raise ValueError("Duplicate NUTS codes found.")

    if len(gdf) != EXPECTED_REGIONS:
        raise ValueError(
            f"Expected {EXPECTED_REGIONS} regions, "
            f"found {len(gdf)}."
        )

    if gdf.geometry.isna().any():
        raise ValueError("Missing geometries found.")

    if gdf.geometry.is_empty.any():
        raise ValueError("Empty geometries found.")

    # Identify invalid geometries.
    invalid_mask = ~gdf.geometry.is_valid
    invalid_count = int(invalid_mask.sum())

    print(f"Invalid geometries before repair: {invalid_count}")

    # Repair only invalid geometries.
    if invalid_count:
        print("Repairing invalid geometries...")

        geometry_column = gdf.geometry.name

        gdf.loc[invalid_mask, geometry_column] = (
            gdf.loc[invalid_mask].geometry.make_valid()
        )

    # Validate geometries after repair.
    remaining_invalid = ~gdf.geometry.is_valid

    if remaining_invalid.any():
        invalid_regions = gdf.loc[
            remaining_invalid, "NUTS_ID"
        ].tolist()

        raise ValueError(
            "Some geometries remain invalid after repair: "
            f"{invalid_regions}"
        )

    if gdf.geometry.is_empty.any():
        raise ValueError(
            "Empty geometries found after repair."
        )

    # NUTS 2 boundaries must remain polygonal.
    allowed_geometry_types = {"Polygon", "MultiPolygon"}

    unexpected_types = (
        set(gdf.geometry.geom_type.unique())
        - allowed_geometry_types
    )

    if unexpected_types:
        raise ValueError(
            "Unexpected geometry types after repair: "
            f"{sorted(unexpected_types)}"
        )

    repaired_count = invalid_count

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    gdf.to_file(PROCESSED_FILE, driver="GeoJSON")

    print("\n========== GISCO SUMMARY ==========")
    print("NUTS version: 2024")
    print(f"Regions: {len(gdf)}")
    print(f"CRS: {gdf.crs}")
    print(f"Repaired geometries: {repaired_count}")
    print(f"Invalid geometries after repair: {remaining_invalid.sum()}")
    print(f"Output: {PROCESSED_FILE}")
    print("===================================")

    return PROCESSED_FILE



def main(force: bool = False):
    """Execute the GISCO collection workflow."""

    raw_file = download_gisco_data(force=force)
    process_gisco_data(raw_file)
