-- staging.partner_invoices

SET ROLE fleet_writer;

BEGIN;

DROP TABLE IF EXISTS staging.partner_invoices;

CREATE TABLE staging.partner_invoices AS
WITH typed AS (
    SELECT
        NULLIF(btrim(invoice_ref), '')                              AS invoice_ref,
        NULLIF(btrim(waybill_ref), '')                              AS waybill_id,
        NULLIF(btrim(partner_name), '')                             AS partner_name,
        NULLIF(btrim(billed_amount_local), '')::numeric(14,2)       AS billed_amount_local,
        NULLIF(btrim(detention_surcharge), '')::numeric(14,2)       AS detention_surcharge_local,
        upper(btrim(curr))                                          AS currency,
        NULLIF(btrim(invoice_status), '')                           AS invoice_status,
        _source,
        _loaded_at
    FROM raw.third_party_partner_invoices
)
SELECT
    invoice_ref,
    waybill_id,
    partner_name,
    billed_amount_local,
    detention_surcharge_local,
    currency,
    invoice_status,
    (detention_surcharge_local > billed_amount_local)               AS flag_detention_exceeds_billed,
    _source,
    _loaded_at
FROM typed;

-- Hand the table to the team role so any teammate in fleet_writer can rebuild it
ALTER TABLE staging.partner_invoices OWNER TO fleet_writer;

ALTER TABLE staging.partner_invoices ADD PRIMARY KEY (invoice_ref);
ALTER TABLE staging.partner_invoices ADD CONSTRAINT partner_invoices_waybill_key UNIQUE (waybill_id);
CREATE INDEX idx_staging_invoices_partner ON staging.partner_invoices (partner_name);

COMMENT ON TABLE staging.partner_invoices IS
    'Cleaned third-party partner invoices. One row per invoice_ref, one per waybill_id. Source: raw.third_party_partner_invoices. Amounts are in the local currency shown in currency (USD columns pending FX rates, issue #16).';

COMMIT;

ANALYZE staging.partner_invoices;

-- ---------------------------------------------------------------------
-- Validation checks: every row should say PASS
-- ---------------------------------------------------------------------
SELECT check_name, actual, expected,
       CASE WHEN actual = expected THEN 'PASS' ELSE 'FAIL' END AS status
FROM (
    SELECT 'row count matches raw' AS check_name,
           (SELECT COUNT(*) FROM staging.partner_invoices)::text AS actual,
           (SELECT COUNT(*) FROM raw.third_party_partner_invoices)::text AS expected
    UNION ALL
    SELECT 'invoice_ref is unique',
           (SELECT COUNT(DISTINCT invoice_ref) FROM staging.partner_invoices)::text,
           (SELECT COUNT(*) FROM staging.partner_invoices)::text
    UNION ALL
    SELECT 'one invoice per waybill',
           (SELECT COUNT(DISTINCT waybill_id) FROM staging.partner_invoices)::text,
           (SELECT COUNT(*) FROM staging.partner_invoices)::text
    UNION ALL
    SELECT 'no NULLs in typed columns',
           (SELECT COUNT(*) FROM staging.partner_invoices
             WHERE billed_amount_local IS NULL OR detention_surcharge_local IS NULL
                OR currency IS NULL OR waybill_id IS NULL)::text,
           '0'
    UNION ALL
    SELECT 'billed amount total unchanged by casting',
           (SELECT SUM(billed_amount_local) FROM staging.partner_invoices)::text,
           (SELECT SUM(billed_amount_local::numeric) FROM raw.third_party_partner_invoices)::text
    UNION ALL
    SELECT 'detention surcharge total unchanged by casting',
           (SELECT SUM(detention_surcharge_local) FROM staging.partner_invoices)::text,
           (SELECT SUM(detention_surcharge::numeric) FROM raw.third_party_partner_invoices)::text
    UNION ALL
    SELECT 'five currencies',
           (SELECT COUNT(DISTINCT currency) FROM staging.partner_invoices)::text,
           '5'
    UNION ALL
    SELECT 'invoices not matching a third-party ledger waybill and carrier',
           (SELECT COUNT(*) FROM staging.partner_invoices i
             WHERE NOT EXISTS (SELECT 1 FROM raw.shipment_waybill_ledger w
                               WHERE w.waybill_id = i.waybill_id
                                 AND w.fleet_ownership = 'Third_Party_Partner'
                                 AND w.carrier_partner_name = i.partner_name))::text,
           '0'
) checks;
