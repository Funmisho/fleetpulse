-- =====================================================================
-- staging.fuel_dispenses
-- Source : raw.fuel_card_dispense_logs  (all TEXT, loaded as-is)
-- Grain  : one row per fuel card transaction (tx_ref)
--
-- What this script does
--   * casts text to proper types (timestamp, numeric)
--   * renames truck_reg -> vehicle_id and currency_code -> currency so
--     joins use the same column names as staging.shipments
--   * derives swipe_date and fuel_cost_local (liters x unit price)
--   * keeps station_hub exactly as recorded: the 7 hubs match the
--     waybill ledger's 7 hubs ("Lagos" and "Lagos Mainland" are
--     different hubs, not spelling variants)
--   * carries _source and _loaded_at through for lineage
--
-- USD conversion is NOT done here. It is blocked on the FX rates
-- (issue #16) and will add unit_price_usd / fuel_cost_usd later.
--
-- Safe to re-run: dropped and rebuilt inside one transaction.
-- Run the whole script; the last result grid shows the validation checks.
-- =====================================================================

SET ROLE fleet_writer;

BEGIN;

DROP TABLE IF EXISTS staging.fuel_dispenses;

CREATE TABLE staging.fuel_dispenses AS
WITH typed AS (
    SELECT
        NULLIF(btrim(tx_ref), '')                           AS tx_ref,
        NULLIF(btrim(truck_reg), '')                        AS vehicle_id,
        NULLIF(btrim(swipe_timestamp), '')::timestamp       AS swipe_timestamp,
        NULLIF(btrim(liters_dispensed), '')::numeric(6,1)   AS liters_dispensed,
        NULLIF(btrim(unit_price_local), '')::numeric(10,2)  AS unit_price_local,
        upper(btrim(currency_code))                         AS currency,
        NULLIF(btrim(station_hub), '')                      AS station_hub,
        _source,
        _loaded_at
    FROM raw.fuel_card_dispense_logs
)
SELECT
    tx_ref,
    vehicle_id,
    swipe_timestamp,
    swipe_timestamp::date                                   AS swipe_date,
    liters_dispensed,
    unit_price_local,
    ROUND(liters_dispensed * unit_price_local, 2)::numeric(14,2) AS fuel_cost_local,
    currency,
    station_hub,
    _source,
    _loaded_at
FROM typed;

ALTER TABLE staging.fuel_dispenses ADD PRIMARY KEY (tx_ref);
CREATE INDEX idx_staging_fuel_vehicle ON staging.fuel_dispenses (vehicle_id);
CREATE INDEX idx_staging_fuel_date    ON staging.fuel_dispenses (swipe_date);

COMMENT ON TABLE staging.fuel_dispenses IS
    'Cleaned fuel card transactions. One row per tx_ref. Source: raw.fuel_card_dispense_logs. Amounts are in the local currency shown in currency (USD columns pending FX rates, issue #16).';

COMMIT;

ANALYZE staging.fuel_dispenses;

-- Back to your own login for the read-only checks below
RESET ROLE;

-- ---------------------------------------------------------------------
-- Validation checks: every row should say PASS
-- ---------------------------------------------------------------------
SELECT check_name, actual, expected,
       CASE WHEN actual = expected THEN 'PASS' ELSE 'FAIL' END AS status
FROM (
    SELECT 'row count matches raw' AS check_name,
           (SELECT COUNT(*) FROM staging.fuel_dispenses)::text AS actual,
           (SELECT COUNT(*) FROM raw.fuel_card_dispense_logs)::text AS expected
    UNION ALL
    SELECT 'tx_ref is unique',
           (SELECT COUNT(DISTINCT tx_ref) FROM staging.fuel_dispenses)::text,
           (SELECT COUNT(*) FROM staging.fuel_dispenses)::text
    UNION ALL
    SELECT 'no NULLs in typed columns',
           (SELECT COUNT(*) FROM staging.fuel_dispenses
             WHERE swipe_timestamp IS NULL OR liters_dispensed IS NULL
                OR unit_price_local IS NULL OR vehicle_id IS NULL OR currency IS NULL)::text,
           '0'
    UNION ALL
    SELECT 'liters total unchanged by casting',
           (SELECT SUM(liters_dispensed) FROM staging.fuel_dispenses)::text,
           (SELECT SUM(liters_dispensed::numeric) FROM raw.fuel_card_dispense_logs)::text
    UNION ALL
    SELECT 'unit price total unchanged by casting',
           (SELECT SUM(unit_price_local) FROM staging.fuel_dispenses)::text,
           (SELECT SUM(unit_price_local::numeric) FROM raw.fuel_card_dispense_logs)::text
    UNION ALL
    SELECT 'fuel cost equals liters x price in raw',
           (SELECT SUM(fuel_cost_local) FROM staging.fuel_dispenses)::text,
           (SELECT SUM(ROUND(liters_dispensed::numeric * unit_price_local::numeric, 2))
              FROM raw.fuel_card_dispense_logs)::text
    UNION ALL
    SELECT 'five currencies',
           (SELECT COUNT(DISTINCT currency) FROM staging.fuel_dispenses)::text,
           '5'
    UNION ALL
    SELECT 'seven station hubs',
           (SELECT COUNT(DISTINCT station_hub) FROM staging.fuel_dispenses)::text,
           '7'
    UNION ALL
    SELECT 'hubs paid in more than one currency',
           (SELECT COUNT(*) FROM (SELECT station_hub FROM staging.fuel_dispenses
                                  GROUP BY station_hub HAVING COUNT(DISTINCT currency) > 1) x)::text,
           '0'
    UNION ALL
    SELECT 'vehicle_ids missing from waybill ledger',
           (SELECT COUNT(*) FROM staging.fuel_dispenses f
             WHERE NOT EXISTS (SELECT 1 FROM raw.shipment_waybill_ledger w
                               WHERE w.vehicle_id = f.vehicle_id))::text,
           '0'
) checks;
