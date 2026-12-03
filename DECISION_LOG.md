# Engineering & Analytical Decision Log

**Team Name:** FleetPulse  
**Industry Track:** Logistics

> **Instructions:** Log every major data transformation and data visualization assumption, metric definition, engineering, modeling choice, and architectural trade-off here. Evaluators review this file to understand *how* your team thinks.

> **Team convention:** Every entry has an ID (`DL-NN`) so issues and PRs can reference it. Add entries through a PR, taking the next free number. Long evidence (profiling output, reconciliation tables) goes in `docs/`, linked from the entry.

---

## 1. Data Cleaning & Schema Decisions

| Date | Decision / Assumption | Alternatives Considered | Rationale & Impact | Owner |
| :--- | :--- | :--- | :--- | :--- |
| 2026-11-26 | **DL-01** Raw tables store every column as `TEXT` (GPS `metadata` as `JSONB`), plus `_source` and `_loaded_at` audit columns. All typing happens in staging. | Casting to proper types at load time | The data is uncleaned: typing on load would either fail on bad values or silently change them. Raw stays an exact record of what arrived and can always be audited or reloaded. | @Funmisho |
| 2026-11-28 | **DL-02** `staging.shipments` keeps one row per `waybill_id`. Profiling found 30,000 duplicate groups, each an exact copy of the same business data, so one copy is kept (2,030,000 → 2,000,000 rows). A primary key on `waybill_id` enforces the grain. | Keeping duplicates; deduplicating in raw | Duplicates would double-count shipments in every SLA and cost metric. Copies were identical, so which one is kept does not affect results. Raw is left unchanged. | @Funmisho |
| 2026-11-28 | **DL-03** Dispatch timestamps are parsed from both source formats (`YYYY-MM-DD HH:MI:SS` and `DD/MM/YYYY HH:MI`). Numerics are cast to `NUMERIC`, text is trimmed, currency codes uppercased. | Dropping rows with the non-standard format | Dropping would lose valid shipments. Any value matching neither format fails the build loudly instead of being silently nulled. | @Funmisho |
| 2026-11-28 | **DL-04** Shipment timestamps are kept timezone-naive and durations are computed directly, assuming one consistent time basis across events. | Converting each event to UTC using its hub's local zone | The data dictionary does not state the timezone convention, so any conversion would be a guess. Recorded as a limitation: cross-border durations may be off if timestamps are local to different zones. | @Funmisho |
| 2026-11-28 | **DL-05** `hub_dwell_hours` is set to `NULL` when departure is before arrival. 22,303 records (21,982 waybills) had negative dwell, all exactly −25 minutes. Original timestamps are kept. | Dropping the rows; taking the absolute value | A constant −25 min suggests a systematic source error, not real dwell time. Nulling keeps the shipment in every other metric without inventing a value. | @Funmisho |
| 2026-11-28 | **DL-06** `vehicle_id` from the shipment ledger is the canonical vehicle ID (17,994 vehicles). Both formats (`TRK_#####`, `VEH-XXXXXX`) occur natively in all sources, so IDs are matched exactly after trimming; no crosswalk is needed. Result is `staging.vehicle_map`. | Building a crosswalk between the two formats | Profiling showed the formats are distinct vehicles, not two spellings of one. 100% of IDs in maintenance, fuel and GPS match the ledger (ledger coverage 99.47–100%). Details: `docs/STAGING_NOTES.md`. | @Funmisho |
| 2026-11-28 | **DL-07** The 12,480 GPS events without `metadata` are excluded from vehicle-level attribution but kept for waybill-level event counts. | Dropping them entirely | They still carry a `waybill_id`, so they count towards per-shipment alert totals. | @Funmisho |
| 2026-11-29 | **DL-08** Local-currency amounts are converted to USD by dividing by the daily rate (quote units per 1 USD); USD amounts use a rate of 1. Missing days use the latest earlier rate (carry-forward), never a future one. `requested_date` and `rate_date` are both stored. | Monthly average rates; filling gaps with the nearest rate in either direction | Conversion now uses the fixed rates. | @Funmisho |
| 2026-11-28 | **DL-09** `staging.maintenance` keeps one row per `maintenance_id` (95,000 rows, none removed). Text is cast to `timestamp`, `numeric(6,1)` hours and `numeric(10,2)` USD cost, with a derived `incident_date`. `vehicle_id` is kept exactly as recorded and `vehicle_id_format` is added (`VEH` 89,420 rows, `TRK` 5,580). The 2 events with 0.0 downtime are flagged in `flag_zero_downtime`, not removed. | Dropping zero-downtime events; mapping `TRK_` IDs to `VEH-` IDs; plain `numeric` with no precision | Profiling found no nulls, duplicates or stray whitespace, and one timestamp format. Both ID formats exist in the ledger (DL-06), so the join key is left untouched. Flagging keeps every event and lets analysts decide. A check confirms downtime and cost totals are unchanged by the casting. | @babatunde-cp |
| 2026-11-28 | **DL-10** `staging.fuel_dispenses` keeps one row per `tx_ref` (210,000 rows, none removed). Types are cast, `truck_reg` becomes `vehicle_id` and `currency_code` becomes `currency`, and `swipe_date` and `fuel_cost_local` (litres × unit price, 2 decimals) are derived. `station_hub` is kept as recorded. | Standardising hub names; keeping the source column names | Renamed columns match `staging.shipments`, so joins are direct. The 7 fuel hubs equal the ledger's 7 hubs: Lagos and Lagos Mainland, and Nairobi and Nairobi CBD, are distinct hubs, not spelling variants. Each hub always uses one currency. Every `vehicle_id` exists in the ledger. | @babatunde-cp |
| 2026-11-29 | **DL-11** `staging.partner_invoices` keeps one row per `invoice_ref` (185,000 rows, none removed), with unique constraints on `invoice_ref` and `waybill_id`. `waybill_ref`, `curr` and `detention_surcharge` become `waybill_id`, `currency` and `detention_surcharge_local`. The 28,569 invoices (15%) whose detention surcharge exceeds the billed amount are flagged in `flag_detention_exceeds_billed` and retained. | Dropping or capping those invoices; adding a combined billed-plus-detention total | `billed_amount_local` equals the ledger's `freight_cost` exactly wherever both use the same currency, so detention appears to be charged on top of the billed amount, not included in it. How the business treats it is unconfirmed, so no total is created. Every invoice matches a third-party ledger waybill and its carrier. | @babatunde-cp |
| 2026-11-29 | **DL-12** `staging.customs_clearances` keeps one row per `clearance_id` (70,000 rows, none removed or flagged), with a unique constraint on `waybill_id`. `hold_hours` is cast to `numeric(6,1)` and `shipment_ref` becomes `waybill_id`. | Flagging long holds above a threshold | The source is clean: hold hours run from 0.1 to 128.3 (3.1% above 48 hours), with 3 border posts and 3 duty statuses. Every clearance matches a cross-border ledger waybill. The business has not defined a "long hold", so no threshold was invented. | @babatunde-cp |
| 2026-11-29 | **DL-13** `staging.gps_events` flattens `metadata` into `vehicle_id`, `corridor_type`, `speed_kmh` and `idle_mins`. The 12,480 events without metadata (5%) are kept and marked `flag_no_metadata`, with the flattened columns left `NULL`. `tz_offset` is kept as recorded and `tz_offset_minutes` is added. | Dropping events without metadata; converting events to UTC using `tz_offset`; dropping `speed_kmh` and `idle_mins` | Implements DL-07. Metadata `vehicle_id` and `corridor_type` agree with the ledger on every event. There is no event timestamp, so `tz_offset` cannot convert anything, and outside Lagos only about 36% of events carry the hub's own offset. Column comments warn that `speed_kmh` and `idle_mins` have the same distribution for every event type. | @babatunde-cp |
| 2026-11-29 | **DL-14** `staging.gps_waybill_summary` holds one row per waybill with any GPS event (249,554): total events, a count for each of the five event types, and events without metadata. No timing measures are included. | Idle-time or duration aggregates; ordering events within a waybill | Without a timestamp, counts are the only valid per-waybill aggregation. 249,108 waybills have exactly one event and 446 have two, so the table is close to one row per event. GPS covers about 12.5% of ledger waybills. | @babatunde-cp |
| 2026-11-30 | **DL-15** Fuel and invoice amounts are converted to USD by `usd_conversion.sql`, applying DL-08. `staging.fx_rates` is keyed by the requested calendar day. Fuel uses `swipe_date`; invoices use the waybill's dispatch date, because invoices carry no date. It adds `unit_price_usd` (4 decimals), `fuel_cost_usd`, `billed_amount_usd` and `detention_surcharge_usd` (2 decimals), plus the rate used. Customs has no money columns. | Monthly average rates; converting at invoice-month rates; adding the USD columns inside each staging script | The conversion needs `raw.fx_rates`, so it is a separate script run after the staging scripts. Using the transaction date ties each amount to the rate for that day. | @babatunde-cp |
| 2026-11-29 | **DL-16** Retain customs hold records in the initial EDA and document potential inconsistencies for further investigation. | Remove inconsistent records; cap hold durations at actual transit time | 6,743 of 68,223 eligible shipments with customs records have hold durations exceeding actual transit time (9.88%). Retaining records avoids unsupported corrections before confirming the business definition. | @jazbar9 |
| 2026-11-29 | **DL-17** Aggregate GPS events by waybill and distinguish routine geofence events from disruption alerts for exploratory analysis. | Count all GPS events as disruptions; join individual events directly to shipments | Shipment-level aggregation prevents duplicate shipment counts. Separating routine movement from disruption alerts supports a more meaningful delay analysis. | @jazbar9 |
| 2026-12-01 | **DL-18** Fuel and invoice amounts are converted to USD by `usd_conversion.sql` using one fixed rate per currency, held in `staging.fx_constant_rates` (EGP 49.5, GHS 15.8, KES 129, NGN 1,600, ZAR 18.2 local units per USD; USD = 1). The same rate applies on every date. It adds `unit_price_usd` (4 decimals), `fuel_cost_usd`, `billed_amount_usd` and `detention_surcharge_usd` (2 decimals), plus the rate used. This replaces the daily-date conversion described in DL-08 for fuel and invoices. | Daily market rates from Frankfurter (DL-23); monthly average rates; adding the USD columns inside each staging script | The rates are derived from the data: each invoice's local amount divided by the ledger's USD freight for the same waybill is constant per currency (118,335 invoices), so the ledger was built with these rates. Using them keeps every USD figure consistent with the ledger and removes currency movement from cost trends. The script re-derives the rates from the data on every run and checks them. | @babatunde-cp |
---

