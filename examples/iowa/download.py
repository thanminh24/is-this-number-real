"""Download two years of Iowa sales into the git-ignored data folder.

Source: State of Iowa, Iowa Liquor Sales, CC BY 4.0, https://data.iowa.gov
"""

import sys
import zipfile
from pathlib import Path

import httpx

BASE_URL = "https://idh-be.iowa.gov/api/v1/datasets"
DATASET_IDS = {2024: 1261, 2025: 1262}
TARGET = Path(__file__).resolve().parents[2] / "data" / "iowa"
TIMEOUT_SECONDS = 120


def download_year(year: int) -> Path:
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
    with zipfile.ZipFile(path) as archive:
        damaged_file = archive.testzip()
    if damaged_file:
        raise RuntimeError(f"Damaged download: {damaged_file}")


def main() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    years = [int(text) for text in sys.argv[1:]] or list(DATASET_IDS)
    for year in years:
        print(download_year(year))


if __name__ == "__main__":
    main()
