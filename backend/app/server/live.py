"""Run one live question at a time in the background."""

import json
import os
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from app.core.loop import AgentError
from app.core.run import Run
from app.core.sources import Sources
from app.company.company_file import find_problems, load_company
from app.company.uploads import MissingUploadError
from app.company.database import Database, DatabaseError
from app.core.model_client import ModelClient, ModelError
from app.server.chat import answer_message, read_turns
from app.settings import COMPANIES, RUNS, load_model_settings

DEFAULT_COMPANY = COMPANIES / "iowa" / "company.toml"
LOCAL_DATABASE = "postgresql://{user}:local-only@127.0.0.1:5440/company"
CHATS = RUNS / "chats"


@dataclass(frozen=True)
class Asked:
    """One message. Without a thread it starts a new chat."""

    text: str
    system: str
    upload_id: str | None = None
    thread: str | None = None


class NotReadyError(RuntimeError):
    """Live questions cannot run. The text says what to fix."""


@dataclass
class LiveRun:
    """What the page reads while the agents work."""

    run_id: str
    question: str
    system: str
    thread: str
    upload_id: str | None = None
    company: str = ""
    events: list[dict] = field(default_factory=list)
    result: dict | None = None
    error: str | None = None
    started: float = field(default_factory=time.monotonic)

    @property
    def is_over(self) -> bool:
        return self.result is not None or self.error is not None

    def describe(self, after: int) -> dict:
        """Leave out the steps the page has already seen."""
        state = asdict(self)
        seconds = round(time.monotonic() - state.pop("started"))
        events = state["events"][max(after, 0) :]
        return state | {"events": events, "seconds": seconds}


def open_company() -> Sources:
    """Open the company named in the settings, or the local example."""
    company_file = os.environ.get("COMPANY_FILE", str(DEFAULT_COMPANY))
    company = load_company(Path(company_file))
    analyst = open_login("ANALYST_DATABASE_URL", "analyst", company.schema)
    checker = open_login("CHECKER_DATABASE_URL", "checker", company.schema)
    try:
        if analyst.can_write() or checker.can_write():
            raise NotReadyError("The database login can write. Use a reader.")
        problems = find_problems(company, checker.read_tables())
    except DatabaseError as error:
        raise NotReadyError(str(error)) from None
    if problems:
        raise NotReadyError("; ".join(problems))
    return Sources(company, analyst, checker)


def open_login(name: str, user: str, schema: str) -> Database:
    address = os.environ.get(name, LOCAL_DATABASE.format(user=user))
    return Database(address, schema)


class LiveRunner:
    """Save each finished run as a chat. A second question must wait."""

    def __init__(
        self,
        open_sources: Callable[[], Sources] = open_company,
        open_client: Callable[[], ModelClient] = lambda: ModelClient(
            load_model_settings()
        ),
        chats: Path = CHATS,
    ) -> None:
        self.chats = chats
        self.open_sources = open_sources
        self.open_client = open_client
        self.runs: dict[str, LiveRun] = {}
        self._busy = threading.Lock()

    def current(self) -> LiveRun | None:
        """The question the agents are working on now."""
        working = (run for run in self.runs.values() if not run.is_over)
        return next(working, None)

    def start(
        self, asked: Asked, open_sources: Callable[[], Sources] | None = None
    ) -> LiveRun:
        """Use the usual company, unless another one is given."""
        if not self._busy.acquire(blocking=False):
            raise NotReadyError("Another question is running. Try again soon.")
        try:
            sources = (open_sources or self.open_sources)()
            client = self.open_client()
        except MissingUploadError:
            self._busy.release()
            raise
        except (RuntimeError, ValueError, OSError) as error:
            self._busy.release()
            raise NotReadyError(str(error)) from None
        run_id = datetime.now().strftime("%Y%m%d-%H%M%S%f")
        live = LiveRun(
            run_id,
            asked.text,
            asked.system,
            asked.thread or run_id,
            asked.upload_id,
            sources.company.name,
        )
        self.runs[live.run_id] = live
        run = Run(client, listener=live.events.append)
        threading.Thread(
            target=self._work, args=(live, sources, run), daemon=True
        ).start()
        return live

    def _work(self, live: LiveRun, sources: Sources, run: Run) -> None:
        try:
            turns = read_turns(self.chats, live.thread)
            report = answer_message(
                live.question, live.system, turns, sources, run
            )
            result = {"report": report, "trace": run.summary()}
            self._save(live, result)
            live.result = result
        except (AgentError, ModelError, DatabaseError) as error:
            live.error = str(error)
            stopped = {"error": live.error}
            self._save(live, {"report": stopped, "trace": run.summary()})
        except Exception:
            live.error = "The run stopped because of a program error."
            raise
        finally:
            self._busy.release()

    def _save(self, live: LiveRun, result: dict) -> None:
        about = {
            "title": live.question,
            "question": live.question,
            "system": live.system,
            "company": live.company,
            "thread": live.thread,
            "upload_id": live.upload_id,
        }
        self.chats.mkdir(parents=True, exist_ok=True)
        path = self.chats / f"{live.run_id}.json"
        path.write_text(json.dumps(about | result, default=str) + "\n")
