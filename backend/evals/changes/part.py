"""The change cases: open them, score them, add up the scores."""

from contextlib import AbstractContextManager
from dataclasses import asdict, dataclass

from evals.changes.build import CASES_FOLDER, CaseView, open_case
from evals.changes.cases import load_cases
from evals.changes.score import Answer, CaseScore, score_case, score_set
from evals.parts import Task
from companies.iowa.load import OWNER_ADDRESS


@dataclass(frozen=True)
class ChangeCases:
    """The change cases, in the form the test runner needs.

    Attributes:
        set_name: The practice set (development) or the locked one.
    """

    set_name: str = "development"

    def load(self) -> list[Task]:
        """List the cases of the set."""
        cases = load_cases(CASES_FOLDER / f"{self.set_name}.json")
        return [Task(case.case_id, case.kind, case) for case in cases]

    def open(self, task: Task) -> AbstractContextManager[CaseView]:
        """Build the private tables of a case and lend them out."""
        return open_case(OWNER_ADDRESS, task.truth)

    def score(self, task: Task, report: dict) -> dict:
        """Compare the verdict and the cause with the truth."""
        answer = Answer(report.get("verdict", ""), report.get("cause", ""))
        return {"score": asdict(score_case(task.truth, answer))}

    def summarize(self, entries: list[dict]) -> dict:
        """Runs per case are equal, so a plain average weighs cases equally."""
        scores = [entry["score"] for entry in entries]
        return asdict(
            score_set(
                [
                    CaseScore(**(score | {"answer": Answer(**score["answer"])}))
                    for score in scores
                ]
            )
        )
