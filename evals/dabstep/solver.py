"""Compute our own local answers to DABstep fee questions.

These are not official DABstep answers. The agent must never see them.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from evals.dabstep.fees import (
    RATE_DIVISOR,
    MonthTotals,
    average_fee,
    fits_list,
    fits_merchant,
    fits_payment,
    total_by_month,
)
from evals.dabstep.records import (
    FeeRule,
    Merchant,
    Payment,
    load_merchants,
    load_payments,
    load_rules,
)


@dataclass(frozen=True)
class Dataset:
    payments: list[Payment]
    rules: list[FeeRule]
    merchants: dict[str, Merchant]
    totals: dict[tuple[str, int], MonthTotals]


def load_dataset(folder: Path) -> Dataset:
    payments = load_payments(folder)
    return Dataset(
        payments=payments,
        rules=load_rules(folder),
        merchants=load_merchants(folder),
        totals=total_by_month(payments),
    )


def merchant_rules(
    dataset: Dataset, merchant_name: str, month: int
) -> list[FeeRule]:
    merchant = dataset.merchants[merchant_name]
    totals = dataset.totals[merchant_name, month]
    return [
        rule for rule in dataset.rules if fits_merchant(rule, merchant, totals)
    ]


def rule_ids_used(dataset: Dataset, payments: Iterable[Payment]) -> set[int]:
    candidates: dict[tuple[str, int], list[FeeRule]] = {}
    used: set[int] = set()
    for payment in payments:
        key = (payment.merchant, payment.month)
        if key not in candidates:
            candidates[key] = merchant_rules(dataset, *key)
        used.update(
            rule.rule_id
            for rule in candidates[key]
            if fits_payment(rule, payment)
        )
    return used


def rule_ids_for_day(
    dataset: Dataset, merchant_name: str, day_of_year: int
) -> set[int]:
    payments = select_payments(
        dataset,
        merchant_name,
        lambda payment: payment.day_of_year == day_of_year,
    )
    return rule_ids_used(dataset, payments)


def rule_ids_for_month(
    dataset: Dataset, merchant_name: str, month: int
) -> set[int]:
    payments = select_payments(
        dataset, merchant_name, lambda payment: payment.month == month
    )
    return rule_ids_used(dataset, payments)


def rule_ids_for_type(
    dataset: Dataset, account_type: str, aci: str
) -> set[int]:
    return {
        rule.rule_id
        for rule in dataset.rules
        if fits_list(rule.account_types, account_type)
        and fits_list(rule.acis, aci)
    }


def rate_change_delta(
    dataset: Dataset, merchant_name: str, month: int, change: tuple[int, float]
) -> float:
    """Return the extra cost when one rule gets a new rate for a month."""
    rule_id, new_rate = change
    rules = merchant_rules(dataset, merchant_name, month)
    rule = next((item for item in rules if item.rule_id == rule_id), None)
    if rule is None:
        return 0.0
    payments = select_payments(
        dataset,
        merchant_name,
        lambda payment: payment.month == month and fits_payment(rule, payment),
    )
    volume = sum(payment.amount for payment in payments)
    return volume * (new_rate - rule.rate) / RATE_DIVISOR


def average_credit_fee(
    dataset: Dataset, card_scheme: str, amount: float
) -> float:
    rules = [
        rule
        for rule in dataset.rules
        if rule.card_scheme == card_scheme and rule.is_credit is not False
    ]
    return average_fee(rules, amount)


def average_type_fee(
    dataset: Dataset, card_scheme: str, account_type: str, amount: float
) -> float:
    rules = scheme_rules_for_type(dataset, card_scheme, account_type)
    return average_fee(rules, amount)


def average_category_fee(
    dataset: Dataset,
    card_scheme: str,
    merchant_kind: tuple[str, int],
    amount: float,
) -> float:
    """Average the fee for one account type and merchant category code."""
    account_type, category_code = merchant_kind
    rules = [
        rule
        for rule in scheme_rules_for_type(dataset, card_scheme, account_type)
        if fits_list(rule.category_codes, category_code)
    ]
    return average_fee(rules, amount)


def scheme_rules_for_type(
    dataset: Dataset, card_scheme: str, account_type: str
) -> list[FeeRule]:
    return [
        rule
        for rule in dataset.rules
        if rule.card_scheme == card_scheme
        and fits_list(rule.account_types, account_type)
    ]


def select_payments(
    dataset: Dataset, merchant_name: str, wanted: Callable[[Payment], bool]
) -> list[Payment]:
    return [
        payment
        for payment in dataset.payments
        if payment.merchant == merchant_name and wanted(payment)
    ]
