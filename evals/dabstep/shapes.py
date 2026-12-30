"""List the payment question shapes, each with its text and its solver."""

import calendar
from collections.abc import Callable
from dataclasses import dataclass, replace

from evals.dabstep import costs, solver
from evals.dabstep.fees import fits_list
from evals.dabstep.solver import Dataset

NUMBER = "number"
WORD = "word"
LIST = "list"
MONEY_DECIMALS = 2
FEE_DECIMALS = 6
Solve = Callable[[Dataset, dict], object]


@dataclass(frozen=True)
class Shape:
    """One way to ask. inputs names the values that fill the text."""

    name: str
    family: str
    text: str
    inputs: tuple[str, ...]
    answer_type: str
    solve: Solve
    decimals: int = 0


def in_month(values: dict):
    return lambda payment: payment.month == values["month"]


def on_day(values: dict):
    return lambda payment: payment.day_of_year == values["day"]


def new_code(data: Dataset, values: dict):
    merchant = data.merchants[values["merchant"]]
    return replace(merchant, category_code=values["code"])


def new_type(data: Dataset, values: dict):
    merchant = data.merchants[values["merchant"]]
    return replace(merchant, account_type=values["type"])


def of_type(values: dict):
    return lambda rule: fits_list(rule.account_types, values["type"])


def of_code(values: dict):
    return lambda rule: fits_list(rule.category_codes, values["code"])


def pick_scheme(averages: dict[str, float], choose: Callable) -> str:
    return choose(sorted(averages), key=averages.get)


def charged_of_type(data: Dataset, values: dict, same: bool) -> set[str]:
    charged = costs.merchants_charged(data, values["rule"], lambda _: True)
    return {
        name
        for name in charged
        if (data.merchants[name].account_type == values["type"]) is same
    }


DEVELOPMENT = (
    Shape(
        "rules_day",
        "rule lookup",
        "Which fee IDs applied to {merchant} on day {day} of 2023?",
        ("merchant", "day"),
        LIST,
        lambda data, v: solver.rule_ids_for_day(data, v["merchant"], v["day"]),
    ),
    Shape(
        "rules_month",
        "rule lookup",
        "Which fee IDs applied to {merchant} in {month_name} 2023?",
        ("merchant", "month"),
        LIST,
        lambda data, v: solver.rule_ids_for_month(
            data, v["merchant"], v["month"]
        ),
    ),
    Shape(
        "rules_type",
        "rule lookup",
        "Which fee IDs fit account type {type} together with ACI {aci}?",
        ("type", "aci"),
        LIST,
        lambda data, v: solver.rule_ids_for_type(data, v["type"], v["aci"]),
    ),
    Shape(
        "average_credit",
        "average fee",
        "What is the average fee {scheme} charges for a credit payment of"
        " {amount} EUR?",
        ("scheme", "amount"),
        NUMBER,
        lambda data, v: solver.average_credit_fee(
            data, v["scheme"], v["amount"]
        ),
        FEE_DECIMALS,
    ),
    Shape(
        "average_type",
        "average fee",
        "What is the average fee {scheme} charges account type {type} for a"
        " payment of {amount} EUR?",
        ("scheme", "type", "amount"),
        NUMBER,
        lambda data, v: solver.average_type_fee(
            data, v["scheme"], v["type"], v["amount"]
        ),
        FEE_DECIMALS,
    ),
    Shape(
        "average_category",
        "average fee",
        "What is the average fee {scheme} charges account type {type} with"
        " merchant category code {code} for a payment of {amount} EUR?",
        ("scheme", "type", "code", "amount"),
        NUMBER,
        lambda data, v: solver.average_category_fee(
            data, v["scheme"], (v["type"], v["code"]), v["amount"]
        ),
        FEE_DECIMALS,
    ),
    Shape(
        "rate_month",
        "rate change",
        "How much more would {merchant} have paid in {month_name} 2023 if the"
        " rate of fee {rule} had been {rate}? Use a minus sign for less.",
        ("merchant", "month", "rule_used", "rate"),
        NUMBER,
        lambda data, v: solver.rate_change_delta(
            data, v["merchant"], v["month"], (v["rule"], v["rate"])
        ),
        FEE_DECIMALS,
    ),
    Shape(
        "rate_year",
        "rate change",
        "How much more would {merchant} have paid in all of 2023 if the rate"
        " of fee {rule} had been {rate}? Use a minus sign for less.",
        ("merchant", "month", "rule_used", "rate"),
        NUMBER,
        lambda data, v: sum(
            solver.rate_change_delta(
                data, v["merchant"], month, (v["rule"], v["rate"])
            )
            for month in range(1, 13)
        ),
        FEE_DECIMALS,
    ),
    Shape(
        "credit_share",
        "simple count",
        "What percentage of {merchant}'s payments in {month_name} 2023 were"
        " made with a credit card?",
        ("merchant", "month"),
        NUMBER,
        lambda data, v: costs.credit_percent(data, v["merchant"], v["month"]),
        MONEY_DECIMALS,
    ),
    Shape(
        "scheme_count",
        "simple count",
        "How many {scheme} payments did {merchant} have in 2023?",
        ("merchant", "scheme"),
        NUMBER,
        lambda data, v: costs.payment_count(data, v["merchant"], v["scheme"]),
    ),
)

