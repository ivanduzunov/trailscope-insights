
"""Extract unique hiking ways from OpenStreetMap."""

from collections import defaultdict
from pathlib import Path
import subprocess

import geopandas as gpd
import osmium
from pyproj import Geod
from shapely.geometry import LineString


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "osm"
INTERIM_DIR = PROJECT_ROOT / "data" / "interim" / "osm"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed" / "osm"

BASE_URL = "https://download.geofabrik.de/europe"
SNAPSHOT = "250101"
TEST_COUNTRY = "bulgaria"

GEOD = Geod(ellps="WGS84")


def download_country_extract(
    country: str,
    force: bool = False,
) -> Path:
    """Download a historical country extract."""

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    filename = f"{country}-{SNAPSHOT}.osm.pbf"
    output_file = RAW_DIR / filename

    if output_file.exists() and not force:
        print(f"Using existing file: {output_file}")
        return output_file

    url = f"{BASE_URL}/{filename}"
    temporary_file = output_file.with_suffix(".osm.pbf.part")

    print(f"Downloading {url}")

    try:
        import requests

        with requests.get(
            url,
            stream=True,
            timeout=(30, 120),
        ) as response:
            response.raise_for_status()

            with temporary_file.open("wb") as file:
                for chunk in response.iter_content(
                    chunk_size=1024 * 1024
                ):
                    if chunk:
                        file.write(chunk)

        temporary_file.replace(output_file)

    except Exception:
        temporary_file.unlink(missing_ok=True)
        raise

    return output_file


def extract_hiking_relations(
    input_file: Path,
    output_file: Path,
) -> Path:
    """Extract hiking relations and their referenced objects."""

    output_file.parent.mkdir(parents=True, exist_ok=True)

    command = [
        "osmium",
        "tags-filter",
        "-o",
        str(output_file),
        str(input_file),
        "r/route=hiking",
        "--overwrite",
    ]

    print("Extracting hiking relations and referenced objects...")

    subprocess.run(command, check=True)

    return output_file


class RelationCollector(osmium.SimpleHandler):
    """Collect relation membership information."""

    def __init__(self):
        super().__init__()
        self.relations = {}

    def relation(self, relation):
        tags = dict(relation.tags)

        way_ids = set()
        child_relation_ids = set()

        for member in relation.members:
            if member.type == "w":
                way_ids.add(member.ref)
            elif member.type == "r":
                child_relation_ids.add(member.ref)

        self.relations[relation.id] = {
            "is_hiking": tags.get("route") == "hiking",
            "ways": way_ids,
            "relations": child_relation_ids,
        }

    def get_hiking_way_ids(self) -> set[int]:
        """Resolve ways belonging to hiking relations."""

        way_ids = set()
        visited = set()

        pending = [
            relation_id
            for relation_id, data in self.relations.items()
            if data["is_hiking"]
        ]

        while pending:
            relation_id = pending.pop()

            if relation_id in visited:
                continue

            visited.add(relation_id)

            relation = self.relations.get(relation_id)

            if relation is None:
                continue

            way_ids.update(relation["ways"])
            pending.extend(relation["relations"])

        return way_ids


class WayCollector(osmium.SimpleHandler):
    """Collect geometries of selected unique ways."""

    def __init__(self, selected_way_ids: set[int], country: str):
        super().__init__()

        self.selected_way_ids = selected_way_ids
        self.country = country
        self.ways = []

    def way(self, way):
        if way.id not in self.selected_way_ids:
            return

        coordinates = []

        for node in way.nodes:
            if not node.location.valid():
                return

            coordinates.append(
                (node.location.lon, node.location.lat)
            )

        if len(coordinates) < 2:
            return

        length_m = GEOD.line_length(
            [point[0] for point in coordinates],
            [point[1] for point in coordinates],
        )

        tags = dict(way.tags)

        self.ways.append({
            "osm_way_id": way.id,
            "source_country": self.country,
            "length_km": length_m / 1000,
            "highway": tags.get("highway"),
            "surface": tags.get("surface"),
            "tracktype": tags.get("tracktype"),
            "name": tags.get("name"),
            "geometry": LineString(coordinates),
        })


def process_hiking_ways(
    input_file: Path,
    country: str,
) -> gpd.GeoDataFrame:
    """Extract unique hiking ways from a filtered PBF."""

    relation_handler = RelationCollector()

    print("Collecting hiking relation memberships...")

    relation_handler.apply_file(str(input_file))

    selected_way_ids = relation_handler.get_hiking_way_ids()

    print(f"Unique referenced way IDs: {len(selected_way_ids)}")

    if not selected_way_ids:
        raise ValueError("No hiking ways were found.")

    way_handler = WayCollector(
        selected_way_ids=selected_way_ids,
        country=country,
    )

    print("Collecting way geometries...")

    way_handler.apply_file(
        str(input_file),
        locations=True,
        idx="flex_mem",
    )

    if not way_handler.ways:
        raise ValueError("No valid hiking way geometries were found.")

    gdf = gpd.GeoDataFrame(
        way_handler.ways,
        geometry="geometry",
        crs="EPSG:4326",
    )

    return gdf


def main(force: bool = False) -> gpd.GeoDataFrame:
    """Run the unique hiking way extraction for Bulgaria."""

    print("\n========== UNIQUE HIKING WAYS ==========")

    raw_file = download_country_extract(
        country=TEST_COUNTRY,
        force=force,
    )

    interim_file = INTERIM_DIR / (
        f"{TEST_COUNTRY}-hiking-ways.osm.pbf"
    )

    if force or not interim_file.exists():
        extract_hiking_relations(raw_file, interim_file)

    gdf = process_hiking_ways(
        input_file=interim_file,
        country=TEST_COUNTRY,
    )

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    output_file = PROCESSED_DIR / (
        f"{TEST_COUNTRY}-unique-hiking-ways.geojson"
    )

    gdf.to_file(output_file, driver="GeoJSON")

    print("\n========== SUMMARY ==========")
    print(f"Country: {TEST_COUNTRY}")
    print(f"Unique ways: {len(gdf)}")
    print(f"Total unique way length: {gdf['length_km'].sum():.2f} km")
    print(f"Output: {output_file}")
    print("=============================")

    return gdf


if __name__ == "__main__":
    main()
