import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import altair as alt
import pandas as pd
import streamlit as st

from app.queries import (
    get_sla_monthly,
    get_sla_corridor_comparison,
    get_sla_corridor_breaches_after,
)

# Readable names for the fleet values stored in the database
FLEET_LABELS = {
    "Company_Owned": "Company-owned",
    "Third_Party_Partner": "Third-party",
}

# Shared colours used on every page of the dashboard
FLEET_COLORS = alt.Scale(
    domain=["Company-owned", "Third-party"],
    range=["#2563EB", "#EA580C"],  # blue, orange
)
PERIOD_COLORS = ["#9CA3AF", "#DC2626"]  # before = grey, after = red

# The two comparison periods (May 2026 is the transition month, left out)
BEFORE_END = "2026-05-01"   # before period: up to 30 Apr 2026
AFTER_START = "2026-06-01"  # after period: from 1 Jun 2026


def compliance_pct(df):
    """Shipment-weighted SLA compliance (%) for a set of rows."""
    eligible = df["eligible"].sum()
    breached = df["breached"].sum()
    if eligible == 0:
        return 0.0
    return (eligible - breached) / eligible * 100


def pct_label(value):
    """Turn 85.46 into '85%' for chart labels."""
    return f"{value:.0f}%"


st.title("Service Performance")
st.write(
    "Monitor delivery SLA compliance across company-owned "
    "and third-party partner fleets."
)

