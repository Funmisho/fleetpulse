BEGIN;

SET LOCAL ROLE fleet_writer;

CREATE TABLE analytics.sla_risk_scores AS

WITH scoring_parameters AS (
    SELECT
        DATE '2026-11-19' AS score_date,
        60 AS window_days
),

historical_counts AS (
    SELECT
        p.score_date,
        s.corridor_code,
        s.fleet_ownership,
        COUNT(*) AS historical_shipments,
        COUNT(*) FILTER (
            WHERE s.sla_breached = TRUE
        ) AS historical_breaches,
        p.window_days
    FROM staging.shipments AS s
    CROSS JOIN scoring_parameters AS p
    WHERE s.shipment_status IN (
        'Delivered_On_Time',
        'Delivered_SLA_Breach'
    )
    AND s.sla_breached IS NOT NULL
    AND s.dispatch_timestamp >= p.score_date - p.window_days
    AND s.dispatch_timestamp < p.score_date
    AND s.delivered_timestamp < p.score_date
    GROUP BY
        p.score_date,
        s.corridor_code,
        s.fleet_ownership,
        p.window_days
)

SELECT
    score_date,
    corridor_code,
    fleet_ownership,
    historical_shipments,
    historical_breaches,
    historical_breaches::DOUBLE PRECISION
        / NULLIF(historical_shipments, 0) AS risk_score,
    window_days,
    'rolling_60_day_baseline'::TEXT AS model_name
FROM historical_counts;

ALTER TABLE analytics.sla_risk_scores
ADD PRIMARY KEY (
    score_date,
    corridor_code,
    fleet_ownership
);

GRANT SELECT ON analytics.sla_risk_scores
TO fleet_dashboard;

COMMIT;

