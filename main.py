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
from utils.translation import tr, tr_data
from database import db
from views import (home, analytics, map as map_page, predictions,
                   resources, anomalies, reports)

# ---------------------------------------------------------------------------
# page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="CrimeIQ: Crime Pattern Analysis & Intelligence",
    layout="wide",
    initial_sidebar_state="expanded",
)

# session defaults
st.session_state.setdefault("theme_mode", "Light")
st.session_state.setdefault("active_dataset", "database")
st.session_state.setdefault("language", "English")

# Autoload Gemini API key from key file if present and not already in session state
if "gemini_api_key" not in st.session_state:
    key_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gemini_key.txt")
    if os.path.exists(key_file):
        try:
            with open(key_file, "r", encoding="utf-8") as f:
                saved_key = f.read().strip()
                st.session_state["gemini_api_key"] = saved_key
        except Exception:
            st.session_state["gemini_api_key"] = ""
    else:
        st.session_state["gemini_api_key"] = ""

H.inject_css()

# ---------------------------------------------------------------------------
# data selection
# ---------------------------------------------------------------------------
def get_active_df():
    limit = st.session_state.get("db_limit", 500000)
    return load_data("database", limit=limit)

# ---------------------------------------------------------------------------
# sidebar
# ---------------------------------------------------------------------------
t = H.get_theme()
with st.sidebar:




    st.markdown(f"<hr style='margin:14px 0;border-color:{t['border']};'>",
                unsafe_allow_html=True)

    # ---- controls ----
    st.markdown(f"##### {tr('Controls')}")

    limit_labels = {
            100000: "100k (Fast)" if st.session_state['language'] == 'English' else "૧૦૦k (ઝડપી)",
            500000: "500k (Recommended)" if st.session_state['language'] == 'English' else "૫૦૦k (ભલામણ કરેલ)",
            1000000: "1M (Detailed)" if st.session_state['language'] == 'English' else "૧M (વિગતવાર)",
            5000000: "Full 5M (Slow)" if st.session_state['language'] == 'English' else "કુલ ૫M (ધીમું)"
        }
    current_limit = st.session_state.get("db_limit", 500000)
    limit_keys = list(limit_labels.keys())
    default_idx = limit_keys.index(current_limit) if current_limit in limit_keys else 1
        
    st.selectbox(
            tr("Preloaded Record Limit"),
        options=limit_keys,
        format_func=lambda x: limit_labels.get(x, str(x)),
        index=default_idx,
        key="db_limit",
        help=tr("Choose the number of records to load from PostgreSQL. Larger sizes take longer to load.")
        )


    # ---- language selection ----
    lang_choice = st.radio(
        tr("Language"),
        ["EN", "GU"],
        index=0 if st.session_state["language"] == "English" else 1,
        horizontal=True,
        format_func=lambda x: "🇬🇧 " + x if x == "EN" else "🇮🇳 " + x
    )
    lang = "English" if lang_choice == "EN" else "ગુજરાતી"

    if lang != st.session_state["language"]:
        st.session_state["language"] = lang
        st.rerun()

    # Gemini API Key input field for dynamic LLM translations
    if lang == "ગુજરાતી":
        api_key_label = "જેમિની API કી (LLM અનુવાદ માટે)"
        api_key_help = "ઉચ્ચ ગુણવત્તાવાળા ડાયનેમિક અનુવાદો સક્ષમ કરવા માટે તમારી જેમિની API કી અહીં પેસ્ટ કરો. તે સ્થાનિક રીતે સેવ થઈ જશે."
        
        new_key = st.text_input(
            api_key_label,
            value=st.session_state.get("gemini_api_key", ""),
            type="password",
            help=api_key_help
        ).strip()
        
        if new_key != st.session_state.get("gemini_api_key"):
            st.session_state["gemini_api_key"] = new_key
            key_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gemini_key.txt")
            try:
                with open(key_file, "w", encoding="utf-8") as f:
                    f.write(new_key)
            except Exception:
                pass
            st.rerun()

    theme = st.radio(tr("Theme"), ["Dark", "Light"],
                     index=0 if st.session_state["theme_mode"] == "Dark" else 1,
                     horizontal=True,
                     format_func=tr)
    if theme != st.session_state["theme_mode"]:
        st.session_state["theme_mode"] = theme
        st.rerun()

    # db status
    db_status = "ONLINE"
    try:
        db.init_db()
        backend = db.backend_name()
    except Exception:
        backend = "postgresql"
        db_status = "OFFLINE"

    if db_status == "ONLINE":
        badge_color = "#336791"
        badge_text = "🐘 DB" if backend == "postgresql" else backend.upper()
    else:
        badge_color = "#ef4444"
        badge_text = f"{backend.upper()} (OFF)"

    st.markdown(
        f"<div style='margin-top:14px;font-size:0.85rem;color:#8b92a8;'>"
        f"<span style='color:{badge_color};font-weight:600;'>"
        f"{badge_text}</span></div>",
        unsafe_allow_html=True)