## 2. KPI & Metric Definitions

* **Primary Business Metric: SLA compliance rate**
  * `SLA compliance rate = COUNT(sla_breached = false) / COUNT(*)`, over shipments with status `Delivered_On_Time` or `Delivered_SLA_Breach` and a non-null transit time.
  * `sla_breached = actual_transit_hours > sla_target_hours`. Equality counts as compliant.
  * `sla_target_hours` (the contracted target per shipment) is authoritative over the 24h / 48h headline targets.
  * `Damaged_Exception` and `In_Transit` are excluded from the denominator. Damaged shipments are reported separately (see below).
  * *Rationale:* this is the figure that fell from 91% to 74% and triggers penalty rebates, so it needs one exact, reproducible formula used by everyone.

* **Secondary Operational Metrics:**
  * **Actual transit hours:** `(delivered_timestamp − dispatch_timestamp)` in hours.
  * **Hub dwell hours:** `(hub_departure_timestamp − hub_arrival_timestamp)` in hours; `NULL` where negative (DL-05).
  * **Damaged exception rate:** `COUNT(status = 'Damaged_Exception') / COUNT(all shipments with a final status)`.
  * **Status–flag mismatch rate:** share of eligible shipments where `shipment_status` disagrees with the calculated `sla_breached`. Used as a data quality check, not a business KPI.
  * **Cost in USD:** `amount_local / fx_rate` for the transaction date (DL-08).
  * *Cost efficiency and fleet metrics (cost per shipment, cost per km, downtime, utilisation) to be added by their owners.*
 
