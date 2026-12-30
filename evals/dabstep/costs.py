"""Work out fees for whole groups of payments."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import replace

from evals.dabstep.fees import (
    PERCENT,
    average_fee,
    fee_for,
    fits_payment,
    fits_range,
)
from evals.dabstep.records import FeeRule, Merchant, Payment
from evals.dabstep.solver import Dataset, merchant_rules

Wanted = Callable[[Payment], bool]
FRAUD_BANDS = ("<7.2%", "7.2%-7.7%", "7.7%-8.3%", ">8.3%")


def total_fees(dataset: Dataset, merchant_name: str, wanted: Wanted) -> float:
    """Add every fitting fee of every wanted payment."""
    groups: dict[int, list[Payment]] = defaultdict(list)
    for payment in dataset.payments:
        if payment.merchant == merchant_name and wanted(payment):
            groups[payment.month].append(payment)
    return sum(
        month_fees(dataset, merchant_name, month, payments)
        for month, payments in groups.items()
    )


def month_fees(
    dataset: Dataset,
    merchant_name: str,
    month: int,
    payments: Iterable[Payment],
) -> float:
    rules = merchant_rules(dataset, merchant_name, month)
    return sum(
        fee_for(rule, payment.amount)
        for payment in payments
        for rule in rules
        if fits_payment(rule, payment)
    )


def fee_change(dataset: Dataset, changed: Merchant, wanted: Wanted) -> float:
    """Return the extra fees if the merchant had these new details."""
    merchants = dataset.merchants | {changed.name: changed}
    after = replace(dataset, merchants=merchants)
    return total_fees(after, changed.name, wanted) - total_fees(
        dataset, changed.name, wanted
    )


def merchants_charged(
    dataset: Dataset, rule_id: int, wanted: Wanted
) -> set[str]:
    """List merchants with at least one wanted payment under a rule."""
    allowed = {
        key
        for key in dataset.totals
        if rule_id in {rule.rule_id for rule in merchant_rules(dataset, *key)}
    }
    rule = next(item for item in dataset.rules if item.rule_id == rule_id)
    return {
        payment.merchant
        for payment in dataset.payments
        if (payment.merchant, payment.month) in allowed
        and wanted(payment)
        and fits_payment(rule, payment)
    }


def scheme_averages(
    dataset: Dataset, fits: Callable[[FeeRule], bool], amount: float
) -> dict[str, float]:
    """Average the fitting fee rules of each card scheme."""
    groups = defaultdict(list)
    for rule in dataset.rules:
        if fits(rule):
            groups[rule.card_scheme].append(rule)
    return {
        scheme: average_fee(rules, amount) for scheme, rules in groups.items()
    }


def fraud_band(dataset: Dataset, merchant_name: str, month: int) -> str:
    percent = dataset.totals[merchant_name, month].fraud_percent
    return next(band for band in FRAUD_BANDS if fits_range(band, percent))


def credit_percent(dataset: Dataset, merchant_name: str, month: int) -> float:
    flags = [
        payment.is_credit
        for payment in dataset.payments
        if payment.merchant == merchant_name and payment.month == month
    ]
    return PERCENT * sum(flags) / len(flags)


def payment_count(dataset: Dataset, merchant_name: str, scheme: str) -> int:
    return sum(
        payment.merchant == merchant_name and payment.card_scheme == scheme
        for payment in dataset.payments
    )
