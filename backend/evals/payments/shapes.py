"""List the payment question shapes, each with its text and its solver."""

import calendar
import re
from collections.abc import Callable
from dataclasses import dataclass, replace

from evals.payments import solver
from evals.payments.fees import average_fee, fits_list
from evals.payments.solver import Dataset, every

NUMBER, WORD, LIST = "number", "word", "list"
COUNT, MONEY, FEE = (NUMBER, 0), (NUMBER, 2), (NUMBER, 6)
NAME, NAMES = (WORD, 0), (LIST, 0)
MONTHS = range(1, 13)
Solve = Callable[[Dataset, dict], object]


@dataclass(frozen=True)
class Shape:
    """One way to ask. The names in the text are the values it needs."""

    name: str
    answer: tuple[str, int]
    text: str
    solve: Solve
    needs_used_rule: bool = False

    @property
    def inputs(self) -> set[str]:
        """The names of the values that must be drawn for the text."""
        names = set(re.findall(r"{(\w+)}", self.text))
        if "month_name" in names or self.needs_used_rule:
            names = names - {"month_name"} | {"month"}
        return names


def during(values: dict) -> solver.Wanted:
    """Keep the payments of the month or day in the question."""
    if "day" in values:
        return lambda payment: payment.day_of_year == values["day"]
    return lambda payment: payment.month == values["month"]


def fitting(values: dict) -> solver.Fits:
    """Keep the rules that fit every value in the question."""

    def fits(rule: solver.FeeRule) -> bool:
        allowed = {
            "scheme": (rule.card_scheme,),
            "type": rule.account_types,
            "code": rule.category_codes,
            "aci": rule.acis,
        }
        return all(
            fits_list(allowed[name], values[name])
            for name in allowed.keys() & values.keys()
        )

    return fits


def fees(data: Dataset, values: dict) -> float:
    """Add up the fees of a merchant in the time asked about."""
    return solver.total_fees(data, values["merchant"], during(values))


def fees_where(keep: Callable[[solver.Payment, dict], bool]) -> Solve:
    """Build a solver that adds up the fees of some payments only."""

    def solve(data: Dataset, values: dict) -> float:
        in_time = during(values)
        return solver.total_fees(
            data,
            values["merchant"],
            lambda payment: in_time(payment) and keep(payment, values),
        )

    return solve


def average(data: Dataset, values: dict) -> float:
    """Average the fee over every rule that fits the question."""
    rules = solver.rules_that_fit(data, fitting(values))
    return average_fee(rules, values["amount"])


def average_credit(data: Dataset, values: dict) -> float:
    """Average the fee over the rules that allow credit cards."""
    rules = solver.rules_that_fit(data, fitting(values))
    credit = [rule for rule in rules if rule.is_credit is not False]
    return average_fee(credit, values["amount"])


def scheme_with(choose: Callable) -> Solve:
    """Build a solver that picks a card scheme by its average fee."""

    def solve(data: Dataset, values: dict) -> str:
        fits, amount = fitting(values), values["amount"]
        averages = solver.scheme_averages(data, fits, amount)
        return choose(sorted(averages), key=averages.get)

    return solve


def rules_used(data: Dataset, values: dict) -> set[int]:
    """Find the rules that applied to a merchant's payments."""
    return solver.rule_ids(data, values["merchant"], during(values))


def rules_fitting(data: Dataset, values: dict) -> set[int]:
    """Find the rules that fit the values in the question."""
    rules = solver.rules_that_fit(data, fitting(values))
    return {rule.rule_id for rule in rules}


def new_rate(wanted: Callable[[dict], solver.Wanted]) -> Solve:
    """Build a solver for the extra cost of a new rate."""
    return lambda data, v: solver.rate_change(
        data, v["merchant"], (v["rule"], v["rate"]), wanted(v)
    )