LOCKED = (
    Shape(
        "fees_day",
        "total fees",
        "What are the total fees in EUR for {merchant} on day {day} of 2023?",
        ("merchant", "day"),
        NUMBER,
        lambda data, v: costs.total_fees(data, v["merchant"], on_day(v)),
        MONEY_DECIMALS,
    ),
    Shape(
        "fees_month",
        "total fees",
        "What are the total fees in EUR for {merchant} in {month_name} 2023?",
        ("merchant", "month"),
        NUMBER,
        lambda data, v: costs.total_fees(data, v["merchant"], in_month(v)),
        MONEY_DECIMALS,
    ),
    Shape(
        "fees_scheme",
        "total fees",
        "What are the total fees in EUR for {merchant}'s {scheme} payments in"
        " {month_name} 2023?",
        ("merchant", "month", "scheme"),
        NUMBER,
        lambda data, v: costs.total_fees(
            data,
            v["merchant"],
            lambda payment: (
                payment.month == v["month"]
                and payment.card_scheme == v["scheme"]
            ),
        ),
        MONEY_DECIMALS,
    ),
    Shape(
        "fees_fraud",
        "total fees",
        "What are the total fees in EUR for {merchant}'s payments with a"
        " fraudulent dispute in {month_name} 2023?",
        ("merchant", "month"),
        NUMBER,
        lambda data, v: costs.total_fees(
            data,
            v["merchant"],
            lambda payment: payment.month == v["month"] and payment.is_fraud,
        ),
        MONEY_DECIMALS,
    ),
    Shape(
        "cheapest",
        "scheme choice",
        "Which card scheme has the lowest average fee for a payment of"
        " {amount} EUR?",
        ("amount",),
        WORD,
        lambda data, v: pick_scheme(
            costs.scheme_averages(data, lambda _: True, v["amount"]), min
        ),
    ),
    Shape(
        "dearest_code",
        "scheme choice",
        "Which card scheme has the highest average fee for merchant category"
        " code {code} and a payment of {amount} EUR?",
        ("code", "amount"),
        WORD,
        lambda data, v: pick_scheme(
            costs.scheme_averages(data, of_code(v), v["amount"]), max
        ),
    ),
    Shape(
        "cheapest_type",
        "scheme choice",
        "Which card scheme has the lowest average fee for account type {type}"
        " and a payment of {amount} EUR?",
        ("type", "amount"),
        WORD,
        lambda data, v: pick_scheme(
            costs.scheme_averages(data, of_type(v), v["amount"]), min
        ),
    ),
    Shape(
        "dearest_type",
        "scheme choice",
        "Which card scheme has the highest average fee for account type {type}"
        " and a payment of {amount} EUR?",
        ("type", "amount"),
        WORD,
        lambda data, v: pick_scheme(
            costs.scheme_averages(data, of_type(v), v["amount"]), max
        ),
    ),
    Shape(
        "charged_year",
        "merchants under a rule",
        "Which merchants had at least one payment under fee {rule} in 2023?",
        ("any_rule",),
        LIST,
        lambda data, v: costs.merchants_charged(
            data, v["rule"], lambda _: True
        ),
    ),
    Shape(
        "charged_month",
        "merchants under a rule",
        "Which merchants had at least one payment under fee {rule} in"
        " {month_name} 2023?",
        ("any_rule", "month"),
        LIST,
        lambda data, v: costs.merchants_charged(data, v["rule"], in_month(v)),
    ),
    Shape(
        "charged_type",
        "merchants under a rule",
        "Which merchants of account type {type} had at least one payment under"
        " fee {rule} in 2023?",
        ("any_rule", "type"),
        LIST,
        lambda data, v: charged_of_type(data, v, True),
    ),
    Shape(
        "rule_narrowed",
        "merchants under a rule",
        "Suppose fee {rule} had been limited to account type {type} in 2023."
        " Which merchants that were charged under it would no longer be?",
        ("any_rule", "type"),
        LIST,
        lambda data, v: charged_of_type(data, v, False),
    ),
    Shape(
        "code_month",
        "changed merchant",
        "How much more would {merchant} have paid in fees in {month_name} 2023"
        " with merchant category code {code}? Use a minus sign for less.",
        ("merchant", "month", "code"),
        NUMBER,
        lambda data, v: costs.fee_change(data, new_code(data, v), in_month(v)),
        MONEY_DECIMALS,
    ),
    Shape(
        "code_year",
        "changed merchant",
        "How much more would {merchant} have paid in fees in all of 2023 with"
        " merchant category code {code}? Use a minus sign for less.",
        ("merchant", "code"),
        NUMBER,
        lambda data, v: costs.fee_change(
            data, new_code(data, v), lambda _: True
        ),
        MONEY_DECIMALS,
    ),
    Shape(
        "type_month",
        "changed merchant",
        "How much more would {merchant} have paid in fees in {month_name} 2023"
        " as account type {type}? Use a minus sign for less.",
        ("merchant", "month", "type"),
        NUMBER,
        lambda data, v: costs.fee_change(data, new_type(data, v), in_month(v)),
        MONEY_DECIMALS,
    ),
    Shape(
        "type_day",
        "changed merchant",
        "How much more would {merchant} have paid in fees on day {day} of 2023"
        " as account type {type}? Use a minus sign for less.",
        ("merchant", "day", "type"),
        NUMBER,
        lambda data, v: costs.fee_change(data, new_type(data, v), on_day(v)),
        MONEY_DECIMALS,
    ),
    Shape(
        "fraud_band",
        "monthly levels",
        "Which fraud level from the fee rules did {merchant} fall in for"
        " {month_name} 2023: <7.2%, 7.2%-7.7%, 7.7%-8.3% or >8.3%?",
        ("merchant", "month"),
        WORD,
        lambda data, v: costs.fraud_band(data, v["merchant"], v["month"]),
    ),
    Shape(
        "month_volume",
        "monthly levels",
        "What was the monthly volume of {merchant} in {month_name} 2023, in"
        " EUR?",
        ("merchant", "month"),
        NUMBER,
        lambda data, v: data.totals[v["merchant"], v["month"]].volume,
        MONEY_DECIMALS,
    ),
    Shape(
        "fraud_months",
        "monthly levels",
        "In how many months of 2023 was {merchant} in the fraud level >8.3%?",
        ("merchant",),
        NUMBER,
        lambda data, v: sum(
            costs.fraud_band(data, v["merchant"], month) == ">8.3%"
            for month in range(1, 13)
        ),
    ),
    Shape(
        "fraud_percent",
        "monthly levels",
        "What was the fraud level of {merchant} in {month_name} 2023, in"
        " percent?",
        ("merchant", "month"),
        NUMBER,
        lambda data, v: data.totals[v["merchant"], v["month"]].fraud_percent,
        MONEY_DECIMALS,
    ),
)

SETS = {"development": DEVELOPMENT, "locked": LOCKED}


def month_name(number: int) -> str:
    return calendar.month_name[number]
