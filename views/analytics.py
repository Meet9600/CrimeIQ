"""PAGE 2 — Crime Analytics."""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils import helpers as H
from utils.translation import tr, tr_data

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"]


def _trend_chart(df):
    ts = (df.set_index("date").resample("W").size()
          .reset_index(name="count"))
    fig = px.area(ts, x="date", y="count", markers=False)
    fig.update_traces(line_color="#3b82f6",
                      fillcolor="rgba(59,130,246,0.18)")
    theme = H.get_theme()
    fig.update_layout(
        height=320,
        title=dict(text=tr("Weekly Crime Trend"), font=dict(color=theme["text"], size=16)),
        xaxis_title=tr("Date"),
        yaxis_title=tr("Incidents"),
        **H.plotly_template()
    )
    return fig


def _donut(df):
    counts = df["crime_type"].value_counts().reset_index()
    counts.columns = ["crime_type", "count"]
    counts["crime_type"] = counts["crime_type"].map(tr_data)
    fig = px.pie(counts, names="crime_type", values="count", hole=0.58)
    fig.update_traces(textposition="inside", textinfo="percent")
    theme = H.get_theme()
    fig.update_layout(
        height=320,
        title=dict(text=tr("Crime Type Distribution"), font=dict(color=theme["text"], size=16)),
        **H.plotly_template()
    )
    return fig


def _hour_dow_heatmap(df):
    pivot = (df.groupby(["day_of_week", "hour"]).size()
             .reset_index(name="count")
             .pivot(index="day_of_week", columns="hour", values="count")
             .reindex(DAYS).fillna(0))
    theme = H.get_theme()
    bg_color = theme["bg"] if theme == H.LIGHT else "#0f1117"
    
    lang = st.session_state.get("language", "English")
    y_labels = [tr_data(d) for d in pivot.index]
    
    fig = go.Figure(go.Heatmap(
        z=pivot.values, x=[f"{h:02d}:00" for h in pivot.columns],
        y=y_labels,
        colorscale=[[0, bg_color], [0.35, "#1e3a8a"],
                    [0.7, "#f59e0b"], [1, "#ef4444"]],
        colorbar=dict(
            title=dict(text=tr("Incidents"), font=dict(color=theme["text"])),
            tickfont=dict(color=theme["text"])
        ),
        hovertemplate="%{y} · %{x}<br>%{z} " + f"{tr('incidents')}<extra></extra>",
    ))
    fig.update_layout(
        height=380,
        title=dict(text=tr("Incident Intensity (Hour × Day of Week)"), font=dict(color=theme["text"], size=16)),
        **H.plotly_template()
    )
    return fig


def _month_bar(df):
    by_month = (df.groupby(df["date"].dt.to_period("M").dt.to_timestamp())
                .size().reset_index(name="count"))
    by_month.columns = ["month", "count"]
    
    lang = st.session_state.get("language", "English")
    if lang == "ગુજરાતી":
        by_month["month_str"] = by_month["month"].apply(
            lambda x: f"{tr_data(x.strftime('%B'))} {x.strftime('%Y')}"
        )
    else:
        by_month["month_str"] = by_month["month"].dt.strftime("%b %Y")
        
    fig = px.bar(by_month, x="month_str", y="count")
    fig.update_traces(marker_color="#3b82f6")
    theme = H.get_theme()
    fig.update_layout(
        height=320,
        title=dict(text=tr("Month-wise Volume"), font=dict(color=theme["text"], size=16)),
        xaxis_title=tr("Month"),
        yaxis_title=tr("Incidents"),
        **H.plotly_template()
    )
    return fig


def _yoy(df):
    d = df.copy()
    d["yr"] = d["date"].dt.year
    d["m"] = d["date"].dt.month
    pivot = d.groupby(["yr", "m"]).size().reset_index(name="count")
    fig = go.Figure()
    palette = ["#3b82f6", "#ef4444", "#22c55e", "#f59e0b"]
    for i, yr in enumerate(sorted(pivot["yr"].unique())):
        sub = pivot[pivot["yr"] == yr]
        fig.add_trace(go.Scatter(
            x=sub["m"], y=sub["count"], mode="lines+markers",
            name=str(yr), line=dict(color=palette[i % len(palette)], width=3)))
    tmpl = H.plotly_template()
    tmpl.pop("xaxis", None)
    theme = H.get_theme()
    
    lang = st.session_state.get("language", "English")
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    if lang == "ગુજરાતી":
        month_names = ["જાન્યુ", "ફેબ્રુ", "માર્ચ", "એપ્રિલ", "મે", "જૂન", "જુલાઈ", "ઑગસ્ટ", "સપ્ટે", "ઓક્ટો", "નવે", "ડિસે"]
        
    fig.update_layout(
        height=320,
        title=dict(text=tr("Year-over-Year Comparison"), font=dict(color=theme["text"], size=16)),
        xaxis=dict(tickmode="array", tickvals=list(range(1, 13)),
                   ticktext=month_names,
                   gridcolor=theme["grid"],
                   tickfont=dict(color=theme["text"]),
                   title=dict(font=dict(color=theme["text"]))),
        **tmpl
    )
    return fig


