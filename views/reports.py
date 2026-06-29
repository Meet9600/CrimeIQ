"""PAGE 7 — Reports (PDF via FPDF2, Excel via openpyxl)."""

import io
import time
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from utils import helpers as H
from utils.translation import tr, tr_data, llm_translate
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


def _exec_summary(s, period_label, force_english=False):
    """Dynamic f-string executive summary paragraph."""
    import streamlit as st
    lang = "English" if force_english else st.session_state.get("language", "English")
    
    if lang == "ગુજરાતી":
        period_gu = "સાપ્તાહિક" if period_label == "Weekly" else ("માસિક" if period_label == "Monthly" else "વિસ્તાર-વિશિષ્ટ")
        return (
            f"{period_gu} અહેવાલ સમયગાળા દરમિયાન, મોનિટર કરેલ વિસ્તાર ({tr_data(s['scope'])}) માં "
            f"કુલ {s['total']:,} ગુનાહિત ઘટનાઓ નોંધાઈ હતી. સૌથી વધુ વારંવાર નોંધાયેલો ગુનો "
            f"{tr_data(s['top_crime'])} હતો, જ્યારે {tr_data(s['top_area'])} એ કોઈપણ ઝોન કરતાં સૌથી વધુ ઘટનાઓ નોંધાવી છે. "
            f"ગુનાખોરીની પ્રવૃત્તિ મુખ્યત્વે {H.fmt_hour(s['peak_hour'])} આસપાસ પીક પર હતી, જે સ્થાપિત સમય રેખા સાથે સુસંગત છે. "
            f"કુલ ઘટનાઓમાંથી હિંસક ગુનાઓ {s['violent']:,} ({s['violent_pct']:.1f}%) હતા, આ ગુનાહિત વિગતો પેટ્રોલિંગ યુનિટ્સની "
            f"તૈનાતીની અગ્રતા નક્કી કરવામાં મદદ કરશે. ઉચ્ચ ગીચતા ધરાવતા વિસ્તારોમાં સતત દેખરેખ રાખવાની ભલામણ કરવામાં આવે છે."
        )
        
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


def has_gujarati_font() -> bool:
    import os
    candidates = [
        "/System/Library/Fonts/Supplemental/Gujarati Sangam MN.ttc",
        "/System/Library/Fonts/Supplemental/GujaratiMT.ttc",
        "/System/Library/Fonts/KohinoorGujarati.ttc"
    ]
    return any(os.path.exists(path) for path in candidates)


