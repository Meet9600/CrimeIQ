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
from sklearn.preprocessing import LabelEncoder, StandardScaler, OneHotEncoder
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


def _build_features(df: pd.DataFrame, mappings: dict = None):
    """Build the modelling frame; target is crime category."""
    d = df.copy()
    if "date" in d.columns and not pd.api.types.is_datetime64_any_dtype(d["date"]):
        d["date"] = pd.to_datetime(d["date"], errors="coerce")
    if "date" in d.columns and "month" not in d.columns:
        d["month"] = d["date"].dt.month
    d["time_slot"] = d["hour"].apply(_slot)
    
    # Feature Engineering for higher accuracy
    d["is_weekend"] = d["day_of_week"].isin(["Saturday", "Sunday"]).astype(int)
    d["month_sin"] = np.sin(2 * np.pi * d["month"] / 12.0)
    d["month_cos"] = np.cos(2 * np.pi * d["month"] / 12.0)
    d["hour_sin"] = np.sin(2 * np.pi * d["hour"] / 24.0)
    d["hour_cos"] = np.cos(2 * np.pi * d["hour"] / 24.0)
    
    # --- Target Encoding / Historical Features ---
    if mappings is None:
        mappings = {}
        if "category" in d.columns:
            d["is_violent"] = (d["category"] == "Violent").astype(int)
            mappings["area_violent_rate"] = d.groupby("area")["is_violent"].mean().to_dict()
            d["is_theft"] = (d["category"] == "Theft").astype(int)
            mappings["area_theft_rate"] = d.groupby("area")["is_theft"].mean().to_dict()
            d["is_night"] = d["time_slot"].isin(["Evening", "Night"]).astype(int)
            mappings["night_violent_rate"] = d[d["is_night"] == 1].groupby("area")["is_violent"].mean().to_dict()

    d["area_violent_rate"] = d["area"].map(mappings.get("area_violent_rate", {})).fillna(0.0)
    d["area_theft_rate"] = d["area"].map(mappings.get("area_theft_rate", {})).fillna(0.0)
    d["night_violent_rate"] = d["area"].map(mappings.get("night_violent_rate", {})).fillna(0.0)

    cols = ["area", "day_of_week", "time_slot", "month", "hour", "is_weekend", 
            "month_sin", "month_cos", "hour_sin", "hour_cos", 
            "area_violent_rate", "area_theft_rate", "night_violent_rate"]
    
    feat = d[cols].copy()
    target = d["category"] if "category" in d.columns else None
    return feat, target, mappings


def _encode(feat: pd.DataFrame, encoders=None, fit=True):
    cat_cols = ["area", "day_of_week", "time_slot"]
    
    if encoders is None:
        encoders = {}
        
    if fit:
        ohe = OneHotEncoder(handle_unknown='ignore', sparse_output=False)
        cat_encoded = ohe.fit_transform(feat[cat_cols].astype(str))
        num_cols = [c for c in feat.columns if c not in cat_cols]
        encoders["ohe"] = ohe
        encoders["cat_cols"] = cat_cols
        encoders["num_cols"] = num_cols
    else:
        ohe = encoders["ohe"]
        cat_cols = encoders["cat_cols"]
        num_cols = encoders["num_cols"]
        cat_encoded = ohe.transform(feat[cat_cols].astype(str))
        
    num_values = feat[num_cols].values
    X = np.hstack([cat_encoded, num_values])
    return X, encoders


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

