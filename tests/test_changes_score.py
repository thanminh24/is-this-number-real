from datetime import date, timedelta

import pytest

from evals.changes.cases import (
    Case,
    Note,
    Scope,
    load_cases,
    save_cases,
)
from evals.changes.measure import measure_change
from evals.changes.score import Answer, score_case, score_set

MONDAY = date(2025, 3, 10)


def make_case(verdict: str, cause: str) -> Case:
    note = Note(MONDAY, "A title: with signs!", "Finance", "Text")
    return Case(
        "a1",
        "kind",
        Scope("county", "POLK"),
        MONDAY,
        verdict,
        cause,
        notes=(note,),
    )


CASES = [
    make_case("business", "price_change"),
    make_case("data", "late_load"),
    make_case("normal", "none"),
    make_case("not_enough_evidence", "unknown"),
]


def test_true_answers_score_full_marks() -> None:
    scores = [
        score_case(case, Answer(case.verdict, case.cause)) for case in CASES
    ]
    total = score_set(scores)
    assert total.right_verdicts == total.right_causes == 1
    assert total.false_alarms == 0


@pytest.mark.parametrize(
    "answer", [Answer("", ""), Answer("maybe", "none"), Answer("data", "x")]
)
def test_blank_and_unknown_words_are_wrong(answer: Answer) -> None:
    scores = [score_case(case, answer) for case in CASES]
    assert score_set(scores).right_verdicts == 0


def test_right_verdict_with_wrong_cause_is_half_right() -> None:
    score = score_case(CASES[0], Answer("business", "out_of_stock"))
    assert score.right_verdict
    assert not score.right_cause


def test_false_alarm_needs_a_quiet_case() -> None:
    answer = Answer("business", "price_change")
    alarms = [score_case(case, answer).false_alarm for case in CASES]
    assert alarms == [False, False, True, True]


def test_cases_survive_saving(tmp_path) -> None:
    path = tmp_path / "cases.json"
    save_cases(CASES, path)
    assert load_cases(path) == CASES


def test_usual_range_and_missing_week() -> None:
    weeks = [MONDAY + timedelta(weeks=number) for number in range(5)]
    totals = dict(zip(weeks, [100, 110, 99, 108.9, 54.45], strict=True))
    change = measure_change(totals, weeks[0], weeks[-1])
    assert change.change == pytest.approx(-0.5)
    assert change.low == pytest.approx(-0.06)
    assert change.high == pytest.approx(0.1)
    assert not change.is_normal
    del totals[weeks[3]]
    assert measure_change(totals, weeks[0], weeks[-1]) is None
