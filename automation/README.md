# FleetPulse Automation

This directory contains n8n workflows developed for automated SLA monitoring and operational alerts within the FleetPulse logistics analytics project.

The workflows connect to the FleetPulse PostgreSQL database, retrieve shipment performance metrics, evaluate SLA breach conditions and send email notifications to support operational monitoring.

## Available Workflows

| Workflow | Description |
|---|---|
| `fleetpulse_shipment_breach_alert.json` | Monitors shipment SLA breach rates across corridors and sends alerts when the configured threshold is exceeded. |
| `fleetpulse_7day_ownership_sla_alert.json` | Monitors seven-day SLA breach rates by fleet ownership category and sends alerts when either category reaches or exceeds the configured threshold. |

---

## 1. Corridor-Level Shipment Breach Alert

### Overview

This n8n workflow monitors shipment SLA performance using data from the FleetPulse PostgreSQL database. It calculates breach rates by corridor and sends an email alert when a corridor exceeds the configured threshold of 40%.

The calculation considers only:

- Shipments with status `Delivered_On_Time` or `Delivered_SLA_Breach`.
- Shipments with a recorded `actual_transit_hours`.
- Shipments with a valid `corridor_type`.

### Workflow Process

1. **Schedule Trigger:** Runs daily at 7:00 PM.
2. **PostgreSQL:** Retrieves eligible shipment records and calculates breach rates by corridor.
3. **IF:** Checks whether the breach rate exceeds 40%.
4. **Send Email:** Sends an alert for corridors exceeding the threshold.

The 40% threshold is configured for proof-of-concept testing and can be adjusted.

### Import Instructions

1. Open n8n.
2. Select **Import from File**.
3. Choose `fleetpulse_shipment_breach_alert.json`.
4. Configure the required credentials.
5. Review the schedule and threshold before activating the workflow.

---

## 2. Seven-Day Fleet Ownership SLA Breach Alert

### Overview

This n8n workflow monitors SLA performance across the two fleet ownership categories:

- Company-Owned
- Third-Party Partner

It retrieves daily SLA metrics from the FleetPulse PostgreSQL analytics layer and calculates the number of eligible shipments, breached shipments and breach rate over a seven-day reporting period.

An email notification is automatically sent when either fleet ownership category reaches or exceeds the configured 40% breach threshold.

### Data Source

The workflow queries the PostgreSQL analytics table:

`analytics.sla_daily`

The query retrieves:

- Fleet ownership category.
- Total eligible shipments.
- Total breached shipments.
- SLA breach rate as a percentage.

Both fleet ownership categories are included in the results, even when no matching records are available for the reporting period.

### Workflow Process

1. **Schedule Trigger:** Initiates the workflow automatically.
2. **PostgreSQL:** Retrieves and aggregates seven-day SLA metrics for both fleet ownership categories.
3. **IF:** Evaluates whether the breach rate is greater than or equal to 40%.
4. **Send Email:** Sends an email alert when a category meets or exceeds the configured threshold.

### Monitoring Configuration

| Parameter | Configuration |
|---|---|
| Monitoring period | 7 days |
| Alert threshold | 40% |
| Comparison operator | Greater than or equal to |
| Fleet categories | Company-Owned and Third-Party Partner |
| Data source | `analytics.sla_daily` |
| Notification method | Email |

The threshold is configurable and intended for proof-of-concept monitoring.

### Import Instructions

1. Open n8n.
2. Select **Import from File**.
3. Choose `fleetpulse_7day_ownership_sla_alert.json`.
4. Configure the required PostgreSQL and email credentials.
5. Review the reporting date, schedule and threshold.
6. Test the workflow and confirm that the email notification works before activating it.

---

## Required Credentials

The workflows require the following credentials to be configured separately in n8n.

### PostgreSQL

- Host
- Port
- Database name
- Username
- Password
- SSL configuration, where required

### SMTP

- SMTP host
- Port
- Username
- Password or app password
- Approved sender and recipient email addresses

Credentials must be configured separately in n8n. Do not include passwords, API keys or private account details in this repository.

---

## Technologies Used

- **n8n:** Workflow automation and execution.
- **PostgreSQL:** Database queries and SLA metric retrieval.
- **SQL:** Shipment aggregation and breach-rate calculations.
- **SMTP:** Automated email notifications.

---

## Hosting and Execution Notes

The workflows were developed and tested using a local n8n installation.

Scheduled executions require the host computer to remain powered on, connected to the internet and running n8n.

For continuous automated execution, the workflows must run on an appropriately hosted n8n instance.

---

## Security Considerations

- Do not commit database passwords or SMTP credentials.
- Configure credentials directly within n8n.
- Use appropriate database permissions for workflow access.
- Avoid exposing sensitive operational or shipment information in public email notifications.
