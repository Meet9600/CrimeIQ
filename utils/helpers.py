"""
Shared helpers for CrimeIQ: CSS injection, theming, KPI computation,
small reusable HTML components, and footer.
"""

import streamlit as st
import pandas as pd
import numpy as np
from utils.translation import tr, tr_data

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
    "shadow": "0 8px 24px rgba(0,0,0,0.3)",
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
    "shadow": "0 6px 18px rgba(26,31,46,0.06)",
}


def get_theme():
    mode = st.session_state.get("theme_mode", "Light")
    return DARK if mode == "Dark" else LIGHT


def plotly_template():
    """Return a dict layout matching the active theme for Plotly figures."""
    t = get_theme()
    color = t["text"]
    grid = t["grid"]
    return dict(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=color, family="Inter, system-ui, sans-serif", size=13),
        xaxis=dict(
            gridcolor=grid, 
            zerolinecolor=grid,
            title=dict(font=dict(color=color)),
            tickfont=dict(color=color)
        ),
        yaxis=dict(
            gridcolor=grid, 
            zerolinecolor=grid,
            title=dict(font=dict(color=color)),
            tickfont=dict(color=color)
        ),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            font=dict(color=color)
        ),
        hoverlabel=dict(
            bgcolor=t["card"],
            font=dict(color=color, family="Inter, system-ui, sans-serif", size=12),
            bordercolor=t["border"]
        ),
        margin=dict(l=10, r=10, t=40, b=10),
    )


