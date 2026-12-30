"""Download the DABstep files into the git-ignored data folder."""

from pathlib import Path

import httpx

from app.settings import DATA

BASE_URL = "https://huggingface.co/datasets/adyen/DABstep/resolve/main/data"
TARGET = DATA / "dabstep"
TIMEOUT_SECONDS = 120
FILES = (
    "context/payments.csv",
    "context/manual.md",
    "context/fees.json",
    "context/merchant_data.json",
    "context/merchant_category_codes.csv",
    "context/acquirer_countries.csv",
    "context/payments-readme.md",
    "tasks/dev.jsonl",
    "tasks/all.jsonl",
)


def download(client: httpx.Client, remote_path: str) -> Path:
    """Save one file and return where it was saved."""
    reply = client.get(f"{BASE_URL}/{remote_path}")
    reply.raise_for_status()
    local_path = TARGET / Path(remote_path).name
    local_path.write_bytes(reply.content)
    return local_path


def main() -> None:
    """Download every file the payment questions need."""
    TARGET.mkdir(parents=True, exist_ok=True)
    options = {"follow_redirects": True, "timeout": TIMEOUT_SECONDS}
    with httpx.Client(**options) as client:
        for remote_path in FILES:
            print(download(client, remote_path))


if __name__ == "__main__":
    main()
