import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import altair as alt
import pandas as pd
import streamlit as st

from app.queries import get_sla_risk_scores

st.set_page_config(
    page_title="SLA Risk Scores",
    page_icon="⚠️",
    layout="wide"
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

st.title("SLA Risk Scores")

try:
    df = get_sla_risk_scores()

    if df.empty:
        st.warning("No risk score records are available.")
        st.stop()

    df["fleet"] = df["fleet_ownership"].map(FLEET_LABELS).fillna(df["fleet_ownership"])

    # Read the snapshot date and window from the data instead of hard-coding them
    latest_date = pd.to_datetime(df["score_date"].max()).strftime("%d %B %Y")
    window_days = int(df["window_days"].iloc[0])

    st.caption(
        "Historical SLA risk scores by corridor and fleet ownership. "
        f"Based on a {window_days}-day rolling historical baseline. "
        f"Latest published snapshot: {latest_date}."
    )

    # ------------------------------------------------------------------
    # Selected corridor
    # ------------------------------------------------------------------
    corridors = sorted(df["corridor_code"].unique())
    fleets = sorted(df["fleet"].unique())

    col1, col2 = st.columns(2)

    with col1:
        selected_corridor = st.selectbox("Select corridor", corridors)

    with col2:
        selected_fleet = st.selectbox("Select fleet ownership", fleets)

    selected_score = df[
        (df["corridor_code"] == selected_corridor)
        & (df["fleet"] == selected_fleet)
    ]

    if selected_score.empty:
        st.warning("No score found for this selection.")
    else:
        score = selected_score.iloc[0]

        st.divider()
        st.subheader("Selected Corridor Risk")

        col1, col2, col3 = st.columns(3)

        col1.metric("Historical Risk Score", f"{score['risk_score']:.1%}")
        col2.metric("Historical Shipments", f"{score['historical_shipments']:,}")
        col3.metric("Historical Breaches", f"{score['historical_breaches']:,}")

        st.caption(
            f"Snapshot: {score['score_date']} | "
            f"Historical window: {score['window_days']} days | "
            f"Method: {score['model_name']}"
        )

    # ------------------------------------------------------------------
    # Comparison chart (bars with % labels)
    # ------------------------------------------------------------------
    st.divider()
    st.subheader("Risk Score Comparison")

    chart_data = df.sort_values("risk_score", ascending=False)

    base = alt.Chart(chart_data).encode(
        x=alt.X(
            "risk_score:Q",
            title="Historical Risk Score",
            axis=alt.Axis(format="%"),
            scale=alt.Scale(domain=[0, 1]),
        ),
        y=alt.Y(
            "corridor_code:N",
            title="Corridor",
            sort=alt.EncodingSortField(
                field="risk_score",
                op="max",
                order="descending"
            ),
        ),
        yOffset=alt.YOffset("fleet:N"),
        color=alt.Color("fleet:N", title="Fleet Ownership", scale=FLEET_COLORS),
        tooltip=[
            alt.Tooltip("corridor_code:N", title="Corridor"),
            alt.Tooltip("fleet:N", title="Fleet"),
            alt.Tooltip("risk_score:Q", title="Risk score", format=".1%"),
            alt.Tooltip("historical_shipments:Q", title="Shipments", format=","),
            alt.Tooltip("historical_breaches:Q", title="Breaches", format=","),
        ],
    )

    bars = base.mark_bar()
    labels = base.mark_text(align="left", dx=3, fontSize=10).encode(
        text=alt.Text("risk_score:Q", format=".0%")
    )

    st.altair_chart(bars + labels, use_container_width=True)

    # ------------------------------------------------------------------
    # Details table
    # ------------------------------------------------------------------
    st.subheader("Risk Score Details")

    display_df = chart_data[
        [
            "corridor_code",
            "fleet",
            "historical_shipments",
            "historical_breaches",
            "risk_score",
        ]
    ].copy()

    display_df["risk_score"] = (display_df["risk_score"] * 100).round(2)

    display_df = display_df.rename(
        columns={
            "corridor_code": "Corridor",
            "fleet": "Fleet Ownership",
            "historical_shipments": "Historical Shipments",
            "historical_breaches": "Historical Breaches",
            "risk_score": "Historical Risk Score (%)",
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