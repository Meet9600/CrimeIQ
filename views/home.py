"""PAGE 1 — Command Center (home)."""

import time
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils import helpers as H
from utils.data_loader import load_uploaded_csv
from utils.translation import tr, tr_data, translate_df
from models.train import detect_anomalies


def _mini_heatmap(df):
    """Compact hour x day-of-week heatmap for the home preview."""
    days = ["Monday", "Tuesday", "Wednesday", "Thursday",
            "Friday", "Saturday", "Sunday"]
    pivot = (df.groupby(["day_of_week", "hour"]).size()
             .reset_index(name="count")
             .pivot(index="day_of_week", columns="hour", values="count")
             .reindex(days).fillna(0))
    
    lang = st.session_state.get("language", "English")
    y_labels = [tr_data(d)[:3] if lang == "English" else tr_data(d) for d in pivot.index]
    
    theme = H.get_theme()
    bg_color = theme["bg"] if theme == H.LIGHT else "#0f1117"
    fig = go.Figure(go.Heatmap(
        z=pivot.values, x=[f"{h:02d}" for h in pivot.columns],
        y=y_labels,
        colorscale=[[0, bg_color], [0.4, "#1e3a8a"],
                    [0.7, "#f59e0b"], [1, "#ef4444"]],
        showscale=False, hovertemplate="%{y} %{x}:00<br>%{z} " + f"{tr('incidents')}<extra></extra>",
    ))
    fig.update_layout(height=230, **H.plotly_template())
    fig.update_layout(margin=dict(l=10, r=10, t=10, b=10))
    return fig


