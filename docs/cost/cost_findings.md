# Cost Page: Findings

Scope: third-party shipments, before and after May 2026. All amounts are in USD at the ledger's fixed exchange rates (DL-27), so currency movement cannot affect the comparison. "Before" is shipments dispatched Nov 2025 to Apr 2026. "After" is Jun to Nov 2026. May 2026 is the transition month and is shown separately.

## Finding 1: Third-party freight prices rose about 26% after April, and company-owned costs did not move

Average freight cost per third-party shipment went from **$174.62 to $219.46 (+25.7%)**. Company-owned shipments went from $174.75 to $174.53 (-0.1%).

The rise is the same everywhere it could hide:
- Cross-border +25.4%, inter-city +25.4% and last-mile +25.7%, so it is not a change in the mix of routes.
- Every one of the six third-party carriers moved from about $172 to $175 per shipment up to $217 to $221, so it is not one carrier.

![Freight cost per shipment by month and fleet](chart1_freight_per_shipment.png)

## Finding 2: Detention is a lateness charge, so the cost problem and the service problem are one problem

Detention is charged on **100% of third-party shipments that breach their SLA and 0% of those delivered on time**, at about $55 each, and that amount did not change. Detention per invoice rose from **$7.84 to $41.60 (5.3 times)** only because the breach rate rose from 14.4% to 75.6%. The share of invoices carrying detention moved in step: 14.2% to 75.7%.

Including detention, the cost of a third-party shipment rose from **$181.35 to $260.34 (+43.6%)**.

Estimated extra third-party cost, Jun to Nov 2026, compared with the pre-May position:
- About **$31.2 million** from the higher freight prices.
- About **$22.8 million** from extra detention (415,030 more breaches than the pre-May rate would produce, at about $55 each).
- About **$54 million in total, roughly $9 million a month.**

![Detention charges follow lateness](chart2_detention_follows_lateness.png)

![What makes up the rise in third-party cost per shipment](chart3_cost_per_shipment_breakdown.png)

## Finding 3: The 19% rise shows up in direction and size range, but not in fuel or fleet operating costs

No single definition reproduces exactly 19%. Network-wide cost per shipment (company-owned and third-party together), Nov to Apr against Jun to Nov, rose:
- **+14.4%** counting freight alone.
- **+24.6%** counting freight and detention.

The brief's 19% sits inside that range. Quarter over quarter, freight plus detention rose 15.2% (Q1 to Q2) and 8.1% (Q2 to Q3).

Fuel and maintenance did not drive it:
- Fuel price per litre is flat at $1.115, and the average fill is flat ($197.9 before, $197.6 after).
- Repair cost per maintenance event is flat ($304.7 before, $303.4 after), and so is downtime per event (13.65 hours before, 13.73 after).

The increase sits in third-party freight prices and detention.

## What this means for the business

- Third-party carriers are now both **more expensive** (+26% on freight) and **less reliable** (breach rate 14% to 76%), and the timing is identical (May 2026).
- Each avoided third-party breach saves about $55 of detention, so fixing lateness reduces cost directly.
- Suggested actions for leadership, to be confirmed with the evidence: review the third-party rate card, route time-critical and last-mile work to the company fleet while carriers recover, and ask what changed with third-party carriers in May.

## Caveats

- Detention and all-in costs come from the 185,000 invoices, which are about 16% of third-party shipments, at a steady 16 to 17% every month. The extra-cost estimate applies the observed rule (detention on every breach, about $55) to all third-party shipments.
- Invoices carry no date, so each is placed in the month its shipment was dispatched.
- Shipment volume grew about 20 times between Nov 2025 and Aug 2026, so the analysis uses per-shipment rates and not totals. The fuel and maintenance logs did not grow with volume, so fuel or maintenance cost per shipment is not meaningful here.
- Nov 2025 is the first month of a volume ramp and Nov 2026 is a partial month.
- Fixed rates measure operations, not real-market value. Market rates would change the dollar level for GHS, NGN and ZAR (DL-27).

## How to reproduce

Every figure and chart comes from the queries in `cost_analysis_queries.sql` in this folder. Run the staging scripts and `usd_conversion.sql` first, then run each query on its own (pgAdmin shows only the last result grid). Chart 1 uses Q1, chart 2 uses Q2 and Q3, and chart 3 uses Q5. Q4 gives the detention rule by shipment outcome and Q6 gives the corridor-type check in finding 1.
