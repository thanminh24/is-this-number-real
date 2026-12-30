"""What one test case is, and how it is saved."""

import json
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path

DAYS_IN_WEEK = 7
WEEKS_SHOWN = 26


@dataclass(frozen=True)
class Scope:
    """The part of the company a question is about."""

    column: str | None = None
    value: str | None = None

    @property
    def label(self) -> str:
        """The words for this part of the company in a question."""
        if self.column is None:
            return "Total sales"
        if self.column == "county":
            return f"Sales in {self.value.title()} county"
        return f"Sales of {self.value} products"


@dataclass(frozen=True)
class Note:
    """One internal document of the company."""

    published: date
    title: str
    author: str
    body: str

    @property
    def file_name(self) -> str:
        """The file name, made from the date and the title."""
        words = "".join(
            letter if letter.isalnum() else " " for letter in self.title
        )
        return f"{self.published}-{'-'.join(words.lower().split())}.md"

    @property
    def text(self) -> str:
        """The whole document, as an agent reads it."""
        return (
            f"# {self.title}\n\nDate: {self.published}\n"
            f"From: {self.author}\n\n{self.body}\n"
        )


@dataclass(frozen=True)
class Case:
    """One question with its planted cause and the truth."""

    case_id: str
    kind: str
    scope: Scope
    week: date
    verdict: str
    cause: str
    plant: dict = field(default_factory=dict)
    notes: tuple[Note, ...] = ()
    facts: dict = field(default_factory=dict)

    @property
    def schema(self) -> str:
        """The name of the private copy of the tables."""
        return f"case_{self.case_id}"

    @property
    def first_day(self) -> date:
        """The Monday of the first week in the copy."""
        return self.week - timedelta(weeks=WEEKS_SHOWN - 1)

    @property
    def last_day(self) -> date:
        """The Sunday of the week in the question."""
        return self.week + timedelta(days=DAYS_IN_WEEK - 1)

    @property
    def question(self) -> str:
        """The question a system gets, without a hint about the cause."""
        week = f"{self.week.day} {self.week:%B %Y}"
        return (
            f"{self.scope.label} in the week of Monday {week} look different"
            " from the week before. What happened?"
        )


def save_cases(cases: list[Case], path: Path) -> None:
    """Write the cases, with their truth, to one JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    entries = [asdict(case) for case in cases]
    text = json.dumps(entries, indent=2, default=str, sort_keys=True)
    path.write_text(text + "\n")


def load_cases(path: Path) -> list[Case]:
    """Read the cases back from a JSON file."""
    return [to_case(entry) for entry in json.loads(path.read_text())]


def to_case(entry: dict) -> Case:
    """Turn one saved entry back into a case."""
    notes = tuple(
        Note(**(note | {"published": date.fromisoformat(note["published"])}))
        for note in entry["notes"]
    )
    fields = {
        "scope": Scope(**entry["scope"]),
        "week": date.fromisoformat(entry["week"]),
        "notes": notes,
    }
    return Case(**(entry | fields))
