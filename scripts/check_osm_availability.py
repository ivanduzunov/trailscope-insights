"""Check availability of historical EU OSM extracts."""

import requests
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_collection.eu_countries import (
    EU_COUNTRIES,
    OSM_SNAPSHOT,
)

BASE_URL = "https://download.geofabrik.de/europe"


def check_availability():
    results = []

    for code, country in EU_COUNTRIES.items():
        filename = f"{country}-{OSM_SNAPSHOT}.osm.pbf"
        url = f"{BASE_URL}/{filename}"

        try:
            response = requests.head(
                url,
                allow_redirects=True,
                timeout=20,
            )

            available = response.status_code == 200
            size = response.headers.get("Content-Length")

            results.append({
                "code": code,
                "country": country,
                "available": available,
                "size_mb": (
                    round(int(size) / (1024 * 1024), 2)
                    if size and available
                    else None
                ),
                "status": response.status_code,
            })

        except requests.RequestException as error:
            results.append({
                "code": code,
                "country": country,
                "available": False,
                "size_mb": None,
                "status": str(error),
            })

    print("\n========== OSM AVAILABILITY ==========")

    for result in results:
        status = "AVAILABLE" if result["available"] else "MISSING"

        print(
            f'{result["code"]} | '
            f'{result["country"]:<15} | '
            f'{status:<10} | '
            f'{result["size_mb"]} MB'
        )

    available_count = sum(
        result["available"] for result in results
    )

    print("--------------------------------------")
    print(f"Available: {available_count}/{len(results)}")
    print("======================================")


if __name__ == "__main__":
    check_availability()