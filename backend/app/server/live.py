"""Run one live question at a time in the background."""

import os
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from app.agents import lead, single
from app.core.loop import AgentError
from app.core.run import Run
from app.core.sources import Sources
from app.company.company_file import find_problems, load_company
from app.company.database import Database, DatabaseError
from app.core.model_client import ModelClient, ModelError
from app.settings import COMPANIES, load_model_settings

DEFAULT_COMPANY = COMPANIES / "iowa" / "company.toml"
LOCAL_DATABASE = "postgresql://{user}:local-only@127.0.0.1:5440/company"
SYSTEMS = {"single": single.explain_change, "team": lead.explain_change}
Explainer = Callable[[str, Sources, Run], dict]


class NotReadyError(RuntimeError):
    """Live questions cannot run. The text says what to fix."""


@dataclass
class LiveRun:
    """What the page reads while the agents work."""

    run_id: str
    question: str
    system: str
    events: list[dict] = field(default_factory=list)
    result: dict | None = None
    error: str | None = None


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
    """Keep finished runs in memory. A second question waits its turn."""

    def __init__(
        self,
        open_sources: Callable[[], Sources] = open_company,
        open_client: Callable[[], ModelClient] = lambda: ModelClient(
            load_model_settings()
        ),
    ) -> None:
        self.open_sources = open_sources
        self.open_client = open_client
        self.runs: dict[str, LiveRun] = {}
        self._busy = threading.Lock()

    def start(self, question: str, system: str) -> LiveRun:
        if not self._busy.acquire(blocking=False):
            raise NotReadyError("Another question is running. Try again soon.")
        try:
            sources, client = self.open_sources(), self.open_client()
        except (RuntimeError, ValueError, OSError) as error:
            self._busy.release()
            raise NotReadyError(str(error)) from None
        live = LiveRun(uuid.uuid4().hex, question, system)
        self.runs[live.run_id] = live
        run = Run(client, listener=live.events.append)
        threading.Thread(
            target=self._work, args=(live, sources, run), daemon=True
        ).start()
        return live

    def _work(self, live: LiveRun, sources: Sources, run: Run) -> None:
        try:
            report = SYSTEMS[live.system](live.question, sources, run)
            live.result = {"report": report, "trace": run.summary()}
        except (AgentError, ModelError, DatabaseError) as error:
            live.error = str(error)
        except Exception:
            live.error = "The run stopped because of a program error."
            raise
        finally:
            self._busy.release()
