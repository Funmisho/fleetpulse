import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st

from app.queries import (
    get_hub_legs_monthly,
    get_hub_dwell_by_origin,
    get_hub_dwell_daily_may,
    get_hub_dwell_by_corridor,
)


st.title("Hub Performance")
st.write(
    "Understand where shipment time is being spent across the journey, "
    "and how performance differs between company-owned and third-party fleets."
)

st.header("Monthly movement across journey legs")

monthly = get_hub_legs_monthly()

# Keep months in chronological order before formatting their labels.
monthly["month"] = pd.to_datetime(monthly["month"])
monthly = monthly.sort_values(["month", "ownership"])

leg_columns = {
    "avg_to_hub_hours": "Time to hub",
    "avg_hub_dwell_hours": "Hub dwell",
    "avg_hub_to_delivery_hours": "Hub to delivery",
}

company_data = (
    monthly[monthly["ownership"] == "Company_Owned"]
    .set_index("month")[list(leg_columns)]
    .rename(columns=leg_columns)
)

third_party_data = (
    monthly[monthly["ownership"] == "Third_Party_Partner"]
    .set_index("month")[list(leg_columns)]
    .rename(columns=leg_columns)
)

company_col, partner_col = st.columns(2)

with company_col:
    st.subheader("Company-owned")
    st.bar_chart(company_data, stack=True, height=350)

with partner_col:
    st.subheader("Third-party")
    st.bar_chart(third_party_data, stack=True, height=350)

st.caption(
    "Each bar stacks the independently calculated average duration of the "
    "three journey legs. Hub dwell averages exclude records with missing "
    "or invalid dwell durations. These totals are not shipment-level "
    "end-to-end averages."
)



st.divider()

st.header("Where did hub dwell increase?")

st.write(
    "Compare average third-party hub dwell before and after "
    "1 May 2026 across all origin hubs."
)

origin = get_hub_dwell_by_origin()

origin_chart = (
    origin.set_index("origin_hub")[
        ["pre_avg_dwell_hours", "post_avg_dwell_hours"]
    ]
    .rename(
        columns={
            "pre_avg_dwell_hours": "Before May",
            "post_avg_dwell_hours": "From May",
        }
    )
)

st.bar_chart(origin_chart, stack=False, height=400)

st.caption(
    "Before: 1 November 2025 to 30 April 2026. "
    "After: 1 May 2026 onwards. Third-party shipments only."
)

st.subheader("Change by origin hub")

display_origin = origin[
    [
        "origin_hub",
        "pre_shipments_with_dwell",
        "pre_avg_dwell_hours",
        "post_shipments_with_dwell",
        "post_avg_dwell_hours",
        "increase_hours",
        "increase_pct",
    ]
].copy()

display_origin = display_origin.rename(
    columns={
        "origin_hub": "Origin hub",
        "pre_shipments_with_dwell": "Before shipments",
        "pre_avg_dwell_hours": "Before May (hrs)",
        "post_shipments_with_dwell": "From May shipments",
        "post_avg_dwell_hours": "From May (hrs)",
        "increase_hours": "Increase (hrs)",
        "increase_pct": "Increase (%)",
    }
)

st.dataframe(
    display_origin.round(2),
    hide_index=True,
    use_container_width=True,
)



st.divider()

st.header("When did the increase begin?")

st.write(
    "Daily third-party hub dwell during May 2026. "
    "The date is based on when shipments arrived at the hub."
)

daily = get_hub_dwell_daily_may()

daily["arrival_date"] = pd.to_datetime(daily["arrival_date"])
daily = daily.sort_values("arrival_date").set_index("arrival_date")

daily_chart = daily[
    ["avg_dwell_hours", "median_dwell_hours"]
].rename(
    columns={
        "avg_dwell_hours": "Average dwell",
        "median_dwell_hours": "Median dwell",
    }
)

st.line_chart(daily_chart, height=350)

st.caption(
    "Average and median dwell are calculated from valid third-party "
    "dwell observations for each hub-arrival date."
)

may_10 = daily.loc[pd.Timestamp("2026-05-10")]
may_11 = daily.loc[pd.Timestamp("2026-05-11")]
may_12 = daily.loc[pd.Timestamp("2026-05-12")]

st.subheader("The change around 11 May")

col1, col2, col3 = st.columns(3)

col1.metric(
    "10 May average",
    f"{may_10['avg_dwell_hours']:.2f} hrs",
)

col2.metric(
    "11 May average",
    f"{may_11['avg_dwell_hours']:.2f} hrs",
    f"+{may_11['avg_dwell_hours'] - may_10['avg_dwell_hours']:.2f} hrs",
)

col3.metric(
    "12 May average",
    f"{may_12['avg_dwell_hours']:.2f} hrs",
)

st.caption(
    "11 May is the first observed day of the sustained increase. "
    "This identifies when the pattern appears in the data, not what caused it."
)


st.divider()

st.header("Does the increase differ by corridor?")

st.write(
    "Compare the three journey legs for third-party shipments "
    "before and after 1 May 2026, grouped by corridor type."
)

corridor = get_hub_dwell_by_corridor()

display_corridor = corridor[
    [
        "corridor_type",
        "pre_shipment_count",
        "pre_to_hub_hours",
        "pre_dwell_hours",
        "pre_hub_to_delivery_hours",
        "post_shipment_count",
        "post_to_hub_hours",
        "post_dwell_hours",
        "post_hub_to_delivery_hours",
    ]
].copy()

display_corridor = display_corridor.rename(
    columns={
        "corridor_type": "Corridor",
        "pre_shipment_count": "Before shipments",
        "pre_to_hub_hours": "Before: to hub (hrs)",
        "pre_dwell_hours": "Before: dwell (hrs)",
        "pre_hub_to_delivery_hours": "Before: hub to delivery (hrs)",
        "post_shipment_count": "From May shipments",
        "post_to_hub_hours": "From May: to hub (hrs)",
        "post_dwell_hours": "From May: dwell (hrs)",
        "post_hub_to_delivery_hours": "From May: hub to delivery (hrs)",
    }
)

st.dataframe(
    display_corridor.round(2),
    hide_index=True,
    use_container_width=True,
)

# Calculate the change in the two affected legs.
corridor_changes = corridor[
    [
        "corridor_type",
        "pre_dwell_hours",
        "post_dwell_hours",
        "pre_hub_to_delivery_hours",
        "post_hub_to_delivery_hours",
    ]
].copy()

corridor_changes["Dwell increase (hrs)"] = (
    corridor_changes["post_dwell_hours"]
    - corridor_changes["pre_dwell_hours"]
)

corridor_changes["Hub-to-delivery increase (hrs)"] = (
    corridor_changes["post_hub_to_delivery_hours"]
    - corridor_changes["pre_hub_to_delivery_hours"]
)

st.subheader("Change in journey times")

st.dataframe(
    corridor_changes[
        [
            "corridor_type",
            "Dwell increase (hrs)",
            "Hub-to-delivery increase (hrs)",
        ]
    ].rename(
        columns={"corridor_type": "Corridor"}
    ).round(2),
    hide_index=True,
    use_container_width=True,
)

