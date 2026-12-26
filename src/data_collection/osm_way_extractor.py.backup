
"""Extract unique hiking ways from OpenStreetMap."""

from collections import Counter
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

        self.matched_way_count = 0
        self.invalid_location_count = 0
        self.insufficient_nodes_count = 0

    def way(self, way):
        if way.id not in self.selected_way_ids:
            return

        self.matched_way_count += 1

        coordinates = []

        for node in way.nodes:
            if not node.location.valid():
                self.invalid_location_count += 1
                return

            coordinates.append(
                (node.location.lon, node.location.lat)
            )

        if len(coordinates) < 2:
            self.insufficient_nodes_count += 1
            return

        length_m = GEOD.line_length(
            [point[0] for point in coordinates],
            [point[1] for point in coordinates],
        )

        tags = dict(way.tags)

        self.ways.append({
            "osm_way_id": way.id,
            "geometry_source_country": self.country,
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

    return gpd.GeoDataFrame(
        way_handler.ways,
        geometry="geometry",
        crs="EPSG:4326",
    )


def collect_hiking_way_ids(input_file: Path) -> set[int]:
    """Collect all unique way IDs referenced by hiking relations."""

    relation_handler = RelationCollector()

    print(f"Reading relations from {input_file.name}...")

    relation_handler.apply_file(str(input_file))

    way_ids = relation_handler.get_hiking_way_ids()

    print(f"Collected {len(way_ids)} unique hiking way IDs.")

    return way_ids


def collect_eu_hiking_way_sources(
    countries: dict[str, str],
    force: bool = False,
) -> dict[int, set[str]]:
    """
    Collect hiking way IDs and track their relation source countries.

    Each key is an OSM way ID.
    Each value is the set of countries whose hiking relations reference it.
    """

    way_sources = {}

    for country_code, country_name in countries.items():
        print(f"\n========== {country_code}: {country_name} ==========")

        raw_file = download_country_extract(
            country=country_name,
            force=force,
        )

        interim_file = INTERIM_DIR / (
            f"{country_name}-hiking-ways.osm.pbf"
        )

        if force or not interim_file.exists():
            extract_hiking_relations(raw_file, interim_file)

        country_way_ids = collect_hiking_way_ids(interim_file)

        before = len(way_sources)

        for way_id in country_way_ids:
            way_sources.setdefault(way_id, set()).add(country_code)

        added = len(way_sources) - before

        print(f"Country unique IDs: {len(country_way_ids)}")
        print(f"New global IDs added: {added}")
        print(f"Global unique IDs: {len(way_sources)}")

    return way_sources


def collect_eu_hiking_way_ids(
    countries: dict[str, str],
    force: bool = False,
) -> set[int]:
    """Collect globally unique hiking way IDs across countries."""

    way_sources = collect_eu_hiking_way_sources(
        countries=countries,
        force=force,
    )

    return set(way_sources)


def print_missing_by_source(
    missing_way_ids: set[int],
    way_sources: dict[int, set[str]],
) -> None:
    """Print missing way counts grouped by relation source country."""

    missing_by_source = Counter()

    for way_id in missing_way_ids:
        for country_code in way_sources.get(way_id, set()):
            missing_by_source[country_code] += 1

    print("\n========== MISSING WAYS BY RELATION SOURCE ==========")

    for country_code, count in sorted(
        missing_by_source.items(),
        key=lambda item: item[1],
        reverse=True,
    ):
        print(f"{country_code}: {count}")

    print("=====================================================")


def collect_eu_hiking_way_geometries(
    countries: dict[str, str],
    selected_way_ids: set[int],
    way_sources: dict[int, set[str]] | None = None,
) -> gpd.GeoDataFrame:
    """
    Collect globally unique hiking way geometries across country extracts.

    Relation source countries and geometry source country are tracked
    separately.
    """

    unique_ways = {}

    for country_code, country_name in countries.items():
        print(f"\n========== GEOMETRIES: {country_code} ==========")

        raw_file = download_country_extract(country_name)

        way_handler = WayCollector(
            selected_way_ids=selected_way_ids,
            country=country_code,
        )

        print(f"Scanning {raw_file.name}...")

        way_handler.apply_file(
            str(raw_file),
            locations=True,
            idx="flex_mem",
        )

        found_in_country = 0
        duplicates = 0

        for way in way_handler.ways:
            way_id = way["osm_way_id"]

            if way_id in unique_ways:
                duplicates += 1
                continue

            if way_sources is not None:
                source_countries = sorted(
                    way_sources.get(way_id, set())
                )
                way["relation_source_countries"] = ",".join(
                    source_countries
                )

            unique_ways[way_id] = way
            found_in_country += 1

        print(f"New unique ways: {found_in_country}")
        print(f"Duplicate ways skipped: {duplicates}")
        print(f"Matched ways in PBF: {way_handler.matched_way_count}")
        print(
            "Ways with invalid node locations: "
            f"{way_handler.invalid_location_count}"
        )
        print(
            "Ways with insufficient nodes: "
            f"{way_handler.insufficient_nodes_count}"
        )
        print(f"Total unique geometries: {len(unique_ways)}")

    gdf = gpd.GeoDataFrame(
        list(unique_ways.values()),
        geometry="geometry",
        crs="EPSG:4326",
    )

    missing_way_ids = selected_way_ids - set(unique_ways)

    print("\n========== GEOMETRY SUMMARY ==========")
    print(f"Requested way IDs: {len(selected_way_ids)}")
    print(f"Found geometries: {len(gdf)}")
    print(f"Missing geometries: {len(missing_way_ids)}")
    print("======================================")

    if way_sources is not None:
        print_missing_by_source(
            missing_way_ids=missing_way_ids,
            way_sources=way_sources,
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
