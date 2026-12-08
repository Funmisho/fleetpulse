# Engineering & Analytical Decision Log

**Team Name:** FleetPulse  
**Industry Track:** Logistics

> **Instructions:** Log every major data transformation and data visualization assumption, metric definition, engineering, modeling choice, and architectural trade-off here. Evaluators review this file to understand *how* your team thinks.

> **Team convention:** Every entry has an ID (`DL-NN`), numbered in sequence from DL-01, so issues and PRs can reference it. Add entries through a PR, taking the next free number. Entries point to related entries by ID (for example, "see DL-02"). Long evidence goes in `docs/`, linked from the entry.

---

## 1. Data Cleaning & Schema Decisions

| Date | Decision / Assumption | Alternatives Considered | Rationale & Impact | Owner |
| :--- | :--- | :--- | :--- | :--- |
| 2026-11-28 | **DL-01** Every staging table keeps one row per business key. Only shipments had duplicates: 30,000 exact copies removed (2,030,000 → 2,000,000 rows). Maintenance (95,000) and fuel (210,000) lost no rows. | Keep duplicates; deduplicate in raw | Duplicates would double-count shipments in every SLA and cost metric. Copies were identical, so the one kept does not matter. Raw is untouched (see DL-09). | @Funmisho, @babatunde-cp |
| 2026-11-28 | **DL-02** Both source timestamp formats are parsed and none dropped; a value matching neither fails the build. Timestamps stay timezone-naive. Hub dwell is `NULL` where negative (22,303 records, all exactly −25 min); original timestamps are kept. | Drop non-standard rows; convert to UTC by hub zone; drop or take the absolute value of negative dwell | No shipment is lost and no value is invented. The timezone convention is undocumented, so any conversion would be a guess; cross-border durations may be off. A constant −25 min points to a source error, not real dwell. | @Funmisho |
| 2026-11-28 | **DL-03** The ledger's `vehicle_id` is the canonical vehicle ID (17,994 vehicles). `TRK_#####` and `VEH-XXXXXX` are distinct vehicles, matched exactly with no crosswalk. | Build a crosswalk between the two formats | 100% of maintenance, fuel and GPS IDs match the ledger. Details: `docs/STAGING_NOTES.md`. | @Funmisho |
| 2026-11-28 | **DL-04** GPS is used as per-waybill event counts only, with routine geofence events separated from disruption alerts. The 12,480 events without `metadata` (5%) are flagged and kept for counts but excluded from vehicle attribution. | Drop events without metadata; timing aggregates; count every GPS event as a disruption | Events have no timestamp, so counts are the only valid aggregation. Coverage is thin (about 12.5% of waybills, 99.8% with a single event), and `speed_kmh` and `idle_mins` look unreliable. | @Funmisho, @babatunde-cp, @jazbar9 |
| 2026-11-29 | **DL-05** All 185,000 partner invoices are kept. The 28,569 (15%) whose detention surcharge exceeds the billed amount are flagged, not removed or capped. No combined billed-plus-detention total is created in staging. USD amounts follow DL-07. | Drop or cap those invoices; add a combined total | Billed amount equals the ledger's freight cost, so detention appears to be charged on top. How the business treats it is unconfirmed. | @babatunde-cp |
| 2026-11-29 | **DL-06** All 70,000 customs records are kept, and no "long hold" threshold is invented. Holds longer than actual transit time (6,743 of 68,223 eligible shipments, 9.88%) are documented for investigation, not corrected. | Flag holds above a threshold; remove or cap at transit time | The source is clean and the business has not defined a long hold. Avoids unsupported corrections. | @babatunde-cp, @jazbar9 |
| 2026-12-01 | **DL-07** Cost analysis uses constant-currency USD at the dataset's fixed rates per USD (NGN 1,600, KES 129, ZAR 18.2, GHS 15.8, EGP 49.5), applied on every date by `usd_conversion.sql`. Market rates stay in `raw.fx_rates` for reference only. Applies to fuel and to invoices (DL-05). | Daily or monthly market rates; both rate sets side by side | The rates are derived from the data (118,335 invoices, constant per currency), so USD figures match the ledger. Market rates differed from the ledger by −0.2% to +39.5% and moved 10 to 20 points over the year, which would mix currency movement into the 19% cost increase. | @babatunde-cp |

---

## 2. KPI & Metric Definitions

* **SLA compliance rate** = shipments with `sla_breached = false` ÷ eligible shipments (status `Delivered_On_Time` or `Delivered_SLA_Breach`, non-null transit time).
  * `sla_breached = actual_transit_hours > sla_target_hours`; equality is compliant. The contracted `sla_target_hours` overrides the 24h / 48h headline.
  * `Damaged_Exception` and `In_Transit` are excluded and damaged shipments are reported separately.
  * *Why:* this is the figure that fell from 91% to 74% and triggers penalty rebates, so everyone needs one reproducible formula.