def inject_css():
    """Global CSS. Adapts to the active theme."""
    t = get_theme()
    css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

    :root, .stApp, [data-testid="stAppViewContainer"] {{
        --primary-color: {t['accent']} !important;
        --background-color: {t['bg']} !important;
        --secondary-background-color: {t['card2']} !important;
        --text-color: {t['text']} !important;
    }}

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

    section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div {{
        background: linear-gradient(180deg, {t['card']} 0%, {t['bg']} 100%) !important;
        background-color: {t['bg']} !important;
        border-right: 1px solid {t['border']} !important;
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
        box-shadow: {t['shadow']};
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

    /* ---- Buttons ---- */
    .stButton button, 
    .stDownloadButton button,
    div[data-testid="stFormSubmitButton"] button,
    button[data-testid="stBaseButton-secondary"] {{
        border-radius: 10px !important;
        border: 1px solid {t['border']} !important;
        background: {t['card2']} !important;
        color: {t['text']} !important;
        padding: 8px 16px !important;
        font-weight: 600 !important;
        transition: all 0.15s ease !important;
        height: auto !important;
        min-height: 38px !important;
        box-shadow: none !important;
        outline: none !important;
    }}
    .stButton button:hover, 
    .stDownloadButton button:hover,
    div[data-testid="stFormSubmitButton"] button:hover,
    button[data-testid="stBaseButton-secondary"]:hover {{
        border-color: {t['accent']} !important;
        color: {t['accent']} !important;
        background: {t['accent']}12 !important;
    }}
    .stButton button:active, 
    .stDownloadButton button:active,
    div[data-testid="stFormSubmitButton"] button:active,
    button[data-testid="stBaseButton-secondary"]:active {{
        background: {t['accent']}22 !important;
        color: {t['accent']} !important;
    }}

    /* Primary Action Buttons (if any) */
    button[data-testid="stBaseButton-primary"] {{
        border-radius: 10px !important;
        border: 1px solid {t['accent']} !important;
        background: {t['accent']} !important;
        color: #ffffff !important;
        padding: 8px 16px !important;
        font-weight: 600 !important;
        transition: all 0.15s ease !important;
        height: auto !important;
        min-height: 38px !important;
        box-shadow: none !important;
        outline: none !important;
    }}
    button[data-testid="stBaseButton-primary"]:hover {{
        background: {t['accent']}ee !important;
        border-color: {t['accent']}ee !important;
        color: #ffffff !important;
    }}

    /* ---- Selectbox & Multiselect Styling ---- */
    div[data-baseweb="select"] {{
        background-color: {t['card2']} !important;
        border: 1px solid {t['border']} !important;
        border-radius: 10px !important;
        transition: border-color 0.15s ease !important;
    }}
    div[data-baseweb="select"]:focus-within {{
        border-color: {t['accent']} !important;
    }}
    /* remove inner borders and backgrounds from BaseWeb nested containers */
    div[data-baseweb="select"] > div {{
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }}
    div[role="combobox"] {{
        background-color: {t['card2']} !important;
        border: 1px solid {t['border']} !important;
        border-radius: 10px !important;
    }}
    /* style text inside selectboxes */
    div[data-baseweb="select"] span, 
    div[data-baseweb="select"] div, 
    div[role="combobox"] span, 
    div[role="combobox"] div {{
        color: {t['text']} !important;
    }}
    /* select box placeholders and inputs */
    div[data-baseweb="select"] div[class*="placeholder"],
    div[data-baseweb="select"] [data-placeholder] {{
        color: {t['muted']} !important;
    }}
    div[data-baseweb="select"] input {{
        color: {t['text']} !important;
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
        padding: 0 !important;
    }}

    /* ---- Input fields & Textareas (Text, Number, Date, etc.) ---- */
    div[data-baseweb="input"] {{
        background-color: {t['card2']} !important;
        border: 1px solid {t['border']} !important;
        border-radius: 10px !important;
        transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
    }}
    div[data-baseweb="input"]:focus-within {{
        border-color: {t['accent']} !important;
    }}
    div[data-baseweb="input"] input, 
    div[data-baseweb="input"] textarea,
    input,
    textarea {{
        background-color: transparent !important;
        border: none !important;
        color: {t['text']} !important;
        box-shadow: none !important;
    }}

    /* ---- Dropdown menus (Selectbox & Multiselect Options) ---- */
    div[data-baseweb="popover"] ul,
    div[role="listbox"] {{
        background-color: {t['card']} !important;
        border: 1px solid {t['border']} !important;
        border-radius: 10px !important;
    }}
    div[data-baseweb="popover"] li,
    div[role="listbox"] [role="option"] {{
        color: {t['text']} !important;
        background-color: transparent !important;
        transition: background-color 0.15s ease, color 0.15s ease !important;
    }}
    div[data-baseweb="popover"] li:hover,
    div[role="listbox"] [role="option"]:hover,
    div[role="listbox"] [aria-selected="true"] {{
        background-color: {t['accent']}22 !important;
        color: {t['accent']} !important;
    }}

    /* ---- Date Picker Calendar Widget ---- */
    div[data-baseweb="calendar"] {{
        background-color: {t['card']} !important;
        border: 1px solid {t['border']} !important;
        border-radius: 12px !important;
        padding: 8px !important;
    }}
    div[data-baseweb="calendar"] * {{
        color: {t['text']} !important;
    }}
    div[data-baseweb="calendar"] button {{
        background-color: transparent !important;
        border: none !important;
        color: {t['text']} !important;
        border-radius: 50% !important;
        width: 34px !important;
        height: 34px !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        transition: background-color 0.15s ease, color 0.15s ease !important;
    }}
    div[data-baseweb="calendar"] button:hover {{
        background-color: {t['accent']}22 !important;
        color: {t['accent']} !important;
    }}
    div[data-baseweb="calendar"] [aria-selected="true"] {{
        background-color: {t['accent']} !important;
        color: #ffffff !important;
        border-radius: 50% !important;
    }}
    div[data-baseweb="calendar"] [aria-selected="true"] * {{
        color: #ffffff !important;
    }}
    div[data-baseweb="calendar"] button:disabled,
    div[data-baseweb="calendar"] button:disabled * {{
        color: {t['muted']} !important;
        opacity: 0.35 !important;
        cursor: not-allowed !important;
        background-color: transparent !important;
    }}

    /* ---- Tags/Pills ---- */
    span[data-baseweb="tag"] {{
        background-color: {t['accent']}22 !important;
        color: {t['accent']} !important;
        border: 1px solid {t['accent']}44 !important;
    }}
    span[data-baseweb="tag"] span {{
        color: {t['accent']} !important;
    }}
    div[data-baseweb="select"] svg {{
        fill: {t['text']} !important;
        color: {t['text']} !important;
    }}
    span[data-baseweb="tag"] svg {{
        fill: {t['accent']} !important;
    }}

    /* ---- Text visibility & Captions ---- */
    label[data-testid="stWidgetLabel"] p {{
        color: {t['text']} !important;
        font-weight: 500;
    }}
    div[data-testid="stCaptionContainer"],
    div[data-testid="stCaptionContainer"] p,
    div[data-testid="stCaptionContainer"] * {{
        color: {t['muted']} !important;
    }}
    div[data-testid="stMarkdownContainer"] {{
        color: {t['text']} !important;
    }}
    div[role="radiogroup"] label p {{
        color: {t['text']} !important;
    }}
    /* ---- Expander Styling ---- */
    div[data-testid="stExpander"] {{
        background-color: {t['card']} !important;
        border: 1px solid {t['border']} !important;
        border-radius: 12px !important;
        overflow: hidden !important;
    }}
    div[data-testid="stExpander"] summary,
    div[data-testid="stExpander"] [role="button"] {{
        background-color: {t['card2']} !important;
        color: {t['text']} !important;
        border: none !important;
    }}
    div[data-testid="stExpander"] summary:hover,
    div[data-testid="stExpander"] [role="button"]:hover {{
        background-color: {t['accent']}12 !important;
    }}
    div[data-testid="stExpander"] summary *,
    div[data-testid="stExpander"] [role="button"] * {{
        color: {t['text']} !important;
    }}
    div[data-testid="stExpander"] > div {{
        background-color: {t['card']} !important;
    }}
    div[data-testid="stExpander"] p, 
    div[data-testid="stExpander"] span {{
        color: {t['text']} !important;
    }}
    div[data-testid="stNotification"] p,
    div[data-testid="stNotification"] * {{
        color: {t['text']} !important;
    }}
    iframe[title="streamlit_option_menu.option_menu"] {{
        background-color: transparent !important;
        border: none !important;
    }}
    /* ---- Slider Widget ---- */
    div[data-testid="stSlider"] * {{
        color: {t['text']} !important;
    }}
    /* ---- File Uploader Widget ---- */
    div[data-testid="stFileUploader"],
    div[data-testid="stFileUploader"] > section,
    div[data-testid="stFileUploaderDropzone"],
    div[data-testid="stFileUploaderDropzone"] > section {{
        background-color: {t['card']} !important;
        border: 1px dashed {t['border']} !important;
        border-radius: 12px !important;
    }}
    div[data-testid="stFileUploader"] *,
    div[data-testid="stFileUploaderDropzone"] * {{
        color: {t['text']} !important;
    }}
    div[data-testid="stFileUploader"] button,
    div[data-testid="stFileUploaderDropzone"] button {{
        background-color: {t['card2']} !important;
        border: 1px solid {t['border']} !important;
        color: {t['text']} !important;
        border-radius: 10px !important;
    }}
    div[data-testid="stFileUploader"] button:hover,
    div[data-testid="stFileUploaderDropzone"] button:hover {{
        border-color: {t['accent']} !important;
        color: {t['accent']} !important;
        background-color: {t['accent']}12 !important;
    }}
    /* ---- Inline Code Block Styling ---- */
    div[data-testid="stMarkdownContainer"] code,
    code {{
        background-color: {t['card2']} !important;
        color: {t['accent']} !important;
        padding: 2px 6px !important;
        border-radius: 4px !important;
        font-family: 'JetBrains Mono', monospace !important;
        font-size: 0.9em !important;
        border: 1px solid {t['border']} !important;
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Reusable HTML components
# ---------------------------------------------------------------------------

def section_header(title: str):
    st.markdown(
        f'<div class="section-head"><div class="bar"></div><h3>{tr(title)}</h3></div>',
        unsafe_allow_html=True,
    )
    st.markdown("<div></div>", unsafe_allow_html=True)


def glass_card(label: str, value: str, delta: str = "", risk: str = "",
               delta_dir: str = "") -> str:
    risk_cls = {"high": "risk-high", "medium": "risk-med",
                "low": "risk-low"}.get(risk, "")
    delta_html = ""
    if delta:
        lang = st.session_state.get("language", "English")
        disp_delta = delta
        if lang == "ગુજરાતી":
            disp_delta = disp_delta.replace("vs last month", "ગયા મહિનાની સરખામણીએ")
            disp_delta = disp_delta.replace("of incidents", "ઘટનાઓ")
        dcls = "up" if delta_dir == "up" else ("down" if delta_dir == "down" else "")
        arrow = "▲" if delta_dir == "up" else ("▼" if delta_dir == "down" else "")
        delta_html = f'<div class="delta {dcls}">{arrow} {disp_delta}</div>'
    return (
        f'<div class="glass-card {risk_cls}">'
        f'<div class="label">{tr(label)}</div>'
        f'<div class="value">{tr_data(value)}</div>{delta_html}</div>'
    )


def glass_row(cards: list):
    st.markdown(f'<div class="glass-row">{"".join(cards)}</div>',
                unsafe_allow_html=True)


def badge(level: str) -> str:
    return f'<span class="badge {level.lower()}">{tr_data(level)}</span>'


def alert_banner(text: str, kind: str = "danger"):
    t = get_theme()
    dot = t["red"] if kind == "danger" else t["green"]
    st.markdown(
        f'<div class="alert-banner {kind}">'
        f'<span class="icon" style="color:{dot};font-size:1.3rem;line-height:1;">'
        f'&#9679;</span><span>{tr(text)}</span></div>',
        unsafe_allow_html=True,
    )


def footer():
    lang = st.session_state.get("language", "English")
    text = (
        'CrimeIQ &nbsp;|&nbsp; ગુનાકીય પદ્ધતિ વિશ્લેષણ અને ઇન્ટેલિજન્સ &nbsp;|&nbsp; <b>મશીન લર્નિંગ</b> દ્વારા સંચાલિત'
        if lang == "ગુજરાતી" else
        'CrimeIQ &nbsp;|&nbsp; Crime Pattern Analysis &amp; Intelligence &nbsp;|&nbsp; Powered by <b>Machine Learning</b>'
    )
    st.markdown(
        f'<div class="ciq-footer">{text}</div>',
        unsafe_allow_html=True,
    )


def how_to_use(text: str):
    with st.expander(tr("How to use this page")):
        st.markdown(tr(text))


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
