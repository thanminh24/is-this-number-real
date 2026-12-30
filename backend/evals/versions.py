"""Say which code and which scorer made a result."""

import hashlib
import subprocess
from pathlib import Path

EVALS = Path(__file__).resolve().parent
CHECKSUM_LENGTH = 12


def find_versions() -> dict[str, str]:
    """Return the commit of the code and a checksum of the scorer."""
    return {"code": find_commit(), "scorer": find_checksum()}


def find_commit() -> str:
    """Return the current commit, marked when files differ from it."""
    command = ["git", "describe", "--always", "--dirty=-changed"]
    found = subprocess.run(command, cwd=EVALS, capture_output=True, text=True)
    return found.stdout.strip() or "unknown"


def find_checksum() -> str:
    """Return one checksum over every file that makes or scores a question."""
    total = hashlib.sha256()
    for path in sorted(EVALS.rglob("*")):
        if path.suffix in {".py", ".md", ".toml"}:
            total.update(path.read_bytes())
    return total.hexdigest()[:CHECKSUM_LENGTH]