* **Alert breach rate** = breached ÷ eligible shipments, using the same eligibility rules as the SLA compliance rate. Alerts use a 40% proof-of-concept threshold: above 40% by corridor (DL-16) and at or above 40% over seven days by fleet ownership (DL-17).
* **Transit and dwell hours:** transit = delivered − dispatch; dwell = hub departure − hub arrival, `NULL` where negative (DL-02).
* **Cost in USD:** local amount ÷ fixed rate (DL-07). Fuel cost = litres × unit price, rounded to 2 decimals (about $1.11 per litre in all five currencies).
* **Data-quality checks, not KPIs:** status–flag mismatch rate; `flag_detention_exceeds_billed` (28,569 of 185,000 invoices, DL-05).
* **GPS and maintenance:** GPS counts per waybill only (DL-04). Downtime and repair cost are used as recorded, with no outlier trimming; the 2 zero-downtime events are flagged.
* *Cost per km, downtime and utilisation metrics are still to be added by their owners.*

---

## 3. Modeling, AI & Architecture Trade-Offs

| Date | Decision | Alternatives Considered | Rationale & Trade-Off | Owner |
| :--- | :--- | :--- | :--- | :--- |
| 2026-11-26 | **DL-08** Shared store is Azure Database for PostgreSQL Flexible Server (B1ms, 32 GB, South Africa North). | Supabase, Neon and MotherDuck free tiers; BigQuery sandbox | The only no-cost option that fits ~690 MB of raw data plus two more layers, five users and a permanent showcase. Trade-off: a small server (1 vCore, 2 GB RAM), so the dashboard reads pre-aggregated `analytics` tables (DL-14). | @Funmisho |
| 2026-11-26 | **DL-09** Three layers: `raw` (exactly as received, all `TEXT`, never hand-edited) → `staging` (typed, cleaned, reconciled) → `analytics` (modelled for analysis, ML and the dashboard). Raw loads swap in atomically after header, field-count and row-count checks. Each staging script ends with a PASS/FAIL validation grid, and USD conversion runs as a separate step after staging (DL-07). | Single schema; cleaning inside notebooks; typing on load | One version of the truth: a fix in staging reaches every user, and raw can always be audited. A changed or failed file stops loudly and never leaves a half-loaded table. Cost: extra storage and build steps. | @Funmisho, @babatunde-cp |
| 2026-11-26 | **DL-10** Three roles: `fleet_reader` (read all layers), `fleet_writer` (data engineers only), `fleet_dashboard` (read `analytics` only, including future tables). Personal logins, a sandbox schema each, and `PUBLIC` connect revoked. Staging scripts run `SET ROLE fleet_writer` (DL-09). | One shared login; dashboard access to `staging`; per-table grants | Nobody overwrites shared tables by accident, and the public dashboard credential cannot see raw or staging. Learned: tables re-owned after creation miss the read grant, so scripts set the role explicitly. | @Funmisho |
| 2026-11-26 | **DL-11** Firewall allows all IPs, with SSL required and strong individual passwords. | IP allow-list per teammate | Teammate IPs change and the hosted dashboard has no fixed IP. Wider exposure is accepted for a time-boxed project, mitigated by SSL, least-privilege roles (DL-10) and a read-only dashboard login. Production would need private networking or an allow-list. | @Funmisho |
| 2026-11-29 | **DL-12** Compare vehicle class, fleet ownership and carrier within each corridor as well as network-wide. | Aggregate breach rates only | Corridor mix and SLA thresholds can distort aggregate results. Within-corridor comparison reduces this but does not prove causation. | @jazbar9 |
| 2026-11-29 | **DL-13** Model predictors are limited to information available after vehicle and carrier allocation and before dispatch. Historical features need a point-in-time availability check. Feeds the model comparison in DL-15. | Use every SLA-associated field; unrestricted historical aggregates | Prevents leakage from transit times, customs holds, GPS alerts and other post-dispatch data. 10 eligible predictors out of 75 fields reviewed. | @jazbar9 |
| 2026-12-04 | **DL-14** The dashboard reads monthly tables `analytics.sla_monthly` (month, corridor, fleet ownership) and `analytics.hub_legs_monthly` (month, origin hub, fleet ownership), built by dispatch month with the Section 2 SLA definition. Leg averages are computed independently so a `NULL` dwell (DL-02) never drops a valid leg. Read access follows DL-10. | Query `staging` directly; group by delivery month; impute negative dwell | Fits the small server (DL-08). Trade-off: reporting is anchored to dispatch month, and SLA eligibility stays provisional pending business confirmation. | @Funmisho |
| 2026-12-04 | **DL-15** Risk score is the rolling 60-day SLA breach rate by corridor and fleet ownership, chosen over logistic regression after a chronological test on 1–15 Nov 2026 (ROC AUC 0.9240, Brier 0.1100, better on all four metrics; calibration gap 0.87 pp vs 3.15 pp). 24 validated scores are published in `analytics.sla_risk_scores` as of 19 Nov 2026, readable by the dashboard role (DL-10). | Static historical rates; logistic regression; Python exports | Interpretable, simpler to maintain, and adapts to change without leakage (DL-13). Trade-offs: group-level estimates only, and a fixed snapshot with no automated refresh yet. | @jazbar9 |
| 2026-12-05 | **DL-16** Corridor-level SLA breach alert built in n8n and PostgreSQL. It calculates breach rates by `corridor_type` for eligible delivered shipments (status `Delivered_On_Time` or `Delivered_SLA_Breach`, recorded `actual_transit_hours`, valid `corridor_type`) and emails an alert when a corridor's rate is above 40%. Eligibility follows Section 2. | Manual database checks; network-wide monitoring; alerts without corridor segmentation | Shows where SLA performance needs attention instead of relying on network averages. The 40% threshold is an initial, configurable proof of concept. Needs PostgreSQL and SMTP credentials configured in n8n. | @benfyne |
| 2026-12-06 | **DL-17** Seven-day fleet ownership SLA breach alert built in n8n and PostgreSQL. It reads `analytics.sla_daily`, calculates eligible shipments, breaches and breach rate separately for Company-Owned and Third-Party Partner fleets, and emails an alert when either rate is at or above a configurable 40% threshold. Same approach as DL-16, applied to fleet ownership. | Manual database checks; network-wide alerts; corridor-level monitoring only (DL-16) | The EDA identified fleet ownership as an important breach indicator (see DL-12), and separate calculations show which group needs attention. The seven-day window tracks recent performance. The 40% threshold needs operational validation. Depends on PostgreSQL, n8n and email credentials. | @benfyne |

