SET ROLE TO fleet_writer;

DROP TABLE IF EXISTS analytics.sla_monthly;

CREATE TABLE analytics.sla_monthly AS
SELECT
    DATE_TRUNC('month', dispatch_timestamp)::DATE AS month,
    corridor_code,
    fleet_ownership,
    COUNT(*) AS eligible,
    COUNT(*) FILTER (
        WHERE sla_breached = TRUE
    ) AS breached
FROM staging.shipments
WHERE shipment_status <> 'Damaged_Exception'
GROUP BY
    DATE_TRUNC('month', dispatch_timestamp)::DATE,
    corridor_code,
    fleet_ownership;


