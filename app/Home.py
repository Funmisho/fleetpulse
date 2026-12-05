import streamlit as st
import altair as alt

from app.queries import get_sla_monthly

st.set_page_config(
    page_title="FleetPulse",
    page_icon="🚚",
    layout="wide"
)

st.title("FleetPulse")
st.subheader("Logistics Performance Dashboard")

st.markdown(
    """
    **The logistics network experienced a sharp deterioration in
    third-party delivery performance from May 2026.**

    - Before May, both fleet ownership groups maintained SLA compliance
      around 85.5%.
    - Third-party compliance fell to 43.2% in May and approximately
      24.4% from June onward.
    - Company-owned fleet compliance remained stable around 85.5%.
    - Third-party hub dwell increased by approximately 6.3 hours
      across all seven origin hubs.
    """
)

st.divider()

st.subheader("The SLA Performance Gap")
st.caption(
    "Monthly percentage of eligible shipments delivered within SLA. "
    "May 2026 marks the observed transition."
)

try:
    sla_df = get_sla_monthly()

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

    headline_chart = (
        alt.Chart(monthly)
        .mark_line(point=True, strokeWidth=3)
        .encode(
            x=alt.X("month:T", title="Month"),
            y=alt.Y(
                "compliance_pct:Q",
                title="SLA Compliance (%)",
                scale=alt.Scale(domain=[0, 100])
            ),
            color=alt.Color(
                "fleet_ownership:N",
                title="Fleet Ownership",
                scale=alt.Scale(
                    domain=["Company_Owned", "Third_Party_Partner"],
                    range=["#2563EB", "#F97316"]
                )
            ),
            tooltip=[
                alt.Tooltip("month:T", title="Month"),
                alt.Tooltip("fleet_ownership:N", title="Fleet"),
                alt.Tooltip(
                    "compliance_pct:Q",
                    title="SLA Compliance",
                    format=".2f"
                )
            ]
        )
        .properties(height=400)
    )

    st.altair_chart(headline_chart, use_container_width=True)

except Exception as e:
    st.error(f"Unable to load headline analytics: {e}")
