CREATE TABLE sales AS
SELECT invoice_id, ordered_on, store_no,
    'Store ' || store_no || ', ' || initcap(store_city) AS store_name,
    initcap(store_city) AS city, county_name AS county, category_name AS category,
    'Supplier ' || vendor_number AS supplier, item_no AS product_no, im_desc AS product_name,
    sales_bottles AS bottles, sales_dollars::numeric(12, 2) AS amount
FROM raw_sales
ORDER BY ordered_on;

CREATE INDEX sales_day ON sales (ordered_on);

CREATE TABLE load_records AS
SELECT ordered_on AS sales_day,
    ordered_on + 1 + time '03:00' AS finished_at,
    count(*)::integer AS rows_expected,
    count(*)::integer AS rows_loaded
FROM sales
GROUP BY ordered_on;

ANALYZE sales;
ANALYZE load_records;

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'analyst') THEN
        CREATE ROLE analyst LOGIN PASSWORD 'local-only';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'checker') THEN
        CREATE ROLE checker LOGIN PASSWORD 'local-only';
    END IF;
END
$$;

GRANT USAGE ON SCHEMA iowa TO analyst, checker;
GRANT SELECT ON sales TO analyst, checker;
GRANT SELECT ON load_records TO checker;
