"""Read saved runs from disk, and keep the owner's notes on them."""

import json
import re
from pathlib import Path

SAFE_NAME = re.compile(r"[\w.-]+")
LABELS_NAME = "labels.json"


class SavedRuns:
    """A folder of run files, one level or more deep."""

    def __init__(self, folder: Path) -> None:
        """Read runs from this folder and the folders in it."""
        self.folder = folder

    def listed(self) -> list[dict]:
        """Return a short line about every run."""
        entries = []
        for path in sorted(self.folder.glob("**/*-[0-9]*.json")):
            entry = json.loads(path.read_text())
            if "trace" in entry:
                name = path.relative_to(self.folder).with_suffix("")
                entries.append(shorten(str(name), entry))
        return entries

    def read(self, name: str) -> dict:
        """Return one run in full.

        Raises:
            KeyError: There is no such run, or the name leaves the folder.
        """
        parts = name.split("/")
        if not all(is_safe(part) for part in parts):
            raise KeyError(name)
        path = self.folder.joinpath(*parts).with_name(f"{parts[-1]}.json")
        if not path.is_file():
            raise KeyError(name)
        return json.loads(path.read_text()) | {"name": name}

    def labels(self) -> dict[str, str]:
        """Return the notes, by the name of the run."""
        path = self.folder / LABELS_NAME
        return json.loads(path.read_text()) if path.exists() else {}

    def save_label(self, name: str, text: str) -> None:
        """Write a note on one run.

        Raises:
            KeyError: There is no such run.
        """
        self.read(name)
        labels = self.labels() | {name: text}
        path = self.folder / LABELS_NAME
        path.write_text(json.dumps(labels, indent=2, sort_keys=True) + "\n")


def is_safe(part: str) -> bool:
    """Accept plain names only, never '..' or a hidden file."""
    return bool(SAFE_NAME.fullmatch(part)) and not part.startswith(".")


def is_right(entry: dict) -> bool | None:
    """Return the main score, or None for a run without one."""
    score = entry.get("score", {})
    return score.get("right_verdict", score.get("right"))


def shorten(name: str, entry: dict) -> dict:
    """Keep only what the list on the page shows."""
    return {
        "name": name,
        "thread": entry.get("thread") or name,
        "upload_id": entry.get("upload_id"),
        "title": entry.get("title", entry.get("kind", name)),
        "question": entry["question"],
        "system": entry.get("system", ""),
        "answer": entry["report"].get("verdict", entry["report"].get("answer")),
        "right": is_right(entry),
        "seconds": entry["trace"]["seconds"],
    }