def _build_pdf(report_type, s, summary_text, stats_df, dist_df=None):
    from fpdf import FPDF
    import os
    import streamlit as st
    import inspect

    lang = st.session_state.get("language", "English")
    use_gujarati = (lang == "ગુજરાતી" and has_gujarati_font())

    pdf = FPDF()
    pdf.add_page()
    
    has_new_x = "new_x" in inspect.signature(pdf.cell).parameters
    nl_kwargs = {"new_x": "LMARGIN", "new_y": "NEXT"} if has_new_x else {"ln": 1}
    
    font_name = "Helvetica"
    font_registered = False
    
    if use_gujarati:
        candidates = [
            "/System/Library/Fonts/Supplemental/Gujarati Sangam MN.ttc",
            "/System/Library/Fonts/Supplemental/GujaratiMT.ttc",
            "/System/Library/Fonts/KohinoorGujarati.ttc"
        ]
        for path in candidates:
            if os.path.exists(path):
                try:
                    pdf.add_font("GujaratiSangamMN", style="", fname=path)
                    font_name = "GujaratiSangamMN"
                    font_registered = True
                    break
                except Exception:
                    pass

    # header band
    pdf.set_fill_color(15, 17, 23)
    pdf.rect(0, 0, 210, 32, "F")
    pdf.set_text_color(59, 130, 246)
    pdf.set_font(font_name, "B" if not font_registered else "", 22)
    pdf.set_xy(10, 8)
    pdf.cell(0, 10, "CrimeIQ", **nl_kwargs)
    
    pdf.set_text_color(200, 200, 200)
    pdf.set_font(font_name, "" if not font_registered else "", 10)
    pdf.set_xy(10, 19)
    
    report_title = (
        f"{tr(report_type)} અહેવાલ | ગુનાકીય પદ્ધતિ વિશ્લેષણ અને ઇન્ટેલિજન્સ"
        if use_gujarati else
        f"{report_type} Report | Crime Pattern Analysis & Intelligence"
    )
    pdf.cell(0, 6, report_title, **nl_kwargs)

    pdf.set_text_color(20, 20, 20)
    pdf.set_y(40)
    pdf.set_font(font_name, "" if not font_registered else "", 9)
    
    date_str = (
        f"બનાવવામાં આવ્યું: {datetime.now().strftime('%d %B %Y, %H:%M')}"
        if use_gujarati else
        f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}"
    )
    pdf.cell(0, 6, date_str, **nl_kwargs)
             
    scope_str = (
        f"અવકાશ (Scope): {tr_data(s['scope'])}"
        if use_gujarati else
        f"Scope: {s['scope']}"
    )
    pdf.cell(0, 6, scope_str, **nl_kwargs)
    pdf.ln(3)

    pdf.set_font(font_name, "B" if not font_registered else "", 13)
    pdf.cell(0, 8, "Executive Summary" if not use_gujarati else "કાર્યકારી સારાંશ", **nl_kwargs)
    pdf.set_font(font_name, "" if not font_registered else "", 10)
    pdf.multi_cell(0, 5.5, summary_text)
    pdf.ln(3)

    pdf.set_font(font_name, "B" if not font_registered else "", 13)
    pdf.cell(0, 8, "Key Statistics" if not use_gujarati else "મુખ્ય આંકડા", **nl_kwargs)
    pdf.set_font(font_name, "" if not font_registered else "", 10)
    pdf.set_fill_color(235, 238, 245)
    for _, row in stats_df.iterrows():
        m_col = stats_df.columns[0]
        v_col = stats_df.columns[1]
        pdf.cell(95, 7, str(row[m_col]), border=1)
        pdf.cell(0, 7, str(row[v_col]), border=1, fill=True, **nl_kwargs)
    pdf.ln(5)

    # ---- native bar chart of crime-type distribution (no external deps) ----
    if dist_df is not None and not dist_df.empty:
        pdf.set_font(font_name, "B" if not font_registered else "", 13)
        pdf.cell(0, 8, "Crime Type Distribution (Top 8)" if not use_gujarati else "ગુનાના પ્રકારનું વિતરણ (ટોચના ૮)", **nl_kwargs)
        top = dist_df.head(8)
        max_v = top["count"].max()
        x0 = pdf.get_x() + 50
        bar_max_w = 120
        pdf.set_font(font_name, "" if not font_registered else "", 9)
        for _, r in top.iterrows():
            y = pdf.get_y()
            pdf.set_text_color(40, 40, 40)
            
            crime_name = tr_data(r["crime_type"])
            pdf.cell(48, 6, str(crime_name)[:24], ln=0)
            w = bar_max_w * (r["count"] / max_v) if max_v else 0
            pdf.set_fill_color(59, 130, 246)
            pdf.rect(x0, y + 0.5, w, 5, "F")
            pdf.set_xy(x0 + w + 2, y)
            pdf.cell(0, 6, f"{int(r['count']):,}", **nl_kwargs)
        pdf.ln(2)

    pdf.set_y(-18)
    pdf.set_font(font_name, "I" if not font_registered else "", 8)
    pdf.set_text_color(120, 120, 120)
    footer_text = (
        "CrimeIQ | ગુનાકીય પદ્ધતિ વિશ્લેષણ અને ઇન્ટેલિજન્સ | મશીન લર્નિંગ દ્વારા સંચાલિત"
        if use_gujarati else
        "CrimeIQ | Crime Pattern Analysis & Intelligence | Powered by Machine Learning"
    )
    pdf.cell(0, 6, footer_text, align="C")

    try:
        return bytes(pdf.output())
    except TypeError:
        return pdf.output(dest='S')


