"""Make the case sets. Running it again gives exactly the same cases."""

import argparse
import hashlib
import random
import tomllib
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import psycopg

from evals.changes.build import CASES_FOLDER, build_tables, drop_tables
from evals.changes.cases import Case, Note, Scope, save_cases
from evals.changes.kinds import HOLIDAY_WEEKS, SETS, Kind
from evals.changes.measure import Change, measure_change, weekly_totals
from evals.changes.recipes import Setting
from evals.changes.source import Source
from companies.iowa.load import OWNER_ADDRESS

NOTES_FOLDER = Path(__file__).resolve().parent
SEED = 47
ONE_IN_DEVELOPMENT = 3
CASE_ID_LENGTH = 6
BACKGROUND_NOTES = 6
TRAPS_PER_CASE = 3
SMALL_GAPS = (0.004, 0.012)
GAP_DAYS = 2
MARGINS = (0.03, 0.09)
CLEAR_GAP = 0.015
WHOLE_STATE_CHANCE = 0.4


class MakeError(RuntimeError):
    """No suitable week was found for a kind of cause."""


def in_words(day: date) -> str:
    """Write a date out in full, such as Monday 1 July 2024."""
    return f"{day:%A} {day.day} {day:%B %Y}"


def make_note(entry: dict, week: date, values: dict) -> Note:
    """Fill in the wording of one note and give it its date."""
    return Note(
        published=week + timedelta(days=entry["days"]),
        title=entry["title"],
        author=entry["author"],
        body=entry["body"].format(**values),
    )


def note_values(scope: Scope, week: date, planted: dict) -> dict:
    """Collect the names and dates that the wordings can mention."""
    days = [date.fromisoformat(day) for day in planted.get("workdays", ())]
    area = scope.value or "the state"
    if scope.column == "county":
        area = f"{scope.value.title()} county"
    values = {
        "scope_value": area,
        "week": in_words(week),
        "previous_day": in_words(week - timedelta(days=1)),
        "day_list": " and ".join(in_words(day) for day in days),
        "notice": f"{week.year}-{week.isocalendar().week}",
    }
    values |= {
        name: planted[name]
        for name in ("subject", "percent")
        if name in planted
    }
    if "day" in planted:
        values["day"] = in_words(date.fromisoformat(planted["day"]))
    return values


def choose_traps(setting: Setting, cause: str) -> list[dict]:
    """Pick false leads of different families, never the true cause."""
    entries = tomllib.loads((NOTES_FOLDER / "traps.toml").read_text())
    shuffled = setting.chance.sample(entries["traps"], len(entries["traps"]))
    traps = {
        trap["family"]: trap["note"]
        for trap in shuffled
        if trap["family"] != cause
    }
    families = setting.chance.sample(sorted(traps), TRAPS_PER_CASE)
    return [traps[family] for family in families]


def other_places(setting: Setting) -> dict[str, str]:
    """Name a supplier and a county that the question is not about."""
    parts = {
        column: sorted(
            scope.value
            for scope in setting.source.totals
            if scope.column == column and scope != setting.scope
        )
        for column in ("supplier", "county")
    }
    county = setting.chance.choice(parts["county"])
    return {
        "other_supplier": setting.chance.choice(parts["supplier"]),
        "other_county": f"{county.title()} county",
    }


def small_gap(setting: Setting) -> dict:
    """Choose a harmless difference between expected and loaded rows."""
    return {
        "gap": round(setting.chance.uniform(*SMALL_GAPS), 4),
        "gap_day": setting.day(setting.chance.randrange(GAP_DAYS)),
    }


def make_notes(
    entries: list[dict], setting: Setting, planted: dict, cause: str
) -> tuple[Note, ...]:
    """Mix the true notes with ordinary ones and false leads."""
    background_path = NOTES_FOLDER / "background.toml"
    background = tomllib.loads(background_path.read_text())["notes"]
    chosen = setting.chance.sample(background, BACKGROUND_NOTES)
    chosen += choose_traps(setting, cause)
    values = note_values(setting.scope, setting.week, planted)
    values |= other_places(setting)
    notes = [
        make_note(entry, setting.week, values) for entry in chosen + entries
    ]
    return tuple(sorted(notes, key=lambda note: (note.published, note.title)))


def is_far_enough(kind: Kind, change: Change | None) -> bool:
    """Check the finished data, not the plan, against the usual range."""
    if kind.plant == "no_previous_week":
        return change is None
    if change is None:
        return False
    if kind.verdict == "normal":
        inside = change.change - change.low, change.high - change.change
        return min(inside) >= CLEAR_GAP
    outside = change.low - change.change, change.change - change.high
    return max(outside) >= CLEAR_GAP


def belongs_to_locked(scope: Scope, week: date) -> bool:
    """Give each part, and each week of the whole state, to one set."""
    name = scope.value or str(week)
    digest = hashlib.sha256(name.encode()).digest()
    return digest[0] % ONE_IN_DEVELOPMENT != 0


def is_open_to(scope: Scope, week: date, kind: Kind) -> bool:
    """Check that a place suits this kind and belongs to its set."""
    if scope.column not in kind.scope_columns:
        return False
    return belongs_to_locked(scope, week) == (kind in SETS["locked"])


