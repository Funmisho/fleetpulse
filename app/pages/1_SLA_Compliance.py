import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
import altair as alt

from app.queries import (
    get_sla_monthly,
    get_sla_corridor_comparison,
    get_sla_corridor_breaches_after,
)

st.title("Service Performance")
st.write(
    "Monitor delivery SLA compliance across company-owned "
    "and third-party partner fleets."
)

try:
    sla_df = get_sla_monthly()

    # Overall performance KPIs
    total_eligible = sla_df["eligible"].sum()
    total_breached = sla_df["breached"].sum()

    compliance_rate = (
        (total_eligible - total_breached) / total_eligible
    ) * 100

    col1, col2, col3 = st.columns(3)

    col1.metric("Eligible Shipments", f"{total_eligible:,}")
    col2.metric("SLA Breaches", f"{total_breached:,}")
    col3.metric("SLA Compliance", f"{compliance_rate:.2f}%")

    # Aggregate monthly performance by fleet
    monthly = (
        sla_df.groupby(
            ["month", "fleet_ownership"], as_index=False
        )[["eligible", "breached"]]
        .sum()
    )

    monthly["compliance_pct"] = (
        (monthly["eligible"] - monthly["breached"])
        / monthly["eligible"] * 100
    )

    # Monthly compliance by fleet ownership
    ownership_chart = monthly.pivot(
        index="month",
        columns="fleet_ownership",
        values="compliance_pct"
    )

    st.divider()
    st.subheader("Monthly SLA Compliance by Fleet")

    st.caption(
        "Percentage of eligible shipments delivered within SLA. "
        "May 2026 is shown separately as the transition month."
    )

    st.line_chart(
        ownership_chart,
        y=["Company_Owned", "Third_Party_Partner"]
    )

    # Overall monthly SLA compliance
    overall_monthly = (
        monthly.groupby("month", as_index=False)
        [["eligible", "breached"]]
        .sum()
    )

    overall_monthly["compliance_pct"] = (
        (overall_monthly["eligible"] - overall_monthly["breached"])
        / overall_monthly["eligible"] * 100
    )

    overall_chart = overall_monthly.set_index("month")[
        ["compliance_pct"]
    ]

    st.divider()
    st.subheader("Overall Monthly SLA Compliance")

    st.caption(
        "Shipment-weighted compliance across company-owned "
        "and third-party partner fleets."
    )

    st.line_chart(overall_chart)

    # Third-party corridor comparison
    corridor_df = get_sla_corridor_comparison()

    corridor_chart = corridor_df.pivot(
        index="corridor_code",
        columns="period",
        values="breach_rate_pct"
    )

    st.divider()
    st.subheader("Third-Party Breach Rate by Corridor")

    st.caption(
        "Comparison of shipment breach rates before May 2026 "
        "(Nov 2025–Apr 2026) and after May 2026 (Jun–Nov 2026). "
        "May is excluded as the transition month."
    )

    st.bar_chart(
        corridor_chart,
        x_label="Corridor",
        y_label="SLA breach rate (%)"
    )

    # Third-party breach volume by corridor
    breach_df = get_sla_corridor_breaches_after()

    breach_chart = (
        alt.Chart(breach_df)
        .mark_bar()
        .encode(
            x=alt.X(
                "breached:Q",
                title="SLA breaches"
            ),
            y=alt.Y(
                "corridor_code:N",
                sort=alt.SortField(
                    field="breached",
                    order="descending"
                ),
                title="Corridor"
            ),
            tooltip=[
                "corridor_code",
                "eligible",
                "breached"
            ]
        )
    )

    st.divider()
    st.subheader("Third-Party SLA Breaches by Corridor")

    st.caption(
        "Total eligible shipment breaches from June to November 2026, "
        "ranked from highest to lowest."
    )

    st.altair_chart(breach_chart, use_container_width=True)

except Exception as e:
    st.error(f"Unable to load service analytics: {e}")
