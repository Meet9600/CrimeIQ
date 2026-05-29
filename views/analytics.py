"""PAGE 2 — Crime Analytics."""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils import helpers as H

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"]


def _trend_chart(df):
    ts = (df.set_index("date").resample("W").size()
          .reset_index(name="count"))
    fig = px.area(ts, x="date", y="count", markers=False)
    fig.update_traces(line_color="#3b82f6",
                      fillcolor="rgba(59,130,246,0.18)")
    fig.update_layout(height=320, title="Weekly Crime Trend",
                      **H.plotly_template())
    return fig


def _donut(df):
    counts = df["crime_type"].value_counts().reset_index()
    counts.columns = ["crime_type", "count"]
    fig = px.pie(counts, names="crime_type", values="count", hole=0.58)
    fig.update_traces(textposition="inside", textinfo="percent")
    fig.update_layout(height=320, title="Crime Type Distribution",
                      **H.plotly_template())
    return fig


def _hour_dow_heatmap(df):
    pivot = (df.groupby(["day_of_week", "hour"]).size()
             .reset_index(name="count")
             .pivot(index="day_of_week", columns="hour", values="count")
             .reindex(DAYS).fillna(0))
    fig = go.Figure(go.Heatmap(
        z=pivot.values, x=[f"{h:02d}:00" for h in pivot.columns],
        y=pivot.index,
        colorscale=[[0, "#0f1117"], [0.35, "#1e3a8a"],
                    [0.7, "#f59e0b"], [1, "#ef4444"]],
        colorbar=dict(title="Count"),
        hovertemplate="%{y} · %{x}<br>%{z} incidents<extra></extra>",
    ))
    fig.update_layout(height=380, title="Incident Intensity — Hour × Day of Week",
                      **H.plotly_template())
    return fig


def _month_bar(df):
    by_month = (df.groupby(df["date"].dt.to_period("M").dt.to_timestamp())
                .size().reset_index(name="count"))
    by_month.columns = ["month", "count"]
    fig = px.bar(by_month, x="month", y="count")
    fig.update_traces(marker_color="#3b82f6")
    fig.update_layout(height=320, title="Month-wise Volume",
                      **H.plotly_template())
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
    fig.update_layout(height=320, title="Year-over-Year Comparison",
                      xaxis=dict(tickmode="array", tickvals=list(range(1, 13)),
                                 ticktext=["Jan", "Feb", "Mar", "Apr", "May",
                                           "Jun", "Jul", "Aug", "Sep", "Oct",
                                           "Nov", "Dec"],
                                 gridcolor=H.get_theme()["grid"]),
                      **tmpl)
    return fig


def _top_areas(df):
    counts = df["area"].value_counts().head(10).reset_index()
    counts.columns = ["area", "count"]
    counts = counts.sort_values("count")
    fig = px.bar(counts, x="count", y="area", orientation="h")
    fig.update_traces(marker_color="#ef4444")
    fig.update_layout(height=380, title="Top 10 Crime Areas",
                      **H.plotly_template())
    return fig


def render(df: pd.DataFrame):
    st.markdown("## Crime Analytics")
    H.how_to_use(
        "Slice the dataset using the filters below — a **date range**, one or more "
        "**crime types**, and an **area**. Every chart is fully interactive: hover "
        "for exact values, drag to zoom, double-click to reset. Charts update live "
        "as you change filters."
    )

    # ---- filters ----
    f1, f2, f3 = st.columns([1.2, 1.4, 1])
    min_d, max_d = df["date"].min().date(), df["date"].max().date()
    with f1:
        dr = st.date_input("Date range", value=(min_d, max_d),
                           min_value=min_d, max_value=max_d)
    with f2:
        types = st.multiselect("Crime types",
                               sorted(df["crime_type"].unique()),
                               default=[])
    with f3:
        area = st.selectbox("Area", ["All"] + sorted(df["area"].unique()))

    fdf = df.copy()
    if isinstance(dr, (tuple, list)) and len(dr) == 2:
        fdf = fdf[(fdf["date"].dt.date >= dr[0]) &
                  (fdf["date"].dt.date <= dr[1])]
    if types:
        fdf = fdf[fdf["crime_type"].isin(types)]
    if area != "All":
        fdf = fdf[fdf["area"] == area]

    if fdf.empty:
        st.warning("No records match the current filters.")
        return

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