try:
    sla_df = get_sla_monthly()
    sla_df["month"] = pd.to_datetime(sla_df["month"])

    # ------------------------------------------------------------------
    # Headline KPIs: before vs after
    # ------------------------------------------------------------------
    before_df = sla_df[sla_df["month"] < BEFORE_END]
    after_df = sla_df[sla_df["month"] >= AFTER_START]

    before_rate = compliance_pct(before_df)
    after_rate = compliance_pct(after_df)
    after_breaches = int(after_df["breached"].sum())

    col1, col2, col3 = st.columns(3)

    col1.metric("SLA compliance, Nov 2025–Apr 2026", f"{before_rate:.1f}%")
    col2.metric(
        "SLA compliance, Jun–Nov 2026",
        f"{after_rate:.1f}%",
        f"{after_rate - before_rate:.1f} pts",
    )
    col3.metric("SLA breaches, Jun–Nov 2026", f"{after_breaches:,}")

    st.caption("May 2026 is left out of both periods as the transition month.")

    # ------------------------------------------------------------------
    # Monthly compliance by fleet (line chart with labels)
    # ------------------------------------------------------------------
    monthly = (
        sla_df.groupby(["month", "fleet_ownership"], as_index=False)
        [["eligible", "breached"]]
        .sum()
        .sort_values("month")
    )

    monthly["compliance_pct"] = (
        (monthly["eligible"] - monthly["breached"])
        / monthly["eligible"] * 100
    )
    monthly["fleet"] = monthly["fleet_ownership"].map(FLEET_LABELS)
    monthly["month_label"] = monthly["month"].dt.strftime("%b %y")
    monthly["label"] = monthly["compliance_pct"].map(pct_label)

    month_order = list(monthly["month_label"].drop_duplicates())

    fleet_base = alt.Chart(monthly).encode(
        x=alt.X("month_label:N", title="Month", sort=month_order),
        y=alt.Y(
            "compliance_pct:Q",
            title="SLA compliance (%)",
            scale=alt.Scale(domain=[0, 100]),
        ),
        color=alt.Color("fleet:N", title="Fleet", scale=FLEET_COLORS),
        tooltip=[
            alt.Tooltip("month_label:N", title="Month"),
            alt.Tooltip("fleet:N", title="Fleet"),
            alt.Tooltip("eligible:Q", title="Eligible", format=","),
            alt.Tooltip("breached:Q", title="Breached", format=","),
            alt.Tooltip("compliance_pct:Q", title="Compliance (%)", format=".1f"),
        ],
    )

    fleet_lines = fleet_base.mark_line(point=True)

    # Company-owned labels sit above the line, third-party below,
    # so they don't overlap before May when both fleets are ~85%.
    company_labels = (
        fleet_base.transform_filter(alt.datum.fleet == "Company-owned")
        .mark_text(dy=-10, fontSize=10)
        .encode(text="label:N")
    )
    partner_labels = (
        fleet_base.transform_filter(alt.datum.fleet == "Third-party")
        .mark_text(dy=14, fontSize=10)
        .encode(text="label:N")
    )

    st.divider()
    st.subheader("Monthly SLA Compliance by Fleet")
    st.caption(
        "Percentage of eligible shipments delivered within SLA. "
        "May 2026 is the transition month between the two periods."
    )
    st.altair_chart(
        fleet_lines + company_labels + partner_labels,
        use_container_width=True,
    )

    # ------------------------------------------------------------------
    # Overall monthly compliance (single line with labels)
    # ------------------------------------------------------------------
    overall_monthly = (
        monthly.groupby(["month", "month_label"], as_index=False)
        [["eligible", "breached"]]
        .sum()
        .sort_values("month")
    )

    overall_monthly["compliance_pct"] = (
        (overall_monthly["eligible"] - overall_monthly["breached"])
        / overall_monthly["eligible"] * 100
    )
    overall_monthly["label"] = overall_monthly["compliance_pct"].map(pct_label)

    overall_base = alt.Chart(overall_monthly).encode(
        x=alt.X("month_label:N", title="Month", sort=month_order),
        y=alt.Y(
            "compliance_pct:Q",
            title="SLA compliance (%)",
            scale=alt.Scale(domain=[0, 100]),
        ),
        tooltip=[
            alt.Tooltip("month_label:N", title="Month"),
            alt.Tooltip("eligible:Q", title="Eligible", format=","),
            alt.Tooltip("breached:Q", title="Breached", format=","),
            alt.Tooltip("compliance_pct:Q", title="Compliance (%)", format=".1f"),
        ],
    )

    overall_line = overall_base.mark_line(point=True)
    overall_labels = overall_base.mark_text(dy=-10, fontSize=10).encode(
        text="label:N"
    )

    st.divider()
    st.subheader("Overall Monthly SLA Compliance")
    st.caption(
        "Shipment-weighted compliance across company-owned "
        "and third-party partner fleets."
    )
    st.altair_chart(overall_line + overall_labels, use_container_width=True)

    # ------------------------------------------------------------------
    # Third-party breach rate by corridor (grouped bars, 0–100%)
    # ------------------------------------------------------------------
    corridor_df = get_sla_corridor_comparison()

    period_labels = {"Before": "Nov 2025–Apr 2026", "After": "Jun–Nov 2026"}
    period_order = list(period_labels.values())

    corridor_df["period"] = corridor_df["period"].map(period_labels)
    corridor_df["label"] = corridor_df["breach_rate_pct"].map(pct_label)

    corridor_base = alt.Chart(corridor_df).encode(
        x=alt.X("corridor_code:N", title="Corridor"),
        xOffset=alt.XOffset("period:N", sort=period_order),
        y=alt.Y(
            "breach_rate_pct:Q",
            title="SLA breach rate (%)",
            scale=alt.Scale(domain=[0, 100]),
        ),
        color=alt.Color(
            "period:N",
            sort=period_order,
            title="Period",
            scale=alt.Scale(domain=period_order, range=PERIOD_COLORS),
        ),
        tooltip=[
            alt.Tooltip("corridor_code:N", title="Corridor"),
            alt.Tooltip("period:N", title="Period"),
            alt.Tooltip("eligible:Q", title="Eligible", format=","),
            alt.Tooltip("breached:Q", title="Breached", format=","),
            alt.Tooltip("breach_rate_pct:Q", title="Breach rate (%)", format=".1f"),
        ],
    )

    corridor_bars = corridor_base.mark_bar()
    corridor_labels = corridor_base.mark_text(dy=-6, fontSize=10).encode(
        text="label:N"
    )

    st.divider()
    st.subheader("Third-Party Breach Rate by Corridor")
    st.caption(
        "Share of eligible third-party shipments that breached SLA, "
        "Nov 2025–Apr 2026 compared with Jun–Nov 2026. "
        "May is excluded as the transition month."
    )
    st.altair_chart(corridor_bars + corridor_labels, use_container_width=True)

    # ------------------------------------------------------------------
    # Third-party breach volume by corridor (horizontal bars with labels)
    # ------------------------------------------------------------------
    breach_df = get_sla_corridor_breaches_after()

    breach_base = alt.Chart(breach_df).encode(
        x=alt.X("breached:Q", title="SLA breaches"),
        y=alt.Y(
            "corridor_code:N",
            sort=alt.SortField(field="breached", order="descending"),
            title="Corridor",
        ),
        tooltip=[
            alt.Tooltip("corridor_code:N", title="Corridor"),
            alt.Tooltip("eligible:Q", title="Eligible", format=","),
            alt.Tooltip("breached:Q", title="Breached", format=","),
        ],
    )

    breach_bars = breach_base.mark_bar()
    breach_labels = breach_base.mark_text(align="left", dx=3, fontSize=10).encode(
        text=alt.Text("breached:Q", format=",")
    )

    st.divider()
    st.subheader("Third-Party SLA Breaches by Corridor")
    st.caption(
        "Number of breached third-party shipments from June to November 2026, "
        "ranked from highest to lowest. This shows volume, not rate: "
        "busier corridors naturally have more breaches."
    )
    st.altair_chart(breach_bars + breach_labels, use_container_width=True)

except Exception as e:
    st.error(f"Unable to load service analytics: {e}")