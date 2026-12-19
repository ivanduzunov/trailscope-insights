
"""Download and process Eurostat regional population data."""

import json
from itertools import product
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests


PROJECT_ROOT = Path(__file__).resolve().parents[2]

API_URL = (
    "https://ec.europa.eu/eurostat/api/"
    "dissemination/statistics/1.0/data/demo_r_d2jan"
)

RAW_DIR = PROJECT_ROOT / "data/raw/eurostat"
PROCESSED_DIR = PROJECT_ROOT / "data/processed/eurostat"

GISCO_FILE = (
    PROJECT_ROOT
    / "data/processed/gisco/nuts2_2024_eu27.geojson"
)

YEAR = "2024"


def download_population_data(force: bool = False) -> Path:
    """Download the original Eurostat population JSON-stat response."""

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    output_file = RAW_DIR / f"population_{YEAR}.json"

    if output_file.exists() and not force:
        print(f"Raw dataset already exists: {output_file}")
        return output_file

    params = {
        "geoLevel": "nuts2",
        "time": YEAR,
        "freq": "A",
        "unit": "NR",
        "sex": "T",
        "age": "TOTAL",
        "format": "JSON",
        "lang": "EN",
    }

    print("Downloading Eurostat population data...")

    response = requests.get(
        API_URL,
        params=params,
        timeout=(30, 120),
    )
    response.raise_for_status()

    data = response.json()

    if "id" not in data or "value" not in data:
        raise ValueError(
            "Unexpected Eurostat JSON-stat response."
        )

    temporary_file = output_file.with_suffix(".json.part")

    try:
        with temporary_file.open(
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                data,
                file,
                ensure_ascii=False,
            )

        temporary_file.replace(output_file)

    except Exception:
        temporary_file.unlink(missing_ok=True)
        raise

    print(f"Raw dataset saved: {output_file}")

    return output_file


def get_category_codes(dimension: dict) -> list:
    """Return category codes ordered by their JSON-stat index."""

    index = dimension["category"]["index"]

    return sorted(
        index,
        key=index.get,
    )


def process_population_data(input_file: Path) -> Path:
    """Convert Eurostat JSON-stat data into a NUTS 2024 CSV."""

    if not GISCO_FILE.exists():
        raise FileNotFoundError(
            f"GISCO regional dataset not found: {GISCO_FILE}"
        )

    with input_file.open(encoding="utf-8") as file:
        data = json.load(file)

    dimension_ids = data["id"]
    dimension_sizes = data["size"]
    dimensions = data["dimension"]
    values = data["value"]

    expected_dimensions = {
        "geo",
        "time",
        "freq",
        "unit",
        "sex",
        "age",
    }

    if not expected_dimensions.issubset(dimension_ids):
        raise ValueError(
            "Eurostat response is missing expected dimensions."
        )

    categories = {
        dimension_id: get_category_codes(
            dimensions[dimension_id]
        )
        for dimension_id in dimension_ids
    }

    dimension_positions = {
        dimension_id: position
        for position, dimension_id in enumerate(
            dimension_ids
        )
    }

    # Use GISCO as the reference for NUTS 2024 regions.
    gisco = gpd.read_file(GISCO_FILE)

    required_columns = {"NUTS_ID", "NAME_LATN"}

    if not required_columns.issubset(gisco.columns):
        raise ValueError(
            "GISCO dataset is missing required columns: "
            f"{required_columns - set(gisco.columns)}"
        )

    if gisco["NUTS_ID"].duplicated().any():
        raise ValueError(
            "GISCO contains duplicate NUTS region codes."
        )

    region_names = (
        gisco.set_index("NUTS_ID")["NAME_LATN"].to_dict()
    )

    expected_regions = set(region_names)

    records = []

    # Iterate through all JSON-stat dimension combinations.
    for coordinates in product(
        *(range(size) for size in dimension_sizes)
    ):
        flat_index = 0

        for position, coordinate in enumerate(coordinates):
            flat_index = (
                flat_index * dimension_sizes[position]
                + coordinate
            )

        geo_position = coordinates[
            dimension_positions["geo"]
        ]

        geo_code = categories["geo"][geo_position]

        # Keep only regions present in the GISCO NUTS 2024 dataset.
        if geo_code not in expected_regions:
            continue

        value = values.get(str(flat_index))

        # Missing observations are not present in the value dictionary.
        if value is None:
            continue

        time_position = coordinates[
            dimension_positions["time"]
        ]

        year = categories["time"][time_position]

        records.append({
            "geo": geo_code,
            "geo_name": region_names[geo_code],
            "year": year,
            "population": value,
        })

    df = pd.DataFrame(records)

    if df.empty:
        raise ValueError(
            "No population observations were extracted."
        )

    df = df.sort_values(
        by="geo",
        ignore_index=True,
    )

    duplicates = df.duplicated(
        subset=["geo", "year"]
    )

    if duplicates.any():
        raise ValueError(
            f"Found {duplicates.sum()} duplicate observations."
        )

    # Validate that every GISCO region has one population observation.
    extracted_regions = set(df["geo"])

    missing_regions = expected_regions - extracted_regions
    unexpected_regions = extracted_regions - expected_regions

    if missing_regions or unexpected_regions:
        raise ValueError(
            "Population coverage does not match GISCO.\n"
            f"Missing regions: {sorted(missing_regions)}\n"
            f"Unexpected regions: {sorted(unexpected_regions)}"
        )

    if len(df) != len(expected_regions):
        raise ValueError(
            "Unexpected number of population observations: "
            f"{len(df)} instead of {len(expected_regions)}."
        )

    if df["population"].isna().any():
        raise ValueError(
            "Population dataset contains missing values."
        )

    PROCESSED_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_file = (
        PROCESSED_DIR / f"population_{YEAR}.csv"
    )

    df.to_csv(
        output_file,
        index=False,
    )

    print("\n========== POPULATION SUMMARY ==========")
    print(f"Reference year: {YEAR}")
    print(f"Reference date: 1 January {YEAR}")
    print(f"NUTS 2024 regions: {len(expected_regions)}")
    print(f"Population observations: {len(df)}")
    print(f"Missing population: {df['population'].isna().sum()}")
    print(
        f"Duplicate observations: "
        f"{df.duplicated(['geo', 'year']).sum()}"
    )
    print(f"Total population: {df['population'].sum():,.0f}")
    print(f"Output: {output_file}")
    print("========================================")

    return output_file


def main(force: bool = False):
    """Execute the Eurostat population collection workflow."""

    raw_file = download_population_data(force=force)
    process_population_data(raw_file)
