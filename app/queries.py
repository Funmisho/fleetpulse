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


@st.cache_data(ttl=300)
def get_sla_corridor_comparison():
    """Compare third-party breach rates before and after May 2026."""
    query = text("""
        SELECT
            corridor_code,
            CASE
                WHEN month < DATE '2026-05-01' THEN 'Before'
                ELSE 'After'
            END AS period,
            SUM(eligible) AS eligible,
            SUM(breached) AS breached,
            100.0 * SUM(breached)
                / NULLIF(SUM(eligible), 0) AS breach_rate_pct
        FROM analytics.sla_monthly
        WHERE fleet_ownership = 'Third_Party_Partner'
          AND (
              month < DATE '2026-05-01'
              OR month >= DATE '2026-06-01'
          )
        GROUP BY corridor_code, period
        ORDER BY corridor_code, period
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)

@st.cache_data(ttl=300)
def get_sla_corridor_breaches_after():
    """Retrieve third-party SLA breach counts by corridor from June 2026."""
    query = text("""
        SELECT
            corridor_code,
            SUM(eligible) AS eligible,
            SUM(breached) AS breached
        FROM analytics.sla_monthly
        WHERE fleet_ownership = 'Third_Party_Partner'
          AND month >= DATE '2026-06-01'
        GROUP BY corridor_code
        ORDER BY breached DESC
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)

@st.cache_data(ttl=300)
def get_hub_legs_monthly():
    """Retrieve shipment-weighted monthly averages for all three legs."""
    query = text("""
        SELECT
            DATE_TRUNC('month', dispatch_timestamp)::DATE AS month,
            fleet_ownership AS ownership,
            COUNT(*) AS shipment_count,
            COUNT(hub_dwell_hours) AS shipments_with_dwell,
            AVG(
                EXTRACT(EPOCH FROM (
                    hub_arrival_timestamp - dispatch_timestamp
                )) / 3600.0
            ) AS avg_to_hub_hours,
            AVG(hub_dwell_hours) AS avg_hub_dwell_hours,
            AVG(
                EXTRACT(EPOCH FROM (
                    delivered_timestamp - hub_departure_timestamp
                )) / 3600.0
            ) AS avg_hub_to_delivery_hours
        FROM staging.shipments
        GROUP BY 1, 2
        ORDER BY 1, 2
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=300)
def get_hub_dwell_by_origin():
    """Compare third-party dwell before and after May 2026 by origin hub."""
    query = text("""
        SELECT
            origin_hub,
            COUNT(hub_dwell_hours) FILTER (
                WHERE dispatch_timestamp < TIMESTAMP '2026-05-01'
            ) AS pre_shipments_with_dwell,
            AVG(hub_dwell_hours) FILTER (
                WHERE dispatch_timestamp < TIMESTAMP '2026-05-01'
            ) AS pre_avg_dwell_hours,
            COUNT(hub_dwell_hours) FILTER (
                WHERE dispatch_timestamp >= TIMESTAMP '2026-05-01'
            ) AS post_shipments_with_dwell,
            AVG(hub_dwell_hours) FILTER (
                WHERE dispatch_timestamp >= TIMESTAMP '2026-05-01'
            ) AS post_avg_dwell_hours
        FROM staging.shipments
        WHERE fleet_ownership = 'Third_Party_Partner'
        GROUP BY origin_hub
        ORDER BY origin_hub
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        df = pd.read_sql(query, conn)

    df["increase_hours"] = (
        df["post_avg_dwell_hours"] - df["pre_avg_dwell_hours"]
    )

    df["increase_pct"] = (
        df["increase_hours"] / df["pre_avg_dwell_hours"] * 100
    )

    return df


@st.cache_data(ttl=300)
def get_hub_dwell_daily_may():
    """Retrieve daily third-party dwell averages during May 2026."""
    query = text("""
        SELECT
            hub_arrival_timestamp::DATE AS arrival_date,
            COUNT(*) AS shipments_with_arrival,
            COUNT(hub_dwell_hours) AS shipments_with_valid_dwell,
            AVG(hub_dwell_hours) AS avg_dwell_hours,
            PERCENTILE_CONT(0.5) WITHIN GROUP (
                ORDER BY hub_dwell_hours
            ) AS median_dwell_hours
        FROM staging.shipments
        WHERE fleet_ownership = 'Third_Party_Partner'
          AND hub_arrival_timestamp >= TIMESTAMP '2026-05-01'
          AND hub_arrival_timestamp < TIMESTAMP '2026-06-01'
        GROUP BY hub_arrival_timestamp::DATE
        ORDER BY arrival_date
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=300)
def get_hub_dwell_by_corridor():
    """Compare third-party transit legs before and after May 2026 by corridor."""
    query = text("""
        SELECT
            corridor_type,
            COUNT(*) FILTER (
                WHERE dispatch_timestamp < TIMESTAMP '2026-05-01'
            ) AS pre_shipment_count,
            AVG(
                EXTRACT(EPOCH FROM (
                    hub_arrival_timestamp - dispatch_timestamp
                )) / 3600.0
            ) FILTER (
                WHERE dispatch_timestamp < TIMESTAMP '2026-05-01'
            ) AS pre_to_hub_hours,
            AVG(hub_dwell_hours) FILTER (
                WHERE dispatch_timestamp < TIMESTAMP '2026-05-01'
            ) AS pre_dwell_hours,
            AVG(
                EXTRACT(EPOCH FROM (
                    delivered_timestamp - hub_departure_timestamp
                )) / 3600.0
            ) FILTER (
                WHERE dispatch_timestamp < TIMESTAMP '2026-05-01'
            ) AS pre_hub_to_delivery_hours,
            COUNT(*) FILTER (
                WHERE dispatch_timestamp >= TIMESTAMP '2026-05-01'
            ) AS post_shipment_count,
            AVG(
                EXTRACT(EPOCH FROM (
                    hub_arrival_timestamp - dispatch_timestamp
                )) / 3600.0
            ) FILTER (
                WHERE dispatch_timestamp >= TIMESTAMP '2026-05-01'
            ) AS post_to_hub_hours,
            AVG(hub_dwell_hours) FILTER (
                WHERE dispatch_timestamp >= TIMESTAMP '2026-05-01'
            ) AS post_dwell_hours,
            AVG(
                EXTRACT(EPOCH FROM (
                    delivered_timestamp - hub_departure_timestamp
                )) / 3600.0
            ) FILTER (
                WHERE dispatch_timestamp >= TIMESTAMP '2026-05-01'
            ) AS post_hub_to_delivery_hours
        FROM staging.shipments
        WHERE fleet_ownership = 'Third_Party_Partner'
        GROUP BY corridor_type
        ORDER BY corridor_type
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)

    
@st.cache_data(ttl=300)
def get_sla_risk_scores():
    """Retrieve historical SLA risk scores by corridor and fleet ownership."""
    query = text("""
        SELECT
            score_date,
            corridor_code,
            fleet_ownership,
            historical_shipments,
            historical_breaches,
            risk_score,
            window_days,
            model_name
        FROM analytics.sla_risk_scores
        ORDER BY risk_score DESC
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)

