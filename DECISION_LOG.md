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
| 2026-11-29 | **DL-08** Local-currency amounts are converted to USD by dividing by the daily rate (quote units per 1 USD); USD amounts use a rate of 1. Missing days use the latest earlier rate (carry-forward), never a future one. `requested_date` and `rate_date` are both stored. | Monthly average rates; filling gaps with the nearest rate in either direction | Daily rates match transaction dates. Carry-forward only uses information available on that day, and keeping `rate_date` shows exactly which rows used a carried-forward rate. | @Funmisho |
| 2026-11-29 | **DL-16** Retain customs hold records in the initial EDA and document potential inconsistencies for further investigation. | Remove inconsistent records; cap hold durations at actual transit time | 6,743 of 68,223 eligible shipments with customs records have hold durations exceeding actual transit time (9.88%). Retaining records avoids unsupported corrections before confirming the business definition. | @jazbar9 |
| 2026-11-29 | **DL-17** Aggregate GPS events by waybill and distinguish routine geofence events from disruption alerts for exploratory analysis. | Count all GPS events as disruptions; join individual events directly to shipments | Shipment-level aggregation prevents duplicate shipment counts. Separating routine movement from disruption alerts supports a more meaningful delay analysis. | @jazbar9 |

---

## 2. KPI & Metric Definitions

* **Primary Business Metric: SLA compliance rate (DL-09)**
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

---

## 3. Modeling, AI & Architecture Trade-Offs

| Date | Decision | Alternatives Considered | Rationale & Trade-Off | Owner |
| :--- | :--- | :--- | :--- | :--- |
| 2026-11-26 | **DL-10** Shared store is Azure Database for PostgreSQL Flexible Server (B1ms, 32 GB, South Africa North) on the team lead's Azure account. | Supabase free (500 MB), Neon free (1 GB), MotherDuck free (3-user cap), BigQuery sandbox (no DML, 60-day table expiry) | Only option that fits ~690 MB of raw data plus two more layers, five users and a permanent showcase at no cost. Trade-off: a small server (1 vCore, 2 GB RAM), so the dashboard reads pre-aggregated `analytics` tables rather than raw data. | @Funmisho |
| 2026-11-26 | **DL-11** Three schema layers: `raw` (as received, never hand-edited) → `staging` (typed, cleaned, reconciled) → `analytics` (modelled for analysis, ML and the dashboard). | Single schema; cleaning inside each notebook | One version of the truth: a cleaning fix in staging reaches every downstream user, and raw can always be audited. Costs extra storage and one more build step. | @Funmisho |
| 2026-11-26 | **DL-12** Access roles: `fleet_reader` (read all layers, every teammate), `fleet_writer` (create/modify, data engineers only), `fleet_dashboard` (read `analytics` only, for the live app). Personal logins plus a `sandbox_<name>` schema each. `CONNECT` revoked from `PUBLIC`. Pipeline sessions and staging scripts run `SET ROLE fleet_writer`. | One shared login for everyone | Nobody can overwrite shared tables by accident, and the public dashboard credential cannot see raw or staging. Learned in practice: tables created as an individual and re-owned later miss the automatic read grant, so scripts must set the role explicitly. | @Funmisho |
| 2026-11-26 | **DL-13** Raw loads use Postgres `COPY` into `raw.<table>__loading`, swapped in atomically once complete (`src/load_utils.py`). Naming: `raw.<source name>` with the redundant `raw_` prefix dropped. | pandas `to_sql`; loading directly into the final table | `COPY` loaded the 2.03M-row ledger in minutes. A failed load never leaves a half-filled table. | @Funmisho |
| 2026-11-26 | **DL-14** Firewall allows all IPs, with SSL required and individual strong passwords. | IP allow-list per teammate | Teammates' IPs change and the hosted dashboard has no fixed IP. Wider exposure, accepted for a time-boxed project and mitigated by SSL, least-privilege roles and a read-only dashboard login. | @Funmisho |
| 2026-11-29 | **DL-15** External FX source is Frankfurter historical rates, USD base, covering EGP, GHS, KES, NGN and ZAR, stored in `raw.fx_rates`. | — | No API key needed, covers every currency in the data, and its terms permit storing the rates in our database. These are reference rates, not executable market rates. Source details: `docs/EXTERNAL_DATA.md`. | @Funmisho |
| 2026-11-29 | **DL-18** Compare vehicle class, fleet ownership and carrier performance within individual corridors as well as across the entire network. | Rely exclusively on aggregate breach rates | Corridor characteristics and contracted SLA thresholds may influence aggregate results. Within-corridor comparisons reduce the influence of corridor composition but do not establish causality. | @jazbar9 |
| 2026-11-29 | **DL-19** Restrict preliminary model predictors to information available after vehicle and carrier allocation and before dispatch, pending scope confirmation. | Include all fields associated with SLA breaches | Prevents target leakage from actual transit times, customs holds, GPS alerts and other post-dispatch outcomes. The initial feature inventory identifies 10 preliminary eligible predictors across 75 reviewed fields. | @jazbar9 |
| 2026-11-29 | **DL-20** Require point-in-time availability validation before constructing historical operational features. | Use historical aggregates without temporal restrictions | Prevents temporal leakage from maintenance, fuel, customs, GPS and invoice records that may not have been available at prediction time. | @jazbar9 |


---

## 4. Known Limitations & Next Steps

* **GPS events have no timestamp.** They can be counted and typed per waybill but not placed in time, which limits GPS-based delay analysis.
* **~5% of GPS events (12,480) have no metadata**, so they cannot be linked to a vehicle directly (DL-07).
* **Timezone convention is undocumented** (DL-04). Cross-border transit times may be skewed if timestamps are local to different hubs.
* **Negative hub dwell anomaly** (constant −25 min on 22,303 records) needs investigation at the source system (DL-05).
* **SLA boundary and rounding convention** of the source system is unconfirmed (e.g. whether 48.0h counts as on time).
* **Contractual treatment of damaged shipments** in SLA reporting is unconfirmed; excluded provisionally (DL-09).
* **FX rates are reference rates** with carry-forward on missing days; the provider may revise historical values, and our database keeps the snapshot retrieved (DL-08, DL-15).
* **Open firewall** (DL-14) is acceptable only for a time-boxed project; production use would need private networking or an IP allow-list.
* **Small database server** (DL-10): heavy queries must run against pre-aggregated `analytics` tables.
* **Limited customs coverage:** Customs records cover only 21.88% of eligible cross-border shipments. Missing records must not be interpreted as zero hold duration (DL-16).
* **Limited GPS coverage and variability:** GPS events cover only 12.48% of eligible shipments, and 99.82% of GPS-referenced shipments have only one recorded event (DL-17).
* **Reporting period alignment:** The dataset reporting period must be aligned with the business case before comparing the calculated SLA compliance rate of 61.82% with the reported 74%.
* **Historical feature availability:** Missing event or completion timestamps restrict reliable point-in-time feature engineering (DL-20).