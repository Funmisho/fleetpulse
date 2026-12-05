import pandas as pd
import streamlit as st

from sqlalchemy import text

from app.database import get_dashboard_engine


@st.cache_data(ttl=3600)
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


@st.cache_data(ttl=3600)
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

@st.cache_data(ttl=3600)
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

@st.cache_data(ttl=3600)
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


@st.cache_data(ttl=3600)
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


@st.cache_data(ttl=3600)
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


@st.cache_data(ttl=3600)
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

    
@st.cache_data(ttl=3600)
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
        WHERE score_date = (SELECT MAX(score_date) FROM analytics.sla_risk_scores)
        ORDER BY risk_score DESC
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=3600)
def get_freight_cost_monthly():
    """Retrieve monthly freight cost per shipment by fleet ownership."""
    query = text("""
        SELECT
            DATE_TRUNC('month', s.dispatch_timestamp)::DATE AS month,
            s.fleet_ownership,
            COUNT(*) AS shipments,
            ROUND(
                AVG(s.freight_cost / r.local_per_usd),
                2
            ) AS freight_usd_per_shipment
        FROM staging.shipments s
        JOIN staging.fx_constant_rates r
            ON r.currency = s.currency
        GROUP BY 1, 2
        ORDER BY 1, 2
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=3600)
def get_detention_monthly():
    """Retrieve monthly detention charges from third-party invoices."""
    query = text("""
        SELECT
            DATE_TRUNC('month', s.dispatch_timestamp)::DATE AS month,
            COUNT(*) AS invoices,
            ROUND(AVG(i.billed_amount_usd), 2) AS billed_usd_per_invoice,
            ROUND(AVG(i.detention_surcharge_usd), 2)
                AS detention_usd_per_invoice,
            ROUND(
                100.0 * AVG((i.detention_surcharge_usd > 0)::INT),
                1
            ) AS pct_invoices_with_detention,
            ROUND(
                AVG(i.detention_surcharge_usd)
                    FILTER (WHERE i.detention_surcharge_usd > 0),
                2
            ) AS detention_usd_when_charged
        FROM staging.partner_invoices i
        JOIN staging.shipments s
            ON s.waybill_id = i.waybill_id
        GROUP BY 1
        ORDER BY 1
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=3600)
def get_third_party_breach_monthly():
    """Retrieve monthly third-party SLA breach rates."""
    query = text("""
        SELECT
            DATE_TRUNC('month', dispatch_timestamp)::DATE AS month,
            COUNT(*) AS eligible_shipments,
            ROUND(
                100.0 * AVG(sla_breached::INT),
                1
            ) AS pct_breached
        FROM staging.shipments
        WHERE fleet_ownership = 'Third_Party_Partner'
          AND shipment_status IN (
              'Delivered_On_Time',
              'Delivered_SLA_Breach'
          )
        GROUP BY 1
        ORDER BY 1
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=3600)
def get_detention_by_outcome():
    """Compare detention charges across shipment outcomes."""
    query = text("""
        SELECT
            s.shipment_status,
            COUNT(*) AS invoices,
            ROUND(
                100.0 * AVG((i.detention_surcharge_usd > 0)::INT),
                1
            ) AS pct_with_detention,
            ROUND(
                AVG(i.detention_surcharge_usd)
                    FILTER (WHERE i.detention_surcharge_usd > 0),
                2
            ) AS detention_usd_when_charged
        FROM staging.partner_invoices i
        JOIN staging.shipments s
            ON s.waybill_id = i.waybill_id
        GROUP BY 1
        ORDER BY 1
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=3600)
def get_third_party_cost_breakdown():
    """Compare third-party freight and detention costs across periods."""
    query = text("""
        WITH inv AS (
            SELECT
                CASE
                    WHEN s.dispatch_timestamp < DATE '2026-05-01'
                        THEN 'Before (Nov 2025-Apr 2026)'
                    WHEN s.dispatch_timestamp < DATE '2026-06-01'
                        THEN 'May 2026'
                    ELSE 'After (Jun-Nov 2026)'
                END AS period,
                i.billed_amount_usd,
                i.detention_surcharge_usd
            FROM staging.partner_invoices i
            JOIN staging.shipments s
                ON s.waybill_id = i.waybill_id
        )
        SELECT
            period,
            COUNT(*) AS invoices,
            ROUND(AVG(billed_amount_usd), 2) AS freight_usd,
            ROUND(AVG(detention_surcharge_usd), 2) AS detention_usd,
            ROUND(
                AVG(billed_amount_usd + detention_surcharge_usd),
                2
            ) AS all_in_usd,
            ROUND(
                100.0 * AVG((detention_surcharge_usd > 0)::INT),
                1
            ) AS pct_with_detention
        FROM inv
        GROUP BY period
        ORDER BY period
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)

@st.cache_data(ttl=3600)
def get_freight_cost_by_corridor_type():
    """Compare third-party freight costs by corridor type before and after May."""
    query = text("""
        SELECT
            s.corridor_type,
            CASE
                WHEN s.dispatch_timestamp < DATE '2026-05-01'
                    THEN 'Before'
                ELSE 'After'
            END AS period,
            COUNT(*) AS shipments,
            ROUND(
                AVG(s.freight_cost / r.local_per_usd),
                2
            ) AS freight_usd_per_shipment
        FROM staging.shipments s
        JOIN staging.fx_constant_rates r
            ON r.currency = s.currency
        WHERE s.fleet_ownership = 'Third_Party_Partner'
          AND (
              s.dispatch_timestamp < DATE '2026-05-01'
              OR s.dispatch_timestamp >= DATE '2026-06-01'
          )
        GROUP BY 1, 2
        ORDER BY 1, 2
    """)

    engine = get_dashboard_engine()

    with engine.connect() as conn:
        return pd.read_sql(query, conn)