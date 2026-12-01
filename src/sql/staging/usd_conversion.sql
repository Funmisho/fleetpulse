-- =====================================================================
-- USD conversion for staging.fuel_dispenses and staging.partner_invoices
-- Basis: the ledger's fixed exchange rates (constant currency).
--
-- Run these first (this script reads their tables):
--   staging.fuel_dispenses     staging.partner_invoices     staging.shipments
--
-- Where the rates come from
--   The ledger's USD freight was built with one fixed rate per currency.
--   Dividing an invoice's local amount by the ledger's USD freight for the
--   same waybill gives the same number on every invoice of a currency
--   (118,335 invoices). The rates below are those numbers, in local units
--   per 1 USD. The checks at the end re-derive them from the data on every
--   run, so a mistyped rate is caught.
--   Rates are joined on currency only. There is no date in the join and no
--   dependency on staging.fx_rates or raw.fx_rates (market rates).
--
-- What this script does
--   1. staging.fx_constant_rates (currency, local_per_usd): six rows
--   2. fuel     : fx_local_per_usd, unit_price_usd, fuel_cost_usd
--   3. invoices : fx_local_per_usd, billed_amount_usd, detention_surcharge_usd
--   4. customs  : no money columns, so nothing to convert
--
-- Safe to re-run. Re-running a staging script drops its USD columns, so
-- run this script again after any staging rebuild.
-- Run the whole script; the last result grid shows the validation checks.
-- =====================================================================

SET ROLE fleet_writer;

BEGIN;

-- ---------------------------------------------------------------------
-- 1. staging.fx_constant_rates
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS staging.fx_constant_rates;

CREATE TABLE staging.fx_constant_rates AS
SELECT
    v.currency::text                                AS currency,
    v.local_per_usd::numeric(20,10)                 AS local_per_usd
FROM (VALUES
    ('EGP',   49.5),
    ('GHS',   15.8),
    ('KES',  129.0),
    ('NGN', 1600.0),
    ('ZAR',   18.2),
    ('USD',    1.0)
) AS v(currency, local_per_usd);

ALTER TABLE staging.fx_constant_rates ADD PRIMARY KEY (currency);

COMMENT ON TABLE staging.fx_constant_rates IS
    'Fixed exchange rates, local currency units per 1 USD, one row per currency. Derived from the data: invoice local amount divided by the ledger USD freight for the same waybill is constant per currency. Used for constant-currency cost analysis; market rates are not used.';

-- ---------------------------------------------------------------------
-- 2. Fuel
-- ---------------------------------------------------------------------
ALTER TABLE staging.fuel_dispenses
    ADD COLUMN IF NOT EXISTS fx_local_per_usd numeric(20,10),
    ADD COLUMN IF NOT EXISTS unit_price_usd    numeric(10,4),
    ADD COLUMN IF NOT EXISTS fuel_cost_usd     numeric(14,2);

UPDATE staging.fuel_dispenses f
SET fx_local_per_usd = x.local_per_usd,
    unit_price_usd   = ROUND(f.unit_price_local / x.local_per_usd, 4),
    fuel_cost_usd    = ROUND(f.fuel_cost_local  / x.local_per_usd, 2)
FROM staging.fx_constant_rates x
WHERE x.currency = f.currency;

-- ---------------------------------------------------------------------
-- 3. Invoices
-- ---------------------------------------------------------------------
-- fx_rate_date came from the earlier date-based version; no date is used now
ALTER TABLE staging.partner_invoices DROP COLUMN IF EXISTS fx_rate_date;

ALTER TABLE staging.partner_invoices
    ADD COLUMN IF NOT EXISTS fx_local_per_usd        numeric(20,10),
    ADD COLUMN IF NOT EXISTS billed_amount_usd       numeric(14,2),
    ADD COLUMN IF NOT EXISTS detention_surcharge_usd numeric(14,2);

UPDATE staging.partner_invoices i
SET fx_local_per_usd        = x.local_per_usd,
    billed_amount_usd       = ROUND(i.billed_amount_local       / x.local_per_usd, 2),
    detention_surcharge_usd = ROUND(i.detention_surcharge_local / x.local_per_usd, 2)
FROM staging.fx_constant_rates x
WHERE x.currency = i.currency;

