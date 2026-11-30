# FleetPulse Shipment Breach Alert

## Overview
This n8n workflow monitors shipment SLA performance using data from the FleetPulse PostgreSQL database. It calculates breach rates by corridor and sends an email alert when a corridor exceeds the configured threshold of 40%.

The calculation considers only:
- Shipments with status `Delivered_On_Time` or `Delivered_SLA_Breach`.
- Shipments with a recorded `actual_transit_hours`.
- Shipments with a valid `corridor_type`.

## Workflow
1. Schedule Trigger: Runs daily at 7:00 pm.
2. PostgreSQL: Retrieves eligible shipment records and calculates breach rates by corridor.
3. IF: Checks whether the breach rate exceeds 40%.
4. Send Email: Sends an alert for corridors exceeding the threshold.

The 40% threshold is for proof-of-concept testing and can be adjusted.

## Import Instructions
1. Open n8n.
2. Select **Import from File**.
3. Choose `fleetpulse_shipment_breach_alert.json`.
4. Configure the required credentials.
5. Review the schedule and threshold before activating the workflow.

## Required Credentials

**PostgreSQL**
- Host
- Port
- Database name
- Username
- Password
- SSL configuration, where required

**SMTP**
- SMTP host
- Port
- Username
- Password or app password
- Approved sender and recipient email addresses

Credentials must be configured separately in n8n. Do not include passwords or private account details in this repository.

## Hosting Note
The workflow was developed and tested using a local n8n installation. Scheduled executions require the host computer to remain powered on, connected to the internet and running n8n.
