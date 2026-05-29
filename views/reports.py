"""PAGE 7 — Reports (PDF via FPDF2, Excel via openpyxl)."""

import io
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from utils import helpers as H
from database import db


def _summary_stats(df, scope_df, scope_label):
    total = len(scope_df)
    top_crime = (scope_df["crime_type"].value_counts().index[0]
                 if total else "—")
    top_area = (scope_df["area"].value_counts().index[0]
                if total else "—")
    peak_hour = (int(scope_df["hour"].value_counts().index[0])
                 if total else 0)
    violent = (scope_df["category"] == "Violent").sum()
    violent_pct = (violent / total * 100) if total else 0
    return {
        "total": total, "top_crime": top_crime, "top_area": top_area,
        "peak_hour": peak_hour, "violent": violent, "violent_pct": violent_pct,
        "scope": scope_label,
    }


def _exec_summary(s, period_label):
    """Dynamic f-string executive summary paragraph."""
    return (
        f"During the {period_label.lower()} reporting period, a total of "
        f"{s['total']:,} criminal incidents were recorded across the monitored "
        f"jurisdiction ({s['scope']}). The most frequently reported offence was "
        f"{s['top_crime']}, while {s['top_area']} registered the highest incident "
        f"volume of any zone. Activity peaked around {H.fmt_hour(s['peak_hour'])}, "
        f"consistent with established temporal patterns. Violent offences accounted "
        f"for {s['violent']:,} incidents ({s['violent_pct']:.1f}% of the total), a "
        f"figure that should inform tactical patrol prioritisation for the next "
        f"cycle. Continued monitoring of high-density zones is recommended."
    )


def _build_pdf(report_type, s, summary_text, stats_df, dist_df=None):
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()
    # header band
    pdf.set_fill_color(15, 17, 23)
    pdf.rect(0, 0, 210, 32, "F")
    pdf.set_text_color(59, 130, 246)
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_xy(10, 8)
    pdf.cell(0, 10, "CrimeIQ", ln=1)
    pdf.set_text_color(200, 200, 200)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_xy(10, 19)
    pdf.cell(0, 6, f"{report_type} Report  -  Crime Pattern Analysis & Intelligence",
             ln=1)

    pdf.set_text_color(20, 20, 20)
    pdf.set_y(40)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}",
             ln=1)
    pdf.cell(0, 6, f"Scope: {s['scope']}", ln=1)
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "Executive Summary", ln=1)
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 5.5, summary_text)
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "Key Statistics", ln=1)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_fill_color(235, 238, 245)
    for _, row in stats_df.iterrows():
        pdf.cell(95, 7, str(row["Metric"]), border=1)
        pdf.cell(0, 7, str(row["Value"]), border=1, ln=1, fill=True)
    pdf.ln(5)

    # ---- native bar chart of crime-type distribution (no external deps) ----
    if dist_df is not None and not dist_df.empty:
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 8, "Crime Type Distribution (Top 8)", ln=1)
        top = dist_df.head(8)
        max_v = top["count"].max()
        x0 = pdf.get_x() + 50
        bar_max_w = 120
        pdf.set_font("Helvetica", "", 9)
        for _, r in top.iterrows():
            y = pdf.get_y()
            pdf.set_text_color(40, 40, 40)
            pdf.cell(48, 6, str(r["crime_type"])[:24], ln=0)
            w = bar_max_w * (r["count"] / max_v) if max_v else 0
            pdf.set_fill_color(59, 130, 246)
            pdf.rect(x0, y + 0.5, w, 5, "F")
            pdf.set_xy(x0 + w + 2, y)
            pdf.cell(0, 6, f"{int(r['count']):,}", ln=1)
        pdf.ln(2)

    pdf.set_y(-18)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(120, 120, 120)
    pdf.cell(0, 6, "CrimeIQ | Crime Pattern Analysis & Intelligence | "
                   "Crime Pattern Analysis & Intelligence", align="C")

    return bytes(pdf.output())


def _build_excel(scope_df, stats_df):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xl:
        stats_df.to_excel(xl, sheet_name="Summary", index=False)
        (scope_df.assign(date=scope_df["date"].dt.strftime("%Y-%m-%d %H:%M"))
         [["case_id", "date", "crime_type", "category", "area", "status"]]
         .to_excel(xl, sheet_name="Incidents", index=False))
        by_area = (scope_df["area"].value_counts().reset_index())
        by_area.columns = ["Area", "Incidents"]
        by_area.to_excel(xl, sheet_name="By Area", index=False)
        by_type = scope_df["crime_type"].value_counts().reset_index()
        by_type.columns = ["Crime Type", "Incidents"]
        by_type.to_excel(xl, sheet_name="By Type", index=False)
    buf.seek(0)
    return buf.getvalue()


