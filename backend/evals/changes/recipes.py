"""Choose the size and subject of a cause so that it can be seen.

A recipe returns the values for its plant, or None when the week is unsuitable.
"""

import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from evals.changes.cases import Scope
from evals.changes.measure import Change
from evals.changes.source import Source

LARGEST_SHARE = 0.8
SMALLEST_KEPT = 0.05
LARGEST_KEPT = 0.75
LARGEST_PRICE_RISE = 1.45
CANADIAN_RATE = 1.37
PROMOTION_FACTOR = 1.6
PROMOTION_WEEKS = 3
SHARE_OF_STORES_CLOSED = 0.6
FEWEST_STORES = 8
WORKDAYS = 5


@dataclass(frozen=True)
class Setting:
    """A possible place for a case, before anything is planted."""

    source: Source
    scope: Scope
    week: date
    change: Change
    margin: float
    chance: random.Random

    def removes_enough(self, share: float) -> bool:
        """Check that losing this share makes the fall unusual."""
        changed = (1 + self.change.change) * (1 - share) - 1
        return changed < self.change.low - self.margin

    def adds_enough(self, factor: float) -> bool:
        """Check that this factor makes the rise unusual."""
        changed = (1 + self.change.change) * factor - 1
        return changed > self.change.high + self.margin

    def day(self, number: int) -> str:
        """Return a day of the week, where 0 is Monday."""
        return str(self.week + timedelta(days=number))


Recipe = Callable[[Setting], dict | None]


def no_change(setting: Setting) -> dict:
    """Plant nothing, for weeks that are normal."""
    return {}


def one_store(setting: Setting) -> dict | None:
    """Choose a store that is large enough to notice when it stops."""
    shares = setting.source.shares(setting.scope, setting.week, "store_no")
    fitting = [
        store_no
        for store_no, share in shares
        if share <= LARGEST_SHARE and setting.removes_enough(share)
    ]
    if not fitting:
        return None
    store_no = setting.chance.choice(fitting)
    name = setting.source.store_name(store_no, setting.week)
    return {"store_no": store_no, "subject": name}


def one_product(setting: Setting) -> dict | None:
    """Take away the best-selling product."""
    shares = setting.source.shares(setting.scope, setting.week, "product_name")
    name, share = shares[0]
    if share > LARGEST_SHARE or not setting.removes_enough(share):
        return None
    return {"product": name, "subject": name}


def higher_price(setting: Setting) -> dict | None:
    """Raise prices just enough to make the week unusual."""
    target = 1 + setting.change.high + setting.margin
    factor = round(target / (1 + setting.change.change) + 0.01, 2)
    if factor > LARGEST_PRICE_RISE:
        return None
    return {"factor": factor, "percent": round(100 * (factor - 1))}


def canadian_dollars(setting: Setting) -> dict | None:
    """Store the amounts in the wrong currency."""
    if not setting.adds_enough(CANADIAN_RATE):
        return None
    return {"factor": CANADIAN_RATE}


def workday_shares(setting: Setting) -> list[tuple[str, float]]:
    """List Monday to Friday by their share, the largest first."""
    shares = setting.source.shares(setting.scope, setting.week, "ordered_on")
    last_workday = setting.day(WORKDAYS - 1)
    return [item for item in shares if item[0] <= last_workday]


def part_of_day(setting: Setting) -> dict | None:
    """Keep only as much of one day as makes the week look unusual."""
    day, share = workday_shares(setting)[0]
    target = 1 + setting.change.low - setting.margin
    removed = 1 - target / (1 + setting.change.change)
    kept = round(1 - removed / share, 2)
    if not SMALLEST_KEPT <= kept <= LARGEST_KEPT:
        return None
    return {"day": day, "kept": kept}


def whole_day_again(setting: Setting) -> dict | None:
    """Load the largest workday a second time."""
    day, share = workday_shares(setting)[0]
    if not setting.adds_enough(1 + share):
        return None
    return {"day": day}


def last_workdays(setting: Setting) -> dict | None:
    """Take Friday, and Thursday too when Friday alone is not enough."""
    shares = dict(workday_shares(setting))
    days: list[str] = []
    removed = 0.0
    for number in (WORKDAYS - 1, WORKDAYS - 2):
        days.insert(0, setting.day(number))
        removed += shares.get(setting.day(number), 0)
        if setting.removes_enough(removed):
            weekend = [setting.day(WORKDAYS), setting.day(WORKDAYS + 1)]
            return {"days": days + weekend, "workdays": days}
    return None


def three_week_offer(setting: Setting) -> dict | None:
    """Lift the three weeks before, so the end of an offer shows."""
    if not setting.removes_enough(1 - 1 / PROMOTION_FACTOR):
        return None
    start = setting.week - timedelta(weeks=PROMOTION_WEEKS)
    return {"factor": PROMOTION_FACTOR, "first_changed": str(start)}


def many_stores(setting: Setting) -> dict | None:
    """Close more than half of the stores."""
    shares = setting.source.shares(setting.scope, setting.week, "store_no")
    if len(shares) < FEWEST_STORES:
        return None
    count = round(len(shares) * SHARE_OF_STORES_CLOSED)
    closed = setting.chance.sample(shares, count)
    if not setting.removes_enough(sum(share for _, share in closed)):
        return None
    return {"stores": sorted(store_no for store_no, _ in closed)}


def one_county(setting: Setting) -> dict | None:
    """Take away the county with the most sales."""
    county, share = setting.source.shares(
        setting.scope, setting.week, "county"
    )[0]
    if not setting.removes_enough(share):
        return None
    return {"county": county, "subject": county.title()}


def returned_goods(setting: Setting) -> dict | None:
    """Return enough goods to lift the week above its usual range."""
    shares = setting.source.shares(setting.scope, setting.week, "product_name")
    product = shares[0][0]
    total = setting.source.totals[setting.scope][setting.week]
    target = 1 + setting.change.high + setting.margin
    returned = total * (target / (1 + setting.change.change) - 1)
    return {
        "product": product,
        "subject": product,
        "day": setting.day(setting.chance.randrange(WORKDAYS)),
        "returned": round(returned),
    }


def two_categories(setting: Setting) -> dict | None:
    """Move sales between two categories and keep the total the same."""
    shares = setting.source.shares(setting.scope, setting.week, "category")
    (first, first_share), (second, second_share) = shares[:2]
    factor = round(1 + 0.4 * first_share / second_share, 3)
    return {
        "from_category": first,
        "to_category": second,
        "factor": factor,
        "subject": f"{first} to {second}",
    }
