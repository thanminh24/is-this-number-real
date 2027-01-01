"""Write the scores page from the totals of the locked and practice runs.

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
        folder: The part of the tests. Its practice runs are in this folder,
            and its locked runs in the folder that ends in `-locked`.
        title: The heading.
        measures: The heading of each score, with its name in the total.
        systems: The name of each system, with the end of its run labels.
        note: What a reader must know to judge the numbers.
    """

    folder: str
    title: str
    measures: dict[str, str]
    systems: dict[str, str]
    note: str


CHANGES = Part(
    folder="changes",
    title="Why did a number change? 48 locked and 24 practice cases",
    measures={
        "Right verdict": "right_verdicts",
        "False alarms": "false_alarms",
        "Right every time": "right_every_time",
    },
    systems={
        "Always 'not enough evidence'": "always-unknown",
        "Fixed rules, no model": "fixed-rules",
        "Single agent": "single",
        "Team": "team",
    },
    note=(
        "Real Iowa sales with causes that we planted, so the cases are cleaner"
        " than real life. On the locked cases the team and the single agent"
        " are right equally often. The team raises far fewer false alarms,"
        " but finds fewer faults in the data. The single agent often names a"
        " cause when nothing proves one."
    ),
)
PAYMENTS = Part(
    folder="payments",
    title="Questions with one exact answer, 60 locked and 20 practice",
    measures={"Right answer": "right", "Right every time": "right_every_time"},
    systems={
        "Always zero": "always-zero",
        "Single agent": "single",
        "Single agent, rules read first": "single-rules-first",
        "Team": "team",
    },
    note=(
        "Our own questions on the DABstep data. This is not a DABstep score."
        " On the locked questions the team is not better than a single agent"
        " that reads the rules first. Exact sums of fees are the weak spot of"
        " every system."
    ),
)
SHARED_NOTE = (
    " Each score is from the locked questions, with the practice score in"
    " brackets. The agents were improved on the practice questions only. The"
    " locked questions were opened once, after that work. Tokens and time are"
    " from the locked questions. Model: {model}, {tries} tries for each"
    " question. The limit is {limit:,} tokens for each"
    " try; a last answer may go slightly over it."
)


@dataclass(frozen=True)
class Totals:
    """The saved totals of one system on both sets of questions."""

    locked: dict
    practice: dict


def read_totals(part: Part, name: str) -> Totals:
    """Read the saved totals of one system."""
    locked = RUNS / f"{part.folder}-locked" / f"final-{name}"
    practice = RUNS / part.folder / f"official-{name}"
    return Totals(
        locked=json.loads((locked / "total.json").read_text()),
        practice=json.loads((practice / "total.json").read_text()),
    )


def write_row(part: Part, system: str, totals: Totals) -> dict:
    """Write one system as a row: its scores, then its cost.

    Each cell holds the locked score, with the practice score in brackets.
    """
    scores = [
        f"{totals.locked[name]:.0%} ({totals.practice[name]:.0%})"
        for name in part.measures.values()
    ]
    tokens = f"{totals.locked['average_tokens'] / THOUSAND:.0f}k"
    if not totals.locked["average_tokens"]:
        tokens = "none"
    seconds = f"{totals.locked['average_seconds']} s"
    return {"system": system, "values": [*scores, tokens, seconds]}


def write_part(part: Part) -> dict:
    """Write one table, with what was fixed for the systems with a model."""
    systems = {
        system: read_totals(part, name) for system, name in part.systems.items()
    }
    settings = systems["Team"].locked["settings"]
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
            write_row(part, system, totals)
            for system, totals in systems.items()
        ],
    }


def main() -> None:
    """Write both tables to the file that the page reads."""
    parts = [write_part(part) for part in (CHANGES, PAYMENTS)]
    TARGET.write_text(json.dumps({"parts": parts}, indent=2) + "\n")
    print(f"Wrote {TARGET}")


if __name__ == "__main__":
    main()
