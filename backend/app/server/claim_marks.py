"""Show a person claims with their proof, and keep what the person decides.

The page never learns what the judge decided, so it cannot influence anybody.
"""

import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

SHEET_NAME = "sheet.json"
MARKS_NAME = "marks.json"
NO_CLAIM = "This claim is not on the sheet."


class Mark(BaseModel):
    """What a person decided about one claim."""

    name: str
    supported: Literal["yes", "no", "unsure"]


class ClaimMarks:
    """The claims to mark and the marks so far, in one folder."""

    def __init__(self, folder: Path) -> None:
        """Read and write in this folder. It may not exist yet."""
        self.folder = folder

    def sheet(self) -> list[dict]:
        """Return the claims to mark, or nothing before they are chosen."""
        path = self.folder / SHEET_NAME
        return json.loads(path.read_text()) if path.exists() else []

    def marks(self) -> dict[str, str]:
        """Return the decisions so far, by the name of the claim."""
        path = self.folder / MARKS_NAME
        return json.loads(path.read_text()) if path.exists() else {}

    def save(self, mark: Mark) -> None:
        """Write one decision. A later one replaces it.

        Raises:
            KeyError: The claim is not on the sheet.
        """
        if mark.name not in {claim["name"] for claim in self.sheet()}:
            raise KeyError(mark.name)
        marks = self.marks() | {mark.name: mark.supported}
        text = json.dumps(marks, indent=2, sort_keys=True)
        (self.folder / MARKS_NAME).write_text(text + "\n")


def add_claim_marks(app: FastAPI, claims: ClaimMarks) -> None:
    """Add reading the claims and saving a decision."""

    @app.get("/api/claims")
    def listed() -> dict:
        return {"claims": claims.sheet(), "marks": claims.marks()}

    @app.post("/api/claims")
    def save(mark: Mark) -> dict[str, str]:
        try:
            claims.save(mark)
        except KeyError:
            raise HTTPException(404, NO_CLAIM) from None
        return claims.marks()
