import altair as alt
import pandas as pd
import streamlit as st

from app.queries import (
    get_sla_monthly,
    get_hub_dwell_by_origin,
    get_third_party_cost_breakdown,
)

st.set_page_config(
    page_title="FleetPulse",
    page_icon="🚚",
    layout="wide"
)

# Shared labels and colours used on every page of the dashboard
FLEET_LABELS = {
    "Company_Owned": "Company-owned",
    "Third_Party_Partner": "Third-party",
}
FLEET_COLORS = alt.Scale(
    domain=["Company-owned", "Third-party"],
    range=["#2563EB", "#EA580C"],  # blue, orange
)

# Comparison periods (May 2026 is the transition month, left out)
BEFORE_END = "2026-05-01"   # before: Nov 2025 to Apr 2026
AFTER_START = "2026-06-01"  # after: Jun to Nov 2026


def compliance_pct(df):
    """Shipment-weighted SLA compliance (%) for a set of rows."""
    eligible = df["eligible"].sum()
    if eligible == 0:
        return 0.0
    return (eligible - df["breached"].sum()) / eligible * 100


def weighted_avg(df, value_col, weight_col):
    """Average of per-hub values, weighted by shipment count."""
    weights = df[weight_col].sum()
    if weights == 0:
        return 0.0
    return (df[value_col] * df[weight_col]).sum() / weights


# ----------------------------------------------------------------------
# Header and problem statement
# ----------------------------------------------------------------------
st.title("🚚 FleetPulse")
st.subheader("Logistics Performance Dashboard")

st.write(
    "SLA compliance across the delivery network has fallen while fleet "
    "and freight costs per shipment have risen. FleetPulse investigates "
    "**when** performance changed, **which part of the network** it "
    "affected, and **where in the journey** the time is being lost."
)

st.divider()

# ----------------------------------------------------------------------
# Headline numbers (calculated from the data, not typed in)
# ----------------------------------------------------------------------
st.subheader("At a glance")
st.caption(
    "Before: Nov 2025–Apr 2026. After: Jun–Nov 2026. "
    "May 2026 is the transition month and is left out of both periods."
)

col1, col2, col3, col4 = st.columns(4)

try:
    sla_df = get_sla_monthly()
    sla_df["month"] = pd.to_datetime(sla_df["month"])

    third_party = sla_df[sla_df["fleet_ownership"] == "Third_Party_Partner"]
    company = sla_df[sla_df["fleet_ownership"] == "Company_Owned"]

    tp_before = compliance_pct(third_party[third_party["month"] < BEFORE_END])
    tp_after = compliance_pct(third_party[third_party["month"] >= AFTER_START])
    co_before = compliance_pct(company[company["month"] < BEFORE_END])
    co_after = compliance_pct(company[company["month"] >= AFTER_START])

    col1.metric(
        "Third-party SLA compliance (after)",
        f"{tp_after:.1f}%",
        f"{tp_after - tp_before:.1f} pts vs before",
    )
    col2.metric(
        "Company-owned SLA compliance (after)",
        f"{co_after:.1f}%",
        f"{co_after - co_before:+.1f} pts vs before",
        delta_color="off",
    )
except Exception as e:
    sla_df = None
    col1.error(f"Unable to load SLA figures: {e}")

try:
    hubs = get_hub_dwell_by_origin()
    dwell_before = weighted_avg(hubs, "pre_avg_dwell_hours", "pre_shipments_with_dwell")
    dwell_after = weighted_avg(hubs, "post_avg_dwell_hours", "post_shipments_with_dwell")

    col3.metric(
        "Third-party hub dwell (from May)",
        f"{dwell_after:.1f} hrs",
        f"{dwell_after - dwell_before:+.1f} hrs vs before",
        delta_color="inverse",
    )
except Exception as e:
    col3.error(f"Unable to load hub figures: {e}")

try:
    cost_df = get_third_party_cost_breakdown()
    before_cost = cost_df.loc[cost_df["period"] == "Before (Nov 2025-Apr 2026)", "all_in_usd"]
    after_cost = cost_df.loc[cost_df["period"] == "After (Jun-Nov 2026)", "all_in_usd"]

    if not before_cost.empty and not after_cost.empty:
        cost_change = (after_cost.iloc[0] - before_cost.iloc[0]) / before_cost.iloc[0] * 100
        col4.metric(
            "Third-party all-in cost per invoiced shipment",
            f"${after_cost.iloc[0]:,.2f}",
            f"{cost_change:+.1f}% vs before",
            delta_color="inverse",
            help="Partner invoice sample, about 16% of third-party shipments.",
        )
except Exception as e:
    col4.error(f"Unable to load cost figures: {e}")

