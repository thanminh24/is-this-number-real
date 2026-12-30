"""Answer every payment question again, in SQL.

This shares no code with the Python solver, so the two can check each other.
"""

from pathlib import Path

import duckdb

SETUP = """
CREATE TABLE payments AS
SELECT row_number() OVER () AS id, merchant, card_scheme, day_of_year AS day,
    eur_amount AS amount, aci, is_credit, has_fraudulent_dispute AS fraud,
    issuing_country = acquirer_country AS domestic,
    month(make_date(year::INT, 1, 1) + (day_of_year - 1)::INT) AS month
FROM read_csv_auto(getvariable('payments_file'));

CREATE TABLE merchants AS
SELECT merchant, account_type, merchant_category_code AS code,
    capture_delay AS delay, TRY_CAST(capture_delay AS INT) AS days
FROM read_json_auto(getvariable('merchants_file'));

CREATE TABLE rules AS
SELECT ID AS rule, * EXCLUDE (ID, account_type, aci, merchant_category_code),
    coalesce(account_type, []) AS types, coalesce(aci, []) AS acis,
    coalesce(merchant_category_code, []) AS codes
FROM read_json(getvariable('rules_file'), columns = {
    ID: 'INT', card_scheme: 'VARCHAR', account_type: 'VARCHAR[]',
    capture_delay: 'VARCHAR', monthly_fraud_level: 'VARCHAR',
    monthly_volume: 'VARCHAR', merchant_category_code: 'INT[]',
    is_credit: 'BOOLEAN', aci: 'VARCHAR[]', fixed_amount: 'DOUBLE',
    rate: 'DOUBLE', intracountry: 'DOUBLE'});

CREATE TABLE totals AS
SELECT merchant, month, sum(amount) AS volume,
    100 * sum(CASE WHEN fraud THEN amount ELSE 0 END) / sum(amount) AS fraud
FROM payments GROUP BY merchant, month;

CREATE TABLE levels AS
SELECT *, CASE WHEN fraud < 7.2 THEN '<7.2%' WHEN fraud <= 7.7
    THEN '7.2%-7.7%' WHEN fraud <= 8.3 THEN '7.7%-8.3%' ELSE '>8.3%' END
    AS level
FROM totals;

CREATE MACRO charges(person, new_type, new_code) AS TABLE
SELECT p.*, r.rule, r.rate, r.fixed_amount + r.rate * p.amount / 10000 AS fee
FROM payments p
JOIN totals t USING (merchant, month)
JOIN merchants m USING (merchant)
JOIN rules r ON r.card_scheme = p.card_scheme
    AND (r.is_credit IS NULL OR r.is_credit = p.is_credit)
    AND (len(r.acis) = 0 OR list_contains(r.acis, p.aci))
    AND (r.intracountry IS NULL OR (r.intracountry = 1) = p.domestic)
    AND (len(r.types) = 0
        OR list_contains(r.types, coalesce(new_type, m.account_type)))
    AND (len(r.codes) = 0
        OR list_contains(r.codes, coalesce(new_code, m.code)))
    AND coalesce(CASE r.capture_delay
        WHEN '<3' THEN coalesce(m.days < 3, false)
        WHEN '3-5' THEN coalesce(m.days BETWEEN 3 AND 5, false)
        WHEN '>5' THEN coalesce(m.days > 5, false)
        ELSE r.capture_delay = m.delay END, true)
    AND CASE r.monthly_volume
        WHEN '<100k' THEN t.volume < 100000
        WHEN '100k-1m' THEN t.volume BETWEEN 100000 AND 1000000
        WHEN '1m-5m' THEN t.volume BETWEEN 1000000 AND 5000000
        WHEN '>5m' THEN t.volume > 5000000 ELSE true END
    AND CASE r.monthly_fraud_level
        WHEN '<7.2%' THEN t.fraud < 7.2
        WHEN '7.2%-7.7%' THEN t.fraud BETWEEN 7.2 AND 7.7
        WHEN '7.7%-8.3%' THEN t.fraud BETWEEN 7.7 AND 8.3
        WHEN '>8.3%' THEN t.fraud > 8.3 ELSE true END
WHERE person IS NULL OR p.merchant = person;
"""

RULES_BY_DAY = """
SELECT merchant, day, list(DISTINCT rule) FROM charges(NULL, NULL, NULL)
GROUP BY ALL
"""

OF_MERCHANT = "charges($merchant, NULL, NULL)"
AVERAGE_FEE = "avg(fixed_amount + rate * $amount / 10000)"
FITS_TYPE = "(len(types) = 0 OR list_contains(types, $type))"
FITS_CODE = "(len(codes) = 0 OR list_contains(codes, $code))"
FEE_SUM = "SELECT coalesce(sum(fee), 0)"
CHARGED = "SELECT DISTINCT merchant FROM charges(NULL, NULL, NULL)"
WITH_TYPE = "JOIN merchants USING (merchant) WHERE rule = $rule"
RATE_CHANGE = "SELECT coalesce(sum(amount * ($rate - rate) / 10000), 0)"