def new_details(wanted: Callable[[dict], solver.Wanted]) -> Solve:
    """Give the merchant the type or category code in the question."""

    def solve(data: Dataset, values: dict) -> float:
        merchant = data.merchants[values["merchant"]]
        changed = replace(
            merchant,
            account_type=values.get("type", merchant.account_type),
            category_code=values.get("code", merchant.category_code),
        )
        return solver.fee_change(data, changed, wanted(values))

    return solve


def whole_year(values: dict) -> solver.Wanted:
    """Keep every payment, because all of them are from 2023."""
    return every


def charged(data: Dataset, values: dict) -> set[str]:
    """Find the merchants that paid under the rule in the question."""
    wanted = during(values) if "month" in values else every
    return solver.merchants_charged(data, values["rule"], wanted)


def charged_of_type(data: Dataset, values: dict) -> set[str]:
    """Keep only the charged merchants of one account type."""
    return {
        name
        for name in charged(data, values)
        if data.merchants[name].account_type == values["type"]
    }


def month_total(name: str) -> Solve:
    """Build a solver that reads one monthly total."""
    return lambda data, v: getattr(data.totals[v["merchant"], v["month"]], name)


DEVELOPMENT = {
    "rule lookup": (
        Shape(
            "rules_day",
            NAMES,
            "Which fee IDs applied to {merchant} on day {day} of 2023?",
            rules_used,
        ),
        Shape(
            "rules_month",
            NAMES,
            "Which fee IDs applied to {merchant} in {month_name} 2023?",
            rules_used,
        ),
        Shape(
            "rules_type",
            NAMES,
            "Which fee IDs fit account type {type} together with ACI {aci}?",
            rules_fitting,
        ),
    ),
    "average fee": (
        Shape(
            "average_credit",
            FEE,
            "What is the average fee {scheme} charges for a credit payment of"
            " {amount} EUR?",
            average_credit,
        ),
        Shape(
            "average_type",
            FEE,
            "What is the average fee {scheme} charges account type {type} for"
            " a payment of {amount} EUR?",
            average,
        ),
        Shape(
            "average_category",
            FEE,
            "What is the average fee {scheme} charges account type {type} with"
            " merchant category code {code} for a payment of {amount} EUR?",
            average,
        ),
    ),
    "rate change": (
        Shape(
            "rate_month",
            FEE,
            "How much more would {merchant} have paid in {month_name} 2023 if"
            " the rate of fee {rule} had been {rate}? Use a minus sign for"
            " less.",
            new_rate(during),
            needs_used_rule=True,
        ),
        Shape(
            "rate_year",
            FEE,
            "How much more would {merchant} have paid in all of 2023 if the"
            " rate of fee {rule} had been {rate}? Use a minus sign for less.",
            new_rate(whole_year),
            needs_used_rule=True,
        ),
    ),
    "simple count": (
        Shape(
            "credit_share",
            MONEY,
            "What percentage of {merchant}'s payments in {month_name} 2023"
            " were made with a credit card?",
            lambda data, v: solver.credit_percent(
                data, v["merchant"], v["month"]
            ),
        ),
        Shape(
            "scheme_count",
            COUNT,
            "How many {scheme} payments did {merchant} have in 2023?",
            lambda data, v: solver.payment_count(
                data, v["merchant"], v["scheme"]
            ),
        ),
    ),
}

