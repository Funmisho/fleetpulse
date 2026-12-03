import pandas as pd
import streamlit as st

from sqlalchemy import text

from app.database import get_dashboard_engine


@st.cache_data(ttl=300)
def get_sla_monthly():
    """Retrieve monthly SLA analytics."""
    query = text("""
        SELECT
            month,
            corridor_code,
            fleet_ownership,
            eligible,
            breached
        FROM analytics.sla_monthly
        ORDER BY month, corridor_code, fleet_ownership
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)