-- USD conversion for staging.fuel_dispenses and staging.partner_invoices

SET ROLE fleet_writer;

BEGIN;

-- ---------------------------------------------------------------------
-- 1. staging.fx_rates
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS staging.fx_rates;

CREATE TABLE staging.fx_rates AS
SELECT
    requested_date                                  AS rate_date,
    rate_date                                       AS observed_date,
    upper(btrim(quote_currency))                    AS currency,
    exchange_rate::numeric(20,10)                   AS local_per_usd,
    (rate_date <> requested_date)                   AS is_carried_forward,
    _source,
    _loaded_at
FROM raw.fx_rates
WHERE upper(btrim(base_currency)) = 'USD';

ALTER TABLE staging.fx_rates ADD PRIMARY KEY (rate_date, currency);
ALTER TABLE staging.fx_rates OWNER TO fleet_writer;

COMMENT ON TABLE staging.fx_rates IS
    'Daily FX rates, one row per calendar day and currency. local_per_usd is units of local currency per 1 USD. observed_date is when the rate was actually published; is_carried_forward marks days that reuse an earlier observation. Source: raw.fx_rates.';

-- ---------------------------------------------------------------------
-- 2. Fuel (rate for the swipe date)
-- ---------------------------------------------------------------------
ALTER TABLE staging.fuel_dispenses
    ADD COLUMN IF NOT EXISTS fx_local_per_usd numeric(20,10),
    ADD COLUMN IF NOT EXISTS unit_price_usd    numeric(10,4),
    ADD COLUMN IF NOT EXISTS fuel_cost_usd     numeric(14,2);

UPDATE staging.fuel_dispenses f
SET fx_local_per_usd = x.local_per_usd,
    unit_price_usd   = ROUND(f.unit_price_local / x.local_per_usd, 4),
    fuel_cost_usd    = ROUND(f.fuel_cost_local  / x.local_per_usd, 2)
FROM staging.fx_rates x
WHERE x.currency  = f.currency
  AND x.rate_date = f.swipe_date;

-- ---------------------------------------------------------------------
-- 3. Invoices (rate for the waybill's dispatch date)
-- ---------------------------------------------------------------------
ALTER TABLE staging.partner_invoices
    ADD COLUMN IF NOT EXISTS fx_rate_date            date,
    ADD COLUMN IF NOT EXISTS fx_local_per_usd        numeric(20,10),
    ADD COLUMN IF NOT EXISTS billed_amount_usd       numeric(14,2),
    ADD COLUMN IF NOT EXISTS detention_surcharge_usd numeric(14,2);

UPDATE staging.partner_invoices i
SET fx_rate_date            = s.dispatch_timestamp::date,
    fx_local_per_usd        = x.local_per_usd,
    billed_amount_usd       = ROUND(i.billed_amount_local       / x.local_per_usd, 2),
    detention_surcharge_usd = ROUND(i.detention_surcharge_local / x.local_per_usd, 2)
FROM staging.shipments s, staging.fx_rates x
WHERE s.waybill_id = i.waybill_id
  AND x.currency   = i.currency
  AND x.rate_date  = s.dispatch_timestamp::date;

COMMENT ON COLUMN staging.fuel_dispenses.fuel_cost_usd IS
    'fuel_cost_local divided by the local_per_usd rate for the swipe date (staging.fx_rates).';
COMMENT ON COLUMN staging.partner_invoices.billed_amount_usd IS
    'billed_amount_local divided by the local_per_usd rate for the waybill''s dispatch date (staging.fx_rates).';

COMMIT;

ANALYZE staging.fx_rates;
ANALYZE staging.fuel_dispenses;
ANALYZE staging.partner_invoices;

-- ---------------------------------------------------------------------
-- Validation checks
--   PASS / FAIL rows must all say PASS.
--   INFO rows are not pass/fail. They show how closely the converted
--   invoice amounts match the ledger's own USD freight (within 1%) for
--   shipments the ledger records in USD. 'All' means the FX rates are the
--   same ones the ledger was built with. A low share means the ledger and
--   the FX table use different rates, which is a decision for the team.
-- ---------------------------------------------------------------------
SELECT check_name, actual, expected,
       CASE WHEN check_name LIKE 'INFO:%' THEN 'INFO'
            WHEN actual = expected THEN 'PASS'
            ELSE 'FAIL' END AS status
FROM (
    SELECT 1 AS sort_key, 'fx_rates rows match raw (USD base)' AS check_name,
           (SELECT COUNT(*) FROM staging.fx_rates)::text AS actual,
           (SELECT COUNT(*) FROM raw.fx_rates)::text AS expected
    UNION ALL
    SELECT 2, 'fx_rates holds all five local currencies',
           (SELECT COUNT(DISTINCT currency) FROM staging.fx_rates
             WHERE currency IN ('EGP','GHS','KES','NGN','ZAR'))::text,
           '5'
    UNION ALL
    SELECT 3, 'one rate for every day and currency (no gaps)',
           (SELECT COUNT(*) FROM staging.fx_rates)::text,
           (SELECT COUNT(DISTINCT rate_date) * COUNT(DISTINCT currency) FROM staging.fx_rates)::text
    UNION ALL
    SELECT 4, 'no zero or negative rates',
           (SELECT COUNT(*) FROM staging.fx_rates WHERE local_per_usd IS NULL OR local_per_usd <= 0)::text,
           '0'
    UNION ALL
    SELECT 5, 'fuel rows without a USD amount',
           (SELECT COUNT(*) FROM staging.fuel_dispenses WHERE fuel_cost_usd IS NULL OR unit_price_usd IS NULL)::text,
           '0'
    UNION ALL
    SELECT 6, 'invoice rows without a USD amount',
           (SELECT COUNT(*) FROM staging.partner_invoices
             WHERE billed_amount_usd IS NULL OR detention_surcharge_usd IS NULL)::text,
           '0'
    UNION ALL
    SELECT 7, 'fuel and invoice row counts unchanged',
           (SELECT (SELECT COUNT(*) FROM staging.fuel_dispenses) + (SELECT COUNT(*) FROM staging.partner_invoices))::text,
           (SELECT (SELECT COUNT(*) FROM raw.fuel_card_dispense_logs) + (SELECT COUNT(*) FROM raw.third_party_partner_invoices))::text
    UNION ALL
    SELECT 8, 'INFO: all currencies, invoices matching ledger USD freight',
           (SELECT COUNT(*) FILTER (WHERE ABS(i.billed_amount_usd - s.freight_cost) <= 0.01 * s.freight_cost)::text
                   || ' of ' || COUNT(*)::text
              FROM staging.partner_invoices i
              JOIN staging.shipments s ON s.waybill_id = i.waybill_id
             WHERE s.currency = 'USD'),
           'all, if rates match the ledger'
    UNION ALL
    SELECT 9, 'INFO: ' || t.currency || ' invoices matching ledger USD freight',
           t.actual,
           'all, if rates match the ledger'
    FROM (
        SELECT i.currency,
               COUNT(*) FILTER (WHERE ABS(i.billed_amount_usd - s.freight_cost) <= 0.01 * s.freight_cost)::text
                   || ' of ' || COUNT(*)::text AS actual
        FROM staging.partner_invoices i
        JOIN staging.shipments s ON s.waybill_id = i.waybill_id
        WHERE s.currency = 'USD'
        GROUP BY i.currency
    ) t
) checks
ORDER BY sort_key, check_name;
