import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
import altair as alt

from app.queries import (
    get_third_party_cost_breakdown,
    get_freight_cost_monthly,
    get_detention_monthly,
    get_third_party_breach_monthly,
    get_freight_cost_by_corridor_type,
    get_detention_by_outcome
)

st.title("Cost Performance")

st.write(
    """
    Monitor third-party freight costs and detention charges.
    Compare costs before, during and after the May 2026 transition.
    """
)

st.caption(
    "All amounts are in USD. Before: Nov 2025–Apr 2026. "
    "May: transition month. After: Jun–Nov 2026. "
    "Cost cards use partner invoices, which cover about 16% of third-party shipments."
)

cost_df = get_third_party_cost_breakdown()

if cost_df.empty:
    st.warning("No cost data is currently available.")
    st.stop()

before_rows = cost_df.loc[cost_df["period"] == "Before (Nov 2025-Apr 2026)"]
after_rows = cost_df.loc[cost_df["period"] == "After (Jun-Nov 2026)"]

if before_rows.empty or after_rows.empty:
    st.warning("Cost comparison periods are missing from the data.")
    st.stop()

before = before_rows.iloc[0]
after = after_rows.iloc[0]


def percentage_change(before_value, after_value):
    return ((after_value - before_value) / before_value) * 100


st.subheader("Third-party cost snapshot")

col1, col2, col3 = st.columns(3)

with col1:
    freight_change = percentage_change(
        before["freight_usd"],
        after["freight_usd"]
    )

    st.metric(
        "Freight per invoiced shipment",
        f"${after['freight_usd']:,.2f}",
        delta=f"{freight_change:+.1f}% vs before",
        delta_color="inverse"
    )

with col2:
    detention_change = percentage_change(
        before["detention_usd"],
        after["detention_usd"]
    )

    st.metric(
        "Detention per invoiced shipment",
        f"${after['detention_usd']:,.2f}",
        delta=f"{detention_change:+.1f}% vs before",
        delta_color="inverse"
    )

with col3:
    all_in_change = percentage_change(
        before["all_in_usd"],
        after["all_in_usd"]
    )

    st.metric(
        "All-in cost per invoiced shipment",
        f"${after['all_in_usd']:,.2f}",
        delta=f"{all_in_change:+.1f}% vs before",
        delta_color="inverse"
    )


st.divider()

st.subheader("Monthly freight cost per shipment (all shipments)")

freight_df = get_freight_cost_monthly()

freight_df["fleet_ownership"] = freight_df["fleet_ownership"].map(
    {"Company_Owned": "Company-owned", "Third_Party_Partner": "Third-party"}
)

freight_chart = (
    alt.Chart(freight_df)
    .mark_line(point=True)
    .encode(
        x=alt.X(
            "month:T",
            title="Dispatch month"
        ),
        y=alt.Y(
            "freight_usd_per_shipment:Q",
            title="Freight cost per shipment (USD)",
            scale=alt.Scale(zero=False)
        ),
        color=alt.Color(
            "fleet_ownership:N",
            title="Fleet ownership",
            scale=alt.Scale(
                domain=["Company-owned", "Third-party"],
                range=["#2563EB", "#EA580C"]
            )
        ),
        tooltip=[
            alt.Tooltip("month:T", title="Month", format="%b %Y"),
            alt.Tooltip("fleet_ownership:N", title="Fleet ownership"),
            alt.Tooltip("shipments:Q", title="Shipments", format=","),
            alt.Tooltip(
                "freight_usd_per_shipment:Q",
                title="Freight per shipment",
                format="$.2f"
            )
        ]
    )
    .properties(height=350)
)

st.altair_chart(freight_chart, use_container_width=True)

st.caption(
    "Monthly average freight cost per shipment, converted to USD "
    "using the project's fixed ledger exchange rates."
)


st.divider()

st.subheader("Monthly detention charges")

detention_df = get_detention_monthly()
breach_df = get_third_party_breach_monthly()

