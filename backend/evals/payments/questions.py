"""Make the payment questions and score answers to them."""

import argparse
import json
import math
import random
from dataclasses import asdict, dataclass

from app.settings import DATA
from evals.payments import solver
from evals.payments.download import TARGET
from evals.payments.shapes import (
    LIST,
    NUMBER,
    SETS,
    Shape,
    during,
    month_name,
    shapes_in,
)
from evals.payments.solver import Dataset, load_dataset

QUESTIONS_FOLDER = DATA / "questions"
PER_SHAPE = {"development": 2, "locked": 3}
SEED = 83
MOST_TRIES = 200
AMOUNTS = (7, 15, 40, 65, 120, 350, 800, 1500, 2750)
RATES = (1, 5, 20, 50, 90)


@dataclass(frozen=True)
class Question:
    """One question with its computed answer."""

    question_id: str
    shape: str
    text: str
    values: dict
    answer_type: str
    decimals: int
    answer: str


def draw_values(shape: Shape, dataset: Dataset, chance: random.Random) -> dict:
    """Draw values that exist in the data."""
    payment = chance.choice(dataset.payments)
    merchants = sorted(dataset.merchants.values(), key=lambda item: item.name)
    codes = sorted({item.category_code for item in merchants})
    types = sorted({item.account_type for item in merchants})
    values = {
        "merchant": payment.merchant,
        "month": payment.month,
        "day": payment.day_of_year,
        "scheme": payment.card_scheme,
        "aci": payment.aci,
        "amount": chance.choice(AMOUNTS),
        "rate": chance.choice(RATES),
        "code": chance.choice(codes),
        "type": chance.choice(types),
        "rule": chance.choice(dataset.rules).rule_id,
    }
    if shape.needs_used_rule:
        wanted = during({"month": payment.month})
        used = solver.rule_ids(dataset, payment.merchant, wanted)
        values["rule"] = chance.choice(sorted(used))
    return {name: values[name] for name in sorted(shape.inputs)}


def write_answer(shape: Shape, value: object) -> str:
    """Write a computed value the way an answer should look."""
    answer_type, decimals = shape.answer
    if answer_type == LIST:
        return ", ".join(str(item) for item in sorted(value))
    return f"{value:.{decimals}f}" if answer_type == NUMBER else str(value)


def is_useful(shape: Shape, value: object) -> bool:
    """Leave out empty lists and changes that change nothing."""
    answer_type, decimals = shape.answer
    if answer_type == NUMBER and decimals:
        return abs(value) >= 10**-decimals
    return answer_type != LIST or bool(value)


def make_shape(shape: Shape, dataset: Dataset, count: int) -> list[Question]:
    """Make different questions of one shape.

    Args:
        shape: The way to ask.
        dataset: The payments, merchants and fee rules.
        count: How many questions to make.

    Raises:
        RuntimeError: Too few useful questions were found.
    """
    chance = random.Random(f"{SEED}-{shape.name}")
    questions: dict[str, Question] = {}
    answers: set[str] = set()
    for attempt in range(MOST_TRIES):
        if len(questions) == count:
            break
        values = draw_values(shape, dataset, chance)
        value = shape.solve(dataset, values)
        names = values | {"month_name": month_name(values.get("month", 0))}
        text = shape.text.format(**names)
        answer = write_answer(shape, value)
        is_repeat = answer in answers and attempt < MOST_TRIES // 2
        if text in questions or is_repeat or not is_useful(shape, value):
            continue
        answers.add(answer)
        questions[text] = Question(
            question_id=f"{shape.name}-{len(questions) + 1}",
            shape=shape.name,
            text=text,
            values=values,
            answer_type=shape.answer[0],
            decimals=shape.answer[1],
            answer=answer,
        )
    if len(questions) < count:
        raise RuntimeError(f"{shape.name}: only {len(questions)} questions")
    return list(questions.values())


def is_right(question: Question, answer: str) -> bool:
    """Compare lists as sets and numbers at the decimals asked for."""
    given = answer.strip()
    if question.answer_type == LIST:
        return split_list(given) == split_list(question.answer)
    if question.answer_type == NUMBER:
        return is_same_number(given, question)
    return given.lower() == question.answer.lower()


def split_list(text: str) -> set[str]:
    """Split a list written with commas. Order and repeats are lost."""
    return {part.strip() for part in text.split(",") if part.strip()}


def is_same_number(given: str, question: Question) -> bool:
    """Compare at the decimals asked for, with a little room."""
    try:
        number = float(given)
    except ValueError:
        return False
    half_step = 0.5 * 10**-question.decimals
    return math.isclose(
        number, float(question.answer), rel_tol=0, abs_tol=1.02 * half_step
    )


def load_questions(name: str) -> list[Question]:
    """Read one saved set of questions."""
    text = (QUESTIONS_FOLDER / f"{name}.json").read_text()
    return [Question(**entry) for entry in json.loads(text)]


def main() -> None:
    """Make one set of questions and save it."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("set_name", choices=SETS)
    name = parser.parse_args().set_name
    dataset = load_dataset(TARGET)
    questions = [
        question
        for shape in shapes_in(name)
        for question in make_shape(shape, dataset, PER_SHAPE[name])
    ]
    QUESTIONS_FOLDER.mkdir(parents=True, exist_ok=True)
    entries = [asdict(question) for question in questions]
    path = QUESTIONS_FOLDER / f"{name}.json"
    path.write_text(json.dumps(entries, indent=2) + "\n")
    print(f"{len(questions)} questions in {path}")


if __name__ == "__main__":
    main()