def _top_areas(df):
    counts = df["area"].value_counts().head(10).reset_index()
    counts.columns = ["area", "count"]
    counts["area"] = counts["area"].map(tr_data)
    counts = counts.sort_values("count")
    fig = px.bar(counts, x="count", y="area", orientation="h")
    fig.update_traces(marker_color="#ef4444")
    theme = H.get_theme()
    fig.update_layout(
        height=380,
        title=dict(text=tr("Top 10 Crime Areas"), font=dict(color=theme["text"], size=16)),
        xaxis_title=tr("Incidents"),
        yaxis_title=tr("Area"),
        **H.plotly_template()
    )
    return fig


def render(df: pd.DataFrame):
    if df.empty:
        st.warning(tr("No records found in the active dataset feed. Please upload a CSV file on the Command Center or select a different feed in the sidebar."))
        return
    st.markdown(f"## {tr('Crime Analytics')}")
    lang = st.session_state.get("language", "English")
    
    if lang == "ગુજરાતી":
        how_to_use_text = (
            "નીચેના ફિલ્ટર્સનો ઉપયોગ કરીને ડેટાસેટનું વિશ્લેષણ કરો: **તારીખ મર્યાદા**, એક અથવા વધુ "
            "**ગુનાના પ્રકારો**, અને એક **વિસ્તાર**. દરેક ચાર્ટ સંપૂર્ણપણે ઇન્ટરેક્ટિવ છે: ચોક્કસ મૂલ્યો "
            "માટે હોવર કરો, ઝૂમ કરવા માટે ડ્રેગ કરો, રીસેટ કરવા માટે ડબલ-ક્લિક કરો. જ્યારે તમે ફિલ્ટર્સ "
            "બદલો છો ત્યારે ચાર્ટ્સ લાઈવ અપડેટ થાય છે."
        )
    else:
        how_to_use_text = (
            "Slice the dataset using the filters below — a **date range**, one or more "
            "**crime types**, and an **area**. Every chart is fully interactive: hover "
            "for exact values, drag to zoom, double-click to reset. Charts update live "
            "as you change filters."
        )
    H.how_to_use(how_to_use_text)

    # ---- filters ----
    f1, f2, f3 = st.columns([1.2, 1.4, 1])
    min_d, max_d = df["date"].min().date(), df["date"].max().date()
    with f1:
        dr = st.date_input(tr("Date range"), value=(min_d, max_d),
                           min_value=min_d, max_value=max_d)
    with f2:
        types = st.multiselect(tr("Crime types"),
                               sorted(df["crime_type"].unique()),
                               default=[], format_func=tr_data)
    with f3:
        area = st.selectbox(tr("Area"), ["All"] + sorted(df["area"].unique()), format_func=tr_data)

    fdf = df.copy()
    if isinstance(dr, (tuple, list)) and len(dr) == 2:
        fdf = fdf[(fdf["date"].dt.date >= dr[0]) &
                  (fdf["date"].dt.date <= dr[1])]
    if types:
        fdf = fdf[fdf["crime_type"].isin(types)]
    if area != "All":
        fdf = fdf[fdf["area"] == area]

    if fdf.empty:
        st.warning(tr("No records match the current filters."))
        return

    if lang == "ગુજરાતી":
        st.caption(f"**{len(fdf):,}** ઘટનાઓ દર્શાવે છે.")
    else:
        st.caption(f"Showing **{len(fdf):,}** incidents.")

    # Row 1
    r1c1, r1c2 = st.columns([1.4, 1])
    with r1c1:
        st.plotly_chart(_trend_chart(fdf), use_container_width=True)
    with r1c2:
        st.plotly_chart(_donut(fdf), use_container_width=True)

    # Row 2
    st.plotly_chart(_hour_dow_heatmap(fdf), use_container_width=True)

    # Row 3
    r3c1, r3c2 = st.columns(2)
    with r3c1:
        st.plotly_chart(_month_bar(fdf), use_container_width=True)
    with r3c2:
        st.plotly_chart(_yoy(fdf), use_container_width=True)

    # Row 4
    st.plotly_chart(_top_areas(fdf), use_container_width=True)
