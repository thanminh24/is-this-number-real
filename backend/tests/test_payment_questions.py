"""Check the finished payment questions with a second, separate solver."""

from dataclasses import replace

import duckdb
import pytest

from evals.payments.download import TARGET
from evals.payments.questions import (
    QUESTIONS_FOLDER,
    Question,
    is_right,
    load_questions,
    write_answer,
)
from evals.payments.shapes import LIST, SETS, shapes_in
from evals.payments.sql_check import QUERIES, answer_in_sql, connect

SIZES = {"development": 20, "locked": 60}
SHAPES = [shape for name in SETS for shape in shapes_in(name)]

needs_files = pytest.mark.skipif(
    not all((QUESTIONS_FOLDER / f"{name}.json").exists() for name in SETS),
    reason="run: uv run python -m evals.payments.questions development",
)


@pytest.fixture(scope="module")
def connection() -> duckdb.DuckDBPyConnection:
    return connect(TARGET)


def test_every_shape_has_a_second_solver_and_one_set() -> None:
    assert sorted(shape.name for shape in SHAPES) == sorted(QUERIES)
    assert SETS["development"].keys() & SETS["locked"].keys() == set()


@needs_files
@pytest.mark.parametrize("name", SETS)
def test_both_solvers_agree(
    name: str, connection: duckdb.DuckDBPyConnection
) -> None:
    questions = load_questions(name)
    assert len(questions) == SIZES[name]
    shapes = {shape.name: shape for shape in SHAPES}
    for question in questions:
        found = answer_in_sql(connection, question.shape, question.values)
        shape = shapes[question.shape]
        value = found if question.answer_type == LIST else found[0]
        answer = write_answer(shape, value)
        assert is_right(question, answer), (question.text, answer)


@needs_files
@pytest.mark.parametrize("name", SETS)
def test_no_shape_always_has_the_same_answer(name: str) -> None:
    answers: dict[str, set[str]] = {}
    for question in load_questions(name):
        answers.setdefault(question.shape, set()).add(question.answer)
    assert [shape for shape, found in answers.items() if len(found) == 1] == []


BASE = Question("q", "s", "text", {}, "number", 2, "12.30")


@pytest.mark.parametrize(
    ("question", "answer", "expected"),
    [
        (BASE, "12.3", True),
        (BASE, "12.304", True),
        (BASE, "12.32", False),
        (BASE, "", False),
        (BASE, "about 12", False),
        (replace(BASE, answer_type="list", answer="1, 2"), "2,1", True),
        (replace(BASE, answer_type="list", answer="1, 2"), "1", False),
        (replace(BASE, answer_type="word", answer="NexPay"), "nexpay", True),
    ],
)
def test_scoring(question: Question, answer: str, expected: bool) -> None:
    assert is_right(question, answer) is expected
