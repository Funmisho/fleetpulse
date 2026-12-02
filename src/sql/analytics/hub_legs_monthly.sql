SET ROLE TO fleet_writer;

DROP TABLE IF EXISTS analytics.hub_legs_monthly;

CREATE TABLE analytics.hub_legs_monthly AS
SELECT
    DATE_TRUNC('month', dispatch_timestamp)::DATE AS month,
    origin_hub,
    fleet_ownership AS ownership,
    AVG(
        EXTRACT(EPOCH FROM (
            hub_arrival_timestamp - dispatch_timestamp
        )) / 3600.0
    ) AS avg_to_hub_hours,
    AVG(hub_dwell_hours) AS avg_hub_dwell_hours,
    AVG(
        EXTRACT(EPOCH FROM (
            delivered_timestamp - hub_departure_timestamp
        )) / 3600.0
    ) AS avg_hub_to_delivery_hours
FROM staging.shipments
GROUP BY
    DATE_TRUNC('month', dispatch_timestamp)::DATE,
    origin_hub,
    fleet_ownership;

