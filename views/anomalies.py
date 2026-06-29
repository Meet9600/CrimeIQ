"""PAGE 6 — Anomaly Detection (Isolation Forest)."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils import helpers as H
from utils.translation import tr, tr_data
from models.train import detect_anomalies
from database import db


@st.cache_data(show_spinner=False)
def _detect_cached(df_hash, df, contamination):
    return detect_anomalies(df, contamination=contamination)


def render(df: pd.DataFrame):
    if df.empty:
        st.warning(tr("No records found in the active dataset feed. Please upload a CSV file on the Command Center or select a different feed in the sidebar."))
        return
    st.markdown(f"## {tr('Anomaly Detection')}")
    lang = st.session_state.get("language", "English")
    
    if lang == "ગુજરાતી":
        how_to_use_text = (
            "**આઇસોલેશન ફોરેસ્ટ** એલગોરિધમનો ઉપયોગ કરીને દૈનિક ગુનાની સંખ્યાના આધારે અસામાન્ય પ્રવૃત્તિ શોધી કાઢવામાં આવે છે. "
            "**શોધ સંવેદનશીલતા** સ્લાઇડર વડે શોધવાની તીવ્રતા નક્કી કરો, જ્યાં ઉચ્ચ મૂલ્ય વધુ ચેતવણીઓ આપશે. "
            "ચાર્ટ પર અસામાન્ય દિવસો લાલ રંગમાં દર્શાવાશે; દરેક અસાધારણ પ્રવૃત્તિ જોખમ સ્તરના બેજ સાથે "
            "અહીં લોગ તરીકે દેખાશે."
        )
    else:
        how_to_use_text = (
            "An **Isolation Forest** is fit on daily incident counts per area (plus "
            "day-of-week and per-area z-score) to flag statistically unusual activity. "
            "The **sensitivity slider** controls the expected proportion of anomalies — "
            "higher values surface more (but noisier) alerts. The time-series highlights "
            "flagged days in red; each detected anomaly gets an alert card with a "
            "severity badge and is written to the anomaly log."
        )
    H.how_to_use(how_to_use_text)

    # ---- advanced filtering ----
    with st.expander(tr("Filter Anomaly Scan View"), expanded=False):
        f1, f2 = st.columns(2)
        min_d, max_d = df["date"].min().date(), df["date"].max().date()
        with f1:
            dr = st.date_input(tr("Date range"), value=(min_d, max_d),
                               min_value=min_d, max_value=max_d, key="anom_date_range")
        with f2:
            area = st.selectbox(tr("Area / Zone"), ["All"] + sorted(df["area"].unique()), key="anom_area", format_func=tr_data)

    fdf = df.copy()
    if isinstance(dr, (tuple, list)) and len(dr) == 2:
        fdf = fdf[(fdf["date"].dt.date >= dr[0]) &
                  (fdf["date"].dt.date <= dr[1])]
    if area != "All":
        fdf = fdf[fdf["area"] == area]

    if fdf.empty:
        st.warning(tr("No records match the current filters."))
        return

    sens = st.slider(tr("Detection sensitivity"), 0.01, 0.12, 0.03, step=0.01,
                     help=tr("Higher = more anomalies flagged (contamination)"))

    with st.spinner(tr("Running Isolation Forest scan…")):
        daily = _detect_cached(f"{len(fdf)}-{fdf['date'].max()}", fdf, sens)

    total_daily = daily.groupby("day")["count"].sum().reset_index()
    anoms = daily[daily["is_anomaly"]].copy().sort_values("day")

    # ---- KPIs ----
    H.glass_row([
        H.glass_card("Days Analysed", f"{daily['day'].nunique():,}", risk="low"),
        H.glass_card("Anomalies Found", f"{len(anoms):,}",
                     risk="high" if len(anoms) else "low"),
        H.glass_card("Sensitivity", f"{sens*100:.0f}%", risk="medium"),
        H.glass_card("Max Deviation",
                     f"{daily['score'].max():.0f}/100", risk="high"),
    ])

    # ---- time-series with anomalies ----
    H.section_header("Daily Incident Volume (Anomalies in Red)")
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=total_daily["day"], y=total_daily["count"], mode="lines",
        line=dict(color="#3b82f6", width=1.5), name=tr("Daily total") if lang == "English" else "દૈનિક કુલ"))
    if not anoms.empty:
        # aggregate anomalous days to city level for plotting markers
        anom_days = anoms.groupby("day")["count"].sum().reset_index()
        merged = total_daily.merge(anom_days[["day"]], on="day")
        fig.add_trace(go.Scatter(
            x=merged["day"], y=merged["count"], mode="markers",
            marker=dict(color="#ef4444", size=10, symbol="x"),
            name=tr("Anomaly") if lang == "English" else "અસાધારણ પ્રવૃત્તિ"))
    fig.update_layout(height=360, **H.plotly_template())
    st.plotly_chart(fig, use_container_width=True)

    # ---- alert cards ----
    if anoms.empty:
        H.alert_banner("No anomalies detected at the current sensitivity.",
                       kind="ok")
    else:
        H.section_header("Active Alerts")
        recent = anoms.sort_values("score", ascending=False).head(8)
        cols = st.columns(2)
        t = H.get_theme()
        for i, (_, r) in enumerate(recent.iterrows()):
            sev = ("CRITICAL" if r["score"] >= 80 else
                   "HIGH" if r["score"] >= 60 else "MEDIUM")
            day_start = pd.Timestamp(r["day"]).floor("D")
            day_end = day_start + pd.Timedelta(days=1)
            day_area = fdf[(fdf["date"] >= day_start) & (fdf["date"] < day_end) & (fdf["area"] == r["area"])]
            crime = (day_area["crime_type"].mode().iloc[0]
                     if not day_area.empty else "—")
            
            if lang == "ગુજરાતી":
                alert_desc = (
                    f"{r['day'].strftime('%d %b %Y')} &nbsp;·&nbsp; {int(r['count'])} ઘટનાઓ<br>"
                    f"મુખ્ય ગુનો: {tr_data(crime)} &nbsp;·&nbsp; "
                    f"વિચલન સ્કોર: <b style='color:{t['red']};'>{r['score']:.0f}/100</b>"
                )
            else:
                alert_desc = (
                    f"{r['day'].strftime('%d %b %Y')} &nbsp;·&nbsp; {int(r['count'])} incidents<br>"
                    f"Dominant: {crime} &nbsp;·&nbsp;"
                    f"Deviation score: <b style='color:{t['red']};'>{r['score']:.0f}/100</b>"
                )
            with cols[i % 2]:
                st.markdown(
                    f"""<div style="background:{t['card']};border:1px solid {t['border']};
                    border-left:4px solid {t['red']};border-radius:12px;
                    padding:14px 16px;margin-bottom:10px;">
                    <div style="display:flex;justify-content:space-between;
                    align-items:center;">
                    <b>{tr_data(r['area'])}</b>{H.badge(sev)}</div>
                    <div style="color:{t['muted']};font-size:0.85rem;margin-top:6px;">
                    {alert_desc}</div></div>""",
                    unsafe_allow_html=True)

            # log to DB (best effort)
            try:
                db.log_anomaly(r["day"], r["area"], crime, r["score"], sev)
            except Exception:
                pass

    # ---- historical log ----
    H.section_header("Historical Anomaly Log")
    if not anoms.empty:
        log = anoms.sort_values("day", ascending=False).copy()
        log["day"] = log["day"].dt.strftime("%d %b %Y")
        log["area"] = log["area"].map(tr_data)
        log = log[["day", "area", "count", "score"]]
        
        if lang == "ગુજરાતી":
            log.columns = ["તારીખ", "વિસ્તાર", "ઘટનાઓ", "વિચલન સ્કોર"]
        else:
            log.columns = ["Date", "Area", "Incidents", "Deviation Score"]
        st.dataframe(log, use_container_width=True, hide_index=True, height=300)
    else:
        st.caption(tr("Log is empty at this sensitivity."))