---

## 4. Known Limitations & Next Steps

**Source data gaps**
* **GPS is thin:** no timestamp, ~5% without metadata, about 12.5% of waybills covered, and `speed_kmh`, `idle_mins` and `tz_offset` are unreliable (DL-04).
* **Invoices and customs are samples:** invoices cover 185,000 of 1,125,401 third-party waybills (DL-05); customs covers 70,000 of 319,840 cross-border waybills, 21.88% of eligible. Missing customs records are not zero hold time (DL-06).
* **Fuel links to shipments only through vehicle and date.**
* **Hub spelling variants remain in `staging.shipments`** (14 spellings for 7 hubs, ~6% lowercase). Standardise before joining hubs to fuel.

**Open business confirmations**
* **Timezone convention** and the **−25 min dwell anomaly** need a source check (DL-02).
* **SLA boundary and rounding** (does 48.0h count as on time?) and the **treatment of damaged shipments** are unconfirmed (Section 2).
* **Detention billing** is unconfirmed (DL-05).
* **Reporting period** must be aligned with the business case before comparing the calculated 61.82% compliance with the reported 74%.
* **SLA targets differ from the brief:** ledger targets are 5–8h last-mile, 14–48h inter-city and 28–60h cross-border, not 24h and 48h. The ledger's per-corridor target is used (Section 2).
* **Risk and alert thresholds:** intervention levels and the 40% alert threshold are proof-of-concept settings that need validation with dispatch leadership (DL-15, DL-16, DL-17).

**Analytical caveats**
* **Association, not cause:** hub and ownership trends show where and when delays rose, not why (DL-12). **11 May 2026** is the first observed day of the sustained rise in hub dwell averages, not a confirmed operational change date.
* **Customs hold and maintenance downtime explain little:** customs hold averages 18.8 hours for on-time and breached shipments alike, and downtime and cost look the same in every failure category (DL-06).
* **USD is constant-currency, not real-market value:** market rates differ by about 11% to 40% for ZAR, NGN and GHS (DL-07).
* **Risk scores are a snapshot:** the test set is 16,384 shipments (1–15 Nov), no dispatches are recorded after 15 Nov, and there is no automated refresh (DL-15). Missing timestamps also limit point-in-time features (DL-13).
* **Infrastructure:** heavy queries must use `analytics` tables (DL-08), and the open firewall is acceptable only for this time-boxed project (DL-11).
* **Alerts depend on a running setup:** both run on scheduled n8n executions and need PostgreSQL connectivity and configured SMTP credentials, so continuous monitoring requires the n8n environment to stay available. The fleet ownership alert also depends on the accuracy and refresh schedule of `analytics.sla_daily` (DL-16, DL-17).