def render(df: pd.DataFrame):
    st.markdown("## Reports")
    H.how_to_use(
        "Generate a formatted intelligence report. Choose **Weekly**, **Monthly** or "
        "**Zone-specific** scope; the executive summary and statistics are built "
        "dynamically from the underlying data. Export a polished **PDF** (FPDF2) with "
        "an embedded distribution chart, or the **raw data as Excel** (openpyxl) with "
        "summary / incidents / by-area / by-type sheets. Every generated report is "
        "written to the report history log."
    )

    c1, c2 = st.columns([1, 1])
    with c1:
        rtype = st.selectbox("Report type",
                             ["Weekly", "Monthly", "Zone-specific"])
    with c2:
        zone = None
        if rtype == "Zone-specific":
            zone = st.selectbox("Zone", sorted(df["area"].unique()))

    # ---- scope the data ----
    latest = df["date"].max()
    if rtype == "Weekly":
        scope_df = df[df["date"] >= latest - pd.Timedelta(days=7)]
        period_label = "Weekly"
        scope_label = "All zones (last 7 days)"
    elif rtype == "Monthly":
        scope_df = df[(df["date"].dt.month == latest.month) &
                      (df["date"].dt.year == latest.year)]
        period_label = "Monthly"
        scope_label = f"All zones ({latest.strftime('%B %Y')})"
    else:
        scope_df = df[df["area"] == zone]
        period_label = "Zone-specific"
        scope_label = f"{zone} (full history)"

    if scope_df.empty:
        st.warning("No data in the selected scope.")
        return

    s = _summary_stats(df, scope_df, scope_label)
    summary_text = _exec_summary(s, period_label)

    # ---- preview ----
    H.section_header("Executive Summary")
    t = H.get_theme()
    st.markdown(
        f"<div style='background:{t['card']};border:1px solid {t['border']};"
        f"border-radius:12px;padding:16px 18px;line-height:1.6;'>{summary_text}</div>",
        unsafe_allow_html=True)

    H.section_header("Key Statistics")
    stats_df = pd.DataFrame({
        "Metric": ["Total Incidents", "Most Common Crime", "Highest-Volume Area",
                   "Peak Hour", "Violent Incidents", "Violent Share"],
        "Value": [f"{s['total']:,}", s["top_crime"], s["top_area"],
                  H.fmt_hour(s["peak_hour"]), f"{s['violent']:,}",
                  f"{s['violent_pct']:.1f}%"],
    })
    cc1, cc2 = st.columns([1, 1])
    with cc1:
        st.dataframe(stats_df, use_container_width=True, hide_index=True)
    counts = scope_df["crime_type"].value_counts().reset_index()
    counts.columns = ["crime_type", "count"]
    with cc2:
        fig = px.pie(counts, names="crime_type", values="count", hole=0.5)
        fig.update_layout(height=300, **H.plotly_template())
        st.plotly_chart(fig, use_container_width=True,
                        config={"displayModeBar": False})

    # ---- exports ----
    H.section_header("Export")
    e1, e2, e3 = st.columns([1, 1, 2])
    with e1:
        if st.button("Generate PDF", use_container_width=True):
            with st.spinner("Building PDF…"):
                pdf_bytes = _build_pdf(rtype, s, summary_text, stats_df,
                                       counts)
                try:
                    db.log_report(rtype, scope_label, summary_text)
                except Exception:
                    pass
            st.session_state["pdf_bytes"] = pdf_bytes
            st.session_state["pdf_name"] = (
                f"crimeiq_{rtype.lower().replace('-', '_')}_report.pdf")
        if st.session_state.get("pdf_bytes"):
            st.download_button("Download PDF",
                               st.session_state["pdf_bytes"],
                               file_name=st.session_state.get(
                                   "pdf_name", "report.pdf"),
                               mime="application/pdf",
                               use_container_width=True)
    with e2:
        xlsx = _build_excel(scope_df, stats_df)
        st.download_button("Download Excel", xlsx,
                           file_name=f"crimeiq_{rtype.lower()}_data.xlsx",
                           mime="application/vnd.openxmlformats-officedocument."
                                "spreadsheetml.sheet",
                           use_container_width=True)

    # ---- report history ----
    H.section_header("Report History")
    hist = db.fetch_reports()
    if not hist.empty:
        h = hist[["created_at", "report_type", "scope"]].head(15).copy()
        h.columns = ["Generated At", "Type", "Scope"]
        st.dataframe(h, use_container_width=True, hide_index=True)
    else:
        st.caption("No reports generated yet.")