def is_possible_week(week: date, kind: Kind) -> bool:
    """Keep one kind to the weeks right after a holiday week."""
    if kind.name != "after_odd_week":
        return True
    return str(week - timedelta(weeks=1)) in HOLIDAY_WEEKS


def settings_for(
    kind: Kind, source: Source, chance: random.Random
) -> list[Setting]:
    """List suitable places in a random but fixed order."""
    settings = [
        Setting(source, scope, week, change, chance.uniform(*MARGINS), chance)
        for (scope, week), change in source.steady.items()
        if is_open_to(scope, week, kind)
        and is_possible_week(week, kind)
        and kind.low <= change.change <= kind.high
        and change.is_normal
    ]
    chance.shuffle(settings)
    return mix_scopes(settings, chance)


def mix_scopes(settings: list[Setting], chance: random.Random) -> list[Setting]:
    """Give the whole state a fair chance beside its many parts."""
    whole = [item for item in settings if item.scope.column is None]
    parts = [item for item in settings if item.scope.column is not None]
    mixed = []
    while whole and parts:
        choose_whole = chance.random() < WHOLE_STATE_CHANCE
        mixed.append(whole.pop() if choose_whole else parts.pop())
    return mixed + whole + parts


def try_case(
    kind: Kind, setting: Setting, entries: list[dict], case_id: str
) -> Case | None:
    """Build one case and keep it only when its change is clear.

    Args:
        kind: The kind of cause to plant.
        setting: The part and the week to plant it in.
        entries: The wordings of the notes about the true cause.
        case_id: The name of the new case.

    Returns:
        The case, or None when this place does not suit it.
    """
    planted = kind.recipe(setting)
    if planted is None:
        return None
    case = Case(
        case_id=case_id,
        kind=kind.name,
        scope=setting.scope,
        week=setting.week,
        verdict=kind.verdict,
        cause=kind.cause,
        plant={"name": kind.plant, "values": small_gap(setting) | planted},
        notes=make_notes(entries, setting, planted, kind.cause),
    )
    change = measure_case(setting.source.connection, case)
    if not is_far_enough(kind, change):
        return None
    facts = {"change_before_planting": round(setting.change.change, 4)}
    if change is not None:
        facts |= {
            "change": round(change.change, 4),
            "usual_low": round(change.low, 4),
            "usual_high": round(change.high, 4),
        }
    return replace(case, facts=facts)


def measure_case(connection: psycopg.Connection, case: Case) -> Change | None:
    """Build the tables of a case for a moment, to measure its change."""
    build_tables(connection, case)
    totals = weekly_totals(connection, case.schema, case.scope)
    drop_tables(connection, case)
    return measure_change(totals, case.first_day, case.week)


def is_fresh(setting: Setting, cases: list[Case], kind: Kind) -> bool:
    """Avoid the same place twice, and the same week or part in one kind."""
    places = {(case.scope, case.week) for case in cases}
    same_kind = [case for case in cases if case.kind == kind.name]
    weeks = {case.week for case in same_kind}
    parts = {case.scope for case in same_kind if case.scope.column}
    return (
        (setting.scope, setting.week) not in places
        and setting.week not in weeks
        and setting.scope not in parts
    )


def add_kind(
    kind: Kind, source: Source, chance: random.Random, cases: list[Case]
) -> None:
    """Add one case per wording to the cases made so far."""
    wordings = tomllib.loads((NOTES_FOLDER / "notes.toml").read_text())
    waiting = list(wordings[kind.name])
    for setting in settings_for(kind, source, chance):
        if not waiting:
            break
        if not is_fresh(setting, cases, kind):
            continue
        entries = waiting[0]["notes"]
        case_id = make_case_id(kind, len(waiting))
        case = try_case(kind, setting, entries, case_id)
        if case is not None:
            cases.append(case)
            waiting.pop(0)
    if waiting:
        raise MakeError(f"{kind.name}: {len(waiting)} cases missing")
    print(f"{kind.name}: done", flush=True)


def make_case_id(kind: Kind, number: int) -> str:
    """Build an ID that says nothing about the cause."""
    digest = hashlib.sha256(f"{kind.name}-{number}".encode()).hexdigest()
    return digest[:CASE_ID_LENGTH]


def make_set(name: str, source: Source) -> list[Case]:
    """Make every kind of case in one set, in an order without meaning."""
    cases: list[Case] = []
    for kind in SETS[name]:
        chance = random.Random(f"{SEED}-{kind.name}")
        add_kind(kind, source, chance, cases)
    return sorted(cases, key=lambda case: case.case_id)


def checksum(path: Path) -> str:
    """Return the SHA-256 checksum of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    """Make one set of cases and print its checksum."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("set_name", choices=SETS)
    name = parser.parse_args().set_name
    path = CASES_FOLDER / f"{name}.json"
    with psycopg.connect(OWNER_ADDRESS, autocommit=True) as connection:
        cases = make_set(name, Source(connection))
    save_cases(cases, path)
    print(f"{len(cases)} cases, checksum {checksum(path)}")


if __name__ == "__main__":
    main()
