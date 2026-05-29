"""PAGE 4 — Predictive Analysis (RandomForest + XGBoost)."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

from utils import helpers as H
from models.train import train_all, predict_risk, DAYS, TIME_SLOTS
from database import db


@st.cache_resource(show_spinner=False)
def _get_models(df_hash: str, _df: pd.DataFrame):
    return train_all(_df)


def _gauge(score, level):
    color = {"LOW": "#22c55e", "MEDIUM": "#f59e0b",
             "HIGH": "#ef4444", "CRITICAL": "#b91c1c"}.get(level, "#3b82f6")
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"suffix": "", "font": {"size": 44}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1},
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
    st.markdown("## Predictive Analysis")
    H.how_to_use(
        "Two classifiers (**Random Forest** and **XGBoost**) are trained on the "
        "loaded data to predict the most likely crime types for a given context. The "
        "stronger model (by weighted F1) becomes the champion and drives the risk "
        "engine. Pick an **area, day, time slot and month**, then run the prediction "
        "to get a 0–100 risk score, a severity badge, the three most probable crime "
        "types, and the model's confidence. Each prediction is logged to the database."
    )

    with st.spinner("Training models (cached after first run)…"):
        bundle = _get_models(f"{len(df)}-{df['date'].max()}", df)

    metrics = bundle["metrics"]
    champ = bundle["champion_name"]

    # ---- model comparison ----
    H.section_header(f"Model Performance — champion: {champ}")
    cols = st.columns(len(metrics) * 4)
    i = 0
    for model_name, m in metrics.items():
        is_champ = model_name == champ
        for label, key in [("Accuracy", "accuracy"), ("Precision", "precision"),
                           ("Recall", "recall"), ("F1", "f1")]:
            with cols[i]:
                st.markdown(
                    H.glass_card(
                        f"{model_name} · {label}",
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
            area = st.selectbox("Area / Zone", sorted(df["area"].unique()))
        with c2:
            day = st.selectbox("Day of week", DAYS)
        with c3:
            slot = st.selectbox("Time slot", TIME_SLOTS)
        with c4:
            month = st.selectbox("Month", list(range(1, 13)),
                                 format_func=lambda m: pd.Timestamp(2025, m, 1)
                                 .strftime("%B"))
        submitted = st.form_submit_button("Run Prediction",
                                          use_container_width=True)

    if submitted:
        with st.spinner("Scoring…"):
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
            st.markdown(
                f"<div style='text-align:center;margin-top:-12px;'>"
                f"Risk level: {H.badge(res['risk_level'])} &nbsp; "
                f"Confidence: <b>{res['confidence']*100:.0f}%</b></div>",
                unsafe_allow_html=True)
        with right:
            H.section_header("Top 3 Likely Crime Types")
            top = pd.DataFrame(res["top3"], columns=["crime", "p"])
            top["pct"] = top["p"] * 100
            fig = px.bar(top.sort_values("pct"), x="pct", y="crime",
                         orientation="h", text=top.sort_values("pct")["pct"]
                         .map(lambda v: f"{v:.1f}%"))
            fig.update_traces(marker_color="#3b82f6", textposition="outside")
            fig.update_layout(height=300, xaxis_title="Probability (%)",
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
        fig = px.bar(imp, x="importance", y="feature", orientation="h")
        fig.update_traces(marker_color="#f59e0b")
        fig.update_layout(height=300, **H.plotly_template())
        st.plotly_chart(fig, use_container_width=True)
