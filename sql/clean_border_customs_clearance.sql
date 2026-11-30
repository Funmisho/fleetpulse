-- PostgreSQL
-- Rebuilds sandbox_saheed.border_customs_clearance from raw.border_customs_clearance.


DO $clean$
DECLARE
    select_list text;
    nonnull_predicate text;
BEGIN
    -- Build the projection from the source schema, omitting ingestion metadata
    -- and converting hold_hours to numeric.
    SELECT string_agg(
        CASE
            WHEN column_name = 'hold_hours' THEN
                format('NULLIF(NULLIF(upper(btrim(src.%I::text)), ''NULL''), '''')::numeric AS %I', column_name, column_name)
            ELSE format('src.%I', column_name)
        END,
        ', ' ORDER BY ordinal_position
    )
    INTO select_list
    FROM information_schema.columns
    WHERE table_schema = 'raw'
      AND table_name = 'border_customs_clearance'
      AND column_name NOT IN ('_source', '_loaded_at');

    SELECT string_agg(format('src.%I IS NOT NULL', column_name), ' AND ' ORDER BY ordinal_position)
    INTO nonnull_predicate
    FROM information_schema.columns
    WHERE table_schema = 'raw'
      AND table_name = 'border_customs_clearance'
      AND column_name NOT IN ('_source', '_loaded_at');

    IF select_list IS NULL OR nonnull_predicate IS NULL THEN
        RAISE EXCEPTION 'Source table raw.border_customs_clearance was not found or has no columns';
    END IF;

    EXECUTE 'DROP TABLE IF EXISTS sandbox_saheed.border_customs_clearance';
    EXECUTE format($sql$
        CREATE TABLE sandbox_saheed.border_customs_clearance AS
        SELECT %s
        FROM (
            SELECT src.*,
                   row_number() OVER (
                       PARTITION BY src.clearance_id, src.shipment_ref, src.border_post
                       ORDER BY src.ctid
                   ) AS _dedupe_rank
            FROM raw.border_customs_clearance AS src
            WHERE %s
        ) AS src
        WHERE src._dedupe_rank = 1
    $sql$, select_list, nonnull_predicate);
END
$clean$;
