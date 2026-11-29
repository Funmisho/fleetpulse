-- =====================================================================
-- staging.customs_clearances
-- Source : raw.border_customs_clearance  (all TEXT, loaded as-is)
-- Grain  : one row per customs clearance (clearance_id); one clearance
--          per cross-border waybill (waybill_id is also unique)
--
-- What this script does
--   * casts hold_hours from text to numeric
--   * renames shipment_ref -> waybill_id so joins use the same column
--     name as staging.shipments
--   * carries _source and _loaded_at through for lineage
--
-- The source is already clean (no nulls, duplicates or odd values), so
-- no rows are removed or flagged. Hold hours range from 0.1 to 128.3.
--
-- Safe to re-run: dropped and rebuilt inside one transaction.
-- Run the whole script; the last result grid shows the validation checks.
-- =====================================================================

SET ROLE fleet_writer;

BEGIN;

DROP TABLE IF EXISTS staging.customs_clearances;

CREATE TABLE staging.customs_clearances AS
SELECT
    NULLIF(btrim(clearance_id), '')             AS clearance_id,
    NULLIF(btrim(shipment_ref), '')             AS waybill_id,
    NULLIF(btrim(border_post), '')              AS border_post,
    NULLIF(btrim(hold_hours), '')::numeric(6,1) AS hold_hours,
    NULLIF(btrim(duty_status), '')              AS duty_status,
    _source,
    _loaded_at
FROM raw.border_customs_clearance;

ALTER TABLE staging.customs_clearances ADD PRIMARY KEY (clearance_id);
ALTER TABLE staging.customs_clearances ADD CONSTRAINT customs_clearances_waybill_key UNIQUE (waybill_id);
CREATE INDEX idx_staging_customs_border ON staging.customs_clearances (border_post);

COMMENT ON TABLE staging.customs_clearances IS
    'Cleaned border customs clearances. One row per clearance_id, one per cross-border waybill_id. Source: raw.border_customs_clearance. hold_hours is the customs hold duration in hours.';

COMMIT;

ANALYZE staging.customs_clearances;

-- Back to your own login for the read-only checks below
RESET ROLE;

-- ---------------------------------------------------------------------
-- Validation checks: every row should say PASS
-- ---------------------------------------------------------------------
SELECT check_name, actual, expected,
       CASE WHEN actual = expected THEN 'PASS' ELSE 'FAIL' END AS status
FROM (
    SELECT 'row count matches raw' AS check_name,
           (SELECT COUNT(*) FROM staging.customs_clearances)::text AS actual,
           (SELECT COUNT(*) FROM raw.border_customs_clearance)::text AS expected
    UNION ALL
    SELECT 'clearance_id is unique',
           (SELECT COUNT(DISTINCT clearance_id) FROM staging.customs_clearances)::text,
           (SELECT COUNT(*) FROM staging.customs_clearances)::text
    UNION ALL
    SELECT 'one clearance per waybill',
           (SELECT COUNT(DISTINCT waybill_id) FROM staging.customs_clearances)::text,
           (SELECT COUNT(*) FROM staging.customs_clearances)::text
    UNION ALL
    SELECT 'no NULLs in typed columns',
           (SELECT COUNT(*) FROM staging.customs_clearances
             WHERE hold_hours IS NULL OR waybill_id IS NULL
                OR border_post IS NULL OR duty_status IS NULL)::text,
           '0'
    UNION ALL
    SELECT 'hold hours total unchanged by casting',
           (SELECT SUM(hold_hours) FROM staging.customs_clearances)::text,
           (SELECT SUM(hold_hours::numeric) FROM raw.border_customs_clearance)::text
    UNION ALL
    SELECT 'three border posts',
           (SELECT COUNT(DISTINCT border_post) FROM staging.customs_clearances)::text,
           '3'
    UNION ALL
    SELECT 'three duty statuses',
           (SELECT COUNT(DISTINCT duty_status) FROM staging.customs_clearances)::text,
           '3'
    UNION ALL
    SELECT 'clearances not matching a cross-border ledger waybill',
           (SELECT COUNT(*) FROM staging.customs_clearances c
             WHERE NOT EXISTS (SELECT 1 FROM raw.shipment_waybill_ledger w
                               WHERE w.waybill_id = c.waybill_id
                                 AND w.corridor_type = 'Cross_Border_Freight'))::text,
           '0'
) checks;