def train_classifiers(df: pd.DataFrame) -> dict:
    feat, target, mappings = _build_features(df)

    y_le = LabelEncoder()
    y = y_le.fit_transform(target.astype(str))

    X, x_encoders = _encode(feat, fit=True)

    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y)

    results = {}

    n_samples = X_tr.shape[0]
    rf_opts = {
        "n_estimators": 150,
        "max_depth": 16,
        "n_jobs": 1,
        "random_state": 42,
        "class_weight": "balanced_subsample"
    }
    if n_samples > 100000:
        rf_opts["max_samples"] = 100000

    rf = RandomForestClassifier(**rf_opts)
    rf.fit(X_tr, y_tr)
    results["RandomForest"] = _score(rf, X_te, y_te)

    best_name, best_model = "RandomForest", rf

    if _HAS_XGB:
        xgb_opts = {
            "n_estimators": 100,
            "max_depth": 6,
            "learning_rate": 0.15,
            "subsample": 0.9,
            "colsample_bytree": 0.9,
            "n_jobs": 1,
            "tree_method": "hist",
            "eval_metric": "mlogloss",
            "random_state": 42
        }
        if n_samples > 100000:
            xgb_opts["subsample"] = 0.1
            xgb_opts["n_estimators"] = 50
            
        xgb = XGBClassifier(**xgb_opts)
        xgb.fit(X_tr, y_tr)
        results["XGBoost"] = _score(xgb, X_te, y_te)
        if results["XGBoost"]["f1"] >= results["RandomForest"]["f1"]:
            best_name, best_model = "XGBoost", xgb

    # Reconstruct feature names after One-Hot Encoding
    ohe = x_encoders["ohe"]
    ohe_features = list(ohe.get_feature_names_out(x_encoders["cat_cols"]))
    feat_names = ohe_features + x_encoders["num_cols"]
    
    importances = getattr(best_model, "feature_importances_", None)
    if importances is not None:
        importances = importances.tolist()

    from datetime import datetime
    bundle = {
        "champion_name": best_name,
        "champion": best_model,
        "x_encoders": x_encoders,
        "y_encoder": y_le,
        "mappings": mappings,
        "feature_names": feat_names,
        "importances": importances,
        "metrics": results,
        "classes": y_le.classes_.tolist(),
        "trained_at_row_count": len(df),
        "trained_at_timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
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
    
    mappings = bundle.get("mappings", {})
    feat, _, _ = _build_features(feat, mappings=mappings)

    X, _ = _encode(feat, encoders=encoders, fit=False)

    proba = model.predict_proba(X)[0]
    classes = y_le.classes_

    order = np.argsort(proba)[::-1]
    top3 = [(classes[i], float(proba[i])) for i in order[:3]]

    # violent crime category
    violent = {"Violent"}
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

def predict_risk_batch(bundle: dict, df: pd.DataFrame) -> np.ndarray:
    """
    Vectorized version of predict_risk.
    Takes a DataFrame with: area, day_of_week, time_slot, month, hour.
    Returns an array of risk scores.
    """
    model = bundle["champion"]
    encoders = bundle["x_encoders"]
    y_le = bundle["y_encoder"]

    mappings = bundle.get("mappings", {})
    feat, _, _ = _build_features(df, mappings=mappings)
    X, _ = _encode(feat, encoders=encoders, fit=False)

    proba = model.predict_proba(X)
    classes = y_le.classes_

    violent_indices = [i for i, c in enumerate(classes) if c == "Violent"]
    if violent_indices:
        violent_p = proba[:, violent_indices].sum(axis=1)
    else:
        violent_p = np.zeros(len(proba))

    concentration = np.sum(proba ** 2, axis=1)

    risk = 100 * (0.6 * violent_p + 0.4 * concentration)
    risk = np.clip(risk * 1.6, 2, 99)

    return risk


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

    # Downsample coordinates for clustering if too large to ensure fast, responsive calculation
    max_coords_sample = 50000
    if len(coords) > max_coords_sample:
        coords_sample = coords.sample(n=max_coords_sample, random_state=42)
        ratio = max_coords_sample / len(coords)
        min_samples_sample = max(5, int(min_samples * ratio))
    else:
        coords_sample = coords
        min_samples_sample = min_samples

    rad_sample = np.radians(coords_sample.values)
    eps = eps_km / 6371.0  # earth radius km -> radians
    db = DBSCAN(eps=eps, min_samples=min_samples_sample, metric="haversine",
                algorithm="ball_tree").fit(rad_sample)

    out = df.copy()
    if len(coords) > max_coords_sample:
        from sklearn.neighbors import BallTree
        tree = BallTree(rad_sample, metric="haversine")
        rad_full = np.radians(coords.values)
        dist, ind = tree.query(rad_full, k=1)
        
        labels_full = db.labels_[ind.flatten()]
        labels_full[dist.flatten() > eps] = -1
        out.loc[coords.index, "cluster"] = labels_full
    else:
        out.loc[coords.index, "cluster"] = db.labels_

    # KMeans comparison
    k = min(8, max(2, len(out["area"].unique())))
    km = KMeans(n_clusters=k, n_init=10, random_state=42)
    km.fit(coords_sample.values)
    km_labels = km.predict(coords.values)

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
    d["day"] = d["date"].dt.floor("D")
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
                          n_estimators=50)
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
        try:
            return joblib.load(path)
        except Exception:
            pass
    return None


