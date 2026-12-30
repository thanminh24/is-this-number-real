"""Run an agent system on the development payment questions.

Start it again with the same label to continue where it stopped.
"""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from psycopg.conninfo import make_conninfo

from capstone.agents.briefing import Sources
from capstone.agents.run import Run
from capstone.company import load_company
from capstone.database import Database
from capstone.model_client import ModelClient
from capstone.settings import load_model_settings
from evals.agents import AGENT_SYSTEMS, AgentSystem
from evals.dabstep.questions import Question, is_right, load_questions
from evals.dabstep.shapes import LIST, NUMBER
from evals.repeat import (
    RUNS_FOLDER,
    average,
    describe_use,
    report_or_nothing,
    run_missing,
)
from examples.iowa.load import OWNER_ADDRESS

QUESTIONS_AT_ONCE = 4
RULES_FILE = Path(__file__).with_name("fee-rules.md")
COMPANY_FILE = (
    Path(__file__).resolve().parents[2]
    / "examples"
    / "payments"
    / "company.toml"
)


def open_sources() -> Sources:
    company = load_company(COMPANY_FILE)
    company = replace(company, notes=(*company.notes, RULES_FILE.read_text()))
    reader = make_conninfo(
        OWNER_ADDRESS, user="payments_reader", password="local-only"
    )
    return Sources(company, Database(reader, company.schema))


def write_task(question: Question) -> str:
    if question.answer_type == LIST:
        return f"{question.text}\nAnswer with a comma-separated list."
    if question.answer_type == NUMBER:
        return (
            f"{question.text}\nAnswer with a number only, rounded to"
            f" {question.decimals} decimals."
        )
    return f"{question.text}\nAnswer with the value only."


def answer_once(
    system: AgentSystem,
    client: ModelClient,
    sources: Sources,
    question: Question,
) -> dict:
    run = Run(client)
    task = write_task(question)
    report = report_or_nothing(
        run, lambda run: system.answer_question(task, sources, run)
    )
    given = str(report.get("answer", ""))
    return {
        "case_id": question.question_id,
        "kind": question.shape,
        "question": task,
        "report": report,
        "right_answer": question.answer,
        "score": {"right": is_right(question, given)},
        "trace": run.summary(),
    }


def summarize(entries: list[dict]) -> dict:
    kinds = sorted({entry["kind"] for entry in entries})
    by_kind = {
        kind: average(
            entry["score"]["right"]
            for entry in entries
            if entry["kind"] == kind
        )
        for kind in kinds
    }
    right = average(entry["score"]["right"] for entry in entries)
    total = {"runs": len(entries), "right": right, "by_kind": by_kind}
    return total | describe_use(entries)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", choices=AGENT_SYSTEMS)
    parser.add_argument("label", help="Name of the folder for the runs")
    parser.add_argument("--times", type=int, default=3)
    chosen = parser.parse_args()
    system = AGENT_SYSTEMS[chosen.system]
    client = ModelClient(load_model_settings())
    sources = open_sources()
    folder: Path = RUNS_FOLDER / "payments" / chosen.label

    def run_question(question: Question) -> list[dict]:
        return list(
            run_missing(
                folder,
                question.question_id,
                chosen.times,
                lambda: answer_once(system, client, sources, question),
            )
        )

    questions = load_questions("development")
    with ThreadPoolExecutor(QUESTIONS_AT_ONCE) as pool:
        groups = pool.map(run_question, questions)
        entries = [entry for group in groups for entry in group]
    total = {"expected_runs": len(questions) * chosen.times}
    total |= summarize(entries)
    (folder / "total.json").write_text(json.dumps(total, indent=2) + "\n")
    print(json.dumps(total, indent=2))


if __name__ == "__main__":
    main()
