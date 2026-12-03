import streamlit as st

st.set_page_config(
    page_title="FleetPulse",
    page_icon="🚚",
    layout="wide"
)

st.title("FleetPulse")
st.subheader("Logistics Performance Dashboard")

st.write(
    """
    Welcome to FleetPulse.

    Monitor shipment SLA compliance, hub performance,
    and fleet efficiency across the logistics network.
    """
)

st.info("Select a page from the navigation menu to explore the dashboard.")