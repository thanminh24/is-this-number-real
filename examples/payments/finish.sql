ALTER TABLE merchant_category_codes DROP COLUMN position;
ALTER TABLE acquirer_countries DROP COLUMN position;
CREATE INDEX payments_merchant ON payments (merchant, day_of_year);
ANALYZE payments, merchants, fees;

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'payments_reader') THEN
        CREATE ROLE payments_reader LOGIN PASSWORD 'local-only';
    END IF;
END
$$;

GRANT USAGE ON SCHEMA payments TO payments_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA payments TO payments_reader;
