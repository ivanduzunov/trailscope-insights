
"""Collect hiking way IDs from all EU-27 OSM country extracts."""

import argparse
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_collection.eu_countries import EU_COUNTRIES, OSM_SNAPSHOT
from src.data_collection.osm_way_extractor import (
    collect_eu_hiking_way_sources,
)


OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "osm"

OUTPUT_FILE = (
    OUTPUT_DIR / f"eu27_hiking_way_sources_{OSM_SNAPSHOT}.csv"
)


def main(force: bool = False) -> None:
    """Collect and save globally unique hiking way IDs and their sources."""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("EU-27 HIKING WAY ID COLLECTION")
    print("=" * 60)
    print(f"Snapshot: {OSM_SNAPSHOT}")
    print(f"Countries: {len(EU_COUNTRIES)}")
    print(f"Force download: {force}")

    way_sources = collect_eu_hiking_way_sources(
        countries=EU_COUNTRIES,
        force=force,
    )

    if not way_sources:
        raise ValueError("No hiking way IDs were collected.")

    records = [
        {
            "osm_way_id": way_id,
            "relation_source_countries": ",".join(
                sorted(source_countries)
            ),
            "relation_source_country_count": len(source_countries),
        }
        for way_id, source_countries in sorted(way_sources.items())
    ]

    df = pd.DataFrame(records)

    # Basic validation.
    if df["osm_way_id"].isna().any():
        raise ValueError("Null OSM way IDs found.")

    if df["osm_way_id"].duplicated().any():
        raise ValueError("Duplicate OSM way IDs found.")

    if df["relation_source_countries"].isna().any():
        raise ValueError("Missing relation source countries found.")

    df.to_csv(OUTPUT_FILE, index=False)

    # Count how many unique way IDs are referenced by each country.
    country_counts = Counter()

    for source_countries in way_sources.values():
        for country_code in source_countries:
            country_counts[country_code] += 1

    print("\n========== COLLECTION SUMMARY ==========")
    print(f"EU countries processed: {len(EU_COUNTRIES)}")
    print(f"Globally unique way IDs: {len(way_sources):,}")
    print(f"CSV rows: {len(df):,}")
    print(f"Unique IDs: {df['osm_way_id'].nunique():,}")

    print("\nUnique hiking way IDs by relation source country:")

    for country_code, count in sorted(country_counts.items()):
        print(f"{country_code}: {count:,}")

    print(f"\nOutput saved to: {OUTPUT_FILE}")
    print("========== COLLECTION COMPLETED ==========")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Collect hiking way IDs from all EU-27 countries."
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download of country extracts and relation extracts.",
    )

    args = parser.parse_args()

    main(force=args.force)
