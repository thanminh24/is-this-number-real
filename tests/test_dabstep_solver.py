"""Compare the solver with DABstep's public development answers."""

import json
from pathlib import Path

import pytest

from evals.dabstep import shapes, solver
from evals.dabstep.sql_check import connect, rule_ids_by_day

FOLDER = Path(__file__).resolve().parents[1] / "data" / "dabstep"
MERCHANT = "Belles_cookbook_store"
RESTAURANT_CODE = 5812

pytestmark = pytest.mark.skipif(
    not (FOLDER / "payments.csv").exists(),
    reason="run: uv run python -m evals.dabstep.download",
)


@pytest.fixture(scope="module")
def dataset() -> solver.Dataset:
    return solver.load_dataset(FOLDER)


@pytest.fixture(scope="module")
def answers() -> dict[str, str]:
    lines = (FOLDER / "dev.jsonl").read_text().splitlines()
    tasks = [json.loads(line) for line in lines]
    return {task["task_id"]: task["answer"] for task in tasks}


def to_ids(answer: str) -> set[int]:
    return {int(part) for part in answer.split(",")}


def test_rule_lists_match_public_answers(
    dataset: solver.Dataset, answers: dict[str, str]
) -> None:
    by_type = shapes.rules_fitting(dataset, {"type": "R", "aci": "B"})
    by_day = shapes.rules_used(dataset, {"merchant": MERCHANT, "day": 10})
    by_month = shapes.rules_used(dataset, {"merchant": MERCHANT, "month": 3})
    assert by_type == to_ids(answers["1464"])
    assert by_day == to_ids(answers["1681"])
    assert by_month == to_ids(answers["1753"])


def test_amounts_match_public_answers(
    dataset: solver.Dataset, answers: dict[str, str]
) -> None:
    payment = {"scheme": "GlobalCard", "amount": 10}
    restaurant = payment | {"type": "H", "code": RESTAURANT_CODE}
    january = shapes.during({"month": 1})
    credit = shapes.average_credit(dataset, payment)
    category = shapes.average(dataset, restaurant)
    delta = solver.rate_change(dataset, MERCHANT, (384, 1), january)
    assert f"{credit:.6f}" == answers["1273"]
    assert f"{category:.6f}" == answers["1305"]
    assert delta == pytest.approx(float(answers["1871"]))


def test_sql_and_python_agree_on_every_merchant_and_day(
    dataset: solver.Dataset,
) -> None:
    from_sql = rule_ids_by_day(connect(FOLDER))
    merchant_days = {
        (payment.merchant, payment.day_of_year) for payment in dataset.payments
    }
    differences = [
        key
        for key in sorted(merchant_days)
        if solver.rule_ids(dataset, key[0], shapes.during({"day": key[1]}))
        != from_sql.get(key, set())
    ]
    assert len(merchant_days) > 0
    assert differences == []
