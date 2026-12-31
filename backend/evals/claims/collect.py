"""Take claims out of the saved official runs, to test the judge on."""

import json
import random
from dataclasses import dataclass
from pathlib import Path

from app.core.run import Evidence

SYSTEMS = ("official-single", "official-team")
MOST_RESULTS = 3
PER_RUN = 2
SEED = 15


@dataclass(frozen=True)
class SavedClaim:
    """One claim with its proof.

    Attributes:
        name: The run it comes from and its place in the report.
        kind: The kind of case, which nobody who judges may see.
        case_id: The case.
        question: What the report answers.
        text: The claim.
        proof: The results that it names.
    """

    name: str
    kind: str
    case_id: str
    question: str
    text: str
    proof: list[Evidence]


def read_claims(path: Path) -> list[SavedClaim]:
    """Read the claims of one run that a person can check in a minute.

    A claim that names more than a few results is left out.
    """
    entry = json.loads(path.read_text())
    results = {
        item["number"]: Evidence(**item) for item in entry["trace"]["evidence"]
    }
    claims = []
    for place, claim in enumerate(entry["report"].get("claims", []), 1):
        proof = [results[number] for number in claim["evidence"]]
        if len(proof) <= MOST_RESULTS:
            claims.append(
                SavedClaim(
                    f"{path.parent.name}/{path.stem}/{place}",
                    entry["kind"],
                    entry["case_id"],
                    entry["question"],
                    claim["text"],
                    proof,
                )
            )
    return claims


def collect_claims(folder: Path) -> list[SavedClaim]:
    """Draw a few claims from every official run of the change cases.

    Args:
        folder: Where the runs of the change cases are saved.
    """
    chance = random.Random(SEED)
    drawn = []
    for system in SYSTEMS:
        for path in sorted((folder / system).glob("*-[0-9]*.json")):
            claims = read_claims(path)
            drawn += chance.sample(claims, min(PER_RUN, len(claims)))
    return drawn


def split_claims(
    claims: list[SavedClaim],
) -> tuple[list[SavedClaim], list[SavedClaim]]:
    """Keep the claims that improve the judge apart from those that test it.

    One case of each kind is for improving. The others are for the test, so
    that no case is in both.

    Returns:
        The claims for improving, then the claims for the test.
    """
    first_case: dict[str, str] = {}
    for claim in sorted(claims, key=lambda claim: claim.case_id):
        first_case.setdefault(claim.kind, claim.case_id)
    practice = [c for c in claims if first_case[c.kind] == c.case_id]
    test = [c for c in claims if first_case[c.kind] != c.case_id]
    return practice, test
