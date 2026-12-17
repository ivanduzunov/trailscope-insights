
"""Run the Eurostat data collection pipeline."""

import argparse
import sys
from pathlib import Path


# Add project root to Python import path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_collection.eurostat_extractor import main


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Download and process Eurostat tourism data."
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Download the source dataset again.",
    )

    args = parser.parse_args()

    main(force=args.force)
