DROP SCHEMA IF EXISTS payments CASCADE;
CREATE SCHEMA payments;
SET search_path = payments;

CREATE TABLE payments (
    psp_reference bigint, merchant text, card_scheme text, year integer,
    hour_of_day integer, minute_of_hour integer, day_of_year integer,
    is_credit boolean, eur_amount numeric(12, 2), ip_country text,
    issuing_country text, device_type text, ip_address text,
    email_address text, card_number text, shopper_interaction text,
    card_bin text, has_fraudulent_dispute boolean,
    is_refused_by_adyen boolean, aci text, acquirer_country text
);
CREATE TABLE merchants (
    merchant text, capture_delay text, acquirer text[],
    merchant_category_code integer, account_type text
);
CREATE TABLE fees (
    id integer, card_scheme text, account_type text[], capture_delay text,
    monthly_fraud_level text, monthly_volume text,
    merchant_category_code integer[], is_credit boolean, aci text[],
    fixed_amount numeric, rate numeric, intracountry numeric
);
CREATE TABLE merchant_category_codes (
    position integer, mcc integer, description text
);
CREATE TABLE acquirer_countries (
    position integer, acquirer text, country_code text
);