t = H.get_theme()

st.markdown(
    f"""
    <div style="padding:6px 0 2px 0;">
      <div style="font-size:1.45rem;font-weight:800;letter-spacing:-0.02em;
                  line-height:1; color:{t['text']};">CrimeIQ</div>
      <div style="font-size:0.7rem;color:{t['muted']};letter-spacing:0.14em;
                  text-transform:uppercase;margin-top:4px;">
        {tr('Crime Intelligence Suite') if st.session_state['language'] == 'English' else 'ક્રાઈમ ઇન્ટેલિજન્સ સ્યુટ'}</div>
    </div>
    """,
    unsafe_allow_html=True,
)
st.markdown(f"<hr style='margin:10px 0;border-color:{t['border']};'>",
            unsafe_allow_html=True)


menu_options = ["Command Center", "Crime Analytics", "Hotspot Map",
                    "Predictive Analysis", "Resource Allocation",
                    "Anomaly Detection", "Reports"]
translated_menu_options = [tr(opt) for opt in menu_options]

selected_translated = option_menu(
    menu_title=None,
    options=translated_menu_options,
    icons=["shield-shaded", "bar-chart", "geo-alt", "lightning",
           "people", "exclamation-triangle", "file-text"],
    default_index=0,
    orientation="horizontal",
    styles={
        "container": {"padding": "0!important", "background-color": "transparent"},
        "icon": {"color": t["muted"], "font-size": "1.0rem"},
        "nav-link": {
            "font-size": "0.95rem", "text-align": "center", "margin": "4px 0",
            "padding": "10px", "border-radius": "6px", "color": t["text"],
            "font-weight": "500", "--hover-color": t["card2"]
        },
        "nav-link-selected": {
            "background-color": t["accent"], "color": "#ffffff",
            "font-weight": "600", "border-bottom": f"3px solid {t['accent']}"
        }
    },
)

selected = menu_options[translated_menu_options.index(selected_translated)]


# ---------------------------------------------------------------------------
# load data + route
# ---------------------------------------------------------------------------
db_error = None
df = None
try:
    df = get_active_df()
except Exception as e:
    db_error = e

PAGES = {
    "Command Center": home.render,
    "Crime Analytics": analytics.render,
    "Hotspot Map": map_page.render,
    "Predictive Analysis": predictions.render,
    "Resource Allocation": resources.render,
    "Anomaly Detection": anomalies.render,
    "Reports": reports.render,
}

if db_error is not None:
    st.error(f"### ⚠️ {tr('Database Connection Error') if st.session_state['language'] == 'English' else 'ડેટાબેઝ કનેક્શન ભૂલ'}")
    st.markdown(f"**{tr('Details:')}** `{db_error}`")
    st.info(tr("Please start your PostgreSQL service, or switch to the **Preloaded Sample Feed** in the sidebar controls to explore the dashboard.") if st.session_state['language'] == 'English' else tr("કૃપા કરીને તમારી PostgreSQL સેવા શરૂ કરો, અથવા ડેશબોર્ડ જોવા માટે સાઇડબાર કંટ્રોલ્સમાં **Preloaded Sample Feed** પર સ્વિચ કરો."))
else:
    PAGES[selected](df)

H.footer()

