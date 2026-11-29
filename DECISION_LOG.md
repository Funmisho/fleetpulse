
# Decision Log

This document records significant technical, analytical and engineering decisions made during the FleetPulse project.

## Decision 001: Project Repository Setup

**Status:** Accepted

**Context:**
The project requires a collaborative environment for cross-functional development.

**Decision:**
A dedicated GitHub repository will serve as the central workspace for source code, documentation, tests and project collaboration.

**Rationale:**
- Centralised version control.
- Collaborative development through branches and pull requests.
- Transparent documentation of engineering decisions.

**Consequences:**
All team contributions will be submitted through feature branches and pull requests.
Raw datasets and sensitive credentials will not be committed.


## Decision 002: Ingesting .csv and .jsonl files

**Status:** Accepted

**Context:**
All columns load as TEXT. The metadata column is JSONB.

Empty CSV cells would be kept as empty strings, and staging decides what they mean. There are none in these files.

Missing GPS metadata is stored as NULL. The key is absent in those events, not set to null.

Each script checks the header (CSVs), field counts per row and unexpected GPS keys, and it stops the load rather than loading wrongly.

Each load compares its row count to the file, and the script exits with an error on a mismatch.

_source holds the plain file name, such as fuel_card_dispense_logs.csv

## Decision 003: creating staging.maintenance 

**Status:** Accepted

The sql script:

**Context:**

Drops and rebuilds staging.maintenance inside one transaction, so it's safe to re-run.

Casts the timestamp to timestamp and adds an incident_date column. 
Downtime becomes numeric(6,1) and cost becomes numeric(10,2), and the checks confirm the totals are unchanged by the casting.

Keeps vehicle_id exactly as recorded and adds vehicle_id_format (VEH or TRK) for easy mapping.

Adds flag_zero_downtime for the 2 rows with 0.0 hours, as a flag, not a deletion.

Carries _source and _loaded_at through, and adds a primary key, two indexes and a table comment.

Ends with a PASS/FAIL results grid: row count = raw, unique IDs, no nulls, 
totals unchanged, five categories, and no vehicle IDs missing from the ledger.

### DECISION 004: Automated SLA Breach Monitoring and Alerting

**Section:** Modeling, AI & Architecture Trade-Offs

**Owner:** @benfyne

**Context:**
FleetPulse requires a way to monitor shipment performance and notify the operations team when SLA breaches become significant. Manual database checks would delay the identification of underperforming corridors.

**Decision:**
Use n8n to automate shipment breach monitoring by connecting directly to the FleetPulse PostgreSQL database. The workflow queries `staging.shipments`, calculates SLA breach rates by `corridor_type`, and evaluates the results against a configurable threshold. Email notifications are sent when a corridor exceeds the threshold.

**Implementation details:**
- PostgreSQL is used as the data source.
- SLA breach rate is calculated using breached shipments divided by total shipments per corridor.
- A 40% threshold is used for proof-of-concept testing.
- The workflow is scheduled to run daily at 7:00 pm.
- Email is used as the notification channel.

**Consequences and limitations:**
- Reduces the need for manual database monitoring.
- Provides timely visibility into corridors with elevated breach rates.
- The 40% threshold is provisional and requires operational validation.
- The workflow on n8n currently runs on a local Windows laptop, so scheduled execution depends on the laptop and n8n remaining active.
