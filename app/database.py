import streamlit as st

from src.db import get_engine


@st.cache_resource
def get_dashboard_engine():
    """Create and reuse a read-only dashboard database engine."""
    return get_engine(role="fleet_dashboard")