COMMENT ON COLUMN staging.fuel_dispenses.fuel_cost_usd IS
    'fuel_cost_local divided by the fixed local_per_usd rate in staging.fx_constant_rates (constant currency).';
COMMENT ON COLUMN staging.partner_invoices.billed_amount_usd IS
    'billed_amount_local divided by the fixed local_per_usd rate in staging.fx_constant_rates (constant currency).';

COMMIT;

ANALYZE staging.fx_constant_rates;
ANALYZE staging.fuel_dispenses;
ANALYZE staging.partner_invoices;

-- Back to your own login for the read-only checks below
RESET ROLE;

-- ---------------------------------------------------------------------
-- Validation checks: every row should say PASS
-- ---------------------------------------------------------------------
SELECT check_name, actual, expected,
       CASE WHEN actual = expected THEN 'PASS' ELSE 'FAIL' END AS status
FROM (
    SELECT 1 AS sort_key, 'six rows in staging.fx_constant_rates' AS check_name,
           (SELECT COUNT(*) FROM staging.fx_constant_rates)::text AS actual,
           '6' AS expected
    UNION ALL
    SELECT 2, 'fixed rates match the rates implied by the data',
           (SELECT COUNT(*)
              FROM (SELECT i.currency,
                           percentile_cont(0.5) WITHIN GROUP (ORDER BY i.billed_amount_local / s.freight_cost) AS implied
                      FROM staging.partner_invoices i
                      JOIN staging.shipments s ON s.waybill_id = i.waybill_id
                     WHERE s.currency = 'USD' AND i.currency <> 'USD'
                     GROUP BY i.currency) d
              JOIN staging.fx_constant_rates f ON f.currency = d.currency
             WHERE ABS(d.implied / f.local_per_usd - 1) < 0.0001)::text,
           '5'
    UNION ALL
    SELECT 3, 'fuel rows without a USD amount',
           (SELECT COUNT(*) FROM staging.fuel_dispenses
             WHERE fuel_cost_usd IS NULL OR unit_price_usd IS NULL OR fx_local_per_usd IS NULL)::text,
           '0'
    UNION ALL
    SELECT 4, 'invoice rows without a USD amount',
           (SELECT COUNT(*) FROM staging.partner_invoices
             WHERE billed_amount_usd IS NULL OR detention_surcharge_usd IS NULL OR fx_local_per_usd IS NULL)::text,
           '0'
    UNION ALL
    SELECT 5, 'fuel and invoice row counts unchanged',
           (SELECT (SELECT COUNT(*) FROM staging.fuel_dispenses) + (SELECT COUNT(*) FROM staging.partner_invoices))::text,
           (SELECT (SELECT COUNT(*) FROM raw.fuel_card_dispense_logs) + (SELECT COUNT(*) FROM raw.third_party_partner_invoices))::text
    UNION ALL
    SELECT 6, 'comparable invoices (ledger freight in USD)',
           (SELECT COUNT(*) FROM staging.partner_invoices i
              JOIN staging.shipments s ON s.waybill_id = i.waybill_id
             WHERE s.currency = 'USD')::text,
           '118335'
    UNION ALL
    SELECT 7, 'comparable invoices more than 1% from ledger USD freight',
           (SELECT COUNT(*) FROM staging.partner_invoices i
              JOIN staging.shipments s ON s.waybill_id = i.waybill_id
             WHERE s.currency = 'USD'
               AND ABS(i.billed_amount_usd - s.freight_cost) > 0.01 * s.freight_cost)::text,
           '0'
    UNION ALL
    SELECT 8, 'currencies with average fuel price outside 1.10 to 1.12 USD per litre',
           (SELECT COUNT(*) FROM (SELECT currency FROM staging.fuel_dispenses
                                   GROUP BY currency
                                  HAVING AVG(unit_price_usd) NOT BETWEEN 1.10 AND 1.12) x)::text,
           '0'
    UNION ALL
    SELECT 9, 'fuel rows with price per litre outside 0.80 to 1.50 USD',
           (SELECT COUNT(*) FROM staging.fuel_dispenses WHERE unit_price_usd NOT BETWEEN 0.80 AND 1.50)::text,
           '0'
) checks
ORDER BY sort_key;