def _build_excel(scope_df, stats_df):
    import streamlit as st
    lang = st.session_state.get("language", "English")
    
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xl:
        sheet_summary = "Summary" if lang == "English" else "સારાંશ"
        sheet_incidents = "Incidents" if lang == "English" else "ઘટનાઓ"
        sheet_by_area = "By Area" if lang == "English" else "વિસ્તારવાર"
        sheet_by_type = "By Type" if lang == "English" else "ગુનાવાર પ્રકાર"
        
        stats_df.to_excel(xl, sheet_name=sheet_summary, index=False)
        
        max_excel_rows = 100000
        if len(scope_df) > max_excel_rows:
            incidents_df = scope_df.sort_values("date", ascending=False).head(max_excel_rows)
        else:
            incidents_df = scope_df
            
        incidents_df_copy = incidents_df.copy()
        if lang == "ગુજરાતી":
            incidents_df_copy["crime_type"] = incidents_df_copy["crime_type"].map(tr_data)
            incidents_df_copy["category"] = incidents_df_copy["category"].map(tr_data)
            incidents_df_copy["area"] = incidents_df_copy["area"].map(tr_data)
            incidents_df_copy["status"] = incidents_df_copy["status"].map(tr_data)
            
        incidents_export = incidents_df_copy.assign(date=incidents_df_copy["date"].dt.strftime("%Y-%m-%d %H:%M"))
        incidents_export = incidents_export[["case_id", "date", "crime_type", "category", "area", "status"]]
        
        if lang == "ગુજરાતી":
            incidents_export.columns = ["કેસ ID", "તારીખ", "ગુના પ્રકાર", "શ્રેણી", "વિસ્તાર", "સ્થિતિ"]
            
        incidents_export.to_excel(xl, sheet_name=sheet_incidents, index=False)
         
        by_area = (scope_df["area"].value_counts().reset_index())
        by_area.columns = ["Area", "Incidents"]
        if lang == "ગુજરાતી":
            by_area["Area"] = by_area["Area"].map(tr_data)
            by_area.columns = ["વિસ્તાર", "ઘટનાઓ"]
        by_area.to_excel(xl, sheet_name=sheet_by_area, index=False)
        
        by_type = scope_df["crime_type"].value_counts().reset_index()
        by_type.columns = ["Crime Type", "Incidents"]
        if lang == "ગુજરાતી":
            by_type["Crime Type"] = by_type["Crime Type"].map(tr_data)
            by_type.columns = ["ગુના પ્રકાર", "ઘટનાઓ"]
        by_type.to_excel(xl, sheet_name=sheet_by_type, index=False)
        
    buf.seek(0)
    return buf.getvalue()


