-- staging.gps_events and staging.gps_waybill_summary

SET ROLE fleet_writer;

BEGIN;

DROP TABLE IF EXISTS staging.gps_waybill_summary;
DROP TABLE IF EXISTS staging.gps_events;

CREATE TABLE staging.gps_events AS
SELECT
    NULLIF(btrim(event_id), '')                         AS event_id,
    NULLIF(btrim(waybill_id), '')                       AS waybill_id,
    NULLIF(btrim(event_type), '')                       AS event_type,
    NULLIF(btrim(tz_offset), '')                        AS tz_offset,
    CASE WHEN btrim(tz_offset) ~ '^[+-][0-9]{2}:[0-9]{2}$'
         THEN (CASE WHEN left(btrim(tz_offset), 1) = '-' THEN -1 ELSE 1 END
               * (substr(btrim(tz_offset), 2, 2)::int * 60
                  + substr(btrim(tz_offset), 5, 2)::int))::smallint
    END                                                 AS tz_offset_minutes,
    (metadata IS NULL OR jsonb_typeof(metadata) <> 'object') AS flag_no_metadata,
    NULLIF(btrim(metadata ->> 'vehicle_id'), '')        AS vehicle_id,
    NULLIF(btrim(metadata ->> 'corridor_type'), '')     AS corridor_type,
    (metadata ->> 'speed_kmh')::integer                 AS speed_kmh,
    (metadata ->> 'idle_mins')::integer                 AS idle_mins,
    _source,
    _loaded_at
FROM raw.gps_telemetry_events;

-- Hand the table to the team role so any teammate in fleet_writer can rebuild it
ALTER TABLE staging.gps_events OWNER TO fleet_writer;

ALTER TABLE staging.gps_events ADD PRIMARY KEY (event_id);
CREATE INDEX idx_staging_gps_waybill ON staging.gps_events (waybill_id);
CREATE INDEX idx_staging_gps_type    ON staging.gps_events (event_type);

COMMENT ON TABLE staging.gps_events IS
    'Cleaned GPS telemetry events, one row per event_id. Source: raw.gps_telemetry_events. The source has no event timestamp, so events cannot be ordered or timed. flag_no_metadata marks events with no metadata object (flattened columns are NULL).';
COMMENT ON COLUMN staging.gps_events.tz_offset IS
    'UTC offset exactly as recorded. For hubs outside Lagos only about 36% of events carry the hub''s local offset; the rest carry +01:00. Not usable for time conversion without a timestamp.';
COMMENT ON COLUMN staging.gps_events.speed_kmh IS
    'Speed from metadata. Treat with caution: the distribution is the same for every event_type.';
COMMENT ON COLUMN staging.gps_events.idle_mins IS
    'Idle minutes from metadata. Treat with caution: the distribution is the same for every event_type, including events that are not idle alerts.';

CREATE TABLE staging.gps_waybill_summary AS
SELECT
    waybill_id,
    COUNT(*)::int                                                         AS total_events,
    COUNT(*) FILTER (WHERE event_type = 'GEOFENCE_HUB_ENTRY')::int        AS hub_entry_events,
    COUNT(*) FILTER (WHERE event_type = 'GEOFENCE_HUB_EXIT')::int         AS hub_exit_events,
    COUNT(*) FILTER (WHERE event_type = 'ROUTE_DEVIATION_ALERT')::int     AS route_deviation_alerts,
    COUNT(*) FILTER (WHERE event_type = 'EXCESSIVE_IDLE_PING')::int       AS idle_pings,
    COUNT(*) FILTER (WHERE event_type = 'BORDER_QUEUE_HOLD')::int         AS border_queue_holds,
    COUNT(*) FILTER (WHERE flag_no_metadata)::int                         AS events_without_metadata
FROM staging.gps_events
GROUP BY waybill_id;

-- Hand the table to the team role so any teammate in fleet_writer can rebuild it
ALTER TABLE staging.gps_waybill_summary OWNER TO fleet_writer;

ALTER TABLE staging.gps_waybill_summary ADD PRIMARY KEY (waybill_id);

COMMENT ON TABLE staging.gps_waybill_summary IS
    'Event counts per waybill by event_type, built from staging.gps_events. Counts only, because the events have no timestamp. Only waybills with at least one GPS event appear (about 12.5% of the ledger).';

COMMIT;

ANALYZE staging.gps_events;
ANALYZE staging.gps_waybill_summary;

-- ---------------------------------------------------------------------
-- Validation checks: every row should say PASS
-- ---------------------------------------------------------------------
SELECT check_name, actual, expected,
       CASE WHEN actual = expected THEN 'PASS' ELSE 'FAIL' END AS status
FROM (
    SELECT 'gps_events row count matches raw' AS check_name,
           (SELECT COUNT(*) FROM staging.gps_events)::text AS actual,
           (SELECT COUNT(*) FROM raw.gps_telemetry_events)::text AS expected
    UNION ALL
    SELECT 'event_id is unique',
           (SELECT COUNT(DISTINCT event_id) FROM staging.gps_events)::text,
           (SELECT COUNT(*) FROM staging.gps_events)::text
    UNION ALL
    SELECT 'no NULLs in event_id, waybill_id, event_type, tz_offset',
           (SELECT COUNT(*) FROM staging.gps_events
             WHERE event_id IS NULL OR waybill_id IS NULL
                OR event_type IS NULL OR tz_offset IS NULL)::text,
           '0'
    UNION ALL
    SELECT 'events flagged as having no metadata',
           (SELECT COUNT(*) FROM staging.gps_events WHERE flag_no_metadata)::text,
           (SELECT COUNT(*) FROM raw.gps_telemetry_events WHERE metadata IS NULL)::text
    UNION ALL
    SELECT 'flattened columns empty exactly when flagged',
           (SELECT COUNT(*) FROM staging.gps_events
             WHERE flag_no_metadata <> (vehicle_id IS NULL OR corridor_type IS NULL
                                        OR speed_kmh IS NULL OR idle_mins IS NULL))::text,
           '0'
    UNION ALL
    SELECT 'tz_offset parsed to minutes for every event',
           (SELECT COUNT(*) FROM staging.gps_events WHERE tz_offset_minutes IS NULL)::text,
           '0'
    UNION ALL
    SELECT 'five event types',
           (SELECT COUNT(DISTINCT event_type) FROM staging.gps_events)::text,
           '5'
    UNION ALL
    SELECT 'events whose waybill is missing from the ledger',
           (SELECT COUNT(*) FROM staging.gps_events e
             WHERE NOT EXISTS (SELECT 1 FROM raw.shipment_waybill_ledger w
                               WHERE w.waybill_id = e.waybill_id))::text,
           '0'
    UNION ALL
    SELECT 'metadata vehicle_id or corridor_type disagreeing with the ledger',
           (SELECT COUNT(*) FROM staging.gps_events e
             WHERE NOT e.flag_no_metadata
               AND NOT EXISTS (SELECT 1 FROM raw.shipment_waybill_ledger w
                               WHERE w.waybill_id = e.waybill_id
                                 AND w.vehicle_id = e.vehicle_id
                                 AND w.corridor_type = e.corridor_type))::text,
           '0'
    UNION ALL
    SELECT 'summary has one row per waybill in gps_events',
           (SELECT COUNT(*) FROM staging.gps_waybill_summary)::text,
           (SELECT COUNT(DISTINCT waybill_id) FROM staging.gps_events)::text
    UNION ALL
    SELECT 'summary event counts add up to gps_events',
           (SELECT SUM(total_events) FROM staging.gps_waybill_summary)::text,
           (SELECT COUNT(*) FROM staging.gps_events)::text
    UNION ALL
    SELECT 'summary rows where type counts do not add up to total',
           (SELECT COUNT(*) FROM staging.gps_waybill_summary
             WHERE hub_entry_events + hub_exit_events + route_deviation_alerts
                   + idle_pings + border_queue_holds <> total_events)::text,
           '0'
) checks;
