"""PAGE 3 — Hotspot Map (Folium, lazy-loaded)."""

import numpy as np
import pandas as pd
import streamlit as st

from utils import helpers as H
from utils.translation import tr, tr_data
from models.train import cluster_hotspots

CAT_COLOR = {"Violent": "red", "Theft": "orange", "Other": "blue"}


@st.cache_data(show_spinner=False)
def _cluster_cached(df_hash: str, df: pd.DataFrame):
    return cluster_hotspots(df)


def render(df: pd.DataFrame):
    if df.empty:
        st.warning(tr("No records found in the active dataset feed. Please upload a CSV file on the Command Center or select a different feed in the sidebar."))
        return
    # lazy import so folium only loads when this page is active
    import folium
    from folium.plugins import HeatMap, MarkerCluster
    from streamlit_folium import st_folium

    st.markdown(f"## {tr('Hotspot Map')}")
    lang = st.session_state.get("language", "English")
    
    if lang == "ગુજરાતી":
        how_to_use_text = (
            "ઘટનાઓનું ઇન્ટરેક્ટિવ ભૌગોલિક દૃશ્ય. ગુના-ઘનતા હીટમેપ, DBSCAN-આધારિત ક્લસ્ટર માર્કર્સ "
            "અને વ્યક્તિગત ઘટના બિંદુઓ (રંગ-કોડેડ: લાલ = હિંસક, નારંગી = ચોરી, વાદળી = અન્ય) વચ્ચે સ્વિચ કરવા "
            "માટે **લેયર ટોગલ્સ** નો ઉપયોગ કરો. **કલાક ફિલ્ટર** સ્લાઇડરનો ઉપયોગ કરીને પીક સમય પ્રમાણે હોટસ્પોટમાં "
            "થતો બદલાવ જોઈ શકાય છે. સાઇડબાર ક્લસ્ટરિંગ એન્જિન દ્વારા શોધાયેલા પાંચ સૌથી ગીચ વિસ્તારોની યાદી દર્શાવે છે."
        )
    else:
        how_to_use_text = (
            "An interactive geographic view of incidents. Use the **layer toggles** to "
            "switch between a crime-density heatmap, DBSCAN-derived cluster markers, and "
            "individual incident points (colour-coded: red = violent, orange = theft, "
            "blue = other). The **hour slider** filters incidents to a single hour of the "
            "day so you can watch how hotspots shift. The sidebar lists the five densest "
            "zones found by the clustering engine."
        )
    H.how_to_use(how_to_use_text)

    t = H.get_theme()

    # ---- advanced filtering ----
    with st.expander(tr("Filter Geographic View"), expanded=False):
        f1, f2, f3 = st.columns([1.2, 1.4, 1])
        min_d, max_d = df["date"].min().date(), df["date"].max().date()
        with f1:
            dr = st.date_input(tr("Date range"), value=(min_d, max_d),
                               min_value=min_d, max_value=max_d, key="map_date_range")
        with f2:
            categories = st.multiselect(tr("Crime Categories"),
                                       ["Violent", "Theft", "Other"],
                                       default=[], key="map_categories", format_func=tr)
        with f3:
            area = st.selectbox(tr("Area / Zone"), ["All"] + sorted(df["area"].unique()), key="map_area", format_func=tr_data)

    fdf = df.copy()
    if isinstance(dr, (tuple, list)) and len(dr) == 2:
        fdf = fdf[(fdf["date"].dt.date >= dr[0]) &
                  (fdf["date"].dt.date <= dr[1])]
    if categories:
        fdf = fdf[fdf["category"].isin(categories)]
    if area != "All":
        fdf = fdf[fdf["area"] == area]

    if fdf.empty:
        st.warning(tr("No records match the current filters."))
        return

    # ---- controls ----
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        show_heat = st.checkbox(tr("Heatmap layer"), value=True)
    with c2:
        show_clusters = st.checkbox(tr("Cluster markers"), value=True)
    with c3:
        show_points = st.checkbox(tr("Incident points"), value=False)
    with c4:
        hour_filter = st.checkbox(tr("Filter by hour"), value=False)

    hour = None
    if hour_filter:
        hour = st.slider(tr("Hour of day"), 0, 23, 20,
                         help=tr("Show only incidents occurring in this hour"))

    with st.spinner(tr("Clustering incidents (DBSCAN)…")):
        clustered, summary, _ = _cluster_cached(
            f"{len(fdf)}-{fdf['date'].max()}", fdf)

    map_df = clustered
    if hour is not None:
        map_df = map_df[map_df["hour"] == hour]

    # ---- top hotspots in sidebar ----
    with st.sidebar:
        st.markdown(f"### {tr('Top Hotspot Zones')}")
        if not summary.empty:
            for _, r in summary.head(5).iterrows():
                zone_disp = r['zone'].replace("Hotspot", "હોટસ્પોટ") if lang == "ગુજરાતી" else r['zone']
                incident_desc = (
                    f"{int(r['incident_count'])} ઘટનાઓ · {tr_data(r['dominant_crime'])}<br>"
                    f"નજીક {tr_data(r['dominant_area'])}"
                    if lang == "ગુજરાતી" else
                    f"{int(r['incident_count'])} incidents · {r['dominant_crime']}<br>"
                    f"near {r['dominant_area']}"
                )
                st.markdown(
                    f"""<div style="background:{t['card']};border:1px solid {t['border']};
                    border-left:3px solid {t['red']};border-radius:10px;
                    padding:10px 12px;margin-bottom:8px;">
                    <div style="font-weight:700;">{zone_disp}</div>
                    <div style="color:{t['muted']};font-size:0.8rem;">
                    {incident_desc}</div></div>""",
                    unsafe_allow_html=True)
        else:
            st.caption(tr("No dense clusters detected."))

    # ---- build map ----
    center = [fdf["latitude"].median(), fdf["longitude"].median()]
    fmap = folium.Map(location=center, zoom_start=7, tiles="CartoDB dark_matter")

    if show_heat and len(map_df):
        heatmap_limit = 50000
        if len(map_df) > heatmap_limit:
            heatmap_data = map_df[["latitude", "longitude"]].sample(n=heatmap_limit, random_state=42).dropna().values.tolist()
        else:
            heatmap_data = map_df[["latitude", "longitude"]].dropna().values.tolist()
        
        HeatMap(heatmap_data,
                radius=12, blur=18, min_opacity=0.3,
                gradient={0.2: "blue", 0.5: "lime", 0.7: "orange", 1: "red"}
                ).add_to(fmap)

    if show_clusters and not summary.empty:
        cl_layer = folium.FeatureGroup(name=tr("Cluster markers"))
        for _, r in summary.iterrows():
            radius = 8 + min(22, r["incident_count"] / 12)
            zone_disp = r['zone'].replace("Hotspot", "હોટસ્પોટ") if lang == "ગુજરાતી" else r['zone']
            popup_text = (
                f"<b>{zone_disp}</b><br>{int(r['incident_count'])} ઘટનાઓ"
                f"<br>મુખ્ય: {tr_data(r['dominant_crime'])}"
                if lang == "ગુજરાતી" else
                f"<b>{r['zone']}</b><br>{int(r['incident_count'])} incidents"
                f"<br>Top: {r['dominant_crime']}"
            )
            folium.CircleMarker(
                location=[r["latitude"], r["longitude"]],
                radius=radius, color="#ef4444", fill=True,
                fill_color="#ef4444", fill_opacity=0.5, weight=2,
                popup=folium.Popup(popup_text, max_width=220),
            ).add_to(cl_layer)
        cl_layer.add_to(fmap)

    if show_points and len(map_df):
        mc = MarkerCluster(name=tr("Incident points"))
        sample = map_df.sample(min(400, len(map_df)), random_state=1)
        for _, r in sample.iterrows():
            color = CAT_COLOR.get(r["category"], "blue")
            if lang == "ગુજરાતી":
                popup = (f"<b>{tr_data(r['crime_type'])}</b><br>"
                         f"{r['date'].strftime('%d %b %Y · %H:%M')}<br>"
                         f"વિસ્તાર: {tr_data(r['area'])}<br>સ્થિતિ: {tr_data(r['status'])}")
            else:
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
    showing_txt = (
        f"દર્શાવેલ ઘટનાઓ {len(map_df):,}" + (f" · કલાક {hour}:00" if hour is not None else "")
        if lang == "ગુજરાતી" else
        f"Showing {len(map_df):,} incidents" + (f" · hour {hour}:00" if hour is not None else "")
    )
    st.markdown(
        f"""<div style="display:flex;gap:18px;flex-wrap:wrap;margin-top:8px;">
        <span><span style="color:#ef4444;">●</span> {tr('Violent')}</span>
        <span><span style="color:#f59e0b;">●</span> {tr('Theft')}</span>
        <span><span style="color:#3b82f6;">●</span> {tr('Other')}</span>
        <span style="color:{t['muted']};">{showing_txt}</span>
        </div>""",
        unsafe_allow_html=True)
