
from pathlib import Path

import geopandas as gpd
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

TOURISM_FILE = (
    PROJECT_ROOT
    / "data/processed/eurostat/tourism_nights_2024.csv"
)

POPULATION_FILE = (
    PROJECT_ROOT
    / "data/processed/eurostat/population_2024.csv"
)

GISCO_FILE = (
    PROJECT_ROOT
    / "data/processed/gisco/nuts2_2024_eu27.geojson"
)

OUTPUT_DIR = PROJECT_ROOT / "data/processed/integrated"

INDICATORS_FILE = OUTPUT_DIR / "regional_indicators_2024.csv"
BOUNDARIES_FILE = OUTPUT_DIR / "regional_boundaries_2024.geojson"

YEAR = 2024
EXPECTED_REGIONS = 244


def validate_columns(
    dataframe: pd.DataFrame,
    required_columns: set[str],
    dataset_name: str,
) -> None:
    """Check whether a dataset contains all required columns."""
    missing_columns = required_columns - set(dataframe.columns)

    if missing_columns:
        raise ValueError(
            f"{dataset_name} is missing columns: "
            f"{sorted(missing_columns)}"
        )


def validate_region_keys(
    keys: set[str],
    dataset_name: str,
    expected_keys: set[str],
) -> None:
    """Check whether regional identifiers match the reference dataset."""
    missing = expected_keys - keys
    extra = keys - expected_keys

    if missing or extra:
        raise ValueError(
            f"{dataset_name} region mismatch. "
            f"Missing: {sorted(missing)}. "
            f"Extra: {sorted(extra)}."
        )


def load_tourism_data() -> pd.DataFrame:
    """Load annual tourism observations for 2024."""
    tourism = pd.read_csv(TOURISM_FILE)

    validate_columns(
        tourism,
        {"geo", "year", "month", "tourist_nights"},
        "Tourism dataset",
    )

    tourism = tourism.loc[
        (tourism["year"] == YEAR)
        & (tourism["month"] == "TOTAL")
    ].copy()

    if tourism["geo"].duplicated().any():
        raise ValueError("Duplicate regional tourism observations found.")

    if tourism["tourist_nights"].isna().any():
        raise ValueError("Missing tourist nights values found.")

    if (tourism["tourist_nights"] < 0).any():
        raise ValueError("Negative tourist nights values found.")

    return tourism[["geo", "tourist_nights"]]


def load_population_data() -> pd.DataFrame:
    """Load regional population observations for 2024."""
    population = pd.read_csv(POPULATION_FILE)

    validate_columns(
        population,
        {"geo", "year", "population"},
        "Population dataset",
    )

    population = population.loc[
        population["year"] == YEAR
    ].copy()

    if population["geo"].duplicated().any():
        raise ValueError("Duplicate regional population observations found.")

    if population["population"].isna().any():
        raise ValueError("Missing population values found.")

    if (population["population"] <= 0).any():
        raise ValueError("Population values must be positive.")

    return population[["geo", "population"]]


def load_gisco_data() -> gpd.GeoDataFrame:
    """Load EU-27 NUTS 2 geographical boundaries."""
    gisco = gpd.read_file(GISCO_FILE)

    validate_columns(
        gisco,
        {"NUTS_ID", "geometry"},
        "GISCO dataset",
    )

    if gisco["NUTS_ID"].duplicated().any():
        raise ValueError("Duplicate NUTS identifiers found in GISCO.")

    if gisco.crs is None:
        raise ValueError("GISCO dataset has no coordinate reference system.")

    if gisco.geometry.isna().any():
        raise ValueError("Missing geometries found in GISCO.")

    if gisco.geometry.is_empty.any():
        raise ValueError("Empty geometries found in GISCO.")

    if not gisco.geometry.is_valid.all():
        raise ValueError("Invalid geometries found in GISCO.")

    return gisco


def integrate_regional_data() -> tuple[pd.DataFrame, gpd.GeoDataFrame]:
    """Merge tourism, population and geographical data."""
    tourism = load_tourism_data()
    population = load_population_data()
    gisco = load_gisco_data()

    tourism_keys = set(tourism["geo"])
    population_keys = set(population["geo"])
    gisco_keys = set(gisco["NUTS_ID"])

    if len(tourism_keys) != EXPECTED_REGIONS:
        raise ValueError(
            f"Expected {EXPECTED_REGIONS} tourism regions, "
            f"found {len(tourism_keys)}."
        )

    if len(population_keys) != EXPECTED_REGIONS:
        raise ValueError(
            f"Expected {EXPECTED_REGIONS} population regions, "
            f"found {len(population_keys)}."
        )

    if len(gisco_keys) != EXPECTED_REGIONS:
        raise ValueError(
            f"Expected {EXPECTED_REGIONS} GISCO regions, "
            f"found {len(gisco_keys)}."
        )

    validate_region_keys(
        population_keys,
        "Population dataset",
        tourism_keys,
    )

    validate_region_keys(
        gisco_keys,
        "GISCO dataset",
        tourism_keys,
    )

    indicators = tourism.merge(
        population,
        on="geo",
        how="inner",
        validate="one_to_one",
    )

    indicators["year"] = YEAR

    # Annual tourist nights per resident.
    indicators["tourism_intensity"] = (
        indicators["tourist_nights"] / indicators["population"]
    )

    indicators = indicators[
        [
            "geo",
            "year",
            "population",
            "tourist_nights",
            "tourism_intensity",
        ]
    ].sort_values("geo").reset_index(drop=True)

    # Join indicators to the geographical boundaries.
    boundaries = gisco.merge(
        indicators,
        left_on="NUTS_ID",
        right_on="geo",
        how="inner",
        validate="one_to_one",
    )

    boundaries = boundaries.drop(columns=["geo"])

    if len(indicators) != EXPECTED_REGIONS:
        raise ValueError("Unexpected number of integrated regions.")

    if len(boundaries) != EXPECTED_REGIONS:
        raise ValueError("Unexpected number of geographical regions.")

    return indicators, boundaries


def save_integrated_data(
    indicators: pd.DataFrame,
    boundaries: gpd.GeoDataFrame,
) -> None:
    """Save integrated indicators and geographical boundaries."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    indicators.to_csv(INDICATORS_FILE, index=False)

    boundaries.to_file(
        BOUNDARIES_FILE,
        driver="GeoJSON",
    )


def main() -> None:
    """Run the regional data integration process."""
    print("=" * 60)
    print("TRAILSCOPE INSIGHTS - DATA INTEGRATION")
    print("=" * 60)

    indicators, boundaries = integrate_regional_data()

    save_integrated_data(indicators, boundaries)

    print(f"Reference year: {YEAR}")
    print(f"Integrated regions: {len(indicators)}")
    print(f"Total population: {indicators['population'].sum():,.0f}")
    print(
        f"Total tourist nights: "
        f"{indicators['tourist_nights'].sum():,.0f}"
    )
    print(
        f"Average tourism intensity: "
        f"{indicators['tourism_intensity'].mean():.4f}"
    )
    print(
        f"Minimum tourism intensity: "
        f"{indicators['tourism_intensity'].min():.4f}"
    )
    print(
        f"Maximum tourism intensity: "
        f"{indicators['tourism_intensity'].max():.4f}"
    )

    print(f"\nIndicators saved to: {INDICATORS_FILE}")
    print(f"Boundaries saved to: {BOUNDARIES_FILE}")

    print("\nData integration completed successfully.")


if __name__ == "__main__":
    main()
