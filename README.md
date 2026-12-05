# FleetPulse

Operational intelligence for logistics SLA monitoring, fleet cost efficiency and pre-dispatch decision-making.

Built by a five-person team for the **DaAI Build Lab 1.0** (Logistics track).

> **Status (30 Nov 2026):** Milestone 2 – Data Landscape. All six sources loaded, eight staging tables built and validated, delay-driver EDA complete, service and cost EDA in progress. Live solution to follow (Milestone 4).

---

## The business problem

A B2B freight and last-mile network runs on SLAs of **24h (urban)** and **48h (inter-city)**. Over the past quarter:

- **SLA compliance fell from 91% to 74%**, triggering contractual penalty rebates
- **Per-shipment fuel and fleet operating costs rose 19%**
- Dispatch is allocated manually, with **no predictive visibility** into corridor bottlenecks, hub transfer delays or external disruptions

**Our goal:** find the root causes of SLA breaches and cost overruns, then build a live tool that improves pre-dispatch decisions and fleet visibility.

We frame it as three connected problems: **service performance** (where and when SLAs break), **cost efficiency** (where fuel and fleet costs concentrate) and **operational decision-making** (what dispatch could know before a truck leaves).

---

## Key findings so far

*Preliminary, from initial EDA. Updated as analysis continues.*

- **Fleet ownership is the strongest breach signal found so far.** Third-party partner vehicles breach SLA on **56.64%** of shipments, against **14.41%** for company-owned vehicles, and the gap holds in all 12 corridors. ([notebook](notebooks/03_eda_delay_drivers.ipynb))
- **Overall SLA compliance across the dataset is 61.82%** (38.18% breached) over 1,949,860 eligible delivered shipments, measured against each shipment's contracted target (definition: [DL-09](DECISION_LOG.md#2-kpi--metric-definitions)). The reporting period behind the case study's 91% → 74% is still being confirmed.
- **Our breach definition is validated:** the calculated breach flag disagrees with the source system's status on only 102 shipments (0.005%).
- **Contracted SLA targets vary widely by corridor**: intra-city 5–8h, inter-city 14–48h, so the 24h/48h headline is not the whole story.
- **Distance, vehicle class and individual carriers show weak links to breaches** compared with fleet ownership.
- **Customs hold time shows no measurable link to breaches**: breach rates are flat (~42%) across all hold-duration bands.
- **Damaged shipments** make up 2.51% of shipments and are reported separately from SLA performance.
- - **Third-party freight prices rose 26% after April 2026, while company-owned costs stayed flat.** Average freight per third-party shipment went from **$174.62 to $219.46**, with the same rise in every corridor type and all six carriers, and in the same month third-party SLA compliance collapsed. ([cost findings](docs/cost/cost_findings.md))
- **Detention surcharges follow lateness:** they are charged on every breached third-party shipment (about $55 each) and never on an on-time one, so they rose 5.3 times as the third-party breach rate went from 14% to 76%. All-in cost per third-party shipment rose **43.6%**, an estimated **$54M** extra between June and November 2026.
- **The case study's 19% cost rise shows up as +14.4% (freight) to +24.6% (with detention) across the network, but not in fuel or maintenance.** Fuel price ($1.11 per litre), repair cost per event ($304) and downtime are flat, so the increase sits in third-party pricing and detention.
- **All findings are exploratory** and show association, not cause.

---

## Architecture

```
 Source files                 Azure PostgreSQL (Flexible Server)                   Consumers
 ─────────────                ──────────────────────────────────────               ─────────
 SQLite ledger    ┐
 SQLite maint.    │           ┌───────┐    ┌──────────┐    ┌───────────┐       ┌─ Notebooks (EDA, ML)
 Partner invoices ├─ Python ─▶│  raw  │──▶ │ staging  │──▶ │ analytics │ ──────┼─ Live dashboard  (M4)
 Fuel card logs   │  (COPY)   └───────┘    └──────────┘    └───────────┘       └─ n8n SLA alerts
 Customs logs     │           as received  typed, cleaned,  modelled for
 GPS events JSONL ┘           all TEXT     deduplicated     analysis & app
```

- **raw:** data exactly as received, never edited by hand
- **staging:** typed, cleaned, deduplicated and reconciled (one canonical vehicle ID, SLA metrics, fixed-rate currency conversion)
- **analytics:** modelled tables for analysis, ML and the dashboard
- **Access:** role-based: read-only for analysts, write for data engineers, and a dashboard login that can only read `analytics`

Every design choice and its trade-offs is recorded in **[DECISION_LOG.md](DECISION_LOG.md)**.

---

## Live demo

*Coming in Milestone 4.*

---

## Repository structure

```
fleetpulse/
├── src/            # database connection + raw loading scripts
├── sql/            # staging build scripts            =
├── notebooks/      # profiling and EDA
├── automation/     # n8n workflows (SLA breach alerts)
├── app/            # live solution (Milestone 4)
├── docs/           # case study, dataset notes, external data sources
├── tests/
├── DECISION_LOG.md
└── requirements.txt
```

---

## Setup

1. Create and activate a virtual environment: `python3 -m venv .venv`
2. Install dependencies: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and fill in your own database login (never commit `.env`)
4. Put the source files in `data/raw/` (see [docs/DATASET.md](docs/DATASET.md))
5. Test your connection: `python src/check_connection.py`

## Loading raw data

```bash
python src/load_sqlite.py   # raw.shipment_waybill_ledger, raw.fleet_maintenance_audit
python src/load_csv.py      # raw.third_party_partner_invoices, raw.fuel_card_dispense_logs, raw.border_customs_clearance
python src/load_jsonl.py    # raw.gps_telemetry_events
```

All loads are atomic: data goes into a temporary table and replaces the live one only when the full load succeeds.

## Building staging



```bash
# Run with the fleet_writer role so tables are owned by the group
psql "$DATABASE_URL" -f sql/staging_shipments.sql
...
```

---

## Team

| Role | GitHub |
| --- | --- |
| Team Lead & Data Engineer | [@Funmisho](https://github.com/Funmisho) |
| Data Engineer / Analyst | [@babatunde-cp](https://github.com/babatunde-cp) |
| Data Analyst | [@Cambiado02](https://github.com/Cambiado02) |
| Data Scientist | [@jazbar9](https://github.com/jazbar9) |
| AI Automation Specialist | [@benfyne](https://github.com/benfyne) |
