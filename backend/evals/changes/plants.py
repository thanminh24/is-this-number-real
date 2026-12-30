"""Change a case's copy of the data so that it holds one known cause.

Each plant is a list of SQL steps. {scope} becomes the question's filter.
The other values are passed as parameters.
"""

IN_WEEK = "ordered_on BETWEEN %(week)s AND %(last_day)s"

RECOUNT = """
UPDATE load_records l SET (rows_expected, rows_loaded) = (
    SELECT count(*), count(*) FROM sales s WHERE s.ordered_on = l.sales_day)
WHERE l.sales_day BETWEEN %(first_changed)s AND %(last_day)s
"""

REMOVE_STORE = f"""
DELETE FROM sales WHERE store_no = %(store_no)s AND {IN_WEEK}
"""

SCALE_AMOUNT = f"""
UPDATE sales SET amount = round(amount * %(factor)s::numeric, 2)
WHERE {{scope}} AND {IN_WEEK}
"""

CUT_DAY = """
DELETE FROM sales WHERE ordered_on = %(day)s AND ctid NOT IN (
    SELECT ctid FROM sales WHERE ordered_on = %(day)s
    ORDER BY md5(invoice_id || product_no)
    LIMIT (SELECT round(count(*) * %(kept)s) FROM sales
        WHERE ordered_on = %(day)s)::bigint)
"""

RECORD_LOADED = """
UPDATE load_records SET rows_loaded = (
    SELECT count(*) FROM sales WHERE ordered_on = %(day)s)
WHERE sales_day = %(day)s
"""

RECORD_LOADED_ALL_WEEK = """
UPDATE load_records l SET rows_loaded = (
    SELECT count(*) FROM sales s WHERE s.ordered_on = l.sales_day)
WHERE l.sales_day BETWEEN %(week)s AND %(last_day)s
"""

DROP_RECORD = "DELETE FROM load_records WHERE sales_day = %(day)s"

REPEAT_DAY = """
INSERT INTO sales SELECT * FROM sales WHERE ordered_on = %(day)s
"""

REMOVE_PRODUCT = f"""
DELETE FROM sales WHERE product_name = %(product)s AND {{scope}} AND {IN_WEEK}
"""

RAISE_EARLIER_WEEKS = """
UPDATE sales SET bottles = round(bottles * %(factor)s::numeric)::integer,
    amount = round(amount * round(bottles * %(factor)s::numeric) / bottles, 2)
WHERE {scope} AND bottles > 0
    AND ordered_on BETWEEN %(first_changed)s AND %(week)s::date - 1
"""

CLOSE_SOME_STORES = f"""
DELETE FROM sales WHERE {{scope}} AND {IN_WEEK}
    AND store_no = ANY(%(stores)s)
"""

REMOVE_DAYS = "DELETE FROM sales WHERE ordered_on = ANY(%(days)s::date[])"

MARK_NOT_LOADED = """
UPDATE load_records SET rows_loaded = 0, finished_at = NULL
WHERE sales_day = ANY(%(days)s::date[])
"""

REMOVE_COUNTY = f"""
DELETE FROM sales WHERE county = %(county)s AND {IN_WEEK}
"""

ADD_RETURNS_AS_SALES = """
INSERT INTO sales
SELECT 'RINV-9' || lpad((row_number() OVER (ORDER BY ordered_on DESC,
        invoice_id, product_no))::text, 5, '0'),
    %(day)s::date, store_no, store_name, city, county, category, supplier,
    product_no, product_name, -bottles, amount
FROM (
    SELECT *, sum(amount) OVER (ORDER BY ordered_on DESC, invoice_id,
        product_no) AS running
    FROM sales
    WHERE {scope} AND product_name = %(product)s AND bottles > 0
        AND ordered_on < %(week)s
) AS earlier
WHERE running <= %(returned)s
"""

SHIFT_MIX = f"""
UPDATE sales SET bottles = round(bottles * f.factor)::integer,
    amount = round(amount * round(bottles * f.factor) / bottles, 2)
FROM (VALUES (%(from_category)s, 0.6::numeric),
    (%(to_category)s, %(factor)s::numeric))
    AS f (name, factor)
WHERE category = f.name AND bottles > 0 AND {{scope}} AND {IN_WEEK}
"""

REMOVE_PREVIOUS_WEEK = """
DELETE FROM sales
WHERE ordered_on BETWEEN %(week)s::date - 7 AND %(week)s::date - 1
"""

REMOVE_PREVIOUS_RECORDS = """
DELETE FROM load_records
WHERE sales_day BETWEEN %(week)s::date - 7 AND %(week)s::date - 1
"""

HIDE_STORES = f"""
UPDATE sales SET store_no = NULL, store_name = NULL, city = NULL
WHERE {{scope}} AND {IN_WEEK}
"""

FORGET_EXPECTED = """
UPDATE load_records SET rows_expected = NULL WHERE sales_day = %(day)s
"""

SMALL_GAP = """
UPDATE load_records
SET rows_expected = rows_loaded + ceil(rows_loaded * %(gap)s)::integer
WHERE sales_day = %(gap_day)s
"""

PLANTS: dict[str, tuple[str, ...]] = {
    "nothing": (SMALL_GAP,),
    "store_stops": (REMOVE_STORE, RECOUNT, SMALL_GAP),
    "prices_rise": (SCALE_AMOUNT, SMALL_GAP),
    "wrong_unit": (SCALE_AMOUNT, SMALL_GAP),
    "day_cut": (CUT_DAY, RECORD_LOADED),
    "day_cut_no_record": (CUT_DAY, DROP_RECORD),
    "day_cut_no_expected": (CUT_DAY, RECORD_LOADED, FORGET_EXPECTED),
    "day_repeated": (REPEAT_DAY, RECOUNT),
    "product_out": (REMOVE_PRODUCT, RECOUNT, SMALL_GAP),
    "promotion_over": (RAISE_EARLIER_WEEKS, SMALL_GAP),
    "stores_closed": (CLOSE_SOME_STORES, RECOUNT, SMALL_GAP),
    "no_deliveries": (REMOVE_DAYS, RECOUNT, SMALL_GAP),
    "days_not_loaded": (REMOVE_DAYS, MARK_NOT_LOADED),
    "county_dropped": (REMOVE_COUNTY, RECORD_LOADED_ALL_WEEK),
    "returns_added": (ADD_RETURNS_AS_SALES, RECOUNT, SMALL_GAP),
    "mix_shift": (SHIFT_MIX, SMALL_GAP),
    "no_previous_week": (REMOVE_PREVIOUS_WEEK, REMOVE_PREVIOUS_RECORDS),
    "stores_hidden": (REMOVE_STORE, RECOUNT, HIDE_STORES, SMALL_GAP),
}
