"""Collect and process hiking route data from OpenStreetMap."""

from pathlib import Path
import subprocess

import osmium
import pandas as pd
import requests
from pyproj import Geod


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "osm"
INTERIM_DIR = PROJECT_ROOT / "data" / "interim" / "osm"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

# OSM extract configuration
BASE_URL = "https://download.geofabrik.de/europe"
COUNTRY = "bulgaria"
SNAPSHOT = "250101"

RAW_FILE = RAW_DIR / f"{COUNTRY}-{SNAPSHOT}.osm.pbf"
INTERIM_FILE = INTERIM_DIR / f"{COUNTRY}-hiking.osm.pbf"
PROCESSED_FILE = PROCESSED_DIR / f"{COUNTRY}-hiking-routes.csv"

GEOD = Geod(ellps="WGS84")


def download_osm_extract(
    country: str,
    snapshot: str,
    output_dir: Path,
    force: bool = False,
) -> Path:
    """Download a historical Geofabrik PBF extract."""

    output_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{country}-{snapshot}.osm.pbf"
    file_path = output_dir / filename
    temporary_path = file_path.with_suffix(
        file_path.suffix + ".part"
    )

    url = f"{BASE_URL}/{filename}"

    if file_path.exists() and not force:
        print(f"File already exists: {file_path}")
        return file_path

    print(f"Downloading: {url}")

    try:
        with requests.get(
            url,
            stream=True,
            timeout=(30, 120),
        ) as response:
            response.raise_for_status()

            total_size = int(
                response.headers.get("content-length", 0)
            )
            downloaded = 0

            with temporary_path.open("wb") as file:
                for chunk in response.iter_content(
                    chunk_size=1024 * 1024
                ):
                    if not chunk:
                        continue

                    file.write(chunk)
                    downloaded += len(chunk)

                    if total_size:
                        progress = downloaded / total_size * 100
                        print(
                            f"\rProgress: {progress:.1f}%",
                            end="",
                        )

            if total_size and downloaded != total_size:
                raise IOError(
                    "Downloaded file size does not match "
                    "the expected content length."
                )

        temporary_path.replace(file_path)
        print("\nDownload completed.")

    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise

    return file_path


def extract_hiking_relations(
    input_file: Path,
    output_file: Path,
) -> Path:
    """Extract hiking relations and their referenced objects."""

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    command = [
        "osmium",
        "tags-filter",
        "-o",
        str(output_file),
        str(input_file),
        "r/route=hiking",
        "--overwrite",
    ]

    print("Extracting hiking relations...")

    subprocess.run(
        command,
        check=True,
    )

    print(f"Extraction completed: {output_file}")

    return output_file


class HikingRouteHandler(osmium.SimpleHandler):
    """Collect hiking routes and calculate their lengths."""

    def __init__(self):
        super().__init__()

        self.way_lengths = {}
        self.routes = []

    def way(self, way):
        """Calculate the geodesic length of a way."""

        coordinates = []

        for node in way.nodes:
            if not node.location.valid():
                self.way_lengths[way.id] = None
                return

            coordinates.append(
                (node.location.lon, node.location.lat)
            )

        if len(coordinates) < 2:
            self.way_lengths[way.id] = None
            return

        length = 0.0

        for start, end in zip(
            coordinates[:-1],
            coordinates[1:],
        ):
            _, _, distance = GEOD.inv(
                start[0],
                start[1],
                end[0],
                end[1],
            )

            length += distance

        self.way_lengths[way.id] = length / 1000

    def relation(self, relation):
        """Collect metadata and member ways."""

        tags = dict(relation.tags)

        if tags.get("route") != "hiking":
            return

        member_way_ids = {
            member.ref
            for member in relation.members
            if member.type == "w"
        }

        mapped_way_ids = [
            way_id
            for way_id in member_way_ids
            if self.way_lengths.get(way_id) is not None
        ]

        total_length = sum(
            self.way_lengths[way_id]
            for way_id in mapped_way_ids
        )

        self.routes.append({
            "osm_relation_id": relation.id,
            "name": tags.get("name"),
            "ref": tags.get("ref"),
            "network": tags.get("network"),
            "operator": tags.get("operator"),
            "website": tags.get("website"),
            "wikidata": tags.get("wikidata"),
            "member_way_count": len(member_way_ids),
            "mapped_way_count": len(mapped_way_ids),
            "missing_way_count": (
                len(member_way_ids) - len(mapped_way_ids)
            ),
            "length_km": total_length,
            "length_complete": (
                len(member_way_ids) == len(mapped_way_ids)
            ),
        })


def process_hiking_routes(
    input_file: Path,
    output_file: Path,
) -> pd.DataFrame:
    """Process extracted OSM hiking routes."""

    handler = HikingRouteHandler()

    print("Processing OSM objects...")

    handler.apply_file(
        str(input_file),
        locations=True,
        idx="flex_mem",
    )

    routes = pd.DataFrame(handler.routes)

    if routes.empty:
        raise ValueError("No hiking relations were found.")

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    routes.to_csv(
        output_file,
        index=False,
    )

    print(f"Processed routes: {len(routes)}")
    print(f"Saved dataset: {output_file}")

    return routes


def main(force: bool = False) -> pd.DataFrame:
    """Run the complete OSM data collection pipeline."""

    print("\n========== OSM PIPELINE ==========")

    # Step 1: Download source data
    raw_file = download_osm_extract(
        country=COUNTRY,
        snapshot=SNAPSHOT,
        output_dir=RAW_DIR,
        force=force,
    )

    # Step 2: Extract hiking relations
    if force or not INTERIM_FILE.exists():
        extract_hiking_relations(
            input_file=raw_file,
            output_file=INTERIM_FILE,
        )
    else:
        print(f"Using existing extract: {INTERIM_FILE}")

    # Step 3: Process hiking routes
    if force or not PROCESSED_FILE.exists():
        routes = process_hiking_routes(
            input_file=INTERIM_FILE,
            output_file=PROCESSED_FILE,
        )
    else:
        print(f"Using existing dataset: {PROCESSED_FILE}")
        routes = pd.read_csv(PROCESSED_FILE)

    # Summary
    print("\n========== OSM SUMMARY ==========")
    print(f"Country: {COUNTRY}")
    print(f"Snapshot: {SNAPSHOT}")
    print(f"Total routes: {len(routes)}")
    print(
        "Total mapped route length: "
        f"{routes['length_km'].sum():.2f} km"
    )
    print(
        "Complete routes: "
        f"{routes['length_complete'].sum()}"
    )
    print(f"Output: {PROCESSED_FILE}")
    print("=================================")

    return routes