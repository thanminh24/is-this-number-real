"""Compute our own local answers to questions about the DABstep payments.

These are not official DABstep answers. The agent must never see them.
"""

from collections import defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path

from evals.payments.fees import (
    PERCENT,
    RATE_DIVISOR,
    MonthTotals,
    average_fee,
    fee_for,
    fits_merchant,
    fits_payment,
    fits_range,
    total_by_month,
)
from evals.payments.records import (
    FeeRule,
    Merchant,
    Payment,
    load_merchants,
    load_payments,
    load_rules,
)

FRAUD_BANDS = ("<7.2%", "7.2%-7.7%", "7.7%-8.3%", ">8.3%")
Wanted = Callable[[Payment], bool]
Fits = Callable[[FeeRule], bool]


def every(item: object) -> bool:
    """Keep everything. Used where nothing needs to be left out."""
    return True


@dataclass(frozen=True)
class Dataset:
    """All records, with the totals and groups that solvers need."""

    payments: list[Payment]
    rules: list[FeeRule]
    merchants: dict[str, Merchant]
    totals: dict[tuple[str, int], MonthTotals]
    by_month: dict[tuple[str, int], list[Payment]]


def load_dataset(folder: Path) -> Dataset:
    """Read the files and prepare the monthly totals."""
    payments = load_payments(folder)
    by_month = defaultdict(list)
    for payment in payments:
        by_month[payment.merchant, payment.month].append(payment)
    return Dataset(
        payments,
        load_rules(folder),
        load_merchants(folder),
        total_by_month(payments),
        dict(by_month),
    )


def find_charges(
    data: Dataset, merchant: str, wanted: Wanted = every, fits: Fits = every
) -> Iterator[tuple[Payment, FeeRule]]:
    """Pair each wanted payment with every fee rule that applies to it."""
    for (name, month), payments in data.by_month.items():
        if name != merchant:
            continue
        chosen = [payment for payment in payments if wanted(payment)]
        if not chosen:
            continue
        details, totals = data.merchants[name], data.totals[name, month]
        rules = [
            rule
            for rule in data.rules
            if fits(rule) and fits_merchant(rule, details, totals)
        ]
        for payment in chosen:
            for rule in rules:
                if fits_payment(rule, payment):
                    yield payment, rule


def rule_ids(data: Dataset, merchant: str, wanted: Wanted) -> set[int]:
    """Find the rules that applied to the wanted payments."""
    return {rule.rule_id for _, rule in find_charges(data, merchant, wanted)}


def rules_that_fit(data: Dataset, fits: Fits) -> list[FeeRule]:
    """List the rules that pass a check."""
    return [rule for rule in data.rules if fits(rule)]


def total_fees(data: Dataset, merchant: str, wanted: Wanted) -> float:
    """Add up all fees for the wanted payments of a merchant."""
    charges = find_charges(data, merchant, wanted)
    return sum(fee_for(rule, payment.amount) for payment, rule in charges)


def fee_change(data: Dataset, changed: Merchant, wanted: Wanted) -> float:
    """Return the extra fees if the merchant had these new details."""
    after = replace(data, merchants=data.merchants | {changed.name: changed})
    new_fees = total_fees(after, changed.name, wanted)
    return new_fees - total_fees(data, changed.name, wanted)


def rate_change(
    data: Dataset, merchant: str, change: tuple[int, float], wanted: Wanted
) -> float:
    """Return the extra cost when one rule gets a new rate."""
    rule_id, new_rate = change
    charges = find_charges(
        data, merchant, wanted, lambda rule: rule.rule_id == rule_id
    )
    return sum(
        payment.amount * (new_rate - rule.rate) / RATE_DIVISOR
        for payment, rule in charges
    )


def merchants_charged(
    data: Dataset, rule_id: int, wanted: Wanted = every
) -> set[str]:
    """List merchants with at least one wanted payment under a rule."""

    def is_rule(rule: FeeRule) -> bool:
        return rule.rule_id == rule_id

    return {
        name
        for name in data.merchants
        if any(find_charges(data, name, wanted, is_rule))
    }


def scheme_averages(
    data: Dataset, fits: Fits, amount: float
) -> dict[str, float]:
    """Average the fitting fee rules of each card scheme."""
    groups = defaultdict(list)
    for rule in rules_that_fit(data, fits):
        groups[rule.card_scheme].append(rule)
    return {name: average_fee(rules, amount) for name, rules in groups.items()}


def fraud_band(data: Dataset, merchant: str, month: int) -> str:
    """Find the fraud level a merchant fell in for one month."""
    percent = data.totals[merchant, month].fraud_percent
    return next(band for band in FRAUD_BANDS if fits_range(band, percent))


def credit_percent(data: Dataset, merchant: str, month: int) -> float:
    """Return the percentage of payments made by credit card."""
    flags = [payment.is_credit for payment in data.by_month[merchant, month]]
    return PERCENT * sum(flags) / len(flags)


def payment_count(data: Dataset, merchant: str, scheme: str) -> int:
    """Count the payments of a merchant with one card scheme."""
    return sum(
        payment.merchant == merchant and payment.card_scheme == scheme
        for payment in data.payments
    )
