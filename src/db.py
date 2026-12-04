import os
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL

load_dotenv()


def get_config(key: str, default=None):
    """Read configuration from environment variables or Streamlit Secrets."""
    if key in os.environ:
        return os.environ[key]

    try:
        return st.secrets[key]
    except (KeyError, FileNotFoundError):
        return default

def get_engine(role: str | None = "fleet_writer"):
    """Create a PostgreSQL engine using the requested database role."""

    url = URL.create(
        "postgresql+psycopg",
        username=get_config("PGUSER"),
        password=get_config("PGPASSWORD"),
        host=get_config("PGHOST"),
        port=int(get_config("PGPORT", 5432)),
        database=get_config("PGDATABASE"),
        query={"sslmode": get_config("PGSSLMODE", "require")},
    )
    engine = create_engine(url, pool_pre_ping=True)

    if role:
        @event.listens_for(engine, "connect")
        def _set_role(dbapi_conn, _record):
            with dbapi_conn.cursor() as cur:
                cur.execute(f"SET ROLE {role}")
            dbapi_conn.commit()  # without this, the role is undone when the pool resets

    return engine


# URL.create handles special characters in the password safely.
# The SET ROLE here applies the fleet_writer convention automatically, so nobody has to remember it.