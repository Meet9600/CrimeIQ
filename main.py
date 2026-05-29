"""
CrimeIQ — Crime Pattern Analysis & Intelligence Dashboard
Main entry point. Run with:  streamlit run main.py
"""

import os
import sys

import streamlit as st
from streamlit_option_menu import option_menu

# make local packages importable regardless of CWD
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils import helpers as H
from utils.data_loader import load_data
from database import db
from views import (home, analytics, map as map_page, predictions,
                   resources, anomalies, reports)

# ---------------------------------------------------------------------------
# page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="CrimeIQ — Crime Pattern Analysis & Intelligence",
    layout="wide",
    initial_sidebar_state="expanded",
)

# session defaults
st.session_state.setdefault("theme_mode", "Dark")
st.session_state.setdefault("active_dataset", "synthetic")

H.inject_css()

# ---------------------------------------------------------------------------
# data selection
# ---------------------------------------------------------------------------
def get_active_df():
    source = st.session_state.get("active_dataset", "synthetic")
    if source == "uploaded":
        if "uploaded_df" in st.session_state:
            return st.session_state["uploaded_df"]
        else:
            return load_data("synthetic")
    return load_data("synthetic")

# ---------------------------------------------------------------------------
# sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        """
        <div style="padding:6px 0 2px 0;">
          <div style="font-size:1.45rem;font-weight:800;letter-spacing:-0.02em;
                      line-height:1;">CrimeIQ</div>
          <div style="font-size:0.7rem;color:#8b92a8;letter-spacing:0.14em;
                      text-transform:uppercase;margin-top:4px;">
            Crime Intelligence Suite</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("<hr style='margin:10px 0;border-color:#2d3348;'>",
                unsafe_allow_html=True)

    selected = option_menu(
        menu_title=None,
        options=["Command Center", "Crime Analytics", "Hotspot Map",
                 "Predictive Analysis", "Resource Allocation",
                 "Anomaly Detection", "Reports"],
        icons=["speedometer2", "bar-chart-fill", "geo-alt-fill",
               "graph-up-arrow", "shield-fill-check", "exclamation-triangle-fill",
               "file-earmark-text-fill"],
        default_index=0,
        styles={
            "container": {"padding": "0", "background-color": "transparent"},
            "icon": {"color": "#8b92a8", "font-size": "16px"},
            "nav-link": {
                "font-size": "0.9rem", "color": "#c7cdda", "font-weight": "500",
                "margin": "3px 0", "border-radius": "10px",
                "--hover-color": "#252a3d",
            },
            "nav-link-selected": {
                "background-color": "#3b82f6", "color": "white",
                "font-weight": "600",
            },
        },
    )

    st.markdown("<hr style='margin:14px 0;border-color:#2d3348;'>",
                unsafe_allow_html=True)

    # ---- controls ----
    st.markdown("##### Controls")
    dataset_option = st.selectbox(
        "Active Dataset Feed",
        ["Preloaded Sample Feed", "Upload Custom CSV"],
        index=0 if st.session_state["active_dataset"] == "synthetic" else 1,
        help="Switch between the high-fidelity preloaded sample or upload your division's raw export CSV."
    )
    
    new_active = "synthetic" if dataset_option == "Preloaded Sample Feed" else "uploaded"
    if new_active != st.session_state["active_dataset"]:
        st.session_state["active_dataset"] = new_active
        st.rerun()

    if st.session_state["active_dataset"] == "uploaded" and "uploaded_df" not in st.session_state:
        st.info("Use the CSV uploader on the **Command Center** page to import your data.")

    theme = st.radio("Theme", ["Dark", "Light"],
                     index=0 if st.session_state["theme_mode"] == "Dark" else 1,
                     horizontal=True)
    if theme != st.session_state["theme_mode"]:
        st.session_state["theme_mode"] = theme
        st.rerun()

    # db status
    db.init_db()
    backend = db.backend_name()
    badge_color = "#22c55e" if backend == "mysql" else "#f59e0b"
    st.markdown(
        f"<div style='margin-top:14px;font-size:0.78rem;color:#8b92a8;'>"
        f"DB: <span style='color:{badge_color};font-weight:600;'>"
        f"{backend.upper()}</span></div>",
        unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# load data + route
# ---------------------------------------------------------------------------
df = get_active_df()

PAGES = {
    "Command Center": home.render,
    "Crime Analytics": analytics.render,
    "Hotspot Map": map_page.render,
    "Predictive Analysis": predictions.render,
    "Resource Allocation": resources.render,
    "Anomaly Detection": anomalies.render,
    "Reports": reports.render,
}

PAGES[selected](df)

H.footer()
