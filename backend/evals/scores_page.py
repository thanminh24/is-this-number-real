"""Write the scores page from the totals of the official runs.

No number is typed by hand. A system without a saved total stops the script.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from app.settings import RUNS

TARGET = Path(__file__).with_name("scores.json")
THOUSAND = 1_000


@dataclass(frozen=True)
class Part:
    """One table on the page.

    Attributes:
        folder: The part of the tests, as a folder of saved runs.
        title: The heading.
        measures: The heading of each score, with its name in the total.
        systems: The name of each system, with the label of its runs.
        note: What a reader must know to judge the numbers.
    """

    folder: str
    title: str
    measures: dict[str, str]
    systems: dict[str, str]
    note: str


CHANGES = Part(
    folder="changes",
    title="Why did a number change? 24 practice cases",
    measures={
        "Right verdict": "right_verdicts",
        "False alarms": "false_alarms",
        "Right every time": "right_every_time",
    },
    systems={
        "Always 'not enough evidence'": "official-always-unknown",
        "Fixed rules, no model": "official-fixed-rules",
        "Single agent": "official-single",
        "Team": "official-team",
    },
    note=(
        "Real Iowa sales with causes that we planted, so the cases are cleaner"
        " than real life. The difference in right verdicts between the team"
        " and the single agent is too small to be sure of. Most false alarms"
        " of the single agent come from one kind of case: a store that stops"
        " without a note."
    ),
)
PAYMENTS = Part(
    folder="payments",
    title="Questions with one exact answer, 20 practice questions",
    measures={"Right answer": "right", "Right every time": "right_every_time"},
    systems={
        "Always zero": "official-always-zero",
        "Single agent": "official-single",
        "Single agent, rules read first": "official-single-rules-first",
        "Team": "official-team",
    },
    note=(
        "Our own questions on the DABstep data. This is not a DABstep score."
        " Reading the rules first explains most of the lead of the team; the"
        " rest is too small to be sure of."
    ),
)
SHARED_NOTE = (
    " These are practice questions that the agents were improved on, mostly"
    " the team. Expect lower scores on the locked questions, which are still"
    " closed. Model: {model}, {tries} tries for each question. The limit is"
    " {limit:,} tokens for each try; a last answer may go slightly over it."
)


def read_total(part: Part, label: str) -> dict:
    """Read the saved total of one system."""
    return json.loads((RUNS / part.folder / label / "total.json").read_text())


def write_row(part: Part, system: str, total: dict) -> dict:
    """Write one system as a row: its scores, then its cost."""
    scores = [f"{total[name]:.0%}" for name in part.measures.values()]
    tokens = f"{total['average_tokens'] / THOUSAND:.0f}k"
    if not total["average_tokens"]:
        tokens = "none"
    seconds = f"{total['average_seconds']} s"
    return {"system": system, "values": [*scores, tokens, seconds]}


def write_part(part: Part) -> dict:
    """Write one table, with what was fixed for the systems with a model."""
    totals = {
        system: read_total(part, label)
        for system, label in part.systems.items()
    }
    settings = totals["Team"]["settings"]
    shared = SHARED_NOTE.format(
        model=settings["model"],
        tries=settings["tries"],
        limit=settings["token_limit"],
    )
    return {
        "title": part.title,
        "note": part.note + shared,
        "columns": [*part.measures, "Average tokens", "Average time"],
        "rows": [
            write_row(part, system, total) for system, total in totals.items()
        ],
    }


def main() -> None:
    """Write both tables to the file that the page reads."""
    parts = [write_part(part) for part in (CHANGES, PAYMENTS)]
    TARGET.write_text(json.dumps({"parts": parts}, indent=2) + "\n")
    print(f"Wrote {TARGET}")


if __name__ == "__main__":
    main()
