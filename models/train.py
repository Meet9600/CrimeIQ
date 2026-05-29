"""
Model training & loading for CrimeIQ.

Models:
  - Classification: RandomForest + XGBoost  -> predict most likely crime CATEGORY
    given (area, day_of_week, time_slot, month, hour-bucket). The better model
    (by weighted F1) is kept as the "champion".
  - Clustering: DBSCAN (primary) + KMeans (comparison) on lat/lon to surface
    geographic hotspots.
  - Anomaly detection: IsolationForest on daily (area, crime) counts.

Everything is persisted with joblib under models/saved/ so the app does not
retrain on every run. Call train_all(df) once (the predictions page does this
behind st.cache_resource) and reuse.
"""

import os
import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.cluster import DBSCAN, KMeans
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
)

try:
    from xgboost import XGBClassifier
    _HAS_XGB = True
except Exception:  # pragma: no cover
    _HAS_XGB = False

SAVE_DIR = os.path.join(os.path.dirname(__file__), "saved")
os.makedirs(SAVE_DIR, exist_ok=True)

TIME_SLOTS = ["Morning", "Afternoon", "Evening", "Night"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"]


def _slot(hour):
    if 5 <= hour < 12:
        return "Morning"
    if 12 <= hour < 17:
        return "Afternoon"
    if 17 <= hour < 22:
        return "Evening"
    return "Night"


def _build_features(df: pd.DataFrame):
    """Build the modelling frame; target is crime category."""
    d = df.copy()
    d["time_slot"] = d["hour"].apply(_slot)
    feat = d[["area", "day_of_week", "time_slot", "month", "hour"]].copy()
    target = d["crime_type"]  # predict specific crime type
    return feat, target


def _encode(feat: pd.DataFrame, encoders=None, fit=True):
    cols = ["area", "day_of_week", "time_slot"]
    out = feat.copy()
    if encoders is None:
        encoders = {}
    for c in cols:
        if fit:
            le = LabelEncoder()
            out[c] = le.fit_transform(out[c].astype(str))
            encoders[c] = le
        else:
            le = encoders[c]
            # map unseen labels to 0
            known = set(le.classes_)
            out[c] = out[c].astype(str).apply(
                lambda v: le.transform([v])[0] if v in known else 0)
    return out.values, encoders


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

def train_classifiers(df: pd.DataFrame) -> dict:
    feat, target = _build_features(df)

    y_le = LabelEncoder()
    y = y_le.fit_transform(target.astype(str))

    X, x_encoders = _encode(feat, fit=True)

    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y)

    results = {}

    rf = RandomForestClassifier(
        n_estimators=200, max_depth=18, n_jobs=-1, random_state=42,
        class_weight="balanced_subsample")
    rf.fit(X_tr, y_tr)
    results["RandomForest"] = _score(rf, X_te, y_te)

    best_name, best_model = "RandomForest", rf

    if _HAS_XGB:
        xgb = XGBClassifier(
            n_estimators=300, max_depth=6, learning_rate=0.1,
            subsample=0.9, colsample_bytree=0.9, n_jobs=-1,
            tree_method="hist", eval_metric="mlogloss", random_state=42)
        xgb.fit(X_tr, y_tr)
        results["XGBoost"] = _score(xgb, X_te, y_te)
        if results["XGBoost"]["f1"] >= results["RandomForest"]["f1"]:
            best_name, best_model = "XGBoost", xgb

    feat_names = ["area", "day_of_week", "time_slot", "month", "hour"]
    importances = getattr(best_model, "feature_importances_", None)
    if importances is not None:
        importances = importances.tolist()

    bundle = {
        "champion_name": best_name,
        "champion": best_model,
        "x_encoders": x_encoders,
        "y_encoder": y_le,
        "feature_names": feat_names,
        "importances": importances,
        "metrics": results,
        "classes": y_le.classes_.tolist(),
    }
    joblib.dump(bundle, os.path.join(SAVE_DIR, "classifier.joblib"))
    return bundle


def _score(model, X_te, y_te) -> dict:
    pred = model.predict(X_te)
    return {
        "accuracy": float(accuracy_score(y_te, pred)),
        "precision": float(precision_score(y_te, pred, average="weighted",
                                            zero_division=0)),
        "recall": float(recall_score(y_te, pred, average="weighted",
                                      zero_division=0)),
        "f1": float(f1_score(y_te, pred, average="weighted", zero_division=0)),
    }


