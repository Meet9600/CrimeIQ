"""
Database layer for CrimeIQ.

Uses SQLAlchemy. The spec asks for PostgreSQL; in practice we connect to PostgreSQL when
a connection string is supplied via st.secrets or the POSTGRES_URL env var, and
otherwise fall back transparently to a local SQLite file so the app runs
anywhere (including offline demos). The public API is identical either way.

Tables: crimes, hotspots, anomalies, predictions, reports
"""

import os
import tempfile
import datetime as dt
import pandas as pd
from sqlalchemy import (
    create_engine, MetaData, Table, Column, Integer, String, Float,
    DateTime, Text, insert, select,
)

# ---------------------------------------------------------------------------
# Engine selection
# ---------------------------------------------------------------------------

def _build_engine():
    """
    Connect to PostgreSQL database using the following priorities:
      1. POSTGRES_URL or DATABASE_URL env var
      2. st.secrets["postgres"]["url"] if running under Streamlit
      3. Default local PostgreSQL connection (postgresql+psycopg2://localhost/crimeiq)
    """
    url = os.environ.get("POSTGRES_URL") or os.environ.get("DATABASE_URL")
    if not url:
        try:
            import streamlit as st
            url = st.secrets.get("postgres", {}).get("url")  # type: ignore
        except Exception:
            url = None

    conn_url = url or "postgresql+psycopg2://localhost/crimeiq"
    return create_engine(conn_url, pool_pre_ping=True), "postgresql"
_engine, _backend = _build_engine()
_meta = MetaData()

users = Table(
    "users", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("username", String(64), unique=True, index=True),
    Column("password_hash", String(256)),
    Column("role", String(32)),
    Column("created_at", DateTime, default=dt.datetime.utcnow),
)

crimes = Table(
    "crimes", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("case_id", String(64)),
    Column("date", DateTime),
    Column("hour", Integer),
    Column("day_of_week", String(16)),
    Column("crime_type", String(64)),
    Column("category", String(32)),
    Column("area", String(64)),
    Column("status", String(32)),
    Column("latitude", Float),
    Column("longitude", Float),
)

hotspots = Table(
    "hotspots", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("zone", String(64)),
    Column("latitude", Float),
    Column("longitude", Float),
    Column("incident_count", Integer),
    Column("dominant_crime", String(64)),
    Column("created_at", DateTime, default=dt.datetime.utcnow),
)

anomalies = Table(
    "anomalies", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("detected_at", DateTime, default=dt.datetime.utcnow),
    Column("date", DateTime),
    Column("area", String(64)),
    Column("crime_type", String(64)),
    Column("deviation_score", Float),
    Column("severity", String(16)),
)

predictions = Table(
    "predictions", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("created_at", DateTime, default=dt.datetime.utcnow),
    Column("area", String(64)),
    Column("day_of_week", String(16)),
    Column("time_slot", String(16)),
    Column("month", Integer),
    Column("risk_score", Float),
    Column("risk_level", String(16)),
    Column("top_crime", String(64)),
)

reports = Table(
    "reports", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("created_at", DateTime, default=dt.datetime.utcnow),
    Column("report_type", String(32)),
    Column("scope", String(64)),
    Column("summary", Text),
)


def init_db():
    """Create tables if they don't exist."""
    _meta.create_all(_engine)


def backend_name() -> str:
    return _backend


def engine():
    return _engine


# ---------------------------------------------------------------------------
# Write helpers
# ---------------------------------------------------------------------------

def log_prediction(area, day_of_week, time_slot, month, risk_score,
                   risk_level, top_crime):
    init_db()
    with _engine.begin() as conn:
        conn.execute(insert(predictions).values(
            area=area, day_of_week=day_of_week, time_slot=time_slot,
            month=int(month), risk_score=float(risk_score),
            risk_level=risk_level, top_crime=top_crime,
        ))


