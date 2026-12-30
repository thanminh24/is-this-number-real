"""Find the fee rules for every merchant and day again, in SQL.

This shares no code with the Python solver, so the two can check each other.
"""

from pathlib import Path

import duckdb

RULES_BY_DAY = """
WITH payments AS (
    SELECT merchant, card_scheme, day_of_year, eur_amount AS amount, aci,
        is_credit, has_fraudulent_dispute AS fraud,
        issuing_country = acquirer_country AS domestic,
        month(make_date(year::INT, 1, 1) + (day_of_year - 1)::INT) AS month
    FROM read_csv_auto(getvariable('payments_file'))
), totals AS (
    SELECT merchant, month, sum(amount) AS volume,
        100 * sum(CASE WHEN fraud THEN amount ELSE 0 END) / sum(amount)
            AS fraud
    FROM payments GROUP BY merchant, month
), merchants AS (
    SELECT merchant, account_type, merchant_category_code AS code,
        capture_delay AS delay, TRY_CAST(capture_delay AS INT) AS days
    FROM read_json_auto(getvariable('merchants_file'))
), rules AS (
    SELECT * FROM read_json(getvariable('rules_file'), columns = {
        ID: 'INT', card_scheme: 'VARCHAR', account_type: 'VARCHAR[]',
        capture_delay: 'VARCHAR', monthly_fraud_level: 'VARCHAR',
        monthly_volume: 'VARCHAR', merchant_category_code: 'INT[]',
        is_credit: 'BOOLEAN', aci: 'VARCHAR[]', intracountry: 'DOUBLE'})
), monthly_rules AS (
    SELECT t.merchant, t.month, r.*
    FROM totals t JOIN merchants m USING (merchant) JOIN rules r ON
        (coalesce(len(r.account_type), 0) = 0
            OR list_contains(r.account_type, m.account_type))
        AND (coalesce(len(r.merchant_category_code), 0) = 0
            OR list_contains(r.merchant_category_code, m.code))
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
)
SELECT p.merchant, p.day_of_year, list(DISTINCT r.ID)
FROM payments p JOIN monthly_rules r
    ON p.merchant = r.merchant AND p.month = r.month
    AND p.card_scheme = r.card_scheme
    AND (r.is_credit IS NULL OR r.is_credit = p.is_credit)
    AND (coalesce(len(r.aci), 0) = 0 OR list_contains(r.aci, p.aci))
    AND (r.intracountry IS NULL OR (r.intracountry = 1) = p.domestic)
GROUP BY ALL
"""


def rule_ids_by_day(folder: Path) -> dict[tuple[str, int], set[int]]:
    connection = duckdb.connect()
    files = {
        "payments_file": "payments.csv",
        "merchants_file": "merchant_data.json",
        "rules_file": "fees.json",
    }
    for variable, file_name in files.items():
        path = str(folder / file_name)
        connection.execute(f"SET VARIABLE {variable} = $path", {"path": path})
    rows = connection.execute(RULES_BY_DAY).fetchall()
    return {(merchant, day): set(ids) for merchant, day, ids in rows}
