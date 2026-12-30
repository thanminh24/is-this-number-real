"""Score answers with code. No model takes part."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.core.reports import CAUSES, VERDICTS
from evals.changes.cases import Case

ALARMS = ("business", "data")


@dataclass(frozen=True)
class Answer:
    """The two fields of a report that are scored."""

    verdict: str
    cause: str


@dataclass(frozen=True)
class CaseScore:
    """How one answer compares with the truth."""

    case_id: str
    truth: str
    answer: Answer
    right_verdict: bool
    right_cause: bool
    false_alarm: bool


@dataclass(frozen=True)
class SetScore:
    """The scores of a whole set, each as a share between 0 and 1."""

    cases: int
    right_verdicts: float
    right_causes: float
    false_alarms: float
    by_verdict: dict[str, float]


def score_case(case: Case, answer: Answer) -> CaseScore:
    """An answer outside the allowed words is wrong, never an error."""
    is_valid = answer.verdict in VERDICTS and answer.cause in CAUSES
    right_verdict = is_valid and answer.verdict == case.verdict
    return CaseScore(
        case_id=case.case_id,
        truth=case.verdict,
        answer=answer,
        right_verdict=right_verdict,
        right_cause=right_verdict and answer.cause == case.cause,
        false_alarm=case.verdict not in ALARMS and answer.verdict in ALARMS,
    )


def share(values: Sequence[bool]) -> float:
    """Return the share of true values, or 0 for an empty list."""
    return sum(values) / len(values) if values else 0.0


def score_set(scores: Sequence[CaseScore]) -> SetScore:
    """Add up the scores. False alarms count only where none was due."""
    quiet = [score for score in scores if score.truth not in ALARMS]
    by_verdict = {
        verdict: share(
            [score.right_verdict for score in scores if score.truth == verdict]
        )
        for verdict in VERDICTS
    }
    return SetScore(
        cases=len(scores),
        right_verdicts=share([score.right_verdict for score in scores]),
        right_causes=share([score.right_cause for score in scores]),
        false_alarms=share([score.false_alarm for score in quiet]),
        by_verdict=by_verdict,
    )
