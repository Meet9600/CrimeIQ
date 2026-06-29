"""PAGE 4 — Predictive Analysis (RandomForest + XGBoost)."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

from utils import helpers as H
from utils.translation import tr, tr_data
from models.train import load_classifier, get_training_state, trigger_background_training, predict_risk, DAYS, TIME_SLOTS
from database import db


def _gauge(score, level):
    theme = H.get_theme()
    color = {"LOW": "#22c55e", "MEDIUM": "#f59e0b",
             "HIGH": "#ef4444", "CRITICAL": "#b91c1c"}.get(level, "#3b82f6")
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"suffix": "", "font": {"size": 44}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1, "tickcolor": theme["text"], "tickfont": {"color": theme["text"]}},
            "bar": {"color": color, "thickness": 0.28},
            "bgcolor": "rgba(0,0,0,0)",
            "borderwidth": 0,
            "steps": [
                {"range": [0, 35], "color": "rgba(34,197,94,0.18)"},
                {"range": [35, 55], "color": "rgba(245,158,11,0.18)"},
                {"range": [55, 75], "color": "rgba(239,68,68,0.18)"},
                {"range": [75, 100], "color": "rgba(185,28,28,0.25)"},
            ],
            "threshold": {"line": {"color": color, "width": 4},
                           "thickness": 0.8, "value": score},
        },
    ))
    fig.update_layout(height=300, **H.plotly_template())
    return fig


def render(df: pd.DataFrame):
    if df.empty:
        st.warning(tr("No records found in the active dataset feed. Please upload a CSV file on the Command Center or select a different feed in the sidebar."))
        return
    st.markdown(f"## {tr('Predictive Analysis')}")
    lang = st.session_state.get("language", "English")

    if lang == "ગુજરાતી":
        how_to_use_text = (
            "બે મશીન લર્નિંગ મોડેલ્સ (**રેન્ડમ ફોરેસ્ટ** અને **XGBoost**) ડેટા પર ટ્રેન થાય છે અને આપેલ સંદર્ભમાં "
            "ગુનાના પ્રકારનું અનુમાન કરે છે. જે મોડેલ વધુ સચોટ હોય (F1 સ્કોર આધારે) તેને મુખ્ય મોડેલ તરીકે પસંદ કરાય છે. "
            "**વિસ્તાર, દિવસ, સમય અને મહિનો** પસંદ કરો, પછી જોખમ સ્કોર (0-100), જોખમ સ્તર, ત્રણ સૌથી વધુ સંભવિત "
            "ગુનાના પ્રકારો અને વિશ્વાસ સ્કોર મેળવવા માટે અનુમાન ચલાવો. દરેક અનુમાન ડેટાબેઝમાં લોગ થાય છે."
        )
    else:
        how_to_use_text = (
            "Two classifiers (**Random Forest** and **XGBoost**) are trained on the "
            "loaded data to predict the most likely crime types for a given context. The "
            "stronger model (by weighted F1) becomes the champion and drives the risk "
            "engine. Pick an **area, day, time slot and month**, then run the prediction "
            "to get a 0–100 risk score, a severity badge, the three most probable crime "
            "types, and the model's confidence. Each prediction is logged to the database."
        )
    H.how_to_use(how_to_use_text)

    state = get_training_state()
    is_training = state.get("status") == "training"
    
    bundle = load_classifier()
    
    if bundle is None and not is_training:
        with st.spinner(tr("Initiating background model training autopilot...")):
            trigger_background_training()
            is_training = True
            state = get_training_state()

    if is_training:
        st.info(tr("🔄 Model Autopilot is Active: Machine learning model is currently retraining in the background on the latest database updates (5M records). Predictions are temporarily offline."))
        
    if st.button(tr("Force Model Retraining")):
        if not is_training:
            trigger_background_training()
            st.rerun()
            
    if bundle is None:
        st.warning(tr("No pre-trained model champion is available yet. Please wait for the initial background training to complete."))
        return
        
    metrics = bundle.get("metrics", {})
    champ = bundle.get("champion_name", "")

    # ---- model comparison ----
    champ_title = tr("Model Performance (Champion: {champ})").format(champ=champ)
    H.section_header(champ_title)
    cols = st.columns(len(metrics) * 4)
    i = 0
    for model_name, m in metrics.items():
        is_champ = model_name == champ
        metrics_labels = [("Accuracy", "accuracy"), ("Precision", "precision"),
                          ("Recall", "recall"), ("F1", "f1")]
        for label, key in metrics_labels:
            label_disp = {"Accuracy": "ચોકસાઈ (Accuracy)", "Precision": "ચોકસાઈ (Precision)", 
                          "Recall": "રીકોલ (Recall)", "F1": "F1 સ્કોર"}.get(label, label) if lang == "ગુજરાતી" else label
            with cols[i]:
                st.markdown(
                    H.glass_card(
                        f"{model_name} · {label_disp}",
                        f"{m[key]*100:.1f}%",
                        risk="low" if is_champ else "medium"),
                    unsafe_allow_html=True)
            i += 1

    st.markdown("<br>", unsafe_allow_html=True)

    # ---- input form ----
    H.section_header("Risk Prediction")
    with st.form("predict_form"):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            area = st.selectbox(tr("Area / Zone"), sorted(df["area"].unique()), format_func=tr_data)
        with c2:
            day = st.selectbox(tr("Day of week"), DAYS, format_func=tr_data)
        with c3:
            slot = st.selectbox(tr("Time slot"), TIME_SLOTS, format_func=tr_data)
        with c4:
            month = st.selectbox(tr("Month"), list(range(1, 13)),
                                 format_func=lambda m: tr_data(pd.Timestamp(2025, m, 1)
                                 .strftime("%B")))
        submitted = st.form_submit_button(tr("Run Prediction"),
                                          use_container_width=True)

    if submitted:
        with st.spinner(tr("Scoring…")):
            res = predict_risk(bundle, area, day, slot, month)

        try:
            db.log_prediction(area, day, slot, month, res["risk_score"],
                              res["risk_level"], res["top3"][0][0])
        except Exception:
            pass

        left, right = st.columns([1, 1.2])
        with left:
            st.plotly_chart(_gauge(res["risk_score"], res["risk_level"]),
                            use_container_width=True,
                            config={"displayModeBar": False})
            
            risk_lvl_lbl = "જોખમ સ્તર" if lang == "ગુજરાતી" else "Risk level"
            confidence_lbl = "આત્મવિશ્વાસ" if lang == "ગુજરાતી" else "Confidence"
            st.markdown(
                f"<div style='text-align:center;margin-top:-12px;'>"
                f"{risk_lvl_lbl}: {H.badge(res['risk_level'])} &nbsp; "
                f"{confidence_lbl}: <b>{res['confidence']*100:.0f}%</b></div>",
                unsafe_allow_html=True)
        with right:
            H.section_header("Top 3 Likely Crime Types")
            top = pd.DataFrame(res["top3"], columns=["crime", "p"])
            top["pct"] = top["p"] * 100
            top["crime"] = top["crime"].map(tr_data)
            
            fig = px.bar(top.sort_values("pct"), x="pct", y="crime",
                         orientation="h", text=top.sort_values("pct")["pct"]
                         .map(lambda v: f"{v:.1f}%"))
            fig.update_traces(marker_color="#3b82f6", textposition="outside")
            fig.update_layout(height=300, xaxis_title=tr("Probability (%)"),
                              yaxis_title="", **H.plotly_template())
            st.plotly_chart(fig, use_container_width=True,
                            config={"displayModeBar": False})

    # ---- feature importance ----
    if bundle.get("importances"):
        H.section_header("Feature Importance")
        imp = pd.DataFrame({
            "feature": bundle["feature_names"],
            "importance": bundle["importances"],
        }).sort_values("importance")
        
        def translate_feat(f):
            if lang != "ગુજરાતી":
                return f
            if f.startswith("area_"):
                return "વિસ્તાર: " + tr_data(f.replace("area_", ""))
            if f.startswith("day_of_week_"):
                return "દિવસ: " + tr_data(f.replace("day_of_week_", ""))
            if f.startswith("time_slot_"):
                return "સમય સ્લોટ: " + tr_data(f.replace("time_slot_", ""))
            
            feat_map = {
                "month": "મહિનો",
                "hour": "કલાક",
                "is_weekend": "વીકએન્ડ છે",
                "month_sin": "મહિનો (સાયન)",
                "month_cos": "મહિનો (કોસ)",
                "hour_sin": "કલાક (સાયન)",
                "hour_cos": "કલાક (કોસ)"
            }
            return feat_map.get(f, f)
            
        imp["feature"] = imp["feature"].apply(translate_feat)
        
        fig = px.bar(imp, x="importance", y="feature", orientation="h")
        fig.update_traces(marker_color="#f59e0b")
        fig.update_layout(height=300, xaxis_title=tr("Importance"), yaxis_title="", **H.plotly_template())
        st.plotly_chart(fig, use_container_width=True)
