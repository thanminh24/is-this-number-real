"""Download two years of Iowa sales into the git-ignored data folder.

Source: State of Iowa, Iowa Liquor Sales, CC BY 4.0, https://data.iowa.gov
"""

import sys
import zipfile
from pathlib import Path

import httpx

from app.settings import DATA

BASE_URL = "https://idh-be.iowa.gov/api/v1/datasets"
DATASET_IDS = {2024: 1261, 2025: 1262}
TARGET = DATA / "iowa"
TIMEOUT_SECONDS = 120


def download_year(year: int) -> Path:
    """Downloads one year of sales as a zip file.

    The file keeps a temporary name until it has passed the check, so a
    broken download is never mistaken for a finished one.

    Args:
        year: One of the years in DATASET_IDS.

    Returns:
        The path of the finished zip file.

    Raises:
        httpx.HTTPStatusError: The server refused the request.
        RuntimeError: The zip file is damaged.
    """
    url = f"{BASE_URL}/{DATASET_IDS[year]}/rows.csv"
    final_path = TARGET / f"sales-{year}.zip"
    partial_path = final_path.with_suffix(".partial")
    options = {"follow_redirects": True, "timeout": TIMEOUT_SECONDS}
    with httpx.stream("GET", url, **options) as reply:
        reply.raise_for_status()
        with partial_path.open("wb") as file:
            for chunk in reply.iter_bytes():
                file.write(chunk)
    check_archive(partial_path)
    partial_path.rename(final_path)
    return final_path


def check_archive(path: Path) -> None:
    """Checks that every file inside the zip file can be read.

    Args:
        path: The zip file to check.

    Raises:
        RuntimeError: A file inside it is damaged.
    """
    with zipfile.ZipFile(path) as archive:
        damaged_file = archive.testzip()
    if damaged_file:
        raise RuntimeError(f"Damaged download: {damaged_file}")


def main() -> None:
    """Downloads the years named on the command line, or every year."""
    TARGET.mkdir(parents=True, exist_ok=True)
    years = [int(text) for text in sys.argv[1:]] or list(DATASET_IDS)
    for year in years:
        print(download_year(year))


if __name__ == "__main__":
    main()