def difference(changed: str, where: str) -> str:
    """Write the query for the extra fees after a change."""
    return (
        f"SELECT ({FEE_SUM} FROM {changed} WHERE {where})"
        f" - ({FEE_SUM} FROM {OF_MERCHANT} WHERE {where})"
    )


def best_scheme(where: str, order: str) -> str:
    """Write the query for the first scheme in order of average fee."""
    return (
        f"SELECT card_scheme FROM rules WHERE {where} GROUP BY 1"
        f" ORDER BY {AVERAGE_FEE} {order} LIMIT 1"
    )


NEW_TYPE = "charges($merchant, $type, NULL)"
NEW_CODE = "charges($merchant, NULL, $code)"
MONTH = "month = $month"
LEVELS = "FROM levels WHERE merchant = $merchant"
PAYMENTS = "FROM payments WHERE merchant = $merchant"

QUERIES = {
    "rules_day": f"SELECT DISTINCT rule FROM {OF_MERCHANT} WHERE day = $day",
    "rules_month": f"SELECT DISTINCT rule FROM {OF_MERCHANT} WHERE {MONTH}",
    "rules_type": f"SELECT rule FROM rules WHERE {FITS_TYPE}"
    " AND (len(acis) = 0 OR list_contains(acis, $aci))",
    "average_credit": f"SELECT {AVERAGE_FEE} FROM rules"
    " WHERE card_scheme = $scheme AND coalesce(is_credit, true)",
    "average_type": f"SELECT {AVERAGE_FEE} FROM rules"
    f" WHERE card_scheme = $scheme AND {FITS_TYPE}",
    "average_category": f"SELECT {AVERAGE_FEE} FROM rules"
    f" WHERE card_scheme = $scheme AND {FITS_TYPE}"
    f" AND {FITS_CODE}",
    "rate_month": f"{RATE_CHANGE} FROM {OF_MERCHANT}"
    f" WHERE rule = $rule AND {MONTH}",
    "rate_year": f"{RATE_CHANGE} FROM {OF_MERCHANT} WHERE rule = $rule",
    "credit_share": f"SELECT 100 * avg(is_credit::INT) {PAYMENTS} AND {MONTH}",
    "scheme_count": f"SELECT count(*) {PAYMENTS} AND card_scheme = $scheme",
    "fees_day": f"{FEE_SUM} FROM {OF_MERCHANT} WHERE day = $day",
    "fees_month": f"{FEE_SUM} FROM {OF_MERCHANT} WHERE {MONTH}",
    "fees_scheme": f"{FEE_SUM} FROM {OF_MERCHANT} WHERE {MONTH}"
    " AND card_scheme = $scheme",
    "fees_fraud": f"{FEE_SUM} FROM {OF_MERCHANT} WHERE {MONTH} AND fraud",
    "cheapest": best_scheme("true", "ASC"),
    "dearest_code": best_scheme(FITS_CODE, "DESC"),
    "cheapest_type": best_scheme(FITS_TYPE, "ASC"),
    "dearest_type": best_scheme(FITS_TYPE, "DESC"),
    "charged_year": f"{CHARGED} WHERE rule = $rule",
    "charged_month": f"{CHARGED} WHERE rule = $rule AND {MONTH}",
    "charged_type": f"{CHARGED} {WITH_TYPE} AND account_type = $type",
    "rule_narrowed": f"{CHARGED} {WITH_TYPE} AND account_type <> $type",
    "code_month": difference(NEW_CODE, MONTH),
    "code_year": difference(NEW_CODE, "true"),
    "type_month": difference(NEW_TYPE, MONTH),
    "type_day": difference(NEW_TYPE, "day = $day"),
    "fraud_band": f"SELECT level {LEVELS} AND {MONTH}",
    "month_volume": f"SELECT volume {LEVELS} AND {MONTH}",
    "fraud_months": f"SELECT count(*) {LEVELS} AND level = '>8.3%'",
    "fraud_percent": f"SELECT fraud {LEVELS} AND {MONTH}",
}


def connect(folder: Path) -> duckdb.DuckDBPyConnection:
    """Load the files into a database in memory."""
    connection = duckdb.connect()
    files = {
        "payments_file": "payments.csv",
        "merchants_file": "merchant_data.json",
        "rules_file": "fees.json",
    }
    for variable, file_name in files.items():
        path = str(folder / file_name)
        connection.execute(f"SET VARIABLE {variable} = $path", {"path": path})
    connection.execute(SETUP)
    return connection


def rule_ids_by_day(
    connection: duckdb.DuckDBPyConnection,
) -> dict[tuple[str, int], set[int]]:
    """Find the rules each merchant paid under, day by day."""
    rows = connection.execute(RULES_BY_DAY).fetchall()
    return {(merchant, day): set(ids) for merchant, day, ids in rows}


def answer_in_sql(
    connection: duckdb.DuckDBPyConnection, shape: str, values: dict
) -> list:
    """Return the first column of the result: one value, or a list."""
    query = QUERIES[shape]
    used = {name: values[name] for name in values if f"${name}" in query}
    return [row[0] for row in connection.execute(query, used).fetchall()]
