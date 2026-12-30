"""The server: live questions, saved runs, scores, and the web page."""

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from capstone.live import PROJECT, LiveRunner, NotReadyError
from capstone.saved import SavedRuns
from capstone.settings import KEY_NAME

HOST = "127.0.0.1"
PORT = 8010
LONGEST_QUESTION = 500
LONGEST_LABEL = 1_000


@dataclass(frozen=True)
class Folders:
    page: Path = PROJECT / "web" / "dist"
    examples: Path = PROJECT / "examples" / "replays"
    runs: Path = PROJECT / "runs"
    scores: Path = PROJECT / "evals" / "scores.json"


class Question(BaseModel):
    text: str = Field(min_length=5, max_length=LONGEST_QUESTION)
    system: Literal["single", "team"] = "team"


class Label(BaseModel):
    name: str
    text: str = Field(max_length=LONGEST_LABEL)


def create_app(
    folders: Folders | None = None, runner: LiveRunner | None = None
) -> FastAPI:
    folders = folders or Folders()
    app = FastAPI(title="Capstone")
    add_basics(app, folders)
    add_live(app, runner or LiveRunner())
    add_saved(app, "examples", SavedRuns(folders.examples))
    add_saved(app, "runs", SavedRuns(folders.runs))
    add_labels(app, SavedRuns(folders.runs))
    if folders.page.is_dir():
        page = StaticFiles(directory=folders.page, html=True)
        app.mount("/", page, name="web")
    return app


def add_basics(app: FastAPI, folders: Folders) -> None:
    @app.get("/api/health")
    def health() -> dict[str, str | bool]:
        """Say only whether a key is set, never the key itself."""
        return {
            "status": "ok",
            "model_key_set": bool(os.environ.get(KEY_NAME)),
        }

    @app.get("/api/scores")
    def scores() -> dict:
        if not folders.scores.exists():
            return {"parts": []}
        return json.loads(folders.scores.read_text())


def add_live(app: FastAPI, runner: LiveRunner) -> None:
    @app.post("/api/live")
    def start(question: Question) -> dict[str, str]:
        try:
            live = runner.start(question.text, question.system)
        except NotReadyError as error:
            raise HTTPException(409, str(error)) from None
        return {"run_id": live.run_id}

    @app.get("/api/live/{run_id}")
    def follow(run_id: str, after: int = 0) -> dict:
        """Return only the steps the page has not seen yet."""
        if run_id not in runner.runs:
            raise HTTPException(404, "No such run")
        state = asdict(runner.runs[run_id])
        return state | {"events": state["events"][max(after, 0) :]}


def add_saved(app: FastAPI, group: str, saved: SavedRuns) -> None:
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
    uvicorn.run(create_app(), host=HOST, port=PORT)
