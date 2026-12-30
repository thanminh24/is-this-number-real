"""Read the DABstep files into typed records."""

import csv
import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path


@dataclass(frozen=True)
class Payment:
    """One card payment."""

    merchant: str
    card_scheme: str
    month: int
    day_of_year: int
    amount: float
    is_credit: bool
    is_domestic: bool
    is_fraud: bool
    aci: str


@dataclass(frozen=True)
class Merchant:
    """One merchant, with the details that decide its fees."""

    name: str
    account_type: str
    category_code: int
    capture_delay: str


@dataclass(frozen=True)
class FeeRule:
    """One fee rule. An empty tuple or None means the rule fits any value."""

    rule_id: int
    card_scheme: str
    account_types: tuple[str, ...]
    category_codes: tuple[int, ...]
    acis: tuple[str, ...]
    is_credit: bool | None
    is_domestic: bool | None
    capture_delay: str | None
    monthly_volume: str | None
    monthly_fraud_level: str | None
    fixed_amount: float
    rate: float


def month_of(year: int, day_of_year: int) -> int:
    """Find the month of a day counted from 1 January."""
    day = date(year, 1, 1) + timedelta(days=day_of_year - 1)
    return day.month


def to_payment(row: dict[str, str]) -> Payment:
    """Turn one line of the payments file into a payment."""
    day_of_year = int(row["day_of_year"])
    return Payment(
        merchant=row["merchant"],
        card_scheme=row["card_scheme"],
        month=month_of(int(row["year"]), day_of_year),
        day_of_year=day_of_year,
        amount=float(row["eur_amount"]),
        is_credit=row["is_credit"] == "True",
        is_domestic=row["issuing_country"] == row["acquirer_country"],
        is_fraud=row["has_fraudulent_dispute"] == "True",
        aci=row["aci"],
    )


def to_rule(entry: dict) -> FeeRule:
    """Turn one entry of the fees file into a rule."""
    domestic = entry["intracountry"]
    return FeeRule(
        rule_id=entry["ID"],
        card_scheme=entry["card_scheme"],
        account_types=tuple(entry["account_type"] or ()),
        category_codes=tuple(entry["merchant_category_code"] or ()),
        acis=tuple(entry["aci"] or ()),
        is_credit=entry["is_credit"],
        is_domestic=None if domestic is None else bool(domestic),
        capture_delay=entry["capture_delay"],
        monthly_volume=entry["monthly_volume"],
        monthly_fraud_level=entry["monthly_fraud_level"],
        fixed_amount=entry["fixed_amount"],
        rate=entry["rate"],
    )


def load_payments(folder: Path) -> list[Payment]:
    """Read all payments."""
    with (folder / "payments.csv").open(newline="") as file:
        return [to_payment(row) for row in csv.DictReader(file)]


def load_rules(folder: Path) -> list[FeeRule]:
    """Read all fee rules."""
    entries = json.loads((folder / "fees.json").read_text())
    return [to_rule(entry) for entry in entries]


def load_merchants(folder: Path) -> dict[str, Merchant]:
    """Read all merchants, by name."""
    entries = json.loads((folder / "merchant_data.json").read_text())
    merchants = [
        Merchant(
            name=entry["merchant"],
            account_type=entry["account_type"],
            category_code=entry["merchant_category_code"],
            capture_delay=entry["capture_delay"],
        )
        for entry in entries
    ]
    return {merchant.name: merchant for merchant in merchants}
