# FleetPulse

**Operational intelligence for logistics SLA monitoring, cost efficiency and pre-dispatch decision-making.**

Built by a four-person team for **DaAI Build Lab 1.0**, Logistics Track.

---

## Deliverables

| Deliverable | Link |
|---|---|
| Walkthrough video | **[Watch the walkthrough](https://www.youtube.com/watch?v=0gMYiA8kkYg)** |
| Data analysis (live dashboard) | **[Open FleetPulse Dashboard](https://fleetpulse-dashboard.streamlit.app/)** |
| Predictive component (live risk check) | **[Open the dashboard](https://fleetpulse-dashboard.streamlit.app/)** and choose **Pre-dispatch Risk Check** in the sidebar |
| Decision log | [DECISION_LOG.md](DECISION_LOG.md) |
| Source code | [GitHub repository](https://github.com/Funmisho/fleetpulse) |

---

## The business problem

A B2B freight and last-mile delivery network operates with contractual SLA targets of **24 hours for urban deliveries** and **48 hours for inter-city deliveries**.

The case study identified three operational challenges:

- SLA compliance fell from 91% to 74%, resulting in contractual penalty rebates.
- Per-shipment fuel and fleet operating costs increased by 19%.
- Dispatch allocation remained largely manual, with limited visibility into corridor bottlenecks, hub transfer delays and operational risks.

**Our goal:** identify the patterns behind SLA breaches and cost increases, then build a solution that improves operational visibility and supports better pre-dispatch decisions.

We approached the problem through three connected areas:

1. **Service performance:** Where and when are shipments breaching their SLAs?
2. **Cost efficiency:** Where are freight and detention costs increasing?
3. **Operational decision-making:** What historical information can help teams assess risk before dispatch, and how can breaches be flagged early?

---

## The solution

FleetPulse is a data platform and interactive dashboard built around a PostgreSQL analytical database.

It transforms raw logistics data into structured analytical datasets and presents the results through a publicly accessible Streamlit application. Two further components support operational decisions: a pre-dispatch risk check and automated SLA breach alerts.

### Live dashboard

[**Open FleetPulse Dashboard →**](https://fleetpulse-dashboard.streamlit.app/)

The dashboard has a home page with an executive summary and four views:

| Page | What it covers |
|---|---|
| Service Performance | SLA compliance trends, fleet comparisons and corridor breach analysis |
| Hub Performance | Time spent travelling to hubs, at hubs and from hubs to delivery |
| Cost Performance | Freight costs, detention charges and cost comparisons across periods |
| Pre-dispatch Risk Check | Estimated SLA breach risk for a chosen corridor and fleet ownership |

### Pre-dispatch risk check (predictive component)

On the **Pre-dispatch Risk Check** page, a dispatcher picks a corridor and fleet ownership and sees the estimated SLA breach risk, how it ranks among all 24 combinations, and how far it sits from the network average.

- **Method:** a rolling 60-day historical breach rate by corridor and fleet ownership.
- **Validation:** tested on a chronological hold-out of 16,384 shipments. It was compared with a logistic regression challenger and performed better (ROC AUC 0.9240 against 0.9227; Brier score 0.1100 against 0.1117), so the simpler method was kept.
- **Publication:** scores are stored in `analytics.sla_risk_scores`.
- **Limits:** the published scores are a fixed snapshot as of 19 November 2026 and are not refreshed automatically. They are estimates from historical patterns, not guarantees for an individual shipment. Risk categories such as high or low have not been defined or validated with dispatch leadership, so none are shown.

### SLA breach alerts (automation component)

Two n8n workflows monitor SLA breach rates and send email alerts when a threshold is reached:

- **Corridor alert:** daily check of breach rate by corridor, alerting above 40%.
- **Seven-day ownership alert:** breach rate by fleet ownership over seven days, alerting at or above 40%.

The workflows are rule-based automation (SQL query, threshold check, email). They do not use machine learning or a language model. The 40% threshold is a proof-of-concept setting. They were developed and run on a local n8n installation, so a recorded demo is provided instead of a hosted instance. Setup details are in [automation/README.md](automation/README.md).

---

## Key findings

The analysis covers shipments dispatched between November 2025 and November 2026. November 2026 is a partial month.

### 1. Service performance

- Overall SLA compliance was approximately **61.82%** across 1,949,860 eligible shipments.
- The decline is a step change, not a gradual slide. Monthly compliance held at about 85.5% until April 2026, then fell sharply from May.
- Third-party SLA compliance fell from approximately 85.5% before May 2026 to approximately 24.5% afterwards.
- Company-owned fleet compliance stayed broadly stable at approximately 85%.
- Eleven of twelve third-party corridors experienced substantial increases in breach rates after May 2026. COR-LAG-KAN was the exception, with a post-May third-party SLA breach rate of approximately 6%. The underlying reason for its different performance remains unknown and would require further operational investigation.

### 2. Hub performance

- Third-party hub dwell increased by approximately **6.3 hours** across all seven origin hubs.
- Daily dwell data shows the first sustained increase around 11 May 2026.
- Time from dispatch to hub remained broadly unchanged.
- Time spent at the hub and travelling from the hub to delivery both increased.

The deterioration was not confined to a single origin hub or corridor type.

### 3. Cost performance

- Third-party shipment-ledger freight cost increased from **$174.62 to $219.46 per shipment**, approximately 25.7%. Company-owned freight cost stayed flat.
- Partner invoice detention charges increased from **$7.84 to $41.60 per invoiced shipment**.
- Within the invoiced sample, detention was charged on late third-party shipments and not on on-time ones, so it rose in line with the breach rate.
- Combined freight and detention increased from **$181.35 to $260.34 per invoiced shipment**, approximately 43.6%.
- Fuel prices and maintenance cost indicators remained broadly stable.
- **Relation to the case study's 19% figure:** across the whole network, per-shipment cost rose by about 14.4% (freight only) to about 24.6% (freight plus detention), which brackets the 19% reported in the brief.

Partner invoices cover approximately 16% of third-party shipments. Invoice-based averages therefore represent an observed sample, not the entire third-party fleet. Who the detention is billed to and what triggers it are unconfirmed. Full findings and reproducing queries are in [docs/cost/](docs/cost/).

### 4. Historical risk assessment

See the pre-dispatch risk check above. Highest and lowest scoring corridor and fleet combinations can be explored on the dashboard.

**Interpretation:** these findings identify when and where performance changed. They establish observed associations, not definitive causes.

---

## Architecture

```text
             Source Data
                 |
                 v
          Python Ingestion
                 |
                 v
       Azure Database for
        PostgreSQL Flexible
              Server
                 |
          +------+------+
          |      |      |
          v      v      v
         raw  staging analytics
                         |
              +----------+----------+
              |                     |
              v                     v
        Streamlit App          n8n alerts
              |                     |
              v                     v
     FleetPulse Dashboard     Email notifications
```

### Data architecture

- **Raw:** source data loaded into PostgreSQL with source-level lineage.
- **Staging:** typed, cleaned, deduplicated and reconciled datasets, including canonical vehicle identifiers and SLA metrics.
- **Analytics:** aggregated and modelled datasets for dashboard reporting, risk scores and alerts.

### Technology stack

| Area | Technology |
|---|---|
| Programming | Python |
| Data manipulation | Pandas |
| Database | Azure Database for PostgreSQL Flexible Server |
| Database access | SQLAlchemy, psycopg |
| Data transformation | PostgreSQL SQL |
| Risk analysis | scikit-learn (challenger model evaluation) |
| Dashboard | Streamlit |
| Visualisation | Altair |
| Alert automation | n8n, SMTP email |
| Deployment | Streamlit Community Cloud |
| Version control | Git and GitHub |

### Deployment and access

The public Streamlit application connects directly to Azure Database for PostgreSQL.

Database access is separated by role:

- `fleet_writer`: responsible for database transformations and writes.
- `fleet_reader`: read-only access required for EDA.
- `fleet_dashboard`: read-only access required by the dashboard.

The dashboard uses database credentials stored in Streamlit Secrets, not credentials committed to the repository.

---

## Repository structure

```text
fleetpulse/
├── app/
│   ├── Home.py
│   ├── database.py
│   ├── queries.py
│   └── pages/
│       ├── 1_SLA_Compliance.py
│       ├── 2_Hubs.py
│       ├── 3_Cost_Performance.py
│       └── 4_Risk_Scores.py
│
├── automation/        # n8n SLA breach alert workflows
├── src/
│   ├── external/
│   └── sql/
│       ├── staging/
│       └── analytics/
│
├── notebooks/
├── docs/
├── DECISION_LOG.md
├── requirements.txt
└── README.md
```

---

## Running locally

### Prerequisites

- Python 3.12 or a compatible version.
- PostgreSQL database with the FleetPulse schemas and tables.
- Access to the required source datasets for full pipeline reproduction.

### 1. Clone the repository

```bash
git clone https://github.com/Funmisho/fleetpulse.git
cd fleetpulse
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows:

```bash
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure database credentials

Copy `.env.example` to `.env` and provide your database connection details:

```env
PGHOST=your-postgres-host
PGPORT=5432
PGDATABASE=fleetpulse
PGUSER=your-database-user
PGPASSWORD=your-password
PGSSLMODE=require
DATA_DIR=data/raw
```

Never commit `.env` or expose database credentials.

### 5. Launch the dashboard

```bash
python -m streamlit run app/Home.py
```

The application will be available at the local Streamlit address displayed in your terminal.

For full data pipeline reproduction, refer to the ingestion scripts, SQL transformations and documentation under `src/` and `docs/`.

---

## Methodology and decisions

Important analytical and engineering decisions are documented in [DECISION_LOG.md](DECISION_LOG.md).

Some important considerations:

- SLA compliance excludes damaged exceptions from the eligible shipment denominator.
- SLA breaches are calculated against each shipment's contracted target.
- May 2026 is treated as a transition month in the main before-and-after service and cost comparisons.
- Hub analysis compares the period before May with the period from May, including May in its later period.
- Fixed exchange rates are used for operational cost comparisons.
- Partner invoices are attributed to shipment dispatch month because invoice dates are unavailable.
- Invoice-based cost findings represent approximately 16% of third-party shipments.
- November 2026 is a partial month.

---

## Limitations

- The analysis describes observed patterns and associations. It does not establish why partner shipments slowed at and after the hubs from May 2026.
- Detention and all-in cost figures rely on the invoiced sample (about 16% of third-party shipments).
- Risk scores are a fixed historical snapshot with no automated refresh, and operational risk thresholds are not yet defined.
- The alert workflows run on a local n8n installation and need a hosted instance for continuous operation.

---

## Team

| Role | GitHub |
|---|---|
| Team Lead & Data Engineer | [@Funmisho](https://github.com/Funmisho) |
| Data Engineer / Analyst | [@babatunde-cp](https://github.com/babatunde-cp) |
| Data Scientist / Analyst| [@jazbar9](https://github.com/jazbar9) |
| AI Automation Specialist | [@benfyne](https://github.com/benfyne) |

---

**Built for DaAI Build Lab 1.0.**