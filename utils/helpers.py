"""
Shared helpers for CrimeIQ: CSS injection, theming, KPI computation,
small reusable HTML components, and footer.
"""

import streamlit as st
import pandas as pd
import numpy as np

# Theme palettes -------------------------------------------------------------
DARK = {
    "bg": "#0f1117",
    "card": "#1e2130",
    "card2": "#252a3d",
    "text": "#e6e9f0",
    "muted": "#8b92a8",
    "border": "#2d3348",
    "accent": "#3b82f6",
    "red": "#ef4444",
    "orange": "#f59e0b",
    "green": "#22c55e",
    "grid": "#2d3348",
}
LIGHT = {
    "bg": "#f4f6fb",
    "card": "#ffffff",
    "card2": "#eef1f8",
    "text": "#1a1f2e",
    "muted": "#5b6478",
    "border": "#d8deeb",
    "accent": "#2563eb",
    "red": "#dc2626",
    "orange": "#d97706",
    "green": "#16a34a",
    "grid": "#e2e8f0",
}


def get_theme():
    mode = st.session_state.get("theme_mode", "Dark")
    return DARK if mode == "Dark" else LIGHT


def plotly_template():
    """Return a dict layout matching the active theme for Plotly figures."""
    t = get_theme()
    return dict(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=t["text"], family="Inter, system-ui, sans-serif", size=13),
        xaxis=dict(gridcolor=t["grid"], zerolinecolor=t["grid"]),
        yaxis=dict(gridcolor=t["grid"], zerolinecolor=t["grid"]),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
        margin=dict(l=10, r=10, t=40, b=10),
    )