# ---------------------------------------------------------------------------
# Training State & Asynchronous Continuous Retraining
# ---------------------------------------------------------------------------

STATE_FILE = os.path.join(SAVE_DIR, "training_state.json")
_training_lock = None

def _get_lock():
    global _training_lock
    if _training_lock is None:
        import threading
        _training_lock = threading.Lock()
    return _training_lock


def get_training_state() -> dict:
    import json
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
            
    # Default state if not exists or corrupted
    classifier = load_classifier()
    last_count = 0
    last_time = None
    if classifier and "trained_at_row_count" in classifier:
        last_count = classifier["trained_at_row_count"]
        last_time = classifier.get("trained_at_timestamp")
        
    return {
        "status": "idle",
        "last_trained_count": last_count,
        "last_trained_time": last_time,
        "error": None
    }


def update_training_state(status: str, last_trained_count: int = None, error: str = None):
    import json
    state = get_training_state()
    state["status"] = status
    if last_trained_count is not None:
        state["last_trained_count"] = last_trained_count
        from datetime import datetime
        state["last_trained_time"] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    state["error"] = error
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(state, f)
    except Exception as e:
        import logging
        logging.error(f"Error writing training state: {e}")


def trigger_background_training():
    """
    Spawns a background thread to reload the database (latest 5M rows) and retrain the champion classifier.
    """
    def _run():
        lock = _get_lock()
        if not lock.acquire(blocking=False):
            import logging
            logging.info("Continuous retraining already in progress. Skipping duplicate run.")
            return
            
        try:
            import logging
            logging.info("Starting background continuous retraining pipeline...")
            update_training_state("training")
            
            from database import db
            current_count = db.get_crimes_count()
            
            # Fetch latest 5M rows from database
            logging.info(f"Retriever: fetching latest {min(5000000, current_count)} records from PostgreSQL...")
            df = db.fetch_crimes(limit=5000000)
            
            if df.empty:
                raise ValueError("PostgreSQL database is empty. Cannot retrain classifiers.")
                
            logging.info(f"Retriever: load complete. Fit classifiers on {len(df)} records...")
            
            # Run training
            train_classifiers(df)
            
            # Trigger DB-based anomaly detection updates since new data appended
            logging.info("Updating daily area anomaly models...")
            detect_anomalies(df)
            
            logging.info("Continuous retraining successfully completed!")
            update_training_state("idle", last_trained_count=current_count)
        except Exception as e:
            import logging
            import traceback
            logging.error(f"Error in background retraining thread: {e}\n{traceback.format_exc()}")
            update_training_state("idle", error=str(e))
        finally:
            lock.release()

    import threading
    t = threading.Thread(target=_run, name="CrimeIQ-ContinuousRetrainer", daemon=True)
    t.start()
    return t