def predict_risk(bundle: dict, area, day_of_week, time_slot, month) -> dict:
    """
    Produce a risk score 0-100 + top crime probabilities for the given context.
    Risk is derived from the model's confidence in violent-category crimes plus
    the overall predicted incident propensity.
    """
    model = bundle["champion"]
    encoders = bundle["x_encoders"]
    y_le = bundle["y_encoder"]

    # representative hour for the slot
    slot_hour = {"Morning": 9, "Afternoon": 14, "Evening": 19, "Night": 2}
    hour = slot_hour.get(time_slot, 12)

    feat = pd.DataFrame([{
        "area": area, "day_of_week": day_of_week,
        "time_slot": time_slot, "month": int(month), "hour": hour,
    }])
    X, _ = _encode(feat, encoders=encoders, fit=False)

    proba = model.predict_proba(X)[0]
    classes = y_le.classes_

    order = np.argsort(proba)[::-1]
    top3 = [(classes[i], float(proba[i])) for i in order[:3]]

    # violent crime types
    violent = {"Assault", "Robbery", "Murder", "Kidnapping"}
    violent_p = sum(proba[i] for i, c in enumerate(classes) if c in violent)

    # concentration: how peaked is the distribution (Herfindahl-style)
    concentration = float(np.sum(proba ** 2))

    risk = 100 * (0.6 * violent_p + 0.4 * concentration)
    risk = float(np.clip(risk * 1.6, 2, 99))  # scale into a usable 0-100 band

    if risk >= 75:
        level = "CRITICAL"
    elif risk >= 55:
        level = "HIGH"
    elif risk >= 35:
        level = "MEDIUM"
    else:
        level = "LOW"

    confidence = float(top3[0][1])

    return {
        "risk_score": risk,
        "risk_level": level,
        "top3": top3,
        "confidence": confidence,
    }


# ---------------------------------------------------------------------------
# Clustering — DBSCAN (primary) + KMeans (comparison)
# ---------------------------------------------------------------------------

def cluster_hotspots(df: pd.DataFrame, eps_km: float = 0.4,
                     min_samples: int = 40):
    """
    Run DBSCAN on lat/lon (haversine) to find dense incident clusters.
    Returns (df_with_cluster, summary_df, kmeans_labels).
    """
    coords = df[["latitude", "longitude"]].dropna()
    if coords.empty:
        return df.assign(cluster=-1), pd.DataFrame(), None

    rad = np.radians(coords.values)
    eps = eps_km / 6371.0  # earth radius km -> radians
    db = DBSCAN(eps=eps, min_samples=min_samples, metric="haversine",
                algorithm="ball_tree").fit(rad)

    out = df.copy()
    out.loc[coords.index, "cluster"] = db.labels_

    # KMeans comparison (fixed k for a stable side-by-side)
    k = min(8, max(2, len(out["area"].unique())))
    km = KMeans(n_clusters=k, n_init=10, random_state=42)
    km_labels = km.fit_predict(coords.values)

    # build hotspot summary from DBSCAN clusters (exclude noise = -1)
    summary_rows = []
    for cl in sorted(set(db.labels_)):
        if cl == -1:
            continue
        mask = out["cluster"] == cl
        sub = out[mask]
        summary_rows.append({
            "zone": f"Hotspot {cl + 1}",
            "latitude": sub["latitude"].mean(),
            "longitude": sub["longitude"].mean(),
            "incident_count": len(sub),
            "dominant_crime": sub["crime_type"].mode().iloc[0]
                if not sub.empty else "—",
            "dominant_area": sub["area"].mode().iloc[0]
                if not sub.empty else "—",
        })
    summary = pd.DataFrame(summary_rows).sort_values(
        "incident_count", ascending=False).reset_index(drop=True) \
        if summary_rows else pd.DataFrame()

    return out, summary, km_labels


# ---------------------------------------------------------------------------
# Anomaly detection — IsolationForest on daily area/crime counts
# ---------------------------------------------------------------------------

def detect_anomalies(df: pd.DataFrame, contamination: float = 0.03):
    """
    Aggregate to daily counts per area, fit IsolationForest, return a frame of
    anomalous (date, area) rows with a deviation score.
    """
    d = df.copy()
    d["day"] = d["date"].dt.normalize()
    daily = d.groupby(["day", "area"]).size().reset_index(name="count")

    if len(daily) < 10:
        daily["is_anomaly"] = False
        daily["score"] = 0.0
        return daily

    # features: count + day-of-week + rolling deviation per area
    daily = daily.sort_values(["area", "day"])
    daily["dow"] = daily["day"].dt.dayofweek
    daily["area_mean"] = daily.groupby("area")["count"].transform("mean")
    daily["area_std"] = daily.groupby("area")["count"].transform("std").fillna(1)
    daily["z"] = (daily["count"] - daily["area_mean"]) / daily["area_std"].replace(0, 1)

    feats = daily[["count", "dow", "z"]].values
    scaler = StandardScaler()
    feats_s = scaler.fit_transform(feats)

    iso = IsolationForest(contamination=contamination, random_state=42,
                          n_estimators=200)
    pred = iso.fit_predict(feats_s)
    scores = -iso.score_samples(feats_s)  # higher = more anomalous

    daily["is_anomaly"] = pred == -1
    # normalise score to 0-100
    s_min, s_max = scores.min(), scores.max()
    daily["score"] = ((scores - s_min) / (s_max - s_min + 1e-9) * 100).round(1)

    joblib.dump({"model": iso, "scaler": scaler},
                os.path.join(SAVE_DIR, "anomaly.joblib"))
    return daily


def train_all(df: pd.DataFrame) -> dict:
    """Train and persist everything; return the classifier bundle."""
    bundle = train_classifiers(df)
    return bundle


def load_classifier():
    path = os.path.join(SAVE_DIR, "classifier.joblib")
    if os.path.exists(path):
        return joblib.load(path)
    return None