* **Fuel cost (local and USD)**
  * `fuel_cost_local = ROUND(liters_dispensed × unit_price_local, 2)`.
  * `fuel_cost_usd = fuel_cost_local ÷ local_per_usd` for `swipe_date` (DL-08).
  * *Rationale:* gives each purchase a comparable cost. At the ledger's fixed rates, fuel prices work out to about $1.11 per litre in all five currencies.

* **Detention exceeds billed (flag)**
  * `flag_detention_exceeds_billed = detention_surcharge_local > billed_amount_local`. Currently 28,569 of 185,000 invoices.
  * *Rationale:* a data quality marker, not a business KPI, pending confirmation of how detention is billed.

* **Invoice USD reconciliation to the ledger (check, not a KPI)**
  * Share of invoices, for shipments the ledger records in USD, where `billed_amount_usd` is within 1% of the ledger's `freight_cost`.
  * With the market rates in `raw.fx_rates`: 36,080 of 118,335 (30%). By currency: KES 35,495 of 35,495; EGP 585 of 4,586; GHS, NGN and ZAR 0.
  * Mean difference from the ledger's USD amount: KES -0.2%, EGP -2.9%, ZAR +11.2%, NGN +17.4%, GHS +39.5%.
  * *Rationale:* shows whether the FX table and the ledger use the same rates.