def render(df: pd.DataFrame):
    t = H.get_theme()
    lang = st.session_state.get("language", "English")

    # ---- live header ----
    now = datetime.now()
    st.markdown(
        f"""
        <div style="display:flex;justify-content:space-between;align-items:flex-end;
                    margin-bottom:6px;flex-wrap:wrap;gap:10px;">
          <div>
            <div style="font-size:2rem;font-weight:800;letter-spacing:-0.03em;">
              {tr('Command Center')}
            </div>
            <div style="color:{t['muted']};font-size:0.9rem;">
              {tr('Operational overview & situational awareness')}
            </div>
          </div>
          <div style="text-align:right;font-family:'JetBrains Mono',monospace;">
            <div style="font-size:1.3rem;font-weight:700;color:{t['accent']};">
              {now.strftime('%H:%M:%S')}
            </div>
            <div style="color:{t['muted']};font-size:0.85rem;">
              {tr(now.strftime('%A'))}, {now.strftime('%d')} {tr(now.strftime('%B'))} {now.strftime('%Y')}
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if lang == "ગુજરાતી":
        how_to_use_text = (
            "**કમાન્ડ સેન્ટર** વર્તમાન મહિનાના ગુનાખોરીના ચિત્રનો એક નજરમાં સારાંશ આપે છે. "
            "નવીનતમ લોડ થયેલ ડેટા સામે KPI કાર્ડ્સ અપડેટ થાય છે. તમારા પોતાના CSV લાવવા માટે "
            "નીચે આપેલા અપલોડરનો ઉપયોગ કરો (NCRB / રાજ્ય ગુના નિકાસ, અથવા તારીખ + ગુના-પ્રકાર કૉલમ ધરાવતી "
            "કોઈપણ ફાઇલ). જ્યારે અસાધારણ પ્રવૃત્તિ શોધ એન્જિન અસામાન્ય વધારો શોધે છે ત્યારે લાલ બેનર "
            "આપમેળે દેખાય છે."
        )
    else:
        how_to_use_text = (
            "The **Command Center** gives a one-glance summary of the current month's "
            "crime picture. KPI cards update against the latest data loaded. Use the "
            "uploader below to bring in your own CSV (an NCRB / state crime export, or "
            "any file with a date + crime-type column). The red banner appears "
            "automatically when the anomaly engine detects an unusual spike."
        )
    H.how_to_use(how_to_use_text)

    # ---- file uploader ----
    with st.expander(tr("Load a custom dataset (CSV)")):
        if lang == "ગુજરાતી":
            uploader_desc = """
            <div style="font-size:0.85rem; line-height:1.6; margin-bottom:12px; color:#8b92a8;">
              તમારા પોતાના રેકોર્ડ્સનું વિશ્લેષણ કરવા માટે, <b>CSV ફાઇલ</b> અપલોડ કરો. 
              સિસ્ટમ સામાન્ય ડેટાબેઝ કૉલમ હેડર્સને આપમેળે ઓળખે છે અને મેપ કરે છે:
              <ul style="margin: 6px 0; padding-left: 18px;">
                <li><b>તારીખ (ફરજિયાત)</b>: <code>date</code>, <code>fir_date</code>, <code>occurred_on</code>, <code>datetime</code></li>
                <li><b>ગુનાનો પ્રકાર (ફરજિયાત)</b>: <code>crime_type</code>, <code>crime_head</code>, <code>primary_type</code></li>
                <li><b>વિસ્તાર/ઝોન (વૈકલ્પિક)</b>: <code>area</code>, <code>police_station</code>, <code>district</code></li>
                <li><b>સ્થિતિ (વૈકલ્પિક)</b>: <code>status</code>, <code>disposal</code>, <code>case_status</code></li>
                <li><b>કોઓર્ડિનેટ્સ (વૈકલ્પિક)</b>: <code>latitude</code> / <code>longitude</code> (ખૂટતા મૂલ્યો આપમેળે વિસ્તાર સેન્ટ્રોઇડ્સ પર સેટ થાય છે!)</li>
              </ul>
            </div>
            """
            uploader_label = "ગુનાનો CSV અપલોડ કરો"
            spinner_text = "ડેટાસેટનું વિશ્લેષણ અને સામાન્યીકરણ ચાલુ છે..."
            success_text = "લોડ થયેલ છે {:,} રેકોર્ડ્સ. ડેશબોર્ડ ફરીથી લોડ થાય છે..."
            error_text = "ફાઇલ પાર્સ કરી શકાઈ નથી: {}"
        else:
            uploader_desc = f"""
            <div style="font-size:0.85rem; line-height:1.6; margin-bottom:12px; color:{t['muted']};">
              To analyze your own records, upload a <b>CSV file</b>. 
              The system auto-detects and maps typical database column headers (case-insensitive) out-of-the-box:
              <ul style="margin: 6px 0; padding-left: 18px;">
                <li><b>Date (Mandatory)</b>: <code>date</code>, <code>fir_date</code>, <code>occurred_on</code>, <code>datetime</code>, <code>timestamp</code></li>
                <li><b>Crime Type (Mandatory)</b>: <code>crime_type</code>, <code>crime_head</code>, <code>primary_type</code>, <code>offense</code>, <code>offence</code></li>
                <li><b>Area/Zone (Optional)</b>: <code>area</code>, <code>police_station</code>, <code>district</code>, <code>neighborhood</code></li>
                <li><b>Status (Optional)</b>: <code>status</code>, <code>disposal</code>, <code>case_status</code>, <code>arrest</code></li>
                <li><b>Coordinates (Optional)</b>: <code>latitude</code> / <code>longitude</code> (Missing values are automatically resolved to district centroids!)</li>
              </ul>
            </div>
            """
            uploader_label = "Upload crime CSV"
            spinner_text = "Parsing and normalising dataset…"
            success_text = "Loaded {:,} records. Reloading dashboard…"
            error_text = "Could not parse file: {}"

        st.markdown(uploader_desc, unsafe_allow_html=True)
        up = st.file_uploader(uploader_label, type=["csv"],
                               label_visibility="collapsed")
        if up is not None:
            file_key = f"{up.name}_{up.size}"
            if st.session_state.get("last_uploaded_file") != file_key:
                try:
                    with st.spinner(spinner_text):
                        new_df = load_uploaded_csv(up)
                    st.session_state["uploaded_df"] = new_df
                    st.session_state["last_uploaded_file"] = file_key
                    st.success(success_text.format(len(new_df)))
                    time.sleep(0.6)
                    st.rerun()
                except Exception as e:
                    st.error(error_text.format(e))
        else:
            st.session_state.pop("last_uploaded_file", None)
            
    if df.empty:
        st.warning(tr("No records found in the active dataset feed. Please upload a CSV file, or select a different feed in the sidebar."))
        return

    # ---- advanced filtering ----
    with st.expander(tr("Filter Operational View"), expanded=False):
        f1, f2, f3 = st.columns([1.2, 1.4, 1])
        min_d, max_d = df["date"].min().date(), df["date"].max().date()
        with f1:
            dr = st.date_input(tr("Date range"), value=(min_d, max_d),
                               min_value=min_d, max_value=max_d, key="home_date_range")
        with f2:
            categories = st.multiselect(tr("Crime Categories"),
                                       ["Violent", "Theft", "Other"],
                                       default=[], key="home_categories", format_func=tr)
        with f3:
            area = st.selectbox(tr("Area / Zone"), ["All"] + sorted(df["area"].unique()), key="home_area", format_func=tr)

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

    if lang == "ગુજરાતી":
        st.caption(f"સક્રિય ફિલ્ટર: કાર્યકારી ગુનાઓ **{len(fdf):,}** માંથી **{len(df):,}** દર્શાવે છે.")
    else:
        st.caption(f"Active filter: Showing **{len(fdf):,}** of **{len(df):,}** operational incidents.")

    # ---- KPI cards ----
    k = H.compute_kpis(fdf)
    hotspots_count = fdf["area"].nunique()  # placeholder; refined on map page

    # detect anomalies quickly for the banner
    with st.spinner(tr("Scanning for anomalies…")):
        daily = detect_anomalies(fdf)
        recent_anoms = daily[daily["is_anomaly"]].sort_values("day")
        recent_anoms = recent_anoms[
            recent_anoms["day"] >= (fdf["date"].max() - pd.Timedelta(days=30))]

    mom = k.get("mom_change", 0)
    cards = [
        H.glass_card("Total Crimes (Month)", f"{k['total_this_month']:,}",
                     delta=f"{abs(mom):.1f}% vs last month",
                     delta_dir="up" if mom > 0 else "down",
                     risk="high" if mom > 5 else ("low" if mom < -5 else "medium")),
        H.glass_card("Highest Crime Area", k["top_area"], risk="high"),
        H.glass_card("Most Common Crime", k["top_crime"], risk="medium"),
        H.glass_card("Peak Crime Hour", H.fmt_hour(k["peak_hour"]), risk="medium"),
        H.glass_card("Active Hotspots", f"{hotspots_count}", risk="high"),
        H.glass_card("Month-over-Month", f"{mom:+.1f}%",
                     risk="high" if mom > 0 else "low"),
    ]
    H.glass_row(cards)

    # ---- anomaly banner ----
    if len(recent_anoms) > 0:
        worst = recent_anoms.sort_values("score", ascending=False).iloc[0]
        if lang == "ગુજરાતી":
            banner_text = (
                f"<b>અસાધારણ પ્રવૃત્તિ શોધી કાઢવામાં આવી છે.</b> તારીખ {worst['day'].strftime('%d %b %Y')} ના રોજ "
                f"<b>{tr_data(worst['area'])}</b> માં અસામાન્ય પ્રવૃત્તિ જોવા મળી છે "
                f"({int(worst['count'])} ઘટનાઓ, વિચલન સ્કોર {worst['score']:.0f}/100). "
                f"અસાધારણ પ્રવૃત્તિ શોધ પેજની સમીક્ષા કરો."
            )
        else:
            banner_text = (
                f"<b>Anomaly detected.</b> Unusual activity in "
                f"<b>{worst['area']}</b> on {worst['day'].strftime('%d %b %Y')} "
                f"({int(worst['count'])} incidents, deviation score "
                f"{worst['score']:.0f}/100). Review the Anomaly Detection page."
            )
        H.alert_banner(banner_text, kind="danger")
    else:
        H.alert_banner("All monitored zones within normal activity bands.",
                       kind="ok")

    # ---- mini heatmap + recent table ----
    c1, c2 = st.columns([1, 1.3])
    with c1:
        H.section_header("Activity Heatmap (preview)")
        st.plotly_chart(_mini_heatmap(fdf), use_container_width=True,
                        config={"displayModeBar": False})
    with c2:
        H.section_header("Recent Incidents")
        recent = (fdf.sort_values("date", ascending=False).head(20)
                  [["case_id", "date", "crime_type", "area", "status"]].copy())
        recent["date"] = recent["date"].dt.strftime("%d %b %Y · %H:%M")
        
        if lang == "ગુજરાતી":
            recent["crime_type"] = recent["crime_type"].map(tr_data)
            recent["area"] = recent["area"].map(tr_data)
            recent["status"] = recent["status"].map(tr_data)
            recent.columns = ["કેસ ID", "તારીખ / સમય", "ગુનો", "વિસ્તાર", "સ્થિતિ"]
        else:
            recent.columns = ["Case ID", "Date / Time", "Crime", "Area", "Status"]
            
        st.dataframe(recent, use_container_width=True, hide_index=True,
                     height=300)
