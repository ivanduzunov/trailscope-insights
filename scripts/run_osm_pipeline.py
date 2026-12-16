
"""Run the Bulgaria hiking data extraction pipeline."""

import argparse
import sys
from pathlib import Path

import pandas as pd

# Add project root to Python import path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.download_osm import download_osm_extract
from src.data_collection.osm_extractor import (
    extract_hiking_relations,
    process_hiking_routes,
)


RAW_DIR = PROJECT_ROOT / "data/raw/osm"
INTERIM_DIR = PROJECT_ROOT / "data/interim/osm"
PROCESSED_DIR = PROJECT_ROOT / "data/processed"

COUNTRY = "bulgaria"
SNAPSHOT = "250101"


def main(force: bool = False):
    """Execute the complete OSM extraction workflow."""

    source_file = RAW_DIR / f"{COUNTRY}-{SNAPSHOT}.osm.pbf"
    filtered_file = INTERIM_DIR / f"{COUNTRY}-hiking.osm.pbf"
    output_file = PROCESSED_DIR / f"{COUNTRY}-hiking-routes.csv"

    # Ensure output directories exist
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    # Step 1: Download the original OSM extract if necessary
    if not source_file.exists() or force:
        print("\n[1/3] Downloading OSM source...")
        download_osm_extract(
            country=COUNTRY,
            snapshot=SNAPSHOT,
            output_dir=RAW_DIR,
            force=force,
        )
    else:
        print(f"\n[1/3] Source file already exists: {source_file}")

    # Step 2: Extract hiking relations if necessary
    if not filtered_file.exists() or force:
        print("\n[2/3] Extracting hiking relations...")
        extract_hiking_relations(
            input_file=source_file,
            output_file=filtered_file,
        )
    else:
        print(f"\n[2/3] Filtered file already exists: {filtered_file}")

    # Step 3: Process hiking routes if necessary
    if not output_file.exists() or force:
        print("\n[3/3] Processing hiking routes...")
        process_hiking_routes(
            input_file=filtered_file,
            output_file=output_file,
        )
    else:
        print(f"\n[3/3] Processed dataset already exists: {output_file}")

    # Load the final dataset for the pipeline summary
    routes = pd.read_csv(output_file)

    print("\n========== PIPELINE SUMMARY ==========")
    print(f"Country: {COUNTRY}")
    print(f"Snapshot: {SNAPSHOT}")
    print(f"Total routes: {len(routes)}")
    print(
        f"Total mapped route length: "
        f"{routes['length_km'].sum():.2f} km"
    )
    print(
        f"Complete routes: "
        f"{routes['length_complete'].sum()}"
    )
    print("======================================")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run the OSM hiking data pipeline."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download and reprocess all OSM data.",
    )
    args = parser.parse_args()

    main(force=args.force)
