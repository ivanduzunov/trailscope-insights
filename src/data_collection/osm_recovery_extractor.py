
"""Recover missing OSM hiking way geometries from selected country extracts."""

import sqlite3
from pathlib import Path

import osmium
from pyproj import Geod
from shapely import wkb
from shapely.geometry import LineString


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "osm"
DB_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "osm"
    / "eu27_hiking_ways_250101.sqlite"
)

RECOVERY_COUNTRIES = {
    "NO": "norway",
    "CH": "switzerland",
}

GEOD = Geod(ellps="WGS84")
BATCH_SIZE = 5_000


def create_recovery_table(connection):
    """Create a separate table for recovered geometries."""

    connection.execute("""
        CREATE TABLE IF NOT EXISTS recovered_ways (
            osm_way_id INTEGER NOT NULL,
            recovery_country TEXT NOT NULL,
            length_km REAL NOT NULL,
            highway TEXT,
            surface TEXT,
            tracktype TEXT,
            name TEXT,
            geometry_wkb BLOB NOT NULL,
            PRIMARY KEY (osm_way_id, recovery_country)
        )
    """)

    connection.commit()


def get_missing_way_ids(connection):
    """Return IDs without geometries in the original EU database."""

    rows = connection.execute("""
        SELECT ws.osm_way_id
        FROM way_sources ws
        LEFT JOIN ways w
            ON ws.osm_way_id = w.osm_way_id
        WHERE w.osm_way_id IS NULL
    """).fetchall()

    return {row[0] for row in rows}


class RecoveryWayCollector(osmium.SimpleHandler):
    """Collect selected missing way geometries in batches."""

    def __init__(
        self,
        missing_way_ids,
        country_code,
        connection,
    ):
        super().__init__()

        self.missing_way_ids = missing_way_ids
        self.country_code = country_code
        self.connection = connection

        self.batch = []
        self.matched_count = 0
        self.inserted_count = 0
        self.invalid_location_count = 0
        self.insufficient_nodes_count = 0

    def way(self, way):
        if way.id not in self.missing_way_ids:
            return

        self.matched_count += 1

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

        geometry = LineString(coordinates)

        length_m = GEOD.line_length(
            [point[0] for point in coordinates],
            [point[1] for point in coordinates],
        )

        tags = dict(way.tags)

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

    def flush(self):
        """Write the current batch to SQLite."""

        if not self.batch:
            return

        self.connection.executemany("""
            INSERT OR REPLACE INTO recovered_ways (
                osm_way_id,
                recovery_country,
                length_km,
                highway,
                surface,
                tracktype,
                name,
                geometry_wkb
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, self.batch)

        self.inserted_count += len(self.batch)
        self.batch.clear()
        self.connection.commit()


def recover_country(
    connection,
    missing_way_ids,
    country_code,
    country_name,
):
    """Scan one country extract for missing geometries."""

    input_file = RAW_DIR / (
        f"{country_name}-250101.osm.pbf"
    )

    if not input_file.exists():
        raise FileNotFoundError(
            f"Missing PBF file: {input_file}"
        )

    print(f"\n========== {country_code}: {country_name} ==========")
    print(f"Scanning: {input_file.name}")
    print(f"Target missing IDs: {len(missing_way_ids):,}")

    # Make reruns deterministic for this country.
    connection.execute(
        "DELETE FROM recovered_ways WHERE recovery_country = ?",
        (country_code,),
    )
    connection.commit()

    handler = RecoveryWayCollector(
        missing_way_ids=missing_way_ids,
        country_code=country_code,
        connection=connection,
    )

    handler.apply_file(
        str(input_file),
        locations=True,
        idx="sparse_file_array",
    )

    handler.flush()

    print(f"Matched ways: {handler.matched_count:,}")
    print(f"Valid geometries inserted: {handler.inserted_count:,}")
    print(
        "Invalid node locations: "
        f"{handler.invalid_location_count:,}"
    )
    print(
        "Insufficient nodes: "
        f"{handler.insufficient_nodes_count:,}"
    )

    return handler.inserted_count


def print_recovery_summary(connection, initial_missing_count):
    """Print per-country and combined recovery statistics."""

    print("\n========== RECOVERY SUMMARY ==========")

    for code in RECOVERY_COUNTRIES:
        count = connection.execute("""
            SELECT COUNT(*)
            FROM recovered_ways
            WHERE recovery_country = ?
        """, (code,)).fetchone()[0]

        print(f"{code}: {count:,} recovered geometries")

    unique_recovered = connection.execute("""
        SELECT COUNT(DISTINCT osm_way_id)
        FROM recovered_ways
    """).fetchone()[0]

    discoveries = connection.execute("""
        SELECT COUNT(*)
        FROM recovered_ways
    """).fetchone()[0]

    overlap = discoveries - unique_recovered

    remaining = initial_missing_count - unique_recovered

    print("--------------------------------------")
    print(f"Total discoveries: {discoveries:,}")
    print(f"Unique recovered IDs: {unique_recovered:,}")
    print(f"Found in both countries: {overlap:,}")
    print(f"Still missing: {remaining:,}")

    if initial_missing_count:
        recovery_rate = (
            unique_recovered / initial_missing_count * 100
        )
        print(f"Recovery rate: {recovery_rate:.2f}%")

    print("======================================")


def main():
    """Run the Norway and Switzerland recovery experiment."""

    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    connection = sqlite3.connect(DB_PATH)

    try:
        create_recovery_table(connection)

        missing_way_ids = get_missing_way_ids(connection)

        initial_missing_count = len(missing_way_ids)

        print("========== INITIAL RECOVERY DATA ==========")
        print(f"Missing unique way IDs: {initial_missing_count:,}")

        if not missing_way_ids:
            print("No missing geometries to recover.")
            return

        for country_code, country_name in RECOVERY_COUNTRIES.items():
            recover_country(
                connection=connection,
                missing_way_ids=missing_way_ids,
                country_code=country_code,
                country_name=country_name,
            )

        print_recovery_summary(
            connection,
            initial_missing_count,
        )

    finally:
        connection.close()


if __name__ == "__main__":
    main()