LOCKED = {
    "total fees": (
        Shape(
            "fees_day",
            MONEY,
            "What are the total fees in EUR for {merchant} on day {day} of"
            " 2023?",
            fees,
        ),
        Shape(
            "fees_month",
            MONEY,
            "What are the total fees in EUR for {merchant} in {month_name}"
            " 2023?",
            fees,
        ),
        Shape(
            "fees_scheme",
            MONEY,
            "What are the total fees in EUR for {merchant}'s {scheme} payments"
            " in {month_name} 2023?",
            fees_where(lambda payment, v: payment.card_scheme == v["scheme"]),
        ),
        Shape(
            "fees_fraud",
            MONEY,
            "What are the total fees in EUR for {merchant}'s payments with a"
            " fraudulent dispute in {month_name} 2023?",
            fees_where(lambda payment, v: payment.is_fraud),
        ),
    ),
    "scheme choice": (
        Shape(
            "cheapest",
            NAME,
            "Which card scheme has the lowest average fee for a payment of"
            " {amount} EUR?",
            scheme_with(min),
        ),
        Shape(
            "dearest_code",
            NAME,
            "Which card scheme has the highest average fee for merchant"
            " category code {code} and a payment of {amount} EUR?",
            scheme_with(max),
        ),
        Shape(
            "cheapest_type",
            NAME,
            "Which card scheme has the lowest average fee for account type"
            " {type} and a payment of {amount} EUR?",
            scheme_with(min),
        ),
        Shape(
            "dearest_type",
            NAME,
            "Which card scheme has the highest average fee for account type"
            " {type} and a payment of {amount} EUR?",
            scheme_with(max),
        ),
    ),
    "merchants under a rule": (
        Shape(
            "charged_year",
            NAMES,
            "Which merchants had at least one payment under fee {rule} in"
            " 2023?",
            charged,
        ),
        Shape(
            "charged_month",
            NAMES,
            "Which merchants had at least one payment under fee {rule} in"
            " {month_name} 2023?",
            charged,
        ),
        Shape(
            "charged_type",
            NAMES,
            "Which merchants of account type {type} had at least one payment"
            " under fee {rule} in 2023?",
            charged_of_type,
        ),
        Shape(
            "rule_narrowed",
            NAMES,
            "Suppose fee {rule} had been limited to account type {type} in"
            " 2023. Which merchants that were charged under it would no longer"
            " be?",
            lambda data, v: charged(data, v) - charged_of_type(data, v),
        ),
    ),
    "changed merchant": (
        Shape(
            "code_month",
            MONEY,
            "How much more would {merchant} have paid in fees in {month_name}"
            " 2023 with merchant category code {code}? Use a minus sign for"
            " less.",
            new_details(during),
        ),
        Shape(
            "code_year",
            MONEY,
            "How much more would {merchant} have paid in fees in all of 2023"
            " with merchant category code {code}? Use a minus sign for less.",
            new_details(whole_year),
        ),
        Shape(
            "type_month",
            MONEY,
            "How much more would {merchant} have paid in fees in {month_name}"
            " 2023 as account type {type}? Use a minus sign for less.",
            new_details(during),
        ),
        Shape(
            "type_day",
            MONEY,
            "How much more would {merchant} have paid in fees on day {day} of"
            " 2023 as account type {type}? Use a minus sign for less.",
            new_details(during),
        ),
    ),
    "monthly levels": (
        Shape(
            "fraud_band",
            NAME,
            "Which fraud level from the fee rules did {merchant} fall in for"
            " {month_name} 2023: <7.2%, 7.2%-7.7%, 7.7%-8.3% or >8.3%?",
            lambda data, v: solver.fraud_band(data, v["merchant"], v["month"]),
        ),
        Shape(
            "month_volume",
            MONEY,
            "What was the monthly volume of {merchant} in {month_name} 2023,"
            " in EUR?",
            month_total("volume"),
        ),
        Shape(
            "fraud_months",
            COUNT,
            "In how many months of 2023 was {merchant} in the fraud level"
            " >8.3%?",
            lambda data, v: sum(
                solver.fraud_band(data, v["merchant"], month) == ">8.3%"
                for month in MONTHS
            ),
        ),
        Shape(
            "fraud_percent",
            MONEY,
            "What was the fraud level of {merchant} in {month_name} 2023, in"
            " percent?",
            month_total("fraud_percent"),
        ),
    ),
}

SETS = {"development": DEVELOPMENT, "locked": LOCKED}


def shapes_in(name: str) -> list[Shape]:
    """List every shape in one set."""
    return [shape for shapes in SETS[name].values() for shape in shapes]


def month_name(number: int) -> str:
    """Return the English name of a month."""
    return calendar.month_name[number]
