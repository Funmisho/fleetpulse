-- PostgreSQL
-- Rebuilds sandbox_saheed.fuel_card_dispense_logs from raw.fuel_card_dispense_logs.
-- Rows with a literal 'NULL' in any data field are excluded; duplicates are
-- removed only when both tx_ref and truck_reg are present and match.

DROP TABLE IF EXISTS sandbox_saheed.fuel_card_dispense_logs;

CREATE TABLE sandbox_saheed.fuel_card_dispense_logs AS
WITH source_rows AS (
    SELECT src.*,
           NULLIF(btrim(src.tx_ref), '') AS _tx_ref_key,
           NULLIF(btrim(src.truck_reg), '') AS _truck_reg_key,
           src.swipe_timestamp::timestamp AS _swipe_ts,
           src.ctid AS _source_ctid
    FROM raw.fuel_card_dispense_logs AS src
    WHERE COALESCE(upper(btrim(src.tx_ref)) <> 'NULL', true)
      AND COALESCE(upper(btrim(src.truck_reg)) <> 'NULL', true)
      AND COALESCE(upper(btrim(src.swipe_timestamp)) <> 'NULL', true)
      AND COALESCE(upper(btrim(src.liters_dispensed)) <> 'NULL', true)
      AND COALESCE(upper(btrim(src.unit_price_local)) <> 'NULL', true)
      AND COALESCE(upper(btrim(src.currency_code)) <> 'NULL', true)
      AND COALESCE(upper(btrim(src.station_hub)) <> 'NULL', true)
), ranked AS (
    SELECT source_rows.*,
           row_number() OVER (
               PARTITION BY _tx_ref_key, _truck_reg_key
               ORDER BY _source_ctid
           ) AS _dedupe_rank
    FROM source_rows
)
SELECT tx_ref,
       truck_reg,
       liters_dispensed::numeric AS liters_dispensed,
       unit_price_local::numeric AS unit_price_local,
       currency_code,
       CASE
           WHEN upper(btrim(station_hub)) LIKE '%LAGOS%' THEN 'Lagos'
           WHEN upper(btrim(station_hub)) LIKE '%NAIROBI%' THEN 'Nairobi'
           ELSE station_hub
       END AS station_hub,
       extract(year FROM _swipe_ts)::integer AS swipe_year,
       extract(month FROM _swipe_ts)::integer AS swipe_month,
       extract(day FROM _swipe_ts)::integer AS swipe_date
FROM ranked
WHERE _tx_ref_key IS NULL
   OR _truck_reg_key IS NULL
   OR _dedupe_rank = 1;