def render(df: pd.DataFrame):
    if df.empty:
        st.warning(tr("No records found in the active dataset feed. Please upload a CSV file on the Command Center or select a different feed in the sidebar."))
        return
    st.markdown(f"## {tr('Reports')}")
    lang = st.session_state.get("language", "English")

    if lang == "ગુજરાતી":
        how_to_use_text = (
            "ફોર્મેટ કરેલ ઇન્ટેલિજન્સ અહેવાલ બનાવો. **સાપ્તાહિક**, **માસિક** અથવા "
            "**વિસ્તાર-વિશિષ્ટ** અવકાશ પસંદ કરો; હેઠળના ડેટામાંથી અહેવાલ સારાંશ અને આંકડા "
            "આપમેળે બને છે. વિતરણ ચાર્ટ સાથેનો આકર્ષક **PDF** (FPDF2) અહેવાલ ડાઉનલોડ કરો, "
            "અથવા સારાંશ / ઘટનાઓ / વિસ્તારવાર પત્રકો ધરાવતી **કાચી માહિતી Excel** (openpyxl) તરીકે મેળવો. "
            "દરેક બનાવેલ અહેવાલ ઇતિહાસમાં સેવ થાય છે."
        )
    else:
        how_to_use_text = (
            "Generate a formatted intelligence report. Choose **Weekly**, **Monthly** or "
            "**Zone-specific** scope; the executive summary and statistics are built "
            "dynamically from the underlying data. Export a polished **PDF** (FPDF2) with "
            "an embedded distribution chart, or the **raw data as Excel** (openpyxl) with "
            "summary / incidents / by-area / by-type sheets. Every generated report is "
            "written to the report history log."
        )
    H.how_to_use(how_to_use_text)

    c1, c2 = st.columns([1, 1])
    with c1:
        rtype = st.selectbox(tr("Report type"),
                             ["Weekly", "Monthly", "Zone-specific"],
                             format_func=tr)
    with c2:
        zone = None
        if rtype == "Zone-specific":
            zone = st.selectbox(tr("Area / Zone"), sorted(df["area"].unique()), format_func=tr_data)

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
        st.warning(tr("No data in the selected scope."))
        return

    s = _summary_stats(df, scope_df, scope_label)
    
    # Generate summary text using LLM translation if key is available, else fallback to manual template translation
    if lang == "ગુજરાતી" and st.session_state.get("gemini_api_key"):
        english_summary = _exec_summary(s, period_label, force_english=True)
        summary_text = llm_translate(english_summary)
        # If translation failed or returned original English text, fallback to the Gujarati template
        if summary_text == english_summary:
            summary_text = _exec_summary(s, period_label)
    else:
        summary_text = _exec_summary(s, period_label)

    # ---- preview ----
    H.section_header("Executive Summary")
    t = H.get_theme()
    st.markdown(
        f"<div style='background:{t['card']};border:1px solid {t['border']};"
        f"border-radius:12px;padding:16px 18px;line-height:1.6;'>{summary_text}</div>",
        unsafe_allow_html=True)

    H.section_header("Key Statistics")
    
    # We create English versions for PDF and localized for display
    stats_labels = ["Total Incidents", "Most Common Crime", "Highest-Volume Area", "Peak Hour", "Violent Incidents", "Violent Share"]
    stats_values = [f"{s['total']:,}", tr_data(s["top_crime"]), tr_data(s["top_area"]), H.fmt_hour(s["peak_hour"]), f"{s['violent']:,}", f"{s['violent_pct']:.1f}%"]
    
    if lang == "ગુજરાતી":
        stats_df = pd.DataFrame({
            "મેટ્રિક": ["કુલ ઘટનાઓ", "સૌથી સામાન્ય ગુનો", "સૌથી વધુ પ્રમાણ ધરાવતો વિસ્તાર", "પીક સમય (કલાક)", "હિંસક ઘટનાઓ", "હિંસક ગુનાઓનો હિસ્સો"],
            "મૂલ્ય": stats_values
        })
    else:
        stats_df = pd.DataFrame({
            "Metric": stats_labels,
            "Value": stats_values
        })

    cc1, cc2 = st.columns([1, 1])
    with cc1:
        st.dataframe(stats_df, use_container_width=True, hide_index=True)
        
    counts = scope_df["crime_type"].value_counts().reset_index()
    counts.columns = ["crime_type", "count"]
    plot_counts = counts.copy()
    plot_counts["crime_type"] = plot_counts["crime_type"].map(tr_data)
    
    with cc2:
        fig = px.pie(plot_counts, names="crime_type", values="count", hole=0.5)
        fig.update_layout(height=300, **H.plotly_template())
        st.plotly_chart(fig, use_container_width=True,
                        config={"displayModeBar": False})

    # ---- exports ----
    H.section_header("Export")
    e1, e2, e3 = st.columns([1, 1, 2])
    with e1:
        if st.button(tr("Generate PDF"), use_container_width=True):
            with st.spinner(tr("Building PDF…")):
                # Check if Gujarati is selected and font is available
                use_guj = (lang == "ગુજરાતી" and has_gujarati_font())
                if use_guj:
                    pdf_stats_df = pd.DataFrame({
                        "મેટ્રિક": ["કુલ ઘટનાઓ", "સૌથી સામાન્ય ગુનો", "સૌથી વધુ પ્રમાણ ધરાવતો વિસ્તાર", "પીક સમય (કલાક)", "હિંસક ઘટનાઓ", "હિંસક ગુનાઓનો હિસ્સો"],
                        "મૂલ્ય": [f"{s['total']:,}", tr_data(s["top_crime"]), tr_data(s["top_area"]),
                                  H.fmt_hour(s["peak_hour"]), f"{s['violent']:,}",
                                  f"{s['violent_pct']:.1f}%"],
                    })
                    pdf_summary_text = summary_text
                else:
                    pdf_stats_df = pd.DataFrame({
                        "Metric": stats_labels,
                        "Value": [f"{s['total']:,}", s["top_crime"], s["top_area"],
                                  H.fmt_hour(s["peak_hour"]), f"{s['violent']:,}",
                                  f"{s['violent_pct']:.1f}%"],
                    })
                    pdf_summary_text = _exec_summary(s, period_label, force_english=True)
                
                pdf_bytes = _build_pdf(rtype, s, pdf_summary_text, pdf_stats_df, counts)
                try:
                    db.log_report(rtype, scope_label, summary_text)
                except Exception:
                    pass
            st.session_state["pdf_bytes"] = pdf_bytes
            st.session_state["pdf_name"] = (
                f"crimeiq_{rtype.lower().replace('-', '_')}_report.pdf")
        if st.session_state.get("pdf_bytes"):
            st.download_button(tr("Download PDF"),
                               st.session_state["pdf_bytes"],
                               file_name=st.session_state.get(
                                   "pdf_name", "report.pdf"),
                               mime="application/pdf",
                               use_container_width=True)
    with e2:
        if lang == "ગુજરાતી":
            excel_stats_df = pd.DataFrame({
                "મેટ્રિક": ["કુલ ઘટનાઓ", "સૌથી સામાન્ય ગુનો", "સૌથી વધુ પ્રમાણ ધરાવતો વિસ્તાર", "પીક સમય (કલાક)", "હિંસક ઘટનાઓ", "હિંસક ગુનાઓનો હિસ્સો"],
                "મૂલ્ય": [f"{s['total']:,}", tr_data(s["top_crime"]), tr_data(s["top_area"]),
                          H.fmt_hour(s["peak_hour"]), f"{s['violent']:,}",
                          f"{s['violent_pct']:.1f}%"],
            })
        else:
            excel_stats_df = pd.DataFrame({
                "Metric": stats_labels,
                "Value": [f"{s['total']:,}", s["top_crime"], s["top_area"],
                          H.fmt_hour(s["peak_hour"]), f"{s['violent']:,}",
                          f"{s['violent_pct']:.1f}%"],
            })
        xlsx = _build_excel(scope_df, excel_stats_df)
        st.download_button(tr("Download Excel"), xlsx,
                           file_name=f"crimeiq_{rtype.lower()}_data.xlsx",
                           mime="application/vnd.openxmlformats-officedocument."
                                "spreadsheetml.sheet",
                           use_container_width=True)
    with e3:
        if st.button(tr("Save Report Database File (.db)"), use_container_width=True):
            with st.spinner(tr("Generating intelligence database bundle…")):
                try:
                    # 1. Fetch historical predictions and anomalies for the scope
                    try:
                        all_preds = db.fetch_predictions()
                        if not all_preds.empty:
                            all_preds["created_at"] = pd.to_datetime(all_preds["created_at"])
                    except Exception:
                        all_preds = pd.DataFrame()

                    try:
                        all_anoms = db.fetch_anomalies()
                        if not all_anoms.empty:
                            all_anoms["date"] = pd.to_datetime(all_anoms["date"])
                            all_anoms["detected_at"] = pd.to_datetime(all_anoms["detected_at"])
                    except Exception:
                        all_anoms = pd.DataFrame()

                    scoped_preds = pd.DataFrame()
                    scoped_anoms = pd.DataFrame()

                    if not all_preds.empty:
                        if rtype == "Weekly":
                            scoped_preds = all_preds[all_preds["created_at"] >= latest - pd.Timedelta(days=7)]
                        elif rtype == "Monthly":
                            scoped_preds = all_preds[(all_preds["created_at"].dt.month == latest.month) & 
                                                     (all_preds["created_at"].dt.year == latest.year)]
                        else:
                            scoped_preds = all_preds[all_preds["area"] == zone]

                    if not all_anoms.empty:
                        if rtype == "Weekly":
                            scoped_anoms = all_anoms[all_anoms["date"] >= latest - pd.Timedelta(days=7)]
                        elif rtype == "Monthly":
                            scoped_anoms = all_anoms[(all_anoms["date"].dt.month == latest.month) & 
                                                     (all_anoms["date"].dt.year == latest.year)]
                        else:
                            scoped_anoms = all_anoms[all_anoms["area"] == zone]

                    # 2. Export SQLite DB bundle named by date & time to database/ folder
                    db_filename = f"report_{datetime.now().strftime('%Y_%m_%d_%H_%M_%S')}.db"
                    
                    # Create English version of stats for database bundle
                    bundle_stats_df = pd.DataFrame({
                        "Metric": stats_labels,
                        "Value": [f"{s['total']:,}", s["top_crime"], s["top_area"],
                                  H.fmt_hour(s["peak_hour"]), f"{s['violent']:,}",
                                  f"{s['violent_pct']:.1f}%"],
                    })
                    bundle_summary = _exec_summary(s, period_label, force_english=True)
                    
                    db.export_to_sqlite_file(
                        scope_df, 
                        db_filename, 
                        stats_df=bundle_stats_df, 
                        summary_text=bundle_summary, 
                        predictions_df=scoped_preds, 
                        anomalies_df=scoped_anoms
                    )
                    
                    # 3. Append records to the active database feed
                    db.save_crimes(scope_df, append=True)
                    
                    # 4. Also log the report to history
                    db.log_report(rtype, scope_label, summary_text)
                    
                    success_msg = (
                        f"ઇન્ટેલિજન્સ ડેટાબેઝ બંડલ database/{db_filename} માં સેવ થયું છે અને સિંક થઈ ગયું છે!"
                        if lang == "ગુજરાતી" else
                        f"Intelligence database bundle saved to database/{db_filename} (containing crimes, analytical outcomes, predictions, and anomalies) and records synced!"
                    )
                    st.success(success_msg)
                    time.sleep(3.0)
                    st.rerun()
                except Exception as e:
                    st.error(f"Error generating database bundle: {e}")

    # ---- report history ----
    H.section_header("Report History")
    hist = db.fetch_reports()
    if not hist.empty:
        h = hist[["created_at", "report_type", "scope", "summary"]].head(15).copy()
        
        # Translate values
        h["report_type"] = h["report_type"].map(tr)
        h["scope"] = h["scope"].map(lambda x: x.replace("All zones (last 7 days)", "બધા ઝોન (છેલ્લા ૭ દિવસ)")
                                             .replace("All zones", "બધા ઝોન")
                                             .replace("full history", "સંપૂર્ણ ઇતિહાસ")
                                             .replace("All", "બધા") if lang == "ગુજરાતી" else x)
                                             
        if lang == "ગુજરાતી":
            h.columns = ["બનાવવામાં આવ્યું", "પ્રકાર", "અવકાશ (Scope)", "સારાંશ"]
        else:
            h.columns = ["Generated At", "Type", "Scope", "Summary"]
        st.dataframe(h, use_container_width=True, hide_index=True)
    else:
        st.caption(tr("No reports generated yet."))