* **GPS event counts per waybill**
  * `hub_entry_events`, `hub_exit_events`, `route_deviation_alerts`, `idle_pings`, `border_queue_holds`, `total_events` and `events_without_metadata`, taken from `staging.gps_events`.
  * *Rationale:* counts only, because events have no timestamp (see section 4).

* **Maintenance downtime and repair cost**
  * `downtime_hours` and `repair_cost_usd` are used as recorded, with zero-downtime events flagged and no outlier trimming. Both have the same distribution in every failure category (mean downtime 13.7 hours).

* **Replace the Fuel cost (local and USD)**
  * `fuel_cost_local = ROUND(liters_dispensed × unit_price_local, 2)`.
  * `fuel_cost_usd = fuel_cost_local ÷ local_per_usd`, using the fixed rate for the currency (DL-27).
  * *Rationale:* gives each purchase a comparable cost. At the fixed rates, fuel prices work out to about $1.11 per litre in all five currencies.

---

## 3. Modeling, AI & Architecture Trade-Offs

| Date | Decision | Alternatives Considered | Rationale & Trade-Off | Owner |
| :--- | :--- | :--- | :--- | :--- |
| 2026-11-26 | **DL-19** Shared store is Azure Database for PostgreSQL Flexible Server (B1ms, 32 GB, South Africa North) on the team lead's Azure account. | Supabase free (500 MB), Neon free (1 GB), MotherDuck free (3-user cap), BigQuery sandbox (no DML, 60-day table expiry) | Only option that fits ~690 MB of raw data plus two more layers, five users and a permanent showcase at no cost. Trade-off: a small server (1 vCore, 2 GB RAM), so the dashboard reads pre-aggregated `analytics` tables rather than raw data. | @Funmisho |
| 2026-11-26 | **DL-20** Three schema layers: `raw` (as received, never hand-edited) → `staging` (typed, cleaned, reconciled) → `analytics` (modelled for analysis, ML and the dashboard). | Single schema; cleaning inside each notebook | One version of the truth: a cleaning fix in staging reaches every downstream user, and raw can always be audited. Costs extra storage and one more build step. | @Funmisho |
| 2026-11-26 | **DL-21** Access roles: `fleet_reader` (read all layers, every teammate), `fleet_writer` (create/modify, data engineers only), `fleet_dashboard` (read `analytics` only, for the live app). Personal logins plus a `sandbox_<name>` schema each. `CONNECT` revoked from `PUBLIC`. Pipeline sessions and staging scripts run `SET ROLE fleet_writer`. | One shared login for everyone | Nobody can overwrite shared tables by accident, and the public dashboard credential cannot see raw or staging. Learned in practice: tables created as an individual and re-owned later miss the automatic read grant, so scripts must set the role explicitly. | @Funmisho |
| 2026-11-26 | **DL-22** Raw loads use Postgres `COPY` into `raw.<table>__loading`, swapped in atomically once complete (`src/load_utils.py`). Naming: `raw.<source name>` with the redundant `raw_` prefix dropped. | pandas `to_sql`; loading directly into the final table | `COPY` loaded the 2.03M-row ledger in minutes. A failed load never leaves a half-filled table. | @Funmisho |
| 2026-11-26 | **DL-23** Firewall allows all IPs, with SSL required and individual strong passwords. | IP allow-list per teammate | Teammates' IPs change and the hosted dashboard has no fixed IP. Wider exposure, accepted for a time-boxed project and mitigated by SSL, least-privilege roles and a read-only dashboard login. | @Funmisho |
| 2026-11-27 | **DL-24** The CSV and JSONL raw loaders (`src/load_csv.py`, `src/load_jsonl.py`) load every CSV column as `TEXT` in file order (the fuel file uses `;`). GPS `metadata` is stored as `JSONB` and is `NULL`, not `{}`, when the key is absent. Each load checks the header (CSVs), each row's field count and unexpected GPS keys, then compares the loaded row count with the file (185,000, 210,000, 70,000 and 250,000). A mismatch exits with an error. | Letting pandas infer types; skipping header and field checks; storing absent metadata as `{}` | Extends DL-01 and DL-21. A changed file fails loudly instead of loading wrongly. `NULL` keeps "no metadata" distinct from an empty object. Re-running is safe because each load replaces its table atomically. | @babatunde-cp |
| 2026-11-30 | **DL-25** Staging build scripts for maintenance, fuel, invoices, customs and GPS follow one pattern: `SET ROLE fleet_writer`, one transaction, `DROP TABLE IF EXISTS` then `CREATE TABLE AS`, keys and indexes, `ANALYZE`, `RESET ROLE`, then a PASS/FAIL validation grid (7, 10, 8, 8 and 12 checks). Checks cover row counts against raw, key uniqueness, nulls, totals unchanged by casting, and reconciliation with the ledger. | -- | Follows DL-20. The scripts rebuild cleanly and can be re-run by any teammate. Tested: tables created without the role switch and re-owned afterwards missed the automatic read grant, and a read-only user got "permission denied". Trade-off: scripts assume the `fleet_writer` role exists. | @babatunde-cp |
| 2026-12-01 | **DL-26** The USD conversion is its own script, run after the staging scripts, and ends with a validation grid of seven checks that must all pass. They include re-deriving the fixed rates from the ledger and invoices, and confirming that converted invoices match the ledger's USD freight. | Putting the conversion inside each staging script | The staging scripts rebuild their tables without USD columns, so the conversion has to run again after any rebuild. Trade-off: one extra step in the run order (staging scripts, then conversion). | @babatunde-cp |
| 2026-12-01 | **DL-27** Cost analysis uses a constant-currency basis: the dataset's fixed rates (NGN 1,600, KES 129, ZAR 18.2, GHS 15.8, EGP 49.5 per USD), as decided by the team lead. The Frankfurter market rates (DL-23) stay in `raw.fx_rates` as reference only and are not used for conversion. | Market rates only; both rate sets side by side | At the fixed rates, shipments recorded in local currency cost the same in USD per km as those recorded in USD on all 12 corridors (ratio 1.00). Converted at market rates, invoice USD differed from the ledger's USD freight by KES -0.2%, EGP -2.9%, ZAR +11.2%, NGN +17.4% and GHS +39.5% on average, and moved 10 to 20 points over the year, which would have mixed currency movement into the 19% cost increase. | @babatunde-cp |
| 2026-11-29 | **DL-28** Compare vehicle class, fleet ownership and carrier performance within individual corridors as well as across the entire network. | Rely exclusively on aggregate breach rates | Corridor characteristics and contracted SLA thresholds may influence aggregate results. Within-corridor comparisons reduce the influence of corridor composition but do not establish causality. | @jazbar9 |
| 2026-11-29 | **DL-29** Restrict preliminary model predictors to information available after vehicle and carrier allocation and before dispatch, pending scope confirmation. | Include all fields associated with SLA breaches | Prevents target leakage from actual transit times, customs holds, GPS alerts and other post-dispatch outcomes. The initial feature inventory identifies 10 preliminary eligible predictors across 75 reviewed fields. | @jazbar9 |
| 2026-11-29 | **DL-30** Require point-in-time availability validation before constructing historical operational features. | Use historical aggregates without temporal restrictions | Prevents temporal leakage from maintenance, fuel, customs, GPS and invoice records that may not have been available at prediction time. | @jazbar9 |


