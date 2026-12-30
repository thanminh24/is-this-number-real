DROP SCHEMA IF EXISTS iowa CASCADE;
CREATE SCHEMA iowa;
SET LOCAL search_path = iowa;

CREATE TEMP TABLE raw_sales (
    invoice_id text, ordered_on date, store_no text, store_name text,
    store_address text, store_city text, store_zip_code text,
    county_fips_code text, county_name text, category_code text,
    category_name text, vendor_number text, vendor_name text, item_no text,
    im_desc text, pack text, bottle_volume_ml text, state_bottle_cost text,
    state_bottle_retail text, sales_bottles integer, sales_dollars numeric,
    sales_liters numeric, sales_gallons numeric
) ON COMMIT DROP;
