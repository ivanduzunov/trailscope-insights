"""Run the OpenStreetMap data collection pipeline."""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_collection.osm_extractor import main


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run the OSM data collection pipeline."
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Download and process the data again.",
    )

    args = parser.parse_args()

    main(force=args.force)