# ----------------------------------------------------------------------
# Headline chart with the May transition marked
# ----------------------------------------------------------------------
st.divider()
st.subheader("The SLA performance gap")
st.caption("Monthly percentage of eligible shipments delivered within SLA, by fleet.")

if sla_df is not None:
    monthly = (
        sla_df.groupby(["month", "fleet_ownership"], as_index=False)
        [["eligible", "breached"]]
        .sum()
        .sort_values("month")
    )
    monthly["compliance_pct"] = (
        (monthly["eligible"] - monthly["breached"]) / monthly["eligible"] * 100
    )
    monthly["fleet"] = monthly["fleet_ownership"].map(FLEET_LABELS)

    lines = (
        alt.Chart(monthly)
        .mark_line(point=True, strokeWidth=3)
        .encode(
            x=alt.X("month:T", title="Month", axis=alt.Axis(format="%b %y")),
            y=alt.Y(
                "compliance_pct:Q",
                title="SLA compliance (%)",
                scale=alt.Scale(domain=[0, 100]),
            ),
            color=alt.Color("fleet:N", title="Fleet", scale=FLEET_COLORS),
            tooltip=[
                alt.Tooltip("month:T", title="Month", format="%b %Y"),
                alt.Tooltip("fleet:N", title="Fleet"),
                alt.Tooltip("eligible:Q", title="Eligible", format=","),
                alt.Tooltip("compliance_pct:Q", title="SLA compliance (%)", format=".1f"),
            ],
        )
    )

    marker_df = pd.DataFrame({"month": [pd.Timestamp("2026-05-01")]})
    marker = (
        alt.Chart(marker_df)
        .mark_rule(strokeDash=[4, 4], color="#6B7280")
        .encode(x="month:T")
    )
    marker_label = (
        alt.Chart(marker_df)
        .mark_text(align="left", dx=5, color="#6B7280", fontSize=11)
        .encode(
            x="month:T",
            y=alt.value(12),
            text=alt.value("May 2026: transition"),
        )
    )

    st.altair_chart(
        (lines + marker + marker_label).properties(height=400),
        use_container_width=True,
    )

# ----------------------------------------------------------------------
# Key findings
# ----------------------------------------------------------------------
st.divider()
st.subheader("Key findings")

st.markdown(
    """
1. **The drop is confined to third-party fleets.** Company-owned compliance
   stayed flat all year, while third-party compliance collapsed from May 2026.
2. **The decline is widespread across third-party corridors.** Eleven of twelve
   corridors experienced substantial increases in breach rates after May 2026.
   This suggests the problem extends beyond an isolated corridor, although the
   data does not establish its cause.
3. **The time is lost at and after the hub.** Time from dispatch to hub is
   unchanged. Hub dwell and hub-to-delivery time both roughly doubled,
   across all seven origin hubs.
4. **The change starts around 11 May 2026.** Daily dwell data shows a
   sustained step up from that date. The data shows *when*, not *why*.
5. **Delays carry a cost.** In the invoiced sample, detention charges are
   strongly associated with SLA-breached shipments.
"""
)

# ----------------------------------------------------------------------
# Page guide
# ----------------------------------------------------------------------
st.divider()
st.subheader("Explore the dashboard")
st.caption("Use the sidebar to open each page.")

g1, g2, g3, g4 = st.columns(4)

with g1:
    st.markdown("**Service Performance**")
    st.write("SLA compliance by month and fleet, and breach rates by corridor.")
with g2:
    st.markdown("**Hub Performance**")
    st.write("Where in the journey time is spent, and when hub dwell increased.")
with g3:
    st.markdown("**Cost Performance**")
    st.write("Freight and detention costs before, during and after May 2026.")
with g4:
    st.markdown("**SLA Risk Scores**")
    st.write("Historical breach risk by corridor and fleet, for pre-dispatch checks.")

# ----------------------------------------------------------------------
# Data notes
# ----------------------------------------------------------------------
st.divider()

with st.expander("About the data"):
    st.markdown(
        """
        - **Coverage:** shipments dispatched November 2025 to November 2026.
          November 2026 is a partial month.
        - **Periods:** before = Nov 2025–Apr 2026, transition = May 2026,
          after = Jun–Nov 2026. Hub Performance compares before May with
          *from* May, so May is included in its "after" figures.
        - **Currency:** all costs are in USD, converted using the fixed
          exchange rates recorded in the shipment ledger.
        - **Invoices:** partner invoices cover about 16% of third-party
          shipments, so invoice-based costs are a sample, not the full picture.
        - **Interpretation:** findings describe observed patterns.
          They identify when and where performance changed, not what caused it.

        Source code, methodology and decision log:
        [github.com/Funmisho/fleetpulse](https://github.com/Funmisho/fleetpulse)
        """
    )