"""The payment questions: ask them, score them, add up the scores."""

from contextlib import AbstractContextManager, nullcontext
from dataclasses import replace
from functools import cached_property
from pathlib import Path

from psycopg.conninfo import make_conninfo

from capstone.agents.sources import Sources
from capstone.company import load_company
from capstone.database import Database
from evals.dabstep.questions import Question, is_right, load_questions
from evals.dabstep.shapes import LIST, NUMBER
from evals.parts import Task, View, average
from examples.iowa.load import OWNER_ADDRESS

RULES_FILE = Path(__file__).with_name("fee-rules.md")
EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def write_task(question: Question) -> str:
    form = "Answer with the value only."
    if question.answer_type == LIST:
        form = "Answer with a comma-separated list."
    if question.answer_type == NUMBER:
        form = (
            "Answer with a number only, rounded to"
            f" {question.decimals} decimals."
        )
    return f"{question.text}\n{form}"


class PaymentQuestions:
    @cached_property
    def sources(self) -> Sources:
        company = load_company(EXAMPLES / "payments" / "company.toml")
        notes = (*company.notes, RULES_FILE.read_text())
        reader = make_conninfo(
            OWNER_ADDRESS, user="payments_reader", password="local-only"
        )
        return Sources(
            replace(company, notes=notes), Database(reader, company.schema)
        )

    def load(self) -> list[Task]:
        questions = load_questions("development")
        return [Task(item.question_id, item.shape, item) for item in questions]

    def open(self, task: Task) -> AbstractContextManager[View]:
        return nullcontext(View(write_task(task.truth), self.sources))

    def score(self, task: Task, report: dict) -> dict:
        given = str(report.get("answer", ""))
        return {
            "score": {"right": is_right(task.truth, given)},
            "right_answer": task.truth.answer,
        }

    def summarize(self, entries: list[dict]) -> dict:
        kinds: dict[str, list[bool]] = {}
        for entry in entries:
            is_correct = entry["score"]["right"]
            kinds.setdefault(entry["kind"], []).append(is_correct)
        return {
            "right": average(entry["score"]["right"] for entry in entries),
            "by_kind": {kind: average(found) for kind, found in kinds.items()},
        }
