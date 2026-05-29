"""PAGE 3 — Hotspot Map (Folium, lazy-loaded)."""

import numpy as np
import pandas as pd
import streamlit as st

from utils import helpers as H
from models.train import cluster_hotspots

CAT_COLOR = {"Violent": "red", "Theft": "orange", "Other": "blue"}


@st.cache_data(show_spinner=False)
def _cluster_cached(df_hash: str, df: pd.DataFrame):
    return cluster_hotspots(df)


def render(df: pd.DataFrame):
    # lazy import so folium only loads when this page is active
    import folium
    from folium.plugins import HeatMap, MarkerCluster
    from streamlit_folium import st_folium

    st.markdown("## Hotspot Map")
    H.how_to_use(
        "An interactive geographic view of incidents. Use the **layer toggles** to "
        "switch between a crime-density heatmap, DBSCAN-derived cluster markers, and "
        "individual incident points (colour-coded: red = violent, orange = theft, "
        "blue = other). The **hour slider** filters incidents to a single hour of the "
        "day so you can watch how hotspots shift. The sidebar lists the five densest "
        "zones found by the clustering engine."
    )

    t = H.get_theme()

    # ---- advanced filtering ----
    with st.expander("Filter Geographic View", expanded=False):
        f1, f2, f3 = st.columns([1.2, 1.4, 1])
        min_d, max_d = df["date"].min().date(), df["date"].max().date()
        with f1:
            dr = st.date_input("Date range", value=(min_d, max_d),
                               min_value=min_d, max_value=max_d, key="map_date_range")
        with f2:
            categories = st.multiselect("Crime Categories",
                                       ["Violent", "Theft", "Other"],
                                       default=[], key="map_categories")
        with f3:
            area = st.selectbox("Area / Zone", ["All"] + sorted(df["area"].unique()), key="map_area")

    fdf = df.copy()
    if isinstance(dr, (tuple, list)) and len(dr) == 2:
        fdf = fdf[(fdf["date"].dt.date >= dr[0]) &
                  (fdf["date"].dt.date <= dr[1])]
    if categories:
        fdf = fdf[fdf["category"].isin(categories)]
    if area != "All":
        fdf = fdf[fdf["area"] == area]

    if fdf.empty:
        st.warning("No records match the current filters.")
        return

    # ---- controls ----
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        show_heat = st.checkbox("Heatmap layer", value=True)
    with c2:
        show_clusters = st.checkbox("Cluster markers", value=True)
    with c3:
        show_points = st.checkbox("Incident points", value=False)
    with c4:
        hour_filter = st.checkbox("Filter by hour", value=False)

    hour = None
    if hour_filter:
        hour = st.slider("Hour of day", 0, 23, 20,
                         help="Show only incidents occurring in this hour")

    with st.spinner("Clustering incidents (DBSCAN)…"):
        clustered, summary, _ = _cluster_cached(
            f"{len(fdf)}-{fdf['date'].max()}", fdf)

    map_df = clustered
    if hour is not None:
        map_df = map_df[map_df["hour"] == hour]

    # ---- top hotspots in sidebar ----
    with st.sidebar:
        st.markdown("### Top Hotspot Zones")
        if not summary.empty:
            for _, r in summary.head(5).iterrows():
                st.markdown(
                    f"""<div style="background:{t['card']};border:1px solid {t['border']};
                    border-left:3px solid {t['red']};border-radius:10px;
                    padding:10px 12px;margin-bottom:8px;">
                    <div style="font-weight:700;">{r['zone']}</div>
                    <div style="color:{t['muted']};font-size:0.8rem;">
                    {int(r['incident_count'])} incidents · {r['dominant_crime']}<br>
                    near {r['dominant_area']}</div></div>""",
                    unsafe_allow_html=True)
        else:
            st.caption("No dense clusters detected.")

    # ---- build map ----
    center = [fdf["latitude"].median(), fdf["longitude"].median()]
    fmap = folium.Map(location=center, zoom_start=7, tiles="CartoDB dark_matter")

    if show_heat and len(map_df):
        HeatMap(map_df[["latitude", "longitude"]].values.tolist(),
                radius=12, blur=18, min_opacity=0.3,
                gradient={0.2: "blue", 0.5: "lime", 0.7: "orange", 1: "red"}
                ).add_to(fmap)

    if show_clusters and not summary.empty:
        cl_layer = folium.FeatureGroup(name="Hotspot clusters")
        for _, r in summary.iterrows():
            radius = 8 + min(22, r["incident_count"] / 12)
            folium.CircleMarker(
                location=[r["latitude"], r["longitude"]],
                radius=radius, color="#ef4444", fill=True,
                fill_color="#ef4444", fill_opacity=0.5, weight=2,
                popup=folium.Popup(
                    f"<b>{r['zone']}</b><br>{int(r['incident_count'])} incidents"
                    f"<br>Top: {r['dominant_crime']}", max_width=220),
            ).add_to(cl_layer)
        cl_layer.add_to(fmap)

    if show_points and len(map_df):
        mc = MarkerCluster(name="Incidents")
        sample = map_df.sample(min(1500, len(map_df)), random_state=1)
        for _, r in sample.iterrows():
            color = CAT_COLOR.get(r["category"], "blue")
            popup = (f"<b>{r['crime_type']}</b><br>"
                     f"{r['date'].strftime('%d %b %Y · %H:%M')}<br>"
                     f"Area: {r['area']}<br>Status: {r['status']}")
            folium.CircleMarker(
                location=[r["latitude"], r["longitude"]], radius=4,
                color=color, fill=True, fill_color=color, fill_opacity=0.7,
                weight=1, popup=folium.Popup(popup, max_width=220),
            ).add_to(mc)
        mc.add_to(fmap)

    folium.LayerControl(collapsed=True).add_to(fmap)

    st_folium(fmap, use_container_width=True, height=560,
              returned_objects=[])

    # legend
    st.markdown(
        f"""<div style="display:flex;gap:18px;flex-wrap:wrap;margin-top:8px;">
        <span><span style="color:#ef4444;">●</span> Violent</span>
        <span><span style="color:#f59e0b;">●</span> Theft</span>
        <span><span style="color:#3b82f6;">●</span> Other</span>
        <span style="color:{t['muted']};">Showing {len(map_df):,} incidents
        {'· hour ' + str(hour) + ':00' if hour is not None else ''}</span>
        </div>""",
        unsafe_allow_html=True)