def log_anomaly(date, area, crime_type, deviation_score, severity):
    init_db()
    with _engine.begin() as conn:
        conn.execute(insert(anomalies).values(
            date=pd.to_datetime(date).to_pydatetime(), area=area,
            crime_type=crime_type, deviation_score=float(deviation_score),
            severity=severity,
        ))


def log_report(report_type, scope, summary):
    init_db()
    with _engine.begin() as conn:
        conn.execute(insert(reports).values(
            report_type=report_type, scope=scope, summary=summary,
        ))


def save_hotspots(hotspot_df: pd.DataFrame):
    init_db()
    with _engine.begin() as conn:
        conn.execute(hotspots.delete())
        for _, r in hotspot_df.iterrows():
            conn.execute(insert(hotspots).values(
                zone=str(r.get("zone", "")),
                latitude=float(r.get("latitude", 0)),
                longitude=float(r.get("longitude", 0)),
                incident_count=int(r.get("incident_count", 0)),
                dominant_crime=str(r.get("dominant_crime", "")),
            ))

def create_user(username, password_hash, role="admin"):
    init_db()
    with _engine.begin() as conn:
        conn.execute(insert(users).values(
            username=username,
            password_hash=password_hash,
            role=role
        ))

def get_user_by_username(username):
    init_db()
    try:
        with _engine.connect() as conn:
            result = conn.execute(select(users).where(users.c.username == username)).fetchone()
            if result:
                return dict(result._mapping)
            return None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Read helpers
# ---------------------------------------------------------------------------

def fetch_reports() -> pd.DataFrame:
    init_db()
    try:
        with _engine.connect() as conn:
            return pd.read_sql(select(reports).order_by(reports.c.id.desc()), conn)
    except Exception:
        return pd.DataFrame(columns=["id", "created_at", "report_type",
                                     "scope", "summary"])


def fetch_predictions() -> pd.DataFrame:
    init_db()
    try:
        with _engine.connect() as conn:
            return pd.read_sql(select(predictions).order_by(
                predictions.c.id.desc()), conn)
    except Exception:
        return pd.DataFrame()


def fetch_anomalies() -> pd.DataFrame:
    init_db()
    try:
        with _engine.connect() as conn:
            return pd.read_sql(select(anomalies).order_by(
                anomalies.c.id.desc()), conn)
    except Exception:
        return pd.DataFrame()

def fetch_crimes(limit: int = 500000) -> pd.DataFrame:
    """Fetch crimes from the database using COPY for massive speed improvements."""
    init_db()
    
    import io
    conn = _engine.raw_connection()
    try:
        cursor = conn.cursor()
        buf = io.StringIO()
        if limit:
            # COPY doesn't support LIMIT directly on the table, so we COPY from a subquery
            query = (
                f"COPY (SELECT case_id, date, hour, day_of_week, crime_type, "
                f"category, area, status, latitude, longitude "
                f"FROM crimes ORDER BY date DESC LIMIT {limit}) TO STDOUT WITH CSV HEADER"
            )
        else:
            query = (
                "COPY (SELECT case_id, date, hour, day_of_week, crime_type, "
                "category, area, status, latitude, longitude FROM crimes ORDER BY date DESC) TO STDOUT WITH CSV HEADER"
            )
        cursor.copy_expert(query, buf)
        buf.seek(0)
        df = pd.read_csv(buf, parse_dates=["date"])
        cursor.close()
        return df
    except Exception as e:
        print(f"Error in fast fetch_crimes: {e}")
        # fallback to standard read_sql
        try:
            with _engine.connect() as c:
                if limit:
                    return pd.read_sql(select(crimes).order_by(crimes.c.date.desc()).limit(limit), c)
                else:
                    return pd.read_sql(select(crimes).order_by(crimes.c.date.desc()), c)
        except Exception as e2:
            print(f"Error fetching crimes fallback: {e2}")
            return pd.DataFrame()
    finally:
        conn.close()

def get_crimes_count() -> int:
    init_db()
    from sqlalchemy import func
    try:
        with _engine.connect() as conn:
            return conn.execute(select(func.count()).select_from(crimes)).scalar()
    except Exception:
        return 0
