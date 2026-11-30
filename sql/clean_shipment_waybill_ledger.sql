-- PostgreSQL
-- Rebuilds sandbox_saheed.shipment_waybill_ledger from the raw ledger.
-- The raw table is left intact; ingestion metadata is excluded from the output.


DO $clean$
DECLARE
    select_list text;
    valid_row_predicate text;
BEGIN
    -- Prepare output expressions and checks for every business column.
    SELECT
        string_agg(
            CASE
                WHEN column_name IN (
                    'dispatch_timestamp',
                    'hub_arrival_timestamp',
                    'hub_departure_timestamp',
                    'delivered_timestamp'
                ) THEN format(
                    $expr$CASE
                        WHEN btrim(src.%1$I::text) ~ '^[0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}$'
                            THEN to_timestamp(btrim(src.%1$I::text), 'DD/MM/YYYY HH24:MI')::timestamp
                        ELSE btrim(src.%1$I::text)::timestamp
                    END AS %1$I$expr$,
                    column_name
                )
                WHEN column_name IN (
                    'cargo_weight_kg', 'freight_cost', 'distance_km', 'sla_target_hours'
                ) THEN format('btrim(src.%I::text)::numeric AS %I', column_name, column_name)
                WHEN column_name = 'origin_hub' THEN
                    format(
                        $expr$regexp_replace(initcap(btrim(src.%1$I::text)), '\mCbd\M', 'CBD', 'gi') AS %1$I$expr$,
                        column_name
                    )
                ELSE format('src.%I AS %I', column_name, column_name)
            END,
            ', ' ORDER BY ordinal_position
        ),
        string_agg(
            format(
                'src.%1$I IS NOT NULL AND btrim(src.%1$I::text) <> '''' AND upper(btrim(src.%1$I::text)) <> ''NULL''',
                column_name
            ),
            ' AND ' ORDER BY ordinal_position
        )
    INTO select_list, valid_row_predicate
    FROM information_schema.columns
    WHERE table_schema = 'raw'
      AND table_name = 'shipment_waybill_ledger'
      AND column_name NOT IN ('_source', '_loaded_at');

    IF select_list IS NULL OR valid_row_predicate IS NULL OR NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'raw'
          AND table_name = 'shipment_waybill_ledger'
          AND column_name = 'waybill_id'
    ) THEN
        RAISE EXCEPTION 'Source table raw.shipment_waybill_ledger was not found or is missing waybill_id';
    END IF;

    EXECUTE 'DROP TABLE IF EXISTS sandbox_saheed.shipment_waybill_ledger';
    EXECUTE format($sql$
        CREATE TABLE sandbox_saheed.shipment_waybill_ledger AS
        WITH valid_rows AS (
            SELECT src.*,
                   row_number() OVER (
                       PARTITION BY btrim(src.waybill_id::text)
                       ORDER BY src.ctid
                   ) AS _dedupe_rank
            FROM raw.shipment_waybill_ledger AS src
            WHERE %s
        )
        SELECT %s
        FROM valid_rows AS src
        WHERE src._dedupe_rank = 1
    $sql$, valid_row_predicate, select_list);
END
$clean$;