---

## 4. Known Limitations & Next Steps

**@Funmisho**
* **GPS events have no timestamp.** They can be counted and typed per waybill but not placed in time, which limits GPS-based delay analysis.
* **~5% of GPS events (12,480) have no metadata**, so they cannot be linked to a vehicle directly (DL-07).
* **Timezone convention is undocumented** (DL-04). Cross-border transit times may be skewed if timestamps are local to different hubs.
* **Negative hub dwell anomaly** (constant −25 min on 22,303 records) needs investigation at the source system (DL-05).
* **SLA boundary and rounding convention** of the source system is unconfirmed (e.g. whether 48.0h counts as on time).
* **Contractual treatment of damaged shipments** in SLA reporting is unconfirmed; excluded provisionally in section 2.
* **FX rates are reference rates** with carry-forward on missing days; the provider may revise historical values, and our database keeps the snapshot retrieved (DL-08, DL-23).
* **Open firewall** (DL-22) is acceptable only for a time-boxed project; production use would need private networking or an IP allow-list.
* **Small database server** (DL-18): heavy queries must run against pre-aggregated `analytics` tables.

 **@babatunde-cp**
* **The SLA targets in the ledger differ from the brief.** `sla_target_hours` is 5, 6 and 8 hours on last-mile corridors, 14 to 48 on inter-city corridors and 28 to 60 on cross-border corridors, not 24 and 48 hours. Consistent with the SLA metric definition in section 2, the ledger's per-corridor target is used.
* **GPS events are a thin sample.** They cover 249,554 waybills (about 12.5% of the ledger), and 249,108 of them have a single event, so trips cannot be traced.
* **GPS `tz_offset` does not follow event location.** Outside Lagos only about 36% of events carry the hub's own offset, and with no timestamp it cannot be applied (related to DL-04).
* **GPS `speed_kmh` and `idle_mins` look unreliable.** Their distributions are the same for every event type, and 89% of idle alerts show a speed above 5 km/h.
* **Invoices, customs and GPS cover only part of the ledger.** Invoices cover 185,000 of 1,125,401 third-party waybills, and customs covers 70,000 of 319,840 cross-border waybills. Analysis using them is based on a sample.
* **The business treatment of detention surcharges is unconfirmed.** 28,569 invoices have a surcharge larger than the billed amount.
* **Fuel cannot be linked to waybills.** It connects only through the vehicle and the date.
* **USD amounts are constant-currency, not real-market values.** Converting at fixed rates keeps cost trends free of currency movement, but it does not show what the money was worth in real markets. Market rates differ from the fixed ones by about 11% to 40% for ZAR, NGN and GHS (DL-27).
* **Customs hold time and maintenance downtime explain little.** Customs hold averages 18.8 hours for both on-time and breached shipments, and maintenance downtime and cost have the same distribution in every failure category.
* **Origin hub spelling variants remain in `staging.shipments`.** 14 spellings for 7 hubs, with about 6% of rows in lowercase, so hub-level joins to fuel need the ledger hubs standardised first.

 **@jazbar9**
* **Limited customs coverage:** Customs records cover only 21.88% of eligible cross-border shipments. Missing records must not be interpreted as zero hold duration (DL-16).
* **Limited GPS coverage and variability:** GPS events cover only 12.48% of eligible shipments, and 99.82% of GPS-referenced shipments have only one recorded event (DL-17).
* **Reporting period alignment:** The dataset reporting period must be aligned with the business case before comparing the calculated SLA compliance rate of 61.82% with the reported 74%.
* **Historical feature availability:** Missing event or completion timestamps restrict reliable point-in-time feature engineering (DL-30).