detention_chart = (
    alt.Chart(detention_df)
    .mark_line(point=True)
    .encode(
        x=alt.X("month:T", title="Dispatch month"),
        y=alt.Y(
            "detention_usd_per_invoice:Q",
            title="Average detention per invoice (USD)",
            scale=alt.Scale(zero=False)
        ),
        tooltip=[
            alt.Tooltip("month:T", title="Month", format="%b %Y"),
            alt.Tooltip(
                "detention_usd_per_invoice:Q",
                title="Detention per invoice",
                format="$.2f"
            ),
            alt.Tooltip(
                "pct_invoices_with_detention:Q",
                title="Invoices with detention",
                format=".1f"
            ),
            alt.Tooltip("invoices:Q", title="Invoices", format=",")
        ]
    )
    .properties(height=300)
)

st.altair_chart(detention_chart, use_container_width=True)

st.caption(
    "Average detention surcharge per partner invoice. "
    "Invoices are attributed to the shipment's dispatch month."
)

st.subheader("Third-party SLA breach rate")

breach_base = alt.Chart(breach_df).transform_calculate(
    label="format(datum.pct_breached, '.0f') + '%'"
).encode(
    x=alt.X("month:T", title="Dispatch month", axis=alt.Axis(format="%b %y")),
    y=alt.Y("pct_breached:Q", title="Eligible shipments breached (%)",
            scale=alt.Scale(domain=[0, 100])),
    tooltip=[
        alt.Tooltip("month:T", title="Month", format="%b %Y"),
        alt.Tooltip("pct_breached:Q", title="Breach rate (%)", format=".1f"),
        alt.Tooltip("eligible_shipments:Q", title="Eligible shipments", format=","),
    ],
)

breach_chart = (
    breach_base.mark_line(point=True, color="#EA580C")
    + breach_base.mark_text(dy=-10, fontSize=10).encode(text="label:N")
).properties(height=300)

st.altair_chart(breach_chart, use_container_width=True)

st.caption(
    "Percentage of eligible third-party shipments that breached SLA. "
    "This covers all eligible shipments, not just invoiced shipments."
)


st.divider()

st.subheader("Third-party cost comparison by period")

period_order = [
    "Before (Nov 2025-Apr 2026)",
    "May 2026",
    "After (Jun-Nov 2026)"
]

period_df = cost_df.melt(
    id_vars=["period"],
    value_vars=["freight_usd", "detention_usd"],
    var_name="cost_component",
    value_name="cost_usd"
)

period_df["cost_component"] = period_df["cost_component"].map({
    "freight_usd": "Freight",
    "detention_usd": "Detention"
})

period_base = alt.Chart(period_df).encode(
    x=alt.X("period:N", title="Period", sort=period_order, axis=alt.Axis(labelAngle=0)),
    y=alt.Y("cost_usd:Q", title="Average cost per invoiced shipment (USD)"),
    color=alt.Color(
        "cost_component:N",
        title="Cost component",
        scale=alt.Scale(domain=["Freight", "Detention"], range=["#475569", "#7C3AED"]),
    ),
    xOffset="cost_component:N",
    tooltip=[
        alt.Tooltip("period:N", title="Period"),
        alt.Tooltip("cost_component:N", title="Cost component"),
        alt.Tooltip("cost_usd:Q", title="Cost (USD)", format="$.2f"),
    ],
)

period_chart = (
    period_base.mark_bar()
    + period_base.mark_text(dy=-6, fontSize=10).encode(
        text=alt.Text("cost_usd:Q", format="$,.0f")
    )
).properties(height=350)

st.altair_chart(period_chart, use_container_width=True)

st.caption(
    "Average freight and detention charges per invoiced shipment. "
    "May 2026 is shown separately as the transition month."
)

st.dataframe(
    cost_df[
        [
            "period",
            "invoices",
            "freight_usd",
            "detention_usd",
            "all_in_usd",
            "pct_with_detention"
        ]
    ],
    hide_index=True,
    use_container_width=True,
    column_config={
        "period": "Period",
        "invoices": st.column_config.NumberColumn("Invoices", format="%d"),
        "freight_usd": st.column_config.NumberColumn("Freight (USD)", format="$%.2f"),
        "detention_usd": st.column_config.NumberColumn("Detention (USD)", format="$%.2f"),
        "all_in_usd": st.column_config.NumberColumn("All-in cost (USD)", format="$%.2f"),
        "pct_with_detention": st.column_config.NumberColumn(
            "Invoices with detention",
            format="%.1f%%"
        )
    }
)


st.divider()

st.subheader("Third-party freight cost by corridor type")

corridor_cost_df = get_freight_cost_by_corridor_type()

