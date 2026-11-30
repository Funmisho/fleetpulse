-- PostgreSQL
-- Rebuilds sandbox_saheed.fleet_maintenance_audit from raw.fleet_maintenance_audit.
-- Drops rows containing either a SQL NULL or the text marker 'NULL' in any
-- source data column (excluding ingestion metadata), then removes duplicates.

DO $clean$
DECLARE
    select_list text;
    no_null_predicate text;
BEGIN
    -- Copy the source columns except ingestion metadata and the original timestamp.
    -- Normalize text NULL markers, and cast the requested measures to numeric.
    SELECT string_agg(
        CASE
            WHEN column_name IN ('downtime_hours', 'repair_cost_usd') THEN
                format(
                    'NULLIF(NULLIF(upper(btrim(src.%I::text)), ''NULL''), '''')::numeric AS %I',
                    column_name, column_name
                )
            ELSE
                format(
                    'CASE WHEN upper(btrim(src.%I::text)) = ''NULL'' THEN NULL ELSE src.%I END AS %I',
                    column_name, column_name, column_name
                )
        END,
        ', ' ORDER BY ordinal_position
    )
    INTO select_list
    FROM information_schema.columns
    WHERE table_schema = 'raw'
      AND table_name = 'fleet_maintenance_audit'
      AND column_name NOT IN ('_source', '_loaded_at', 'incident_timestamp');

    -- Check all source data columns, including incident_timestamp before it is split.
    SELECT string_agg(
        format('src.%I IS NOT NULL AND upper(btrim(src.%I::text)) <> ''NULL''', column_name, column_name),
        ' AND ' ORDER BY ordinal_position
    )
    INTO no_null_predicate
    FROM information_schema.columns
    WHERE table_schema = 'raw'
      AND table_name = 'fleet_maintenance_audit'
      AND column_name NOT IN ('_source', '_loaded_at');

    IF select_list IS NULL OR no_null_predicate IS NULL OR NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'raw'
          AND table_name = 'fleet_maintenance_audit'
          AND column_name = 'incident_timestamp'
    ) THEN
        RAISE EXCEPTION 'Source table raw.fleet_maintenance_audit was not found or is missing incident_timestamp';
    END IF;

    EXECUTE 'DROP TABLE IF EXISTS sandbox_saheed.fleet_maintenance_audit';
    EXECUTE format($sql$
        CREATE TABLE sandbox_saheed.fleet_maintenance_audit AS
        WITH normalized AS (
            SELECT src.*,
                   CASE WHEN upper(btrim(src.maintenance_id::text)) = 'NULL' THEN NULL
                        ELSE NULLIF(btrim(src.maintenance_id::text), '') END AS _maintenance_id_key,
                   CASE WHEN upper(btrim(src.vehicle_id::text)) = 'NULL' THEN NULL
                        ELSE NULLIF(btrim(src.vehicle_id::text), '') END AS _vehicle_id_key,
                   NULLIF(NULLIF(upper(btrim(src.incident_timestamp::text)), 'NULL'), '')::timestamp AS _incident_ts,
                   src.ctid AS _source_ctid
            FROM raw.fleet_maintenance_audit AS src
            WHERE %s
        ), ranked AS (
            SELECT normalized.*,
                   row_number() OVER (
                       PARTITION BY _maintenance_id_key, _vehicle_id_key
                       ORDER BY _source_ctid
                   ) AS _dedupe_rank
            FROM normalized
        )
        SELECT %s,
               extract(year FROM _incident_ts)::integer AS incident_year,
               extract(month FROM _incident_ts)::integer AS incident_month,
               extract(day FROM _incident_ts)::integer AS incident_date
        FROM ranked AS src
        WHERE src._dedupe_rank = 1
    $sql$, no_null_predicate, select_list);
END
$clean$;
