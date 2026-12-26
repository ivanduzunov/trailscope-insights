
"""Stream EU-27 hiking way geometries into a SQLite database."""

import csv
import sqlite3
from pathlib import Path

import osmium
from pyproj import Geod
from shapely.geometry import LineString
from shapely import wkb

from src.data_collection.eu_countries import EU_COUNTRIES, OSM_SNAPSHOT
from src.data_collection.osm_way_extractor import download_country_extract


PROJECT_ROOT = Path(__file__).resolve().parents[2]

SOURCE_CSV = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "osm"
    / f"eu27_hiking_way_sources_{OSM_SNAPSHOT}.csv"
)

DATABASE_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "osm"
    / f"eu27_hiking_ways_{OSM_SNAPSHOT}.sqlite"
)

MISSING_CSV = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "osm"
    / f"eu27_hiking_ways_missing_{OSM_SNAPSHOT}.csv"
)

GEOD = Geod(ellps="WGS84")
BATCH_SIZE = 5_000


def create_database(connection: sqlite3.Connection) -> None:
    """Create the database tables if they do not exist."""

    connection.execute("""
        CREATE TABLE IF NOT EXISTS way_sources (
            osm_way_id INTEGER PRIMARY KEY,
            relation_source_countries TEXT NOT NULL,
            relation_source_country_count INTEGER NOT NULL
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS ways (
            osm_way_id INTEGER PRIMARY KEY,
            geometry_source_country TEXT NOT NULL,
            length_km REAL NOT NULL,
            highway TEXT,
            surface TEXT,
            tracktype TEXT,
            name TEXT,
            geometry_wkb BLOB NOT NULL
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS processed_countries (
            country_code TEXT PRIMARY KEY
        )
    """)

    connection.commit()


def load_way_sources(
    connection: sqlite3.Connection,
) -> set[int]:
    """Load relation source metadata and return selected way IDs."""

    if not SOURCE_CSV.exists():
        raise FileNotFoundError(
            f"Way source CSV not found: {SOURCE_CSV}"
        )

    print(f"Loading way sources from {SOURCE_CSV.name}...")

    batch = []
    selected_ids = set()

    with SOURCE_CSV.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        for row in reader:
            way_id = int(row["osm_way_id"])
            selected_ids.add(way_id)

            batch.append((
                way_id,
                row["relation_source_countries"],
                int(row["relation_source_country_count"]),
            ))

            if len(batch) >= BATCH_SIZE:
                connection.executemany(
                    """
                    INSERT OR REPLACE INTO way_sources
                    VALUES (?, ?, ?)
                    """,
                    batch,
                )
                connection.commit()
                batch.clear()

    if batch:
        connection.executemany(
            """
            INSERT OR REPLACE INTO way_sources
            VALUES (?, ?, ?)
            """,
            batch,
        )
        connection.commit()

    print(f"Loaded unique way IDs: {len(selected_ids):,}")

    return selected_ids


