"""Choose claims for a person to mark, then compare the marks with the judge.

choose: write the sheet for the page. Refused claims are rare, so up to half of
the sheet is refused claims.
compare: weigh both halves back to their real share.
"""

import argparse
import json
import random
from pathlib import Path

from app.agents.judge import NO, YES
from app.server.claim_marks import MARKS_NAME, SHEET_NAME, ClaimMarks
from evals.claims.run import FOLDER
from evals.parts import average

SHEET_SIZE = 40
SEED = 40
SHOWN = ("name", "question", "text", "proof")


def read_decisions(folder: Path) -> list[dict]:
    """Read every usable decision of the judge under one label."""
    entries = [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))]
    return [entry for entry in entries if entry["supported"] in (YES, NO)]


def choose_claims(entries: list[dict]) -> list[dict]:
    """Draw refused and accepted claims, without repeating a sentence.

    Args:
        entries: The decisions of the judge.

    Returns:
        The claims in mixed order, without anything the judge said.
    """
    chance = random.Random(SEED)
    mixed = chance.sample(entries, len(entries))
    distinct = list({entry["text"]: entry for entry in mixed}.values())
    refused = [entry for entry in distinct if entry["supported"] == NO]
    accepted = [entry for entry in distinct if entry["supported"] == YES]
    chosen = refused[: SHEET_SIZE // 2]
    chosen += accepted[: SHEET_SIZE - len(chosen)]
    chance.shuffle(chosen)
    return [{name: entry[name] for name in SHOWN} for entry in chosen]


def compare_marks(entries: list[dict], marks: dict[str, str]) -> dict:
    """Say how often the person and the judge agree.

    Args:
        entries: All decisions of the judge, also on claims not marked.
        marks: What the person decided, by the name of the claim.

    Returns:
        The counts for each decision of the judge, and the agreement to expect
        over all claims. None when one side has no marks yet.
    """
    result: dict = {"unsure": list(marks.values()).count("unsure")}
    expected = 0.0
    is_complete = True
    for decision, name in ((NO, "refused"), (YES, "accepted")):
        group = [e for e in entries if e["supported"] == decision]
        given = [marks.get(entry["name"]) for entry in group]
        agreed = [mark == decision for mark in given if mark in (YES, NO)]
        result[f"judge {name}"] = len(agreed)
        result[f"judge {name}, person agrees"] = sum(agreed)
        is_complete = is_complete and (bool(agreed) or not group)
        expected += average(agreed) * len(group) / len(entries)
    result["agreement over all claims"] = (
        round(expected, 2) if is_complete else None
    )
    return result


def write_sheet(claims: list[dict]) -> None:
    """Save the claims for the page.

    Raises:
        SystemExit: Somebody already marked claims on the old sheet.
    """
    if (FOLDER / MARKS_NAME).exists():
        raise SystemExit("There are marks already. Move them away first.")
    text = json.dumps(claims, indent=1)
    (FOLDER / SHEET_NAME).write_text(text + "\n")
    print(f"{len(claims)} claims to mark")


def main() -> None:
    """Choose the claims, or compare the marks."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("choose", "compare"))
    parser.add_argument("label", help="The decisions on the test claims")
    chosen = parser.parse_args()
    entries = read_decisions(FOLDER / "test" / chosen.label)
    if not entries:
        parser.exit(1, "No decisions under this label\n")
    if chosen.step == "choose":
        write_sheet(choose_claims(entries))
        return
    marks = ClaimMarks(FOLDER).marks()
    print(json.dumps(compare_marks(entries, marks), indent=2))


if __name__ == "__main__":
    main()
