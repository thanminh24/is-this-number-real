"""Say which code and which scorer made a result."""

import hashlib
import subprocess
from pathlib import Path

from app.settings import PROJECT

EVALS = Path(__file__).resolve().parent
CHECKSUM_LENGTH = 12
FROZEN_SETS = EVALS / "frozen-sets.sha256"
CHANGED = "-changed"


def find_versions() -> dict[str, str]:
    """Return the commit of the code and a checksum of the scorer."""
    return {"code": find_commit(), "scorer": find_checksum()}


def find_commit() -> str:
    """Return the current commit, marked when files differ from it."""
    command = ["git", "describe", "--always", f"--dirty={CHANGED}"]
    found = subprocess.run(command, cwd=EVALS, capture_output=True, text=True)
    return found.stdout.strip() or "unknown"


def find_checksum() -> str:
    """Return one checksum over every file that makes or scores a question."""
    total = hashlib.sha256()
    for path in sorted(EVALS.rglob("*")):
        if path.suffix in {".py", ".md", ".toml"}:
            total.update(path.read_bytes())
    return total.hexdigest()[:CHECKSUM_LENGTH]


def check_locked_run() -> None:
    """Refuse to open the locked questions unless the result can be trusted.

    Raises:
        SystemExit: The code is not committed, or a question file changed
            after it was frozen.
    """
    if find_commit().endswith(CHANGED):
        raise SystemExit("Commit the code before a locked run.")
    for line in FROZEN_SETS.read_text().splitlines():
        expected, name = line.split()
        content = (PROJECT / name).read_bytes()
        if hashlib.sha256(content).hexdigest() != expected:
            raise SystemExit(f"{name} changed after it was frozen.")
