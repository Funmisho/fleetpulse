-- =====================================================================
-- Cost analysis queries (read-only SELECTs, safe to run as yourself)
--
-- Reads: staging.shipments, staging.partner_invoices,
--        staging.fx_constant_rates (fixed ledger rates, DL-27)
-- Run the staging scripts and usd_conversion.sql first.
--
-- Periods used throughout
--   before = shipments dispatched Nov 2025 to Apr 2026
--   May    = May 2026 (the transition month, shown separately)
--   after  = shipments dispatched Jun 2026 to Nov 2026
-- Dispatch month comes from staging.shipments.dispatch_timestamp, because
-- invoices carry no date of their own.
-- Run each query on its own; pgAdmin shows only the last result grid.
-- =====================================================================


-- ---------------------------------------------------------------------
-- Q1. Freight cost per shipment by month and fleet (USD, fixed rates)
--     Chart 1: company-owned stays flat, third-party steps up in May.
-- ---------------------------------------------------------------------
SELECT date_trunc('month', s.dispatch_timestamp)::date          AS month,
       s.fleet_ownership,
       COUNT(*)                                                 AS shipments,
       ROUND(AVG(s.freight_cost / r.local_per_usd), 2)          AS freight_usd_per_shipment
FROM staging.shipments s
JOIN staging.fx_constant_rates r ON r.currency = s.currency
GROUP BY 1, 2
ORDER BY 1, 2;


-- ---------------------------------------------------------------------
-- Q2. Third-party detention by month (from the invoiced shipments)
--     Chart 2: share of invoices with detention, and USD per invoice.
-- ---------------------------------------------------------------------
SELECT date_trunc('month', s.dispatch_timestamp)::date          AS month,
       COUNT(*)                                                 AS invoices,
       ROUND(AVG(i.billed_amount_usd), 2)                       AS billed_usd_per_invoice,
       ROUND(AVG(i.detention_surcharge_usd), 2)                 AS detention_usd_per_invoice,
       ROUND(100.0 * AVG((i.detention_surcharge_usd > 0)::int), 1) AS pct_invoices_with_detention,
       ROUND(AVG(i.detention_surcharge_usd) FILTER (WHERE i.detention_surcharge_usd > 0), 2) AS detention_usd_when_charged
FROM staging.partner_invoices i
JOIN staging.shipments s ON s.waybill_id = i.waybill_id
GROUP BY 1
ORDER BY 1;


-- ---------------------------------------------------------------------
-- Q3. Third-party breach rate by month, to compare with Q2
--     (breach rate = breached / eligible, eligible = delivered on time or breached, DL-09)
-- ---------------------------------------------------------------------
SELECT date_trunc('month', dispatch_timestamp)::date            AS month,
       COUNT(*)                                                 AS eligible_shipments,
       ROUND(100.0 * AVG(sla_breached::int), 1)                 AS pct_breached
FROM staging.shipments
WHERE fleet_ownership = 'Third_Party_Partner'
  AND shipment_status IN ('Delivered_On_Time', 'Delivered_SLA_Breach')
GROUP BY 1
ORDER BY 1;


-- ---------------------------------------------------------------------
-- Q4. Is detention charged on late shipments? By shipment outcome
-- ---------------------------------------------------------------------
SELECT s.shipment_status,
       COUNT(*)                                                 AS invoices,
       ROUND(100.0 * AVG((i.detention_surcharge_usd > 0)::int), 1) AS pct_with_detention,
       ROUND(AVG(i.detention_surcharge_usd) FILTER (WHERE i.detention_surcharge_usd > 0), 2) AS detention_usd_when_charged
FROM staging.partner_invoices i
JOIN staging.shipments s ON s.waybill_id = i.waybill_id
GROUP BY 1
ORDER BY 1;


-- ---------------------------------------------------------------------
-- Q5. Before / after summary, third-party only
--     Chart 3: what makes up the rise in cost per shipment.
-- ---------------------------------------------------------------------
WITH inv AS (
    SELECT CASE WHEN s.dispatch_timestamp <  DATE '2026-05-01' THEN '1 before (Nov25-Apr26)'
                WHEN s.dispatch_timestamp <  DATE '2026-06-01' THEN '2 May 2026'
                ELSE                                                '3 after (Jun-Nov26)' END AS period,
           i.billed_amount_usd, i.detention_surcharge_usd
    FROM staging.partner_invoices i
    JOIN staging.shipments s ON s.waybill_id = i.waybill_id
)
SELECT period,
       COUNT(*)                                                           AS invoices,
       ROUND(AVG(billed_amount_usd), 2)                                   AS freight_usd,
       ROUND(AVG(detention_surcharge_usd), 2)                             AS detention_usd,
       ROUND(AVG(billed_amount_usd + detention_surcharge_usd), 2)         AS all_in_usd,
       ROUND(100.0 * AVG((detention_surcharge_usd > 0)::int), 1)          AS pct_with_detention
FROM inv
GROUP BY period
ORDER BY period;


-- ---------------------------------------------------------------------
-- Q6. Freight cost per shipment by corridor type, third-party, before vs after
--     Shows the rise is the same in every corridor type (not a mix effect).
-- ---------------------------------------------------------------------
SELECT s.corridor_type,
       CASE WHEN s.dispatch_timestamp < DATE '2026-05-01' THEN 'before'
            WHEN s.dispatch_timestamp >= DATE '2026-06-01' THEN 'after' END   AS period,
       COUNT(*)                                                               AS shipments,
       ROUND(AVG(s.freight_cost / r.local_per_usd), 2)                        AS freight_usd_per_shipment
FROM staging.shipments s
JOIN staging.fx_constant_rates r ON r.currency = s.currency
WHERE s.fleet_ownership = 'Third_Party_Partner'
  AND (s.dispatch_timestamp < DATE '2026-05-01' OR s.dispatch_timestamp >= DATE '2026-06-01')
GROUP BY 1, 2
ORDER BY 1, 2 DESC;
