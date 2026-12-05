import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
from app.queries import get_sla_risk_scores
import altair as alt

st.set_page_config(
    page_title="SLA Risk Scores",
    page_icon="⚠️",
    layout="wide"
)

st.title("SLA Risk Scores")
st.caption(
    "Historical SLA risk scores by corridor and fleet ownership. "
    "Based on a 60-day rolling historical baseline. "
    "Latest published snapshot: 19 November 2026."
)

try:
    df = get_sla_risk_scores()

    if df.empty:
        st.warning("No risk score records are available.")
        st.stop()

    corridors = sorted(df["corridor_code"].unique())
    ownerships = sorted(df["fleet_ownership"].unique())

    col1, col2 = st.columns(2)

    with col1:
        selected_corridor = st.selectbox(
            "Select corridor",
            corridors
        )

    with col2:
        selected_ownership = st.selectbox(
            "Select fleet ownership",
            ownerships
        )

    selected_score = df[
        (df["corridor_code"] == selected_corridor)
        & (df["fleet_ownership"] == selected_ownership)
    ]

    if selected_score.empty:
        st.warning("No score found for this selection.")
    else:
        score = selected_score.iloc[0]

        st.divider()
        st.subheader("Selected Corridor Risk")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Historical Risk Score",
            f"{score['risk_score']:.1%}"
        )

        col2.metric(
            "Historical Shipments",
            f"{score['historical_shipments']:,}"
        )

        col3.metric(
            "Historical Breaches",
            f"{score['historical_breaches']:,}"
        )

        st.caption(
            f"Snapshot: {score['score_date']} | "
            f"Historical window: {score['window_days']} days | "
            f"Method: {score['model_name']}"
        )

    st.divider()
    st.subheader("Risk Score Comparison")

    chart_data = df.sort_values("risk_score", ascending=False)

    chart = (
        alt.Chart(chart_data)
        .mark_bar()
        .encode(
            x=alt.X(
                "risk_score:Q",
                title="Historical Risk Score",
                axis=alt.Axis(format="%")
            ),
            y=alt.Y(
                "corridor_code:N",
                title="Corridor",
                sort=alt.EncodingSortField(
                    field="risk_score",
                    op="max",
                    order="descending"
                )
            ),
            yOffset=alt.YOffset("fleet_ownership:N"),
            color=alt.Color(
                "fleet_ownership:N",
                title="Fleet Ownership"
            ),
            tooltip=[
                "corridor_code",
                "fleet_ownership",
                alt.Tooltip("risk_score:Q", format=".1%"),
                "historical_shipments",
                "historical_breaches"
            ]
        )
    )

    st.altair_chart(chart, use_container_width=True)

    st.subheader("Risk Score Details")

    display_df = chart_data[
        [
            "corridor_code",
            "fleet_ownership",
            "historical_shipments",
            "historical_breaches",
            "risk_score"
        ]
    ].copy()

    display_df["risk_score"] = (
        display_df["risk_score"] * 100
    ).round(2)

    display_df = display_df.rename(
        columns={
            "corridor_code": "Corridor",
            "fleet_ownership": "Fleet Ownership",
            "historical_shipments": "Historical Shipments",
            "historical_breaches": "Historical Breaches",
            "risk_score": "Historical Risk Score (%)"
        }
    )

    st.dataframe(display_df, hide_index=True, use_container_width=True)

    st.caption(
           "The score summarizes historical breach patterns within the "
            "baseline window. It should not be interpreted as a guaranteed "
            "probability of a future breach."
    )


except Exception as e:
    st.error(f"Unable to load SLA risk scores: {e}")