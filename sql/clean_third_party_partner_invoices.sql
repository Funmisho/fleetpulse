-- PostgreSQL
-- Rebuilds sandbox_saheed.third_party_partner_invoices from the raw invoices.
-- Ingestion metadata is excluded; rows with missing/blank/literal NULL values
-- in any business column are removed, then waybill_ref is used for deduplication.

DO $clean$
DECLARE
    select_list text;
    valid_row_predicate text;
BEGIN
    -- Build the output from business columns only, converting the two amount
    -- fields to numeric.
    SELECT
        string_agg(
            CASE
                WHEN column_name IN ('billed_amount_local', 'detention_surcharge') THEN
                    format('btrim(src.%I::text)::numeric AS %I', column_name, column_name)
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
      AND table_name = 'third_party_partner_invoices'
      AND column_name NOT IN ('_source', '_loaded_at');

    IF select_list IS NULL OR valid_row_predicate IS NULL OR NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'raw'
          AND table_name = 'third_party_partner_invoices'
          AND column_name = 'waybill_ref'
    ) THEN
        RAISE EXCEPTION 'Source table raw.third_party_partner_invoices was not found or is missing waybill_ref';
    END IF;

    EXECUTE 'DROP TABLE IF EXISTS sandbox_saheed.third_party_partner_invoices';
    EXECUTE format($sql$
        CREATE TABLE sandbox_saheed.third_party_partner_invoices AS
        WITH valid_rows AS (
            SELECT src.*,
                   row_number() OVER (
                       PARTITION BY btrim(src.waybill_ref::text)
                       ORDER BY src.ctid
                   ) AS _dedupe_rank
            FROM raw.third_party_partner_invoices AS src
            WHERE %s
        )
        SELECT %s
        FROM valid_rows AS src
        WHERE src._dedupe_rank = 1
    $sql$, valid_row_predicate, select_list);
END
$clean$;
