import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
from app.queries import get_sla_monthly

st.title("SLA Compliance")
st.write("Monitor shipment delivery performance against SLA targets.")

try:
    sla_df = get_sla_monthly()

    total_eligible = sla_df["eligible"].sum()
    total_breached = sla_df["breached"].sum()

    compliance_rate = (
        (total_eligible - total_breached) / total_eligible
    ) * 100

    st.subheader("Overall Performance")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Eligible Shipments",
        f"{total_eligible:,}"
    )

    col2.metric(
        "SLA Breaches",
        f"{total_breached:,}"
    )

    col3.metric(
        "SLA Compliance",
        f"{compliance_rate:.2f}%"
    )

    st.divider()

    st.subheader("Monthly SLA Data")
    st.dataframe(sla_df, use_container_width=True)

except Exception as e:
    st.error(f"Unable to load SLA analytics: {e}")