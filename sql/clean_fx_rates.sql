-- PostgreSQL
-- Rebuilds sandbox_saheed.fx_rates from raw.fx_rates, excluding ingestion
-- metadata and rows with missing date/numeric values or a literal 'NULL'.
-- Exchange rates are rounded to four decimal places.

DO $clean$
DECLARE
    select_list text;
    valid_row_predicate text;
BEGIN
    SELECT string_agg(
        CASE
            WHEN column_name = 'exchange_rate' THEN
                format('round(src.%I::numeric, 4) AS %I', column_name, column_name)
            ELSE format('src.%I', column_name)
        END,
        ', ' ORDER BY ordinal_position
    )
    INTO select_list
    FROM information_schema.columns
    WHERE table_schema = 'raw'
      AND table_name = 'fx_rates'
      AND column_name NOT IN ('_source', '_loaded_at');

    -- Reject literal NULL text in any retained column. Also reject SQL NULLs
    -- for date/time and numeric columns, where a missing value is invalid.
    SELECT string_agg(
        format(
            'COALESCE(upper(btrim(src.%I::text)) <> ''NULL'', true)%s',
            column_name,
            CASE
                WHEN data_type IN (
                    'smallint', 'integer', 'bigint', 'numeric', 'decimal',
                    'real', 'double precision', 'date', 'timestamp without time zone',
                    'timestamp with time zone', 'time without time zone',
                    'time with time zone'
                ) OR data_type LIKE 'interval%%'
                THEN format(' AND src.%I IS NOT NULL', column_name)
                ELSE ''
            END
        ),
        ' AND ' ORDER BY ordinal_position
    )
    INTO valid_row_predicate
    FROM information_schema.columns
    WHERE table_schema = 'raw'
      AND table_name = 'fx_rates'
      AND column_name NOT IN ('_source', '_loaded_at');

    IF select_list IS NULL OR valid_row_predicate IS NULL THEN
        RAISE EXCEPTION 'Source table raw.fx_rates was not found or has no retained columns';
    END IF;

    EXECUTE 'DROP TABLE IF EXISTS sandbox_saheed.fx_rates';
    EXECUTE format(
        'CREATE TABLE sandbox_saheed.fx_rates AS SELECT %s FROM raw.fx_rates AS src WHERE %s',
        select_list,
        valid_row_predicate
    );
END
$clean$;

