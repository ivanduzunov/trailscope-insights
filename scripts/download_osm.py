
"""Download a historical OpenStreetMap extract from Geofabrik."""

import argparse
from pathlib import Path

import requests


BASE_URL = "https://download.geofabrik.de/europe"

COUNTRY = "bulgaria"
SNAPSHOT = "250101"

OUTPUT_DIR = Path("data/raw/osm")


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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Download a historical OSM extract."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Download the extract again, even if it exists.",
    )
    args = parser.parse_args()

    downloaded_file = download_osm_extract(
        country=COUNTRY,
        snapshot=SNAPSHOT,
        output_dir=OUTPUT_DIR,
        force=args.force,
    )

    print(f"Saved to: {downloaded_file}")
