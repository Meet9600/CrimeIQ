"""PAGE 5 — Resource Allocation."""

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from utils import helpers as H


def _zone_risk_table(df):
    """Build per-area risk profile from historical volume + violent share."""
    g = df.groupby("area")
    prof = pd.DataFrame({
        "incidents": g.size(),
        "violent": g.apply(lambda x: (x["category"] == "Violent").sum()),
    })
    prof["violent_share"] = prof["violent"] / prof["incidents"]
    # composite risk = normalised volume + violent share
    prof["vol_norm"] = prof["incidents"] / prof["incidents"].max()
    prof["risk"] = 0.65 * prof["vol_norm"] + 0.35 * prof["violent_share"]
    prof = prof.sort_values("risk", ascending=False)

    def level(r):
        if r >= 0.66:
            return "HIGH"
        if r >= 0.4:
            return "MEDIUM"
        return "LOW"

    prof["risk_level"] = prof["risk"].apply(level)

    # peak hours per area
    peak = (df.groupby(["area", "hour"]).size().reset_index(name="c")
            .sort_values("c", ascending=False).groupby("area").head(2))
    peak_str = (peak.groupby("area")["hour"]
                .apply(lambda hs: ", ".join(H.fmt_hour(int(h)) for h in hs)))
    prof["peak_hours"] = peak_str
    return prof.reset_index()


def render(df: pd.DataFrame):
    st.markdown("## Resource Allocation")
    H.how_to_use(
        "Translate risk into deployment. Set the number of **available patrol "
        "units** and the engine distributes them across zones proportional to each "
        "zone's composite risk (incident volume + violent-crime share), guaranteeing "
        "at least one unit to every zone. The table shows recommended units, peak "
        "hours and priority per zone; the shift breakdown splits coverage across "
        "Morning / Evening / Night. Download the full plan as CSV."
    )

    # ---- advanced filtering ----
    with st.expander("Filter Data for Resource Allocation", expanded=False):
        f1, f2 = st.columns(2)
        min_d, max_d = df["date"].min().date(), df["date"].max().date()
        with f1:
            dr = st.date_input("Date range", value=(min_d, max_d),
                               min_value=min_d, max_value=max_d, key="res_date_range")
        with f2:
            categories = st.multiselect("Crime Categories",
                                       ["Violent", "Theft", "Other"],
                                       default=[], key="res_categories")

    fdf = df.copy()
    if isinstance(dr, (tuple, list)) and len(dr) == 2:
        fdf = fdf[(fdf["date"].dt.date >= dr[0]) &
                  (fdf["date"].dt.date <= dr[1])]
    if categories:
        fdf = fdf[fdf["category"].isin(categories)]

    if fdf.empty:
        st.warning("No records match the current filters.")
        return

    prof = _zone_risk_table(fdf)

    c1, c2 = st.columns([1, 2])
    with c1:
        units = st.slider("Available patrol units", 5, 120, 40, step=1)
    with c2:
        st.markdown("<br>", unsafe_allow_html=True)

    # allocate proportional to risk, min 1 per zone
    n_zones = len(prof)
    base = np.ones(n_zones, dtype=int)  # 1 each
    remaining = max(0, units - n_zones)
    weights = prof["risk"].values
    weights = weights / weights.sum()
    extra = np.floor(weights * remaining).astype(int)
    alloc = base + extra
    # distribute rounding remainder to highest-risk zones
    leftover = units - alloc.sum()
    order = np.argsort(weights)[::-1]
    for i in range(int(max(0, leftover))):
        alloc[order[i % n_zones]] += 1
    prof["units"] = alloc

    # priority ranking
    prof["priority"] = range(1, n_zones + 1)

    # coverage estimate: assume each unit covers a fixed incident-load capacity
    incident_load = prof["incidents"].sum()
    capacity_per_unit = incident_load / max(units, 1) * units
    # simple heuristic: coverage scales with units vs an "ideal" of ~1 unit per
    # 250 incidents/2yr
    ideal_units = max(1, int(incident_load / 250))
    coverage = min(100, units / ideal_units * 100)

    # ---- KPI cards ----
    H.glass_row([
        H.glass_card("Patrol Units", f"{units}", risk="low"),
        H.glass_card("Zones Covered", f"{n_zones}", risk="low"),
        H.glass_card("Est. Coverage", f"{coverage:.0f}%",
                     risk="low" if coverage >= 80 else
                     ("medium" if coverage >= 50 else "high")),
        H.glass_card("High-Risk Zones",
                     f"{(prof['risk_level'] == 'HIGH').sum()}", risk="high"),
    ])

    # ---- allocation table ----
    H.section_header("Deployment Plan")
    show = prof[["area", "risk_level", "units", "peak_hours", "priority"]].copy()
    show.columns = ["Zone", "Risk Level", "Recommended Units",
                    "Peak Hours", "Priority"]

    def _style(row):
        c = {"HIGH": "#ef444433", "MEDIUM": "#f59e0b33",
             "LOW": "#22c55e22"}.get(row["Risk Level"], "")
        return [f"background-color:{c}"] * len(row)

    st.dataframe(show.style.apply(_style, axis=1),
                 use_container_width=True, hide_index=True, height=430)

    csv = show.to_csv(index=False).encode()
    st.download_button("Download deployment plan (CSV)", csv,
                       file_name="crimeiq_deployment_plan.csv",
                       mime="text/csv")

    # ---- shift breakdown ----
    H.section_header("Shift-wise Breakdown")
    df2 = fdf.copy()
    df2["slot"] = df2["hour"].apply(H.time_slot)
    # collapse to 3 ops shifts
    shift_map = {"Morning": "Morning", "Afternoon": "Morning",
                 "Evening": "Evening", "Night": "Night"}
    df2["shift"] = df2["slot"].map(shift_map)
    shift_share = df2["shift"].value_counts(normalize=True)

    s1, s2, s3 = st.columns(3)
    for col, shift in [(s1, "Morning"), (s2, "Evening"), (s3, "Night")]:
        share = shift_share.get(shift, 0)
        shift_units = int(round(units * share))
        with col:
            st.markdown(
                H.glass_card(f"{shift} Shift",
                             f"{shift_units} units",
                             delta=f"{share*100:.0f}% of incidents",
                             risk="medium"),
                unsafe_allow_html=True)

    # ---- priority bar viz ----
    H.section_header("Zone Priority Overview")
    fig = px.bar(prof.sort_values("risk"), x="risk", y="area",
                 orientation="h", color="risk_level",
                 color_discrete_map={"HIGH": "#ef4444", "MEDIUM": "#f59e0b",
                                     "LOW": "#22c55e"})
    fig.update_layout(height=400, xaxis_title="Composite Risk", yaxis_title="",
                      **H.plotly_template())
    st.plotly_chart(fig, use_container_width=True)
