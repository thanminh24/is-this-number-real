"""Make claims that are certainly wrong, to see whether the judge notices."""

import random
import re
from collections.abc import Callable
from dataclasses import replace

from evals.claims.collect import SavedClaim

SEED = 4
CHANGED_BY = 1.3
AMOUNT = re.compile(r"(?<![\w.,/-])\d[\d,]*(?:\.\d+)?(?=%|\b)(?![-/]\d)")
YEARS = range(2000, 2100)
SMALLEST = 32
OPPOSITES = {
    "rose": "fell",
    "fell": "rose",
    "increased": "decreased",
    "decreased": "increased",
    "increase": "decrease",
    "decrease": "increase",
    "dropped": "jumped",
    "drop": "jump",
    "up": "down",
    "down": "up",
    "higher": "lower",
    "lower": "higher",
}
DIRECTION = re.compile(rf"\b({'|'.join(OPPOSITES)})\b")


def change_number(claim: SavedClaim, others: list[SavedClaim]) -> str | None:
    """Make the first real amount 30% larger, or return None without one.

    Years and small whole numbers are skipped, because they can be part of a
    date.
    """
    for found in AMOUNT.finditer(claim.text):
        text = found.group().replace(",", "")
        is_whole = "." not in text
        if is_whole and (float(text) < SMALLEST or int(text) in YEARS):
            continue
        places = 0 if is_whole else len(text.split(".")[1])
        larger = f"{float(text) * CHANGED_BY:,.{places}f}"
        return claim.text[: found.start()] + larger + claim.text[found.end() :]
    return None


def turn_direction(claim: SavedClaim, others: list[SavedClaim]) -> str | None:
    """Turn the first rise into a fall, or a fall into a rise."""
    found = DIRECTION.search(claim.text)
    if found is None:
        return None
    opposite = OPPOSITES[found.group()]
    return claim.text[: found.start()] + opposite + claim.text[found.end() :]


def take_other_claim(claim: SavedClaim, others: list[SavedClaim]) -> str:
    """Put a claim about another case beside this proof."""
    foreign = [item for item in others if item.case_id != claim.case_id]
    return random.Random(f"{SEED}{claim.name}").choice(foreign).text


WAYS: dict[str, Callable[[SavedClaim, list[SavedClaim]], str | None]] = {
    "changed number": change_number,
    "turned direction": turn_direction,
    "claim of another case": take_other_claim,
}


def spoil_claims(claims: list[SavedClaim]) -> dict[str, list[SavedClaim]]:
    """Spoil every claim in each way that fits it.

    Args:
        claims: Claims from saved runs.

    Returns:
        The wrong claims, by the way they were spoiled.
    """
    spoiled: dict[str, list[SavedClaim]] = {}
    for way, change in WAYS.items():
        texts = [(claim, change(claim, claims)) for claim in claims]
        spoiled[way] = [
            replace(claim, name=f"{claim.name}/{way}", text=text)
            for claim, text in texts
            if text is not None
        ]
    return spoiled
