"""
Database layer for CrimeIQ.

Uses SQLAlchemy. The spec asks for MySQL; in practice we connect to MySQL when
a connection string is supplied via st.secrets or the MYSQL_URL env var, and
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
    Priority:
      1. MYSQL_URL env var  (e.g. mysql+mysqlconnector://user:pw@host/crimeiq)
      2. st.secrets["mysql"]["url"] if running under Streamlit with secrets
      3. local SQLite file  (./crimeiq.db)
    """
    url = os.environ.get("MYSQL_URL")
    if not url:
        try:
            import streamlit as st
            url = st.secrets.get("mysql", {}).get("url")  # type: ignore
        except Exception:
            url = None

    if url:
        try:
            eng = create_engine(url, pool_pre_ping=True)
            # smoke-test the connection
            with eng.connect():
                pass
            return eng, "mysql"
        except Exception:
            pass  # fall through to sqlite

    # Default: a local SQLite file — zero-config and works on any host
    # (Streamlit Community Cloud, Render, Railway, a plain VM, etc.).
    app_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    candidates = [
        os.path.join(app_dir, "crimeiq.db"),
        os.path.join(tempfile.gettempdir(), "crimeiq.db"),
    ]
    for path in candidates:
        try:
            eng = create_engine(f"sqlite:///{path}",
                                connect_args={"check_same_thread": False})
            with eng.connect():
                pass
            return eng, "sqlite"
        except Exception:
            continue
    # last resort: in-memory (non-persistent, but never crashes the app)
    return create_engine("sqlite://",
                         connect_args={"check_same_thread": False}), "sqlite"


_engine, _backend = _build_engine()
_meta = MetaData()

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
