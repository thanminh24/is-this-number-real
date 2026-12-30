"""Check the finished payment questions with a second, separate solver."""

from dataclasses import replace

import duckdb
import pytest

from evals.dabstep.download import TARGET
from evals.dabstep.questions import (
    QUESTIONS_FOLDER,
    Question,
    is_right,
    load_questions,
    write_answer,
)
from evals.dabstep.shapes import LIST, SETS
from evals.dabstep.sql_check import QUERIES, answer_in_sql, connect

SIZES = {"development": 20, "locked": 60}
SHAPES = {shape.name: shape for shapes in SETS.values() for shape in shapes}

needs_files = pytest.mark.skipif(
    not all((QUESTIONS_FOLDER / f"{name}.json").exists() for name in SETS),
    reason="run: uv run python -m evals.dabstep.questions development",
)


@pytest.fixture(scope="module")
def connection() -> duckdb.DuckDBPyConnection:
    return connect(TARGET)


def test_every_shape_has_a_second_solver_and_one_set() -> None:
    names = [shape.name for shapes in SETS.values() for shape in shapes]
    families = [{shape.family for shape in shapes} for shapes in SETS.values()]
    assert sorted(names) == sorted(QUERIES)
    assert families[0] & families[1] == set()


@needs_files
@pytest.mark.parametrize("name", SETS)
def test_both_solvers_agree(
    name: str, connection: duckdb.DuckDBPyConnection
) -> None:
    questions = load_questions(name)
    assert len(questions) == SIZES[name]
    for question in questions:
        found = answer_in_sql(connection, question.shape, question.values)
        shape = SHAPES[question.shape]
        value = found if shape.answer_type == LIST else found[0]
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