corridor_cost_df["corridor_type"] = corridor_cost_df["corridor_type"].str.replace("_", " ")

corridor_order = [
    "Cross Border Freight",
    "Inter City Linehaul",
    "Intra City LastMile"
]

corridor_base = alt.Chart(corridor_cost_df).encode(
    x=alt.X("corridor_type:N", title="Corridor type", sort=corridor_order,
            axis=alt.Axis(labelAngle=0)),
    y=alt.Y("freight_usd_per_shipment:Q", title="Freight per shipment (USD)"),
    xOffset="period:N",
    color=alt.Color(
        "period:N",
        title="Period",
        scale=alt.Scale(domain=["Before", "After"], range=["#9CA3AF", "#DC2626"]),
    ),
    tooltip=[
        alt.Tooltip("corridor_type:N", title="Corridor"),
        alt.Tooltip("period:N", title="Period"),
        alt.Tooltip("shipments:Q", title="Shipments", format=","),
        alt.Tooltip("freight_usd_per_shipment:Q", title="Freight per shipment", format="$.2f"),
    ],
)

corridor_chart = (
    corridor_base.mark_bar()
    + corridor_base.mark_text(dy=-6, fontSize=10).encode(
        text=alt.Text("freight_usd_per_shipment:Q", format="$,.0f")
    )
).properties(height=350)

st.altair_chart(corridor_chart, use_container_width=True)

st.caption(
    "Third-party freight cost per shipment before and after May 2026. "
    "May is excluded from this comparison."
)


st.divider()

st.subheader("Detention charges by shipment outcome")

outcome_df = get_detention_by_outcome()

outcome_base = alt.Chart(outcome_df).transform_calculate(
    label="format(datum.pct_with_detention, '.0f') + '%'"
).encode(
    x=alt.X("shipment_status:N", title="Shipment outcome", sort="-y",
            axis=alt.Axis(labelAngle=0)),
    y=alt.Y("pct_with_detention:Q", title="Invoices with detention (%)",
            scale=alt.Scale(domain=[0, 100])),
    tooltip=[
        alt.Tooltip("shipment_status:N", title="Shipment outcome"),
        alt.Tooltip("invoices:Q", title="Invoices", format=","),
        alt.Tooltip("pct_with_detention:Q", title="Invoices with detention (%)", format=".1f"),
        alt.Tooltip("detention_usd_when_charged:Q", title="Average detention when charged",
                    format="$.2f"),
    ],
)

outcome_chart = (
    outcome_base.mark_bar(color="#7C3AED")
    + outcome_base.mark_text(dy=-6, fontSize=10).encode(text="label:N")
).properties(height=350)

st.altair_chart(outcome_chart, use_container_width=True)

st.dataframe(
    outcome_df,
    hide_index=True,
    use_container_width=True,
    column_config={
        "shipment_status": "Shipment outcome",
        "invoices": st.column_config.NumberColumn("Invoices", format="%d"),
        "pct_with_detention": st.column_config.NumberColumn(
            "Invoices with detention",
            format="%.1f%%"
        ),
        "detention_usd_when_charged": st.column_config.NumberColumn(
            "Average detention when charged",
            format="$%.2f"
        )
    }
)

st.caption(
    "Detention is strongly associated with SLA-breached shipments in the "
    "invoiced sample. Partner invoices cover only a subset of shipments."
)


st.divider()

with st.expander("Methodology and data limitations"):
    st.markdown(
        """
        **Cost measurement**
        - All monetary values are presented in USD.
        - Shipment-ledger freight costs use fixed exchange rates
          from the project's FX conversion table.
        - Partner invoice costs use the USD amounts recorded
          in the invoice staging table.

        **Period definitions**
        - Before: November 2025 to April 2026.
        - Transition: May 2026.
        - After: June to November 2026.
        - November 2026 is a partial month.

        **Invoice coverage**
        - Partner invoices cover approximately 16% of
          third-party shipments.
        - Invoice averages should not be interpreted as
          costs across all third-party shipments.
        - Invoices are attributed to shipment dispatch month
          because invoice dates are unavailable.

        **Interpretation**
        - Detention charges are strongly associated with
          SLA-breached shipments in the invoiced sample.
        - This association does not independently establish
          the cause of the charges.
        - Cost comparisons describe observed patterns and
          should not be interpreted as proof of causation.
        """
    )