def inject_css():
    """Global CSS. Adapts to the active theme."""
    t = get_theme()
    css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

    .stApp {{
        background:
            radial-gradient(1200px 600px at 80% -10%, {t['accent']}18, transparent 60%),
            radial-gradient(900px 500px at 0% 0%, {t['red']}10, transparent 55%),
            {t['bg']};
        color: {t['text']};
        font-family: 'Inter', system-ui, sans-serif;
    }}

    /* hide default streamlit chrome */
    #MainMenu {{visibility: hidden;}}
    footer {{visibility: hidden;}}
    header[data-testid="stHeader"] {{background: transparent;}}

    section[data-testid="stSidebar"] {{
        background: linear-gradient(180deg, {t['card']} 0%, {t['bg']} 100%);
        border-right: 1px solid {t['border']};
    }}

    h1, h2, h3, h4 {{ color: {t['text']}; letter-spacing: -0.02em; }}

    /* ---- glassmorphism stat cards ---- */
    .glass-row {{ display:flex; gap:14px; flex-wrap:wrap; margin: 6px 0 18px 0; }}
    .glass-card {{
        flex: 1 1 160px;
        background: linear-gradient(160deg, {t['card']}cc, {t['card2']}99);
        backdrop-filter: blur(12px);
        border: 1px solid {t['border']};
        border-radius: 16px;
        padding: 18px 20px;
        position: relative;
        overflow: hidden;
        box-shadow: 0 8px 24px rgba(0,0,0,0.25);
    }}
    .glass-card::before {{
        content:""; position:absolute; top:0; left:0; right:0; height:3px;
        background: var(--accent, {t['accent']});
    }}
    .glass-card.risk-high::before {{ background: {t['red']}; }}
    .glass-card.risk-med::before  {{ background: {t['orange']}; }}
    .glass-card.risk-low::before  {{ background: {t['green']}; }}
    .glass-card .label {{
        font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.08em;
        color: {t['muted']}; font-weight: 600; margin-bottom: 6px;
    }}
    .glass-card .value {{ font-size: 1.7rem; font-weight: 800; line-height: 1.1; }}
    .glass-card .delta {{ font-size: 0.8rem; font-weight: 600; margin-top: 4px; }}
    .delta.up {{ color: {t['red']}; }}
    .delta.down {{ color: {t['green']}; }}

    /* ---- badges ---- */
    .badge {{
        display:inline-block; padding: 4px 12px; border-radius: 999px;
        font-size: 0.72rem; font-weight: 700; text-transform: uppercase;
        letter-spacing: 0.05em;
    }}
    .badge.low {{ background: {t['green']}22; color: {t['green']}; border:1px solid {t['green']}55; }}
    .badge.medium {{ background: {t['orange']}22; color: {t['orange']}; border:1px solid {t['orange']}55; }}
    .badge.high {{ background: {t['red']}22; color: {t['red']}; border:1px solid {t['red']}55; }}
    .badge.critical {{ background: {t['red']}; color: #fff; border:1px solid {t['red']}; }}

    /* ---- alert banner ---- */
    .alert-banner {{
        border-radius: 14px; padding: 16px 20px; margin: 8px 0 18px 0;
        border: 1px solid; display:flex; align-items:center; gap:14px;
        font-weight: 500;
    }}
    .alert-banner.danger {{ background: {t['red']}18; border-color:{t['red']}66; color:{t['text']}; }}
    .alert-banner.ok {{ background: {t['green']}14; border-color:{t['green']}55; color:{t['text']}; }}
    .alert-banner .icon {{ font-size: 1.5rem; }}

    /* ---- section header ---- */
    .section-head {{
        display:flex; align-items:center; gap:12px; margin: 22px 0 4px 0;
    }}
    .section-head .bar {{ width:4px; height:24px; border-radius:4px; background:{t['accent']}; }}
    .section-head h3 {{ margin:0; font-size: 1.15rem; }}

    /* dataframe tweaks */
    .stDataFrame {{ border:1px solid {t['border']}; border-radius: 12px; }}

    /* metric (native) tweaks */
    div[data-testid="stMetric"] {{
        background: {t['card']}; border:1px solid {t['border']};
        border-radius: 14px; padding: 14px 16px;
    }}

    /* footer */
    .ciq-footer {{
        margin-top: 40px; padding: 18px 0; text-align:center;
        color:{t['muted']}; font-size: 0.8rem; border-top:1px solid {t['border']};
        letter-spacing: 0.04em;
    }}
    .ciq-footer b {{ color:{t['accent']}; }}

    /* buttons */
    .stButton button, .stDownloadButton button {{
        border-radius: 10px; border:1px solid {t['border']};
        background: {t['card2']}; color:{t['text']}; font-weight:600;
        transition: all .15s ease;
    }}
    .stButton button:hover, .stDownloadButton button:hover {{
        border-color:{t['accent']}; color:{t['accent']};
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Reusable HTML components
# ---------------------------------------------------------------------------

def section_header(title: str):
    st.markdown(
        f'<div class="section-head"><div class="bar"></div><h3>{title}</h3></div>',
        unsafe_allow_html=True,
    )
    st.markdown("<div></div>", unsafe_allow_html=True)


def glass_card(label: str, value: str, delta: str = "", risk: str = "",
               delta_dir: str = "") -> str:
    risk_cls = {"high": "risk-high", "medium": "risk-med",
                "low": "risk-low"}.get(risk, "")
    delta_html = ""
    if delta:
        dcls = "up" if delta_dir == "up" else ("down" if delta_dir == "down" else "")
        arrow = "▲" if delta_dir == "up" else ("▼" if delta_dir == "down" else "")
        delta_html = f'<div class="delta {dcls}">{arrow} {delta}</div>'
    return (
        f'<div class="glass-card {risk_cls}">'
        f'<div class="label">{label}</div>'
        f'<div class="value">{value}</div>{delta_html}</div>'
    )


def glass_row(cards: list):
    st.markdown(f'<div class="glass-row">{"".join(cards)}</div>',
                unsafe_allow_html=True)


def badge(level: str) -> str:
    return f'<span class="badge {level.lower()}">{level}</span>'


def alert_banner(text: str, kind: str = "danger"):
    t = get_theme()
    dot = t["red"] if kind == "danger" else t["green"]
    st.markdown(
        f'<div class="alert-banner {kind}">'
        f'<span class="icon" style="color:{dot};font-size:1.3rem;line-height:1;">'
        f'&#9679;</span><span>{text}</span></div>',
        unsafe_allow_html=True,
    )


def footer():
    st.markdown(
        '<div class="ciq-footer">CrimeIQ &nbsp;|&nbsp; Crime Pattern Analysis '
        '&amp; Intelligence &nbsp;|&nbsp; Powered by <b>Machine Learning</b></div>',
        unsafe_allow_html=True,
    )


def how_to_use(text: str):
    with st.expander("How to use this page"):
        st.markdown(text)


# ---------------------------------------------------------------------------
# KPI / aggregation helpers
# ---------------------------------------------------------------------------

def risk_from_count(count: int, hi: int, lo: int) -> str:
    if count >= hi:
        return "high"
    if count >= lo:
        return "low"
    return "medium"


def compute_kpis(df: pd.DataFrame) -> dict:
    """Compute the headline KPIs for the command centre."""
    if df.empty:
        return {}
    latest = df["date"].max()
    this_month = df[(df["date"].dt.month == latest.month) &
                    (df["date"].dt.year == latest.year)]
    # previous month window
    prev_anchor = (latest.replace(day=1) - pd.Timedelta(days=1))
    prev_month = df[(df["date"].dt.month == prev_anchor.month) &
                    (df["date"].dt.year == prev_anchor.year)]

    total_this = len(this_month)
    total_prev = len(prev_month)
    mom = ((total_this - total_prev) / total_prev * 100) if total_prev else 0.0

    top_area = this_month["area"].value_counts()
    top_area_name = top_area.index[0] if len(top_area) else "—"

    top_crime = this_month["crime_type"].value_counts()
    top_crime_name = top_crime.index[0] if len(top_crime) else "—"

    peak_hour = this_month["hour"].value_counts()
    peak = int(peak_hour.index[0]) if len(peak_hour) else 0

    return {
        "total_this_month": total_this,
        "top_area": top_area_name,
        "top_crime": top_crime_name,
        "peak_hour": peak,
        "mom_change": mom,
        "month_label": latest.strftime("%B %Y"),
    }


def fmt_hour(h: int) -> str:
    suffix = "AM" if h < 12 else "PM"
    hh = h % 12
    if hh == 0:
        hh = 12
    return f"{hh:02d}:00 {suffix}"


def time_slot(hour: int) -> str:
    if 5 <= hour < 12:
        return "Morning"
    if 12 <= hour < 17:
        return "Afternoon"
    if 17 <= hour < 22:
        return "Evening"
    return "Night"


CATEGORY_COLORS = {"Violent": "#ef4444", "Theft": "#f59e0b", "Other": "#3b82f6"}
