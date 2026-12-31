"""The payment questions: ask them, score them, add up the scores."""

from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, replace
from functools import cached_property
from pathlib import Path

from psycopg.conninfo import make_conninfo

from app.core.sources import Sources
from app.company.company_file import load_company
from app.company.database import Database
from app.settings import COMPANIES
from evals.payments.questions import Question, is_right, load_questions
from evals.payments.shapes import LIST, NUMBER
from evals.parts import Task, View, average
from companies.iowa.load import OWNER_ADDRESS

RULES_FILE = Path(__file__).with_name("fee-rules.md")


def write_task(question: Question) -> str:
    """Add the form of the answer to the question."""
    form = "Answer with the value only."
    if question.answer_type == LIST:
        form = "Answer with a comma-separated list."
    if question.answer_type == NUMBER:
        form = (
            "Answer with a number only, rounded to"
            f" {question.decimals} decimals."
        )
    return f"{question.text}\n{form}"


@dataclass
class PaymentQuestions:
    """The payment questions, in the form the test runner needs.

    Attributes:
        set_name: The practice set (development) or the locked one.
    """

    set_name: str = "development"

    @cached_property
    def sources(self) -> Sources:
        """The payment tables and the manual, opened once."""
        company = load_company(COMPANIES / "payments" / "company.toml")
        notes = (*company.notes, RULES_FILE.read_text())
        reader = make_conninfo(
            OWNER_ADDRESS, user="payments_reader", password="local-only"
        )
        return Sources(
            replace(company, notes=notes), Database(reader, company.schema)
        )

    def load(self) -> list[Task]:
        """List the questions of the set."""
        questions = load_questions(self.set_name)
        return [Task(item.question_id, item.shape, item) for item in questions]

    def open(self, task: Task) -> AbstractContextManager[View]:
        """Lend out the question. The tables are the same for all."""
        return nullcontext(View(write_task(task.truth), self.sources))

    def score(self, task: Task, report: dict) -> dict:
        """Compare the answer with our own computed answer."""
        given = str(report.get("answer", ""))
        return {
            "score": {"right": is_right(task.truth, given)},
            "right_answer": task.truth.answer,
        }

    def summarize(self, entries: list[dict]) -> dict:
        """Return the share of right answers, in all and per kind."""
        kinds: dict[str, list[bool]] = {}
        for entry in entries:
            is_correct = entry["score"]["right"]
            kinds.setdefault(entry["kind"], []).append(is_correct)
        return {
            "right": average(entry["score"]["right"] for entry in entries),
            "by_kind": {kind: average(found) for kind, found in kinds.items()},
        }
