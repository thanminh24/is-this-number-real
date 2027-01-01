"""The server: live questions, saved runs, scores, and the web page."""

import argparse
import json
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.company.uploads import Uploads
from app.core.engine import read_engine
from app.server.claim_marks import ClaimMarks, add_claim_marks
from app.server.live import Asked, LiveRunner, NotReadyError
from app.server.overview_api import add_overview
from app.server.own_chats import add_own_chats
from app.server.saved import SavedRuns
from app.server.upload_api import add_uploads
from app.server.visitors import refuse_other_sites
from app.settings import PROJECT, RUNS, has_model_key

HOST = "127.0.0.1"
PORT = 8010
LONGEST_QUESTION = 500
LONGEST_LABEL = 1_000
LONGEST_THREAD = 40
NOT_HERE = "This chat is not on this computer."


@dataclass(frozen=True)
class Folders:
    """Where the server finds what it shows.

    Attributes:
        page: The built web page.
        examples: Runs that come with the project.
        chats: Chats held on this computer.
        tests: Test runs, for the review page. None leaves out every test page.
        scores: The table on the scores page.
    """

    page: Path = PROJECT / "frontend" / "dist"
    examples: Path = PROJECT / "backend" / "replays"
    chats: Path = RUNS / "chats"
    tests: Path | None = None
    scores: Path = PROJECT / "backend" / "evals" / "scores.json"


class Question(BaseModel):
    """One message from the page.

    Attributes:
        text: What the person wrote.
        upload_id: The person's own data. None means the example company.
        thread: The chat it belongs to. None starts a new one.
    """

    text: str = Field(min_length=2, max_length=LONGEST_QUESTION)
    upload_id: str | None = None
    thread: str | None = Field(default=None, max_length=LONGEST_THREAD)


class Label(BaseModel):
    """A person's note on one saved run."""

    name: str
    text: str = Field(max_length=LONGEST_LABEL)


def create_app(
    folders: Folders | None = None,
    runner: LiveRunner | None = None,
    uploads: Uploads | None = None,
) -> FastAPI:
    """Build the server.

    Args:
        folders: Where to read files. Tests give their own.
        runner: What runs the live questions.
        uploads: Where uploaded data is kept.

    Returns:
        The application, with the web page when it has been built.
    """
    folders = folders or Folders()
    uploads = uploads or Uploads()
    runner = runner or LiveRunner()
    app = FastAPI(title="Capstone")
    refuse_other_sites(app)
    add_basics(app, folders)
    add_live(app, runner, uploads)
    add_uploads(app, uploads)
    add_overview(app, runner.open_sources, uploads)
    add_saved(app, "examples", SavedRuns(folders.examples))
    add_saved(app, "chats", SavedRuns(folders.chats))
    add_own_chats(app, folders.chats, runner)
    if folders.tests:
        add_tests(app, SavedRuns(folders.tests), folders.scores)
    if folders.page.is_dir():
        page = StaticFiles(directory=folders.page, html=True)
        app.mount("/", page, name="web")
    return app


def add_basics(app: FastAPI, folders: Folders) -> None:
    """Add the health check, which also says what the page may show."""

    @app.get("/api/health")
    def health() -> dict[str, str | bool]:
        """Say only whether a key is set, never the key itself."""
        return {
            "status": "ok",
            "model_key_set": has_model_key(),
            "shows_tests": folders.tests is not None,
        }


def add_tests(app: FastAPI, saved: SavedRuns, table: Path) -> None:
    """Add the scores, runs and claims, which a customer never sees."""
    add_saved(app, "runs", saved)
    add_labels(app, saved)
    add_claim_marks(app, ClaimMarks(saved.folder / "claims"))

    @app.get("/api/scores")
    def scores() -> dict:
        if not table.exists():
            return {"parts": []}
        return json.loads(table.read_text())


def add_live(app: FastAPI, runner: LiveRunner, uploads: Uploads) -> None:
    """Add starting a question and following its steps."""

    @app.post("/api/live")
    def start(question: Question) -> dict[str, str]:
        chosen = question.upload_id
        source = partial(uploads.open, chosen) if chosen else None
        try:
            live = runner.start(Asked(**question.model_dump()), source)
        except NotReadyError as error:
            raise HTTPException(409, str(error)) from None
        return {"run_id": live.run_id, "thread": live.thread}

    @app.get("/api/live")
    def current() -> dict[str, str] | None:
        live = runner.current()
        return live and {
            "run_id": live.run_id,
            "thread": live.thread,
            "question": live.question,
        }

    @app.get("/api/live/{run_id}")
    def follow(run_id: str, after: int = 0) -> dict:
        """Return only the steps the page has not seen yet."""
        if run_id not in runner.runs:
            raise HTTPException(404, NOT_HERE)
        return runner.runs[run_id].describe(after)


def add_saved(app: FastAPI, group: str, saved: SavedRuns) -> None:
    """Add a list of saved runs, and reading one of them."""

    @app.get(f"/api/{group}", name=f"list_{group}")
    def listed() -> list[dict]:
        return saved.listed()

    @app.get(f"/api/{group}/{{name:path}}", name=f"read_{group}")
    def read(name: str) -> dict:
        try:
            return saved.read(name)
        except KeyError:
            raise HTTPException(404, NOT_HERE) from None


def add_labels(app: FastAPI, saved: SavedRuns) -> None:
    """Add reading and writing the notes on saved runs."""

    @app.get("/api/labels")
    def labels() -> dict[str, str]:
        return saved.labels()

    @app.post("/api/labels")
    def save(label: Label) -> dict[str, str]:
        try:
            saved.save_label(label.name, label.text)
        except KeyError:
            raise HTTPException(404, NOT_HERE) from None
        return saved.labels()


def main() -> None:
    """Start the server on this computer only."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--with-tests",
        action="store_const",
        const=RUNS,
        help="Also show the scores and the failed test runs",
    )
    folders = Folders(tests=parser.parse_args().with_tests)
    read_engine()
    uvicorn.run(create_app(folders), host=HOST, port=PORT)
