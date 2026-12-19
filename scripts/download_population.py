
"""Run the Eurostat population data pipeline."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_collection.population_extractor import main


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Download and process Eurostat population data."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Download and process the population data again.",
    )

    args = parser.parse_args()
    main(force=args.force)
