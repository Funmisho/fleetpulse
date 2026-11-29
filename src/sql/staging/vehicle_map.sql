
CREATE SCHEMA IF NOT EXISTS staging;

DROP TABLE IF EXISTS staging.vehicle_map;

CREATE TABLE staging.vehicle_map AS
WITH ledger_ids AS (
    SELECT DISTINCT
        NULLIF(BTRIM(vehicle_id), '') AS vehicle_id
    FROM raw.shipment_waybill_ledger
    WHERE NULLIF(BTRIM(vehicle_id), '') IS NOT NULL
),
maintenance_ids AS (
    SELECT DISTINCT
        NULLIF(BTRIM(vehicle_id), '') AS vehicle_id
    FROM raw.fleet_maintenance_audit
    WHERE NULLIF(BTRIM(vehicle_id), '') IS NOT NULL
),
fuel_ids AS (
    SELECT DISTINCT
        NULLIF(BTRIM(truck_reg), '') AS vehicle_id
    FROM raw.fuel_card_dispense_logs
    WHERE NULLIF(BTRIM(truck_reg), '') IS NOT NULL
),
gps_ids AS (
    SELECT DISTINCT
        NULLIF(BTRIM(metadata ->> 'vehicle_id'), '') AS vehicle_id
    FROM raw.gps_telemetry_events
    WHERE NULLIF(BTRIM(metadata ->> 'vehicle_id'), '') IS NOT NULL
)
SELECT
    l.vehicle_id AS canonical_vehicle_id,
    CASE
        WHEN l.vehicle_id ~ '^TRK_[0-9]+$'
            THEN 'TRK_numeric'
        WHEN l.vehicle_id ~ '^VEH-[A-Z0-9]+$'
            THEN 'VEH_alphanumeric'
        ELSE 'other'
    END AS id_format,
    l.vehicle_id AS ledger_vehicle_id,
    m.vehicle_id AS maintenance_vehicle_id,
    f.vehicle_id AS fuel_truck_reg,
    g.vehicle_id AS gps_vehicle_id,
    (m.vehicle_id IS NOT NULL) AS has_maintenance,
    (f.vehicle_id IS NOT NULL) AS has_fuel,
    (g.vehicle_id IS NOT NULL) AS has_gps
FROM ledger_ids l
LEFT JOIN maintenance_ids m
    ON l.vehicle_id = m.vehicle_id
LEFT JOIN fuel_ids f
    ON l.vehicle_id = f.vehicle_id
LEFT JOIN gps_ids g
    ON l.vehicle_id = g.vehicle_id;

-- enforce uniqueness at the database level:
ALTER TABLE staging.vehicle_map
    ADD PRIMARY KEY (canonical_vehicle_id);

ALTER TABLE staging.vehicle_map
    OWNER TO fleet_writer;
