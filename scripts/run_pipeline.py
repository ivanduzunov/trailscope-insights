"""Run all TrailScope Insights data collection pipelines."""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_collection.osm_extractor import main as run_osm
from src.data_collection.eurostat_extractor import main as run_eurostat
from src.data_collection.gisco_extractor import main as run_gisco
from src.data_collection.population_extractor import main as run_population
from src.data_integration.regional_integration import (
    main as run_integration,
)


def main(force: bool = False) -> None:
    """Run all data collection pipelines sequentially."""

    pipelines = [
        ("OpenStreetMap", run_osm),
        ("Eurostat", run_eurostat),
        ("GISCO", run_gisco),
        ("Eurostat Population", run_population),
    ]

    print("\n===================================")
    print("TRAILSCOPE INSIGHTS DATA PIPELINE")
    print("===================================")

    for name, pipeline in pipelines:
        print(f"\nStarting {name} pipeline...")
        pipeline(force=force)
        print(f"{name} pipeline completed successfully.")

    print("\n[5/5] Running Regional Data Integration...")
    run_integration()

    print("\n===================================")
    print("ALL PIPELINES COMPLETED SUCCESSFULLY")
    print("===================================")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run all TrailScope Insights data pipelines."
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Download and process all data sources again.",
    )

    args = parser.parse_args()

    main(force=args.force)