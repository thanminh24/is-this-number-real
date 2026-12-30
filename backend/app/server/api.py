"""The server: live questions, saved runs, scores, and the web page."""

import json
import os
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.company.uploads import Uploads
from app.server.live import Asked, LiveRunner, NotReadyError
from app.server.saved import SavedRuns
from app.server.upload_api import add_uploads
from app.settings import KEY_NAME, PROJECT, RUNS

HOST = "127.0.0.1"
PORT = 8010
LONGEST_QUESTION = 500
LONGEST_LABEL = 1_000
LONGEST_THREAD = 40


@dataclass(frozen=True)
class Folders:
    """Where the server finds what it shows.

    Attributes:
        page: The built web page.
        examples: Runs that come with the project.
        runs: Runs made on this computer.
        scores: The table on the scores page.
    """

    page: Path = PROJECT / "frontend" / "dist"
    examples: Path = PROJECT / "backend" / "replays"
    runs: Path = RUNS
    scores: Path = PROJECT / "backend" / "evals" / "scores.json"


class Question(BaseModel):
    """One message from the page.

    Attributes:
        text: What the person wrote.
        system: Who answers a why question.
        upload_id: The person's own data. None means the example company.
        thread: The chat it belongs to. None starts a new one.
    """

    text: str = Field(min_length=2, max_length=LONGEST_QUESTION)
    system: Literal["single", "team"] = "team"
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
    app = FastAPI(title="Capstone")
    add_basics(app, folders)
    add_live(app, runner or LiveRunner(), uploads)
    add_uploads(app, uploads)
    add_saved(app, "examples", SavedRuns(folders.examples))
    add_saved(app, "runs", SavedRuns(folders.runs))
    add_saved(app, "chats", SavedRuns(folders.runs / "chats"))
    add_labels(app, SavedRuns(folders.runs))
    if folders.page.is_dir():
        page = StaticFiles(directory=folders.page, html=True)
        app.mount("/", page, name="web")
    return app


def add_basics(app: FastAPI, folders: Folders) -> None:
    """Add the health check and the scores."""

    @app.get("/api/health")
    def health() -> dict[str, str | bool]:
        """Say only whether a key is set, never the key itself."""
        return {"status": "ok", "model_key_set": bool(os.environ.get(KEY_NAME))}

    @app.get("/api/scores")
    def scores() -> dict:
        if not folders.scores.exists():
            return {"parts": []}
        return json.loads(folders.scores.read_text())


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
            raise HTTPException(404, "No such run")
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
            raise HTTPException(404, "No such run") from None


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
            raise HTTPException(404, "No such run") from None
        return saved.labels()


def main() -> None:
    """Start the server on this computer only."""
    uvicorn.run(create_app(), host=HOST, port=PORT)
