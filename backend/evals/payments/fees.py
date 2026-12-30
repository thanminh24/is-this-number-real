"""Decide which fee rules apply to a payment, following manual section 5."""

from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass

from evals.payments.records import FeeRule, Merchant, Payment

RATE_DIVISOR = 10_000
PERCENT = 100
UNIT_SIZES = {"k": 1_000, "m": 1_000_000}
NAMED_DELAYS = ("immediate", "manual")


@dataclass
class MonthTotals:
    volume: float = 0.0
    fraud_volume: float = 0.0

    @property
    def fraud_percent(self) -> float:
        return PERCENT * self.fraud_volume / self.volume


def fee_for(rule: FeeRule, amount: float) -> float:
    return rule.fixed_amount + rule.rate * amount / RATE_DIVISOR


def average_fee(rules: Collection[FeeRule], amount: float) -> float:
    return sum(fee_for(rule, amount) for rule in rules) / len(rules)


def fits_list(allowed: Collection, value: object) -> bool:
    return not allowed or value in allowed


def fits_flag(required: bool | None, value: bool) -> bool:
    return required is None or required == value


def parse_bound(text: str) -> float:
    number = text.strip("%<>")
    unit_size = UNIT_SIZES.get(number[-1], 1)
    return float(number.rstrip("km")) * unit_size


def fits_range(range_text: str | None, value: float) -> bool:
    if range_text is None:
        return True
    if range_text.startswith("<"):
        return value < parse_bound(range_text)
    if range_text.startswith(">"):
        return value > parse_bound(range_text)
    low, high = range_text.split("-")
    return parse_bound(low) <= value <= parse_bound(high)


def fits_delay(required: str | None, delay: str) -> bool:
    if required is None or required == delay:
        return True
    if required in NAMED_DELAYS or delay in NAMED_DELAYS:
        return False
    return fits_range(required, float(delay))


def total_by_month(
    payments: Iterable[Payment],
) -> dict[tuple[str, int], MonthTotals]:
    totals: dict[tuple[str, int], MonthTotals] = defaultdict(MonthTotals)
    for payment in payments:
        month_totals = totals[payment.merchant, payment.month]
        month_totals.volume += payment.amount
        month_totals.fraud_volume += payment.amount * payment.is_fraud
    return dict(totals)


def fits_merchant(
    rule: FeeRule, merchant: Merchant, totals: MonthTotals
) -> bool:
    return (
        fits_list(rule.account_types, merchant.account_type)
        and fits_list(rule.category_codes, merchant.category_code)
        and fits_delay(rule.capture_delay, merchant.capture_delay)
        and fits_range(rule.monthly_volume, totals.volume)
        and fits_range(rule.monthly_fraud_level, totals.fraud_percent)
    )


def fits_payment(rule: FeeRule, payment: Payment) -> bool:
    return (
        rule.card_scheme == payment.card_scheme
        and fits_list(rule.acis, payment.aci)
        and fits_flag(rule.is_credit, payment.is_credit)
        and fits_flag(rule.is_domestic, payment.is_domestic)
    )