class StreamingWayCollector(osmium.SimpleHandler):
    """Extract selected ways and write them to SQLite in batches."""

    def __init__(
        self,
        selected_way_ids: set[int],
        connection: sqlite3.Connection,
        country_code: str,
    ):
        super().__init__()

        self.selected_way_ids = selected_way_ids
        self.connection = connection
        self.country_code = country_code

        self.batch = []
        self.matched_way_count = 0
        self.inserted_way_count = 0
        self.invalid_location_count = 0
        self.insufficient_nodes_count = 0

    def way(self, way) -> None:
        if way.id not in self.selected_way_ids:
            return

        self.matched_way_count += 1

        coordinates = []

        for node in way.nodes:
            if not node.location.valid():
                self.invalid_location_count += 1
                return

            coordinates.append((
                node.location.lon,
                node.location.lat,
            ))

        if len(coordinates) < 2:
            self.insufficient_nodes_count += 1
            return

        length_m = GEOD.line_length(
            [point[0] for point in coordinates],
            [point[1] for point in coordinates],
        )

        tags = dict(way.tags)

        geometry = LineString(coordinates)

        self.batch.append((
            way.id,
            self.country_code,
            length_m / 1000,
            tags.get("highway"),
            tags.get("surface"),
            tags.get("tracktype"),
            tags.get("name"),
            sqlite3.Binary(wkb.dumps(geometry)),
        ))

        if len(self.batch) >= BATCH_SIZE:
            self.flush()

    def flush(self) -> None:
        """Write the current batch without duplicating existing ways."""

        if not self.batch:
            return

        cursor = self.connection.executemany(
            """
            INSERT OR IGNORE INTO ways (
                osm_way_id,
                geometry_source_country,
                length_km,
                highway,
                surface,
                tracktype,
                name,
                geometry_wkb
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            self.batch,
        )

        self.inserted_way_count += cursor.rowcount
        self.batch.clear()


def collect_country_geometries(
    connection: sqlite3.Connection,
    selected_way_ids: set[int],
    country_code: str,
    country_name: str,
) -> None:
    """Scan one country extract and persist matching geometries."""

    already_processed = connection.execute(
        """
        SELECT 1
        FROM processed_countries
        WHERE country_code = ?
        """,
        (country_code,),
    ).fetchone()

    if already_processed:
        print(f"{country_code} already processed. Skipping.")
        return

    print(f"\n========== {country_code}: {country_name} ==========")

    raw_file = download_country_extract(country_name)

    handler = StreamingWayCollector(
        selected_way_ids=selected_way_ids,
        connection=connection,
        country_code=country_code,
    )

    print(f"Scanning {raw_file.name}...")
    print("Using disk-based sparse location index.")

    handler.apply_file(
        str(raw_file),
        locations=True,
        idx="sparse_file_array",
    )

    handler.flush()

    # Commit the geometry batch before marking the country complete.
    connection.commit()

    connection.execute(
        """
        INSERT OR IGNORE INTO processed_countries
        VALUES (?)
        """,
        (country_code,),
    )
    connection.commit()

    print(f"Matched ways: {handler.matched_way_count:,}")
    print(f"New geometries inserted: {handler.inserted_way_count:,}")
    print(
        "Invalid node locations: "
        f"{handler.invalid_location_count:,}"
    )
    print(
        "Insufficient nodes: "
        f"{handler.insufficient_nodes_count:,}"
    )

    total = connection.execute(
        "SELECT COUNT(*) FROM ways"
    ).fetchone()[0]

    print(f"Total geometries in database: {total:,}")


def export_missing_ids(
    connection: sqlite3.Connection,
) -> int:
    """Export way IDs for which no valid geometry was found."""

    MISSING_CSV.parent.mkdir(parents=True, exist_ok=True)

    query = """
        SELECT
            s.osm_way_id,
            s.relation_source_countries,
            s.relation_source_country_count
        FROM way_sources s
        LEFT JOIN ways w
            ON s.osm_way_id = w.osm_way_id
        WHERE w.osm_way_id IS NULL
        ORDER BY s.osm_way_id
    """

    count = 0

    with MISSING_CSV.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.writer(file)

        writer.writerow([
            "osm_way_id",
            "relation_source_countries",
            "relation_source_country_count",
        ])

        cursor = connection.execute(query)

        while True:
            rows = cursor.fetchmany(BATCH_SIZE)

            if not rows:
                break

            writer.writerows(rows)
            count += len(rows)

    print(f"Missing IDs exported: {count:,}")
    print(f"Missing IDs file: {MISSING_CSV}")

    return count


def main() -> None:
    """Build the EU-27 hiking ways geometry database."""

    DATABASE_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("\n========== EU-27 STREAMING OSM EXTRACTION ==========")

    connection = sqlite3.connect(DATABASE_FILE)

    try:
        # Keep SQLite's memory usage controlled.
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=NORMAL")
        connection.execute("PRAGMA cache_size=-65536")
        connection.execute("PRAGMA temp_store=FILE")

        create_database(connection)

        selected_way_ids = load_way_sources(connection)

        for country_code, country_name in EU_COUNTRIES.items():
            collect_country_geometries(
                connection=connection,
                selected_way_ids=selected_way_ids,
                country_code=country_code,
                country_name=country_name,
            )

        found = connection.execute(
            "SELECT COUNT(*) FROM ways"
        ).fetchone()[0]

        requested = connection.execute(
            "SELECT COUNT(*) FROM way_sources"
        ).fetchone()[0]

        missing = export_missing_ids(connection)

        processed = connection.execute(
            "SELECT COUNT(*) FROM processed_countries"
        ).fetchone()[0]

        print("\n========== FINAL SUMMARY ==========")
        print(f"Countries processed: {processed}/{len(EU_COUNTRIES)}")
        print(f"Requested unique ways: {requested:,}")
        print(f"Found valid geometries: {found:,}")
        print(f"Missing geometries: {missing:,}")

        coverage = found / requested * 100 if requested else 0
        print(f"Geometry coverage: {coverage:.2f}%")
        print(f"Database: {DATABASE_FILE}")
        print("===================================")

    finally:
        connection.close()


if __name__ == "__main__":
    main()
