
"""Download and process Eurostat regional tourism data."""

import json
from itertools import product
from pathlib import Path

import pandas as pd
import requests


PROJECT_ROOT = Path(__file__).resolve().parents[2]

API_URL = (
    "https://ec.europa.eu/eurostat/api/"
    "dissemination/statistics/1.0/data/tour_occ_nin2m"
)

RAW_DIR = PROJECT_ROOT / "data/raw/eurostat"
PROCESSED_DIR = PROJECT_ROOT / "data/processed/eurostat"

YEAR = "2024"

# EU-27 country codes used as prefixes in NUTS region codes.
EU27_COUNTRIES = {
    "AT", "BE", "BG", "CY", "CZ", "DE", "DK",
    "EE", "EL", "ES", "FI", "FR", "HR", "HU",
    "IE", "IT", "LT", "LU", "LV", "MT", "NL",
    "PL", "PT", "RO", "SE", "SI", "SK",
}

# Legacy NUTS 2021 codes that are not valid NUTS 2024
# regional identifiers.
LEGACY_NUTS_CODES = {
    "NL31",
    "NL33",
    "PT16",
    "PT17",
    "PT18",
}


def download_eurostat_data(force: bool = False) -> Path:
    """Download the original Eurostat JSON-stat response."""

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    output_file = RAW_DIR / f"tourism_nights_{YEAR}.json"

    if output_file.exists() and not force:
        print(f"Raw dataset already exists: {output_file}")
        return output_file

    params = {
        "geoLevel": "nuts2",
        "time": YEAR,
        "freq": "A",
        "c_resid": "TOTAL",
        "unit": "NR",
        "nace_r2": "I551-I553",
        "format": "JSON",
        "lang": "EN",
    }

    print("Downloading Eurostat tourism data...")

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


def process_eurostat_data(input_file: Path) -> Path:
    """Convert Eurostat JSON-stat data into a regional CSV."""

    with input_file.open(encoding="utf-8") as file:
        data = json.load(file)

    dimension_ids = data["id"]
    dimension_sizes = data["size"]
    dimensions = data["dimension"]
    values = data["value"]

    expected_dimensions = {
        "geo",
        "month",
        "time",
        "freq",
        "c_resid",
        "unit",
        "nace_r2",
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

    geo_labels = dimensions["geo"]["category"].get(
        "label", {}
    )

    month_labels = dimensions["month"]["category"].get(
        "label", {}
    )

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

        # Missing observations are not present in the value dictionary.
        value = values.get(str(flat_index))

        geo_position = coordinates[
            dimension_positions["geo"]
        ]

        geo_code = categories["geo"][geo_position]

        # Keep only EU-27 NUTS 2 regions.
        if geo_code[:2] not in EU27_COUNTRIES:
            continue

        # Exclude legacy NUTS codes.
        if geo_code in LEGACY_NUTS_CODES:
            continue

        month_position = coordinates[
            dimension_positions["month"]
        ]

        month_code = categories["month"][month_position]

        time_position = coordinates[
            dimension_positions["time"]
        ]

        year = categories["time"][time_position]

        records.append({
            "geo": geo_code,
            "geo_name": geo_labels.get(geo_code),
            "year": year,
            "month": month_code,
            "month_name": month_labels.get(month_code),
            "tourist_nights": value,
        })

    df = pd.DataFrame(records)

    if df.empty:
        raise ValueError(
            "No EU-27 observations were extracted."
        )

    df = df.sort_values(
        by=["geo", "month"],
        ignore_index=True,
    )

    duplicates = df.duplicated(
        subset=["geo", "year", "month"]
    )

    if duplicates.any():
        raise ValueError(
            f"Found {duplicates.sum()} duplicate observations."
        )

    PROCESSED_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_file = (
        PROCESSED_DIR / f"tourism_nights_{YEAR}.csv"
    )

    df.to_csv(
        output_file,
        index=False,
    )

    monthly = df[df["month"] != "TOTAL"]
    annual = df[df["month"] == "TOTAL"]

    print("\n========== EUROSTAT SUMMARY ==========")
    print(f"Year: {YEAR}")
    print(f"EU-27 regional codes: {df['geo'].nunique()}")
    print(f"Total observations: {len(df)}")
    print(f"Monthly observations: {len(monthly)}")
    print(f"Annual observations: {len(annual)}")
    print(
        f"Missing tourist nights: "
        f"{df['tourist_nights'].isna().sum()}"
    )
    print(
        f"Duplicate observations: "
        f"{df.duplicated(['geo', 'year', 'month']).sum()}"
    )
    print(f"Output: {output_file}")
    print("======================================")

    return output_file


def main(force: bool = False):
    """Execute the Eurostat collection workflow."""

    raw_file = download_eurostat_data(force=force)
    process_eurostat_data(raw_file)
