from flask import Flask, render_template, request, jsonify, session, make_response, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS
# Trigger hot reload
from utils import data_loader
from utils.translation import tr, tr_data, translate_df
import json
import pandas as pd
import numpy as np
import logging
import traceback
import io
from datetime import datetime
from fpdf import FPDF
from flask import send_file

# Setup logging to file
logging.basicConfig(filename='flask_debug.log', level=logging.DEBUG)

import threading
from models import train

_background_training_checker_started = False
_bg_checker_lock = threading.Lock()

def start_background_training_checker():
    global _background_training_checker_started
    with _bg_checker_lock:
        if _background_training_checker_started:
            return
        _background_training_checker_started = True

    def _check_loop():
        import time
        from database import db
        import logging
        
        logging.info("Starting background training check daemon...")
        # Give Flask server a few seconds to start up fully
        time.sleep(5)
        
        while True:
            try:
                state = train.get_training_state()
                # If training is already running, skip checking
                if state.get("status") == "training":
                    time.sleep(30)
                    continue
                    
                current_count = db.get_crimes_count()
                last_count = state.get("last_trained_count", 0)
                
                # If database has more crimes than what was trained on, retrain!
                if current_count > last_count:
                    logging.info(f"Retraining checker: Database row count ({current_count}) exceeds last trained count ({last_count}). Triggering auto-retrain.")
                    train.trigger_background_training()
            except Exception as e:
                logging.error(f"Error in auto-retraining checker loop: {e}")
            time.sleep(30) # check every 30 seconds

    t = threading.Thread(target=_check_loop, name="CrimeIQ-RetrainChecker", daemon=True)
    t.start()

app = Flask(__name__)
app.secret_key = 'crimeiq-secure-offline-key'
CORS(app)

@app.before_request
def start_checker_on_first_request():
    start_background_training_checker()

    # Create default admin user if none exists
    from database import db
    if not db.get_user_by_username('admin'):
        db.create_user('admin', generate_password_hash('admin123'))

@app.before_request
def require_login():
    allowed_routes = ['login', 'static', 'set_language']
    if request.endpoint not in allowed_routes and not session.get('user_id'):
        return redirect(url_for('login'))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        from database import db
        user = db.get_user_by_username(username)
        
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            return redirect(url_for('index'))
        else:
            return render_template("login.html", error="Invalid credentials or unauthorized personnel.")
            
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.context_processor
def inject_translation():
    return dict(tr=tr, tr_data=tr_data, get_lang=lambda: session.get('language', 'English'))

@app.route("/api/set_language", methods=["POST"])
def set_language():
    data = request.json
    lang = data.get('language', 'English')
    session['language'] = lang
    return jsonify({"success": True, "language": lang})

# Cache for the dataset
_CRIME_DF = None
_LAST_CRIME_COUNT = 0

def get_data():
    global _CRIME_DF, _LAST_CRIME_COUNT
    from database import db
    current_count = db.get_crimes_count()
    
    if _CRIME_DF is not None and current_count != _LAST_CRIME_COUNT:
        import logging
        logging.info(f"Data appended! Count changed from {_LAST_CRIME_COUNT} to {current_count}. Invalidating cache.")
        _CRIME_DF = None
        global _MODEL_BUNDLE
        _MODEL_BUNDLE = None
        
    if _CRIME_DF is None:
        _CRIME_DF = data_loader.load_data("database", limit=None)
        _LAST_CRIME_COUNT = current_count
        if _CRIME_DF is not None and not _CRIME_DF.empty:
            if not pd.api.types.is_datetime64_any_dtype(_CRIME_DF['date']):
                _CRIME_DF['date'] = pd.to_datetime(_CRIME_DF['date'], errors='coerce')
            if 'month' not in _CRIME_DF.columns:
                _CRIME_DF['month'] = _CRIME_DF['date'].dt.month
            if 'year' not in _CRIME_DF.columns:
                _CRIME_DF['year'] = _CRIME_DF['date'].dt.year
    return _CRIME_DF

@app.route("/")
def index():
    return render_template("command_center.html", active_page="command_center")

@app.route("/analytics")
def analytics():
    df = get_data()
    min_date = df['date'].min().strftime('%Y-%m-%d') if not df.empty else ""
    max_date = df['date'].max().strftime('%Y-%m-%d') if not df.empty else ""
    crime_types = sorted(df['crime_type'].dropna().unique().tolist()) if not df.empty else []
    areas = sorted(df['area'].dropna().unique().tolist()) if not df.empty else []
    
    return render_template("analytics.html", 
                           active_page="analytics",
                           min_date=min_date,
                           max_date=max_date,
                           crime_types=crime_types,
                           areas=areas)

@app.route("/hotspots")
def hotspots():
    df = get_data()
    min_date = df['date'].min().strftime('%Y-%m-%d') if not df.empty else ""
    max_date = df['date'].max().strftime('%Y-%m-%d') if not df.empty else ""
    crime_types = sorted(df['crime_type'].dropna().unique().tolist()) if not df.empty else []
    areas = sorted(df['area'].dropna().unique().tolist()) if not df.empty else []
    
    return render_template("hotspots.html", 
                           active_page="hotspots",
                           min_date=min_date,
                           max_date=max_date,
                           crime_types=crime_types,
                           areas=areas)

@app.route("/predictions")
def predictions():
    global _MODEL_BUNDLE
    from models import train
    
    if _MODEL_BUNDLE is None:
        _MODEL_BUNDLE = train.load_classifier()
        
    df = get_data()
    areas = sorted(df['area'].dropna().unique().tolist()) if not df.empty else []
    
    # Check continuous training status
    state = train.get_training_state()
    is_training = state.get("status") == "training"
    
    # If no pre-trained model exists on disk, trigger background retraining
    if _MODEL_BUNDLE is None and not is_training and not df.empty:
        logging.info("Predictions page: No trained model found on disk. Spawning background training...")
        train.trigger_background_training()
        is_training = True
        state = train.get_training_state()
        
    metrics = _MODEL_BUNDLE.get("metrics", {}) if _MODEL_BUNDLE else {}
    champion = _MODEL_BUNDLE.get("champion_name", "") if _MODEL_BUNDLE else ""
    
    return render_template("predictions.html", 
                           active_page="predictions", 
                           areas=areas, 
                           metrics=metrics, 
                           champion=champion,
                           is_training=is_training,
                           training_state=state)

@app.route("/resources")
def resources():
    df = get_data()
    min_date = df['date'].min().strftime('%Y-%m-%d') if not df.empty else ""
    max_date = df['date'].max().strftime('%Y-%m-%d') if not df.empty else ""
    categories = sorted(df['category'].dropna().unique().tolist()) if not df.empty else []
    areas = sorted(df['area'].dropna().unique().tolist()) if not df.empty else []
    return render_template("resources.html", 
                           active_page="resources",
                           min_date=min_date,
                           max_date=max_date,
                           categories=categories,
                           areas=areas)

@app.route("/anomalies")
def anomalies():
    df = get_data()
    min_date = df['date'].min().strftime('%Y-%m-%d') if not df.empty else ""
    max_date = df['date'].max().strftime('%Y-%m-%d') if not df.empty else ""
    areas = sorted(df['area'].dropna().unique().tolist()) if not df.empty else []
    return render_template("anomalies.html", 
                           active_page="anomalies", 
                           min_date=min_date, 
                           max_date=max_date, 
                           areas=areas)
@app.route("/detective")
def detective_page():
    if not session.get('user_id'): return redirect(url_for('login'))
    return render_template("detective.html", active_page="detective")

@app.route("/reports")
def reports():
    from database import db
    try:
        hist = db.fetch_reports()
        if not hist.empty:
            reports = hist[["created_at", "report_type", "scope", "summary"]].head(15).to_dict('records')
        else:
            reports = []
    except Exception:
        reports = []
        
    df = get_data()
    areas = sorted(df['area'].dropna().unique().tolist()) if df is not None and not df.empty else []
    
    return render_template("reports.html", active_page="reports", reports=reports, areas=areas)

@app.route("/api/overview")
def api_overview():
    df = get_data()
    if df is None or df.empty:
        return jsonify({"error": "No data available"}), 500

    fdf = translate_df(df.copy())
    total_incidents = len(fdf)
    categories = fdf["category"].value_counts().to_dict()
    
    # Calculate 14-day trend
    recent_trend = fdf.groupby(fdf['date'].dt.date).size().tail(14).to_dict()
    recent_trend_formatted = {str(k): int(v) for k, v in recent_trend.items()}
    
    # Calculate 24-hour cycle
    if 'hour' in fdf.columns:
        hour_dist = fdf['hour'].value_counts().sort_index().to_dict()
    else:
        hour_dist = {}
    hour_dist_formatted = {str(k): int(v) for k, v in hour_dist.items()}
    
    from database import db
    anom_df = db.fetch_anomalies()
    recent_anomalies = []
    if not anom_df.empty:
        top5 = anom_df.head(5)
        for _, row in top5.iterrows():
            recent_anomalies.append({
                "id": int(row.get("id", 0)),
                "date": row.get("date", "").strftime('%Y-%m-%d') if pd.notnull(row.get("date")) else "",
                "area": str(row.get("area", "")),
                "crime_type": str(row.get("crime_type", "")),
                "severity": str(row.get("severity", "")),
                "deviation_score": float(row.get("deviation_score", 0.0))
            })
            
    return jsonify({
        "total_incidents": total_incidents,
        "categories": categories,
        "recent_trend": recent_trend_formatted,
        "hour_dist": hour_dist_formatted,
        "recent_anomalies": recent_anomalies
    })

@app.route("/api/analytics_data")
def api_analytics_data():
    df = get_data()
    if df is None or df.empty:
        return jsonify({"error": "No data available"}), 500

    # Get query parameters for filtering
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    area = request.args.get('area')
    types = request.args.getlist('types[]')

    # Apply filters
    fdf = df.copy()
    
    if start_date:
        fdf = fdf[fdf['date'] >= pd.to_datetime(start_date)]
    if end_date:
        fdf = fdf[fdf['date'] < pd.to_datetime(end_date) + pd.Timedelta(days=1)]
    if area and area != "All":
        fdf = fdf[fdf['area'] == area]
    if types and len(types) > 0 and types[0] != '':
        fdf = fdf[fdf['crime_type'].isin(types)]

    fdf = translate_df(fdf)

    if fdf.empty:
        return jsonify({
            "trend_dates": [], "trend_counts": [],
            "crime_types": {}, "areas": {}
        })

    # Trend by date
    trend = fdf.groupby(fdf['date'].dt.floor('d')).size().reset_index(name='count')
    trend['date'] = trend['date'].dt.strftime('%Y-%m-%d')
    
    # Crimes by type
    crime_types = fdf["crime_type"].value_counts().head(10).to_dict()
    
    # Top areas
    areas = fdf["area"].value_counts().head(10).to_dict()
    
    return jsonify({
        "trend_dates": trend['date'].tolist(),
        "trend_counts": trend['count'].tolist(),
        "crime_types": crime_types,
        "areas": areas
    })



@app.route("/api/hotspots_data")
def api_hotspots_data():
    df = get_data()
    if df is None or df.empty:
        return jsonify({"error": "No data available"}), 500
        
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    types = request.args.getlist('types[]')
    area = request.args.get('area')
    hour_val = request.args.get('hour')

    fdf = df.copy()
    if start_date:
        fdf = fdf[fdf['date'] >= pd.to_datetime(start_date)]
    if end_date:
        fdf = fdf[fdf['date'] < pd.to_datetime(end_date) + pd.Timedelta(days=1)]
    if types and len(types) > 0 and types[0] != '':
        fdf = fdf[fdf['crime_type'].isin(types)]
    if area and area != 'All':
        fdf = fdf[fdf['area'] == area]
    if hour_val and hour_val != "All" and hour_val != "":
        if "-" in hour_val:
            s_hr, e_hr = map(int, hour_val.split("-"))
            if s_hr > e_hr:
                fdf = fdf[(fdf['hour'] >= s_hr) | (fdf['hour'] <= e_hr)]
            else:
                fdf = fdf[(fdf['hour'] >= s_hr) & (fdf['hour'] <= e_hr)]
        else:
            try:
                fdf = fdf[fdf['hour'] == int(hour_val)]
            except ValueError:
                pass

    fdf = translate_df(fdf)

    if fdf.empty:
        return jsonify({"points": []})

    # Get a sample of 1000 points to not overwhelm browser
    sample = fdf.sample(min(1000, len(fdf)))
    sample = sample.dropna(subset=['latitude', 'longitude'])
    
    points = []
    for _, row in sample.iterrows():
        points.append({
            "lat": row['latitude'],
            "lon": row['longitude'],
            "type": row['crime_type'],
            "date": row['date'].strftime('%Y-%m-%d') if pd.notnull(row['date']) else '',
            "time": row['date'].strftime('%H:%M:%S') if pd.notnull(row['date']) else '',
            "status": row['status'] if pd.notnull(row['status']) else 'Unknown'
        })
    
    return jsonify({"points": points})

from models import train

_MODEL_BUNDLE = None

@app.route("/api/predictions_data", methods=['POST'])
def api_predictions_data():
    global _MODEL_BUNDLE
    
    if _MODEL_BUNDLE is None:
        _MODEL_BUNDLE = train.load_classifier()
        
    if _MODEL_BUNDLE is None:
        return jsonify({"error": "Model training is in progress. Please wait a few moments and try again."}), 202
        
    df = get_data()
    if df is None or df.empty:
        return jsonify({"error": "No data available"}), 500
        
    data = request.json
    area = data.get('area')
    day = data.get('day')
    slot = data.get('slot')
    month = data.get('month')
    
    if not all([area, day, slot, month]):
        return jsonify({"error": "Missing input parameters"}), 400
        
    try:
        res = train.predict_risk(_MODEL_BUNDLE, area, day, slot, int(month))
        return jsonify({
            "risk_score": res["risk_score"],
            "risk_level": tr_data(res["risk_level"]),
            "raw_level": res["risk_level"],
            "top3": [[tr_data(t[0]), t[1]] for t in res["top3"]],
            "confidence": res["confidence"]
        })
    except Exception as e:
        logging.error("Error in api_predictions_data: " + traceback.format_exc())
        return jsonify({"error": str(e)}), 500

@app.route("/api/predict_heatmap", methods=['POST'])
def api_predict_heatmap():
    """Returns risk scores for ALL areas for rendering a full state heatmap"""
    global _MODEL_BUNDLE
    from models import train
    
    if _MODEL_BUNDLE is None:
        _MODEL_BUNDLE = train.load_classifier()
        
    if _MODEL_BUNDLE is None:
        return jsonify({"error": "Model training is in progress. Please wait a few moments and try again."}), 202

    data = request.json
    day = data.get('day')
    slot = data.get('slot')
    month = data.get('month')
    req_area = data.get('area')

    if not all([day, slot, month]):
        return jsonify({"error": "Missing input parameters"}), 400

    from utils.data_loader import AREAS, AREA_PROFILES
    
    target_areas = [req_area] if req_area and req_area != "All" else AREAS
    
    results = []
    for a in target_areas:
        try:
            res = train.predict_risk(_MODEL_BUNDLE, a, day, slot, int(month))
            center = AREA_PROFILES.get(a, {}).get("center", (23.0225, 72.5714))
            results.append({
                "area": a,
                "lat": center[0],
                "lon": center[1],
                "risk_score": res["risk_score"],
                "risk_level": res["risk_level"]
            })
        except Exception:
            pass
            
    return jsonify({"predictions": results})

@app.route("/trigger_retrain2")
def trigger_retrain2():
    from models import train
    train.trigger_background_training()
    return "Retraining started!"

@app.route("/api/trigger_retrain", methods=['POST'])
def api_trigger_retrain():
    from models import train
    state = train.get_training_state()
    if state.get("status") == "training":
        return jsonify({"success": False, "message": "Retraining is already in progress."})
        
    train.trigger_background_training()
    return jsonify({"success": True, "message": "Background retraining triggered successfully."})

@app.route("/trigger_load")
def trigger_load():
    return api_load_5m_data()

@app.route("/api/load_5m_data", methods=['POST'])
def api_load_5m_data():
    try:
        logging.info("Flask API: Starting bulk data load of 5M records...")
        import pandas as pd
        import io
        import time
        from database import db
        from utils import data_loader
        
        start = time.time()
        df_raw = pd.read_csv("sample_5m_incidents.csv")
        logging.info(f"Flask API: Loaded {len(df_raw)} records from CSV in {time.time() - start:.2f}s")
        
        df = data_loader.normalize_crime_dataframe(df_raw)
        cols = ["case_id", "date", "hour", "day_of_week", "crime_type", "category", "area", "status", "latitude", "longitude"]
        df = df[cols]
        
        buf = io.StringIO()
        df.to_csv(buf, index=False, header=False)
        buf.seek(0)
        
        db.init_db()
        conn = db._engine.raw_connection()
        cursor = conn.cursor()
        cursor.execute("TRUNCATE TABLE crimes;")
        cursor.copy_expert("COPY crimes (case_id, date, hour, day_of_week, crime_type, category, area, status, latitude, longitude) FROM STDIN WITH CSV", buf)
        conn.commit()
        cursor.close()
        conn.close()
        
        # Reset the in-memory dataframe cache
        global _CRIME_DF
        _CRIME_DF = None
        
        logging.info("Flask API: Bulk load of 5M records completed successfully!")
        return jsonify({"success": True, "message": f"Successfully loaded {len(df)} records into database."})
    except Exception as e:
        import traceback
        logging.error(f"Flask API load error: {e}\n{traceback.format_exc()}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/test_insert", methods=['POST'])
def api_test_insert():
    try:
        from database import db
        from sqlalchemy import insert
        import datetime as dt
        
        db.init_db()
        with db._engine.begin() as conn:
            conn.execute(insert(db.crimes).values(
                case_id="FIR-TEST-AUTO-2",
                date=dt.datetime.now(),
                hour=12,
                day_of_week="Friday",
                crime_type="Theft",
                category="Theft",
                area="Ahmedabad City",
                status="Open",
                latitude=23.0225,
                longitude=72.5714
            ))
        return jsonify({"success": True, "count": db.get_crimes_count()})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/training_status", methods=['GET'])
def api_training_status():
    from models import train
    global _MODEL_BUNDLE
    state = train.get_training_state()
    if state.get("status") == "idle" and _MODEL_BUNDLE is not None:
        disk_model = train.load_classifier()
        if disk_model and disk_model.get("trained_at_timestamp") != _MODEL_BUNDLE.get("trained_at_timestamp"):
            logging.info("API training_status: New model bundle detected on disk. Invalidating in-memory cache.")
            _MODEL_BUNDLE = disk_model
    return jsonify(state)

@app.route("/api/detective", methods=['POST'])
def api_detective():
    from utils.ai_detective import detective
    data = request.json
    response = detective.process_query(data['query'])
    
    return jsonify(response)

# --- M.O. Clustering API ---
@app.route("/api/mo_clusters", methods=["POST"])
def mo_clusters_api():
    if not session.get('user_id'):
        return jsonify({"success": False, "message": "Unauthorized"}), 401
        
    df = get_data()
    if df is None or df.empty:
        return jsonify({"success": False, "message": "No data available."})
        
    data = request.json or {}
    start_date = data.get('start_date')
    end_date = data.get('end_date')
    ctype = data.get('type', '')
    area = data.get('area', '')
    hour_val = data.get('hour', '')
    
    fdf = df.copy()
    if start_date and end_date:
        fdf = fdf[(fdf["date"].dt.strftime('%Y-%m-%d') >= start_date) &
                  (fdf["date"].dt.strftime('%Y-%m-%d') <= end_date)]
    if ctype and ctype != "All":
        fdf = fdf[fdf["crime_type"] == ctype]
    if area and area != "All":
        fdf = fdf[fdf["area"] == area]
    if hour_val and hour_val != "Any Hour" and hour_val != "":
        if "-" in hour_val:
            s_hr, e_hr = map(int, hour_val.split("-"))
            if s_hr > e_hr:
                fdf = fdf[(fdf['hour'] >= s_hr) | (fdf['hour'] <= e_hr)]
            else:
                fdf = fdf[(fdf['hour'] >= s_hr) & (fdf['hour'] <= e_hr)]
        else:
            try:
                h = int(hour_val)
                fdf = fdf[fdf["hour"] == h]
            except ValueError:
                pass

    if fdf.empty:
        return jsonify({"success": True, "clusters": []})

    from utils.mo_clustering import find_serial_patterns
    response = find_serial_patterns(fdf)
    return jsonify(response)

@app.route("/api/anomalies_data", methods=['POST'])
def api_anomalies_data():
    from models import train
    df = get_data()
    if df is None or df.empty:
        return jsonify({"error": "No data available"}), 500
        
    data = request.json
    sensitivity = float(data.get('sensitivity', 0.03))
    
    # Optional filters
    start_date = data.get('start_date')
    end_date = data.get('end_date')
    area = data.get('area', 'All')
    
    fdf = df.copy()
    if start_date and end_date:
        fdf = fdf[(fdf["date"].dt.strftime('%Y-%m-%d') >= start_date) &
                  (fdf["date"].dt.strftime('%Y-%m-%d') <= end_date)]
    if area != "All":
        fdf = fdf[fdf["area"] == area]

    if fdf.empty:
        return jsonify({"error": "No data matches filters"}), 400

    try:
        daily = train.detect_anomalies(fdf, contamination=sensitivity)
        
        # Format for JSON
        total_daily = daily.groupby("day")["count"].sum().reset_index()
        total_daily["day"] = total_daily["day"].dt.strftime('%Y-%m-%d')
        
        anoms = daily[daily["is_anomaly"]].copy().sort_values("day")
        anoms["day_str"] = anoms["day"].dt.strftime('%Y-%m-%d')
        
        # Align anomalous days to the daily total line
        anom_dates = anoms["day_str"].unique().tolist()
        merged = total_daily[total_daily["day"].isin(anom_dates)]
        anom_x = merged["day"].tolist()
        anom_y = merged["count"].tolist()
        
        alerts = []
        recent = anoms.sort_values("score", ascending=False).head(8)
        for _, r in recent.iterrows():
            sev = "CRITICAL" if r["score"] >= 80 else "HIGH" if r["score"] >= 60 else "MEDIUM"
            day_start = pd.Timestamp(r["day"]).floor("D")
            day_end = day_start + pd.Timedelta(days=1)
            day_area = fdf[(fdf["date"] >= day_start) & (fdf["date"] < day_end) & (fdf["area"] == r["area"])]
            crime = day_area["crime_type"].mode().iloc[0] if not day_area.empty else "—"
            
            alerts.append({
                "date": r["day_str"],
                "area": r["area"],
                "incidents": int(r["count"]),
                "score": float(r["score"]),
                "severity": sev,
                "crime": crime
            })
            
            # log to DB silently
            try:
                from database import db
                db.log_anomaly(r["day"], r["area"], crime, r["score"], sev)
            except Exception:
                pass
                
        # Full historical log
        log = []
        hist = anoms.sort_values("day", ascending=False).copy()
        for _, r in hist.iterrows():
            log.append({
                "date": r["day_str"],
                "area": r["area"],
                "incidents": int(r["count"]),
                "score": float(r["score"])
            })

        return jsonify({
            "kpis": {
                "days_analysed": int(daily['day'].nunique()),
                "anomalies_found": len(anoms),
                "sensitivity": int(sensitivity * 100),
                "max_deviation": int(daily['score'].max()) if not daily.empty else 0
            },
            "timeseries": {
                "x": total_daily["day"].tolist(),
                "y": total_daily["count"].tolist(),
                "anom_x": anom_x,
                "anom_y": anom_y
            },
            "alerts": alerts,
            "log": log
        })

    except Exception as e:
        logging.error("Error in anomalies: " + traceback.format_exc())
        return jsonify({"error": str(e)}), 500

@app.route("/api/export_anomalies_pdf", methods=['POST'])
def api_export_anomalies_pdf():
    try:
        from fpdf import FPDF
        import inspect
        import io
        
        data = request.json
        officer_name = data.get('officer_name', 'Not Specified')
        officer_rank = data.get('officer_rank', 'Not Specified')
        officer_dept = data.get('officer_dept', 'Not Specified')
        notes = data.get('notes', '')
        
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        area = data.get('area', 'All')
        sensitivity = float(data.get('sensitivity', 0.03))
        
        df = get_data()
        if df is None or df.empty:
            return jsonify({"error": "No data available"}), 500
            
        fdf = df.copy()
        if start_date and end_date:
            fdf = fdf[(fdf["date"].dt.strftime('%Y-%m-%d') >= start_date) &
                      (fdf["date"].dt.strftime('%Y-%m-%d') <= end_date)]
        if area != "All":
            fdf = fdf[fdf["area"] == area]
            
        from models import train
        daily = train.detect_anomalies(fdf, contamination=sensitivity)
        anoms = daily[daily["is_anomaly"]].copy().sort_values("day")
        anoms["day_str"] = anoms["day"].dt.strftime('%Y-%m-%d')
        
        class PDF(FPDF):
            def footer(self):
                self.set_y(-15)
                self.set_font("Helvetica", "I", 8)
                self.set_text_color(120, 120, 120)
                self.cell(0, 6, "CONFIDENTIAL // LAW ENFORCEMENT SENSITIVE // OFFICIAL USE ONLY", align="C")
                
        pdf = PDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        
        has_new_x = "new_x" in inspect.signature(pdf.cell).parameters
        nl_kwargs = {"new_x": "LMARGIN", "new_y": "NEXT"} if has_new_x else {"ln": 1}
        
        pdf.add_page()
        
        # Header Band
        pdf.set_fill_color(31, 41, 55) # Dark slate
        pdf.rect(0, 0, 210, 35, "F")
        
        pdf.set_text_color(59, 130, 246) # Blue accent
        pdf.set_font("Helvetica", "B", 24)
        pdf.set_xy(10, 8)
        pdf.cell(0, 10, "CrimeIQ", **nl_kwargs)
        
        pdf.set_text_color(229, 231, 235) # Light gray
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_xy(10, 18)
        pdf.cell(0, 6, "ANOMALY ANALYSIS TRANSFER REPORT", **nl_kwargs)
        
        # Details section
        pdf.set_text_color(31, 41, 55)
        pdf.set_y(42)
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 6, f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}", **nl_kwargs)
        pdf.cell(0, 6, f"Scope: {area} (Date Range: {start_date or 'Full'} to {end_date or 'Full'})", **nl_kwargs)
        pdf.cell(0, 6, f"Engine: Isolation Forest (Sensitivity: {sensitivity*100:.0f}%)", **nl_kwargs)
        pdf.cell(0, 6, f"Total Anomalous Spikes Identified: {len(anoms)} events", **nl_kwargs)
        
        pdf.ln(5)
        
        # Divider Line
        pdf.set_draw_color(209, 213, 219)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(5)
        
        # Transfer Details Header
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(220, 38, 38) # Red heading
        pdf.cell(0, 8, "OFFICIAL RECIPIENT TRANSFER BLOCK", **nl_kwargs)
        
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(31, 41, 55)
        pdf.cell(0, 6, f"Assigned Investigation Officer: {officer_name}", **nl_kwargs)
        pdf.cell(0, 6, f"Rank/Title: {officer_rank}", **nl_kwargs)
        pdf.cell(0, 6, f"Department/Commissionerate: {officer_dept}", **nl_kwargs)
        
        if notes:
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 9)
            pdf.cell(0, 5, "Transfer Notes & Directives:", **nl_kwargs)
            pdf.set_font("Helvetica", "I", 9)
            pdf.multi_cell(0, 5, notes)
            pdf.ln(3)
        else:
            pdf.ln(5)
            
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(5)
        
        # Anomaly Log Table
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(31, 41, 55)
        pdf.cell(0, 8, "IDENTIFIED STATISTICAL ANOMALIES LOG (RECENT 30 EVENTS)", **nl_kwargs)
        
        # Table Header
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(243, 244, 246)
        pdf.cell(35, 8, "Date", border=1, fill=True)
        pdf.cell(75, 8, "Area / Commissionerate", border=1, fill=True)
        pdf.cell(40, 8, "Daily Crime Count", border=1, fill=True)
        pdf.cell(40, 8, "Deviation Score", border=1, fill=True, **nl_kwargs)
        
        # Table Rows
        pdf.set_font("Helvetica", "", 9)
        recent_anoms = anoms.sort_values("day", ascending=False).head(30)
        for _, r in recent_anoms.iterrows():
            pdf.cell(35, 7, str(r["day_str"]), border=1)
            pdf.cell(75, 7, str(r["area"]), border=1)
            pdf.cell(40, 7, str(int(r["count"])), border=1)
            pdf.cell(40, 7, f"{r['score']:.1f}/100", border=1, **nl_kwargs)
            
        if len(anoms) > 30:
            pdf.set_font("Helvetica", "I", 9)
            pdf.cell(0, 7, f"... and {len(anoms) - 30} additional anomalous records omitted for brevity. See CrimeIQ database logs.", **nl_kwargs)
            
        raw_pdf = pdf.output()
        if isinstance(raw_pdf, str):
            pdf_bytes = raw_pdf.encode('latin-1')
        else:
            pdf_bytes = bytes(raw_pdf)
        
        # Log this report export to reports database
        report_summary = (
            f"Anomaly report transferred to Officer {officer_name} ({officer_rank}, {officer_dept}). "
            f"Contains {len(anoms)} flagged anomalies across date range {start_date} to {end_date} at sensitivity {sensitivity*100:.0f}%."
        )
        try:
            from database import db
            db.log_report("Anomaly Transfer", officer_name, report_summary)
        except Exception as e:
            logging.error(f"Failed to log anomaly transfer report: {e}")
            
        # Sanitize officer name to ASCII only for safe HTTP headers
        import unicodedata
        import re
        safe_name = unicodedata.normalize('NFKD', officer_name).encode('ascii', 'ignore').decode('ascii')
        safe_name = re.sub(r'[^a-zA-Z0-9_\-]', '', safe_name.replace(' ', '_'))
        if not safe_name:
            safe_name = "officer"
            
        download_name = f"anomaly_transfer_report_{safe_name.lower()}.pdf"
            
        mem = io.BytesIO(pdf_bytes)
        response = send_file(
            mem,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=download_name
        )
        response.headers["Content-Type"] = "application/pdf"
        response.headers["Content-Disposition"] = f'attachment; filename="{download_name}"'
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response
    except Exception as e:
        import traceback
        logging.error(f"Failed to export anomalies PDF: {e}\n{traceback.format_exc()}")
        return jsonify({"error": str(e)}), 500

def _zone_risk_table(df):
    is_violent = df["category"] == "Violent"
    prof = pd.DataFrame({
        "incidents": df.groupby("area", observed=True).size(),
        "violent": is_violent.groupby(df["area"], observed=True).sum()
    })
    prof["violent_share"] = prof["violent"] / prof["incidents"]
    prof["vol_norm"] = prof["incidents"] / prof["incidents"].max()
    prof["risk"] = 0.65 * prof["vol_norm"] + 0.35 * prof["violent_share"]
    prof = prof.sort_values("risk", ascending=False)

    def level(r):
        if r >= 0.66: return "HIGH"
        if r >= 0.33: return "MEDIUM"
        return "LOW"

    prof["risk_level"] = prof["risk"].apply(level)

    def fmt_hour(h):
        return f"{h:02d}:00"

    peak = (df.groupby(["area", "hour"]).size().reset_index(name="c")
            .sort_values("c", ascending=False).groupby("area").head(2))
    peak_str = (peak.groupby("area")["hour"]
                .apply(lambda hs: ", ".join(fmt_hour(int(h)) for h in hs)))
    prof["peak_hours"] = peak_str
    return prof.reset_index()

def _ml_zone_risk_table(df, req_start, req_end, cats=None, req_area=None, event_override=False, event_zone='', event_multiplier=1.0):
    """
    Combines historical volume with ML projection and applies optional scenario testing multipliers.
    """
    from models import train
    global _MODEL_BUNDLE
    if _MODEL_BUNDLE is None:
        _MODEL_BUNDLE = train.load_classifier()
        
    areas = df['area'].dropna().unique().tolist()
    if req_area and req_area != '':
        areas = [req_area]
        
    date_range = pd.date_range(start=req_start, end=req_end) if req_end else pd.date_range(start=req_start, periods=1)
    
    # 1. Base historical volume using Trailing 24-Month Window for relevance and performance
    max_db_date = df['date'].max()
    cutoff_date = max_db_date - pd.DateOffset(months=24)
    recent_df = df[(df['date'] >= cutoff_date) & (df['area'].isin(areas))]
    
    # If filtered by category, we respect that in the historical count
    hist_df = recent_df
    if cats and len(cats) > 0 and cats[0] != '':
        hist_df = hist_df[hist_df['category'].isin(cats)]
        
    base_incidents = hist_df.groupby("area").size()
    total_db_days = max(1, len(recent_df['date'].dt.date.unique()))
    incidents_per_day = base_incidents / total_db_days
    
    # Estimated incident volume for the requested time period
    estimated_volume = incidents_per_day * len(date_range)
    
    # 2. Build ML projection dataframe for representative sampling of requested dates
    # To keep it fast, we sample the unique (month, day_of_week) present in the requested range
    unique_days = set((d.month, d.day_name()) for d in date_range)
    records = []
    slots = ["Morning", "Afternoon", "Evening", "Night"]
    slot_hours = {"Morning": 9, "Afternoon": 14, "Evening": 19, "Night": 2}
    
    for month, dow in unique_days:
        for area in areas:
            for slot in slots:
                records.append({
                    "area": area,
                    "day_of_week": dow,
                    "time_slot": slot,
                    "month": month,
                    "hour": slot_hours[slot]
                })
    
    proj_df = pd.DataFrame(records)
    
    # 3. Batch prediction using ML model
    risk_scores = train.predict_risk_batch(_MODEL_BUNDLE, proj_df)
    proj_df["risk_score"] = risk_scores
    
    # Average ML risk per area
    area_risk = proj_df.groupby("area")["risk_score"].mean()
    
    # 4. Composite Allocation Logic
    prof = pd.DataFrame(index=areas)
    prof["incidents"] = estimated_volume.reindex(areas).fillna(0)
    prof["vol_norm"] = prof["incidents"] / prof["incidents"].max() if prof["incidents"].max() > 0 else 0
    prof["ml_risk_norm"] = area_risk / 100.0
    
    # Allocation weighted by historical base volume (65%) and ML projected risk (35%)
    prof["risk"] = 0.65 * prof["vol_norm"] + 0.35 * prof["ml_risk_norm"]
    
    # Apply Scenario Testing (Event Override)
    if event_override and event_zone in prof.index:
        prof.loc[event_zone, "risk"] *= float(event_multiplier)
        
    prof = prof.sort_values("risk", ascending=False)
    
    def level(r):
        if r >= 0.66: return "HIGH"
        if r >= 0.33: return "MEDIUM"
        return "LOW"
    prof["risk_level"] = prof["risk"].apply(level)
    
    # Add peak hours from maximum historical data
    def fmt_hour(h): return f"{h:02d}:00"
    peak = (hist_df.groupby(["area", "hour"]).size().reset_index(name="c")
            .sort_values("c", ascending=False).groupby("area").head(2))
    peak_str = (peak.groupby("area")["hour"]
                .apply(lambda hs: ", ".join(fmt_hour(int(h)) for h in hs)))
    prof["peak_hours"] = peak_str.reindex(areas).fillna("N/A")
    prof["area"] = prof.index
    
    return prof.reset_index(drop=True)


@app.route("/api/resources_data", methods=['POST'])
def api_resources_data():
    df = get_data()
    if df is None or df.empty:
        return jsonify({"error": "No data available"}), 500
        
    data = request.json or {}
    units = int(data.get('units', 40))
    start_date = data.get('start_date')
    end_date = data.get('end_date')
    cats = data.get('categories', [])
    req_area = data.get('area', '')
    
    event_override = data.get('event_override', False)
    event_zone = data.get('event_zone', '')
    event_multiplier = float(data.get('event_multiplier', 1.0))

    if not start_date:
        return jsonify({"error": "Start date is required"}), 400
        
    req_start = pd.to_datetime(start_date)
    req_end = pd.to_datetime(end_date) if end_date else req_start
    
    # Generate ML-driven zone risk table using maximum historical data + ML projection
    try:
        prof = _ml_zone_risk_table(df, req_start, req_end, cats, req_area, event_override, event_zone, event_multiplier)
    except Exception as e:
        import traceback
        logging.error(f"ML Allocation Error: {e}\n{traceback.format_exc()}")
        return jsonify({"error": "Failed to generate ML allocation projection"}), 500
        
    is_forecast = True # All allocations are now ML forecasts!
    n_zones = len(prof)
    
    if n_zones == 0:
         return jsonify({"error": "No zones found"}), 400

    alloc = np.zeros(n_zones, dtype=int)
    if units >= n_zones:
        alloc += 1
        remaining = units - n_zones
    else:
        remaining = units

    weights = prof["risk"].values
    weights = weights / weights.sum() if weights.sum() > 0 else np.ones(n_zones)/n_zones
    
    extra = np.floor(weights * remaining).astype(int)
    alloc += extra
    
    leftover = remaining - extra.sum()
    order = np.argsort(weights)[::-1]
    for i in range(int(leftover)):
        alloc[order[i % n_zones]] += 1
        
    prof["units"] = alloc
    prof["priority"] = range(1, n_zones + 1)
    
    incident_load = prof["incidents"].sum()
    ideal_units = max(1, int(incident_load / 250))
    coverage = min(100, units / ideal_units * 100)
    
    # Ensure shift distribution matches the selected category, area, and 24-month recency
    max_db_date = df['date'].max()
    cutoff_date = max_db_date - pd.DateOffset(months=24)
    shift_df = df[df['date'] >= cutoff_date]
    if req_area and req_area != '':
        shift_df = shift_df[shift_df['area'] == req_area]
    if cats and len(cats) > 0 and cats[0] != '':
        shift_df = shift_df[shift_df['category'].isin(cats)]
        
    df2 = pd.DataFrame()
    df2["slot"] = pd.cut(shift_df["hour"], bins=[0, 6, 12, 18, 25], right=False, labels=["Night", "Morning", "Afternoon", "Evening"])
    shift_map = {"Morning": "Morning", "Afternoon": "Morning", "Evening": "Evening", "Night": "Night"}
    df2["shift"] = df2["slot"].map(shift_map)
    shift_share = df2["shift"].value_counts(normalize=True).to_dict()
    
    shifts = [
        {"name": "Morning", "units": int(round(units * shift_share.get("Morning", 0))), "share": shift_share.get("Morning", 0)},
        {"name": "Evening", "units": int(round(units * shift_share.get("Evening", 0))), "share": shift_share.get("Evening", 0)},
        {"name": "Night", "units": int(round(units * shift_share.get("Night", 0))), "share": shift_share.get("Night", 0)},
    ]
    
    # allocations list
    allocations = []
    for _, row in prof.iterrows():
        is_override = bool(event_override and row["area"] == event_zone)
        allocations.append({
            "area": row["area"],
            "risk_level": row["risk_level"],
            "units": int(row["units"]),
            "peak_hours": row["peak_hours"],
            "priority": int(row["priority"]),
            "risk": float(row["risk"]),
            "is_override": is_override
        })
        
    return jsonify({
        "kpis": {
            "units": units,
            "zones": n_zones,
            "coverage": coverage,
            "high_risk": int((prof['risk_level'] == 'HIGH').sum()),
            "is_forecast": is_forecast
        },
        "allocations": allocations,
        "shifts": shifts
    })

@app.route("/api/export_deployment_pdf", methods=['POST'])
def export_deployment_pdf():
    # We rebuild the allocation based on the passed parameters
    df = get_data()
    if df is None or df.empty:
        return jsonify({"error": "No data available"}), 500
        
    data = request.json or {}
    units = int(data.get('units', 40))
    start_date = data.get('start_date')
    end_date = data.get('end_date')
    cats = data.get('categories', [])
    req_area = data.get('area')
    
    event_override = data.get('event_override', False)
    event_zone = data.get('event_zone', '')
    event_multiplier = float(data.get('event_multiplier', 1.0))

    if not start_date:
        return jsonify({"error": "Start date is required"}), 400
        
    req_start = pd.to_datetime(start_date)
    req_end = pd.to_datetime(end_date) if end_date else req_start
    
    # Generate ML-driven zone risk table
    prof = _ml_zone_risk_table(df, req_start, req_end, cats, req_area, event_override, event_zone, event_multiplier)
    n_zones = len(prof)
    
    if n_zones == 0:
        return jsonify({"error": "No zones found"}), 400

    alloc = np.zeros(n_zones, dtype=int)
    if units >= n_zones:
        alloc += 1
        remaining = units - n_zones
    else:
        remaining = units

    weights = prof["risk"].values
    weights = weights / weights.sum() if weights.sum() > 0 else np.ones(n_zones)/n_zones
    
    extra = np.floor(weights * remaining).astype(int)
    alloc += extra
    
    leftover = remaining - extra.sum()
    order = np.argsort(weights)[::-1]
    for i in range(int(leftover)):
        alloc[order[i % n_zones]] += 1
        
    prof["units"] = alloc
    prof["priority"] = range(1, n_zones + 1)
    
    show = prof[["area", "risk_level", "units", "peak_hours", "priority"]].copy()
    show.columns = ["Zone", "Risk Level", "Recommended Units", "Peak Hours", "Priority"]
    
    try:
        from fpdf import FPDF
        
        class PDF(FPDF):
            def header(self):
                self.set_font('Arial', 'B', 15)
                self.cell(0, 10, 'CrimeIQ Resource Deployment Plan', border=0, ln=1, align='C')
                self.ln(5)
            
            def footer(self):
                self.set_y(-15)
                self.set_font('Arial', 'I', 8)
                self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')
                
        pdf = PDF()
        pdf.add_page()
        
        # Report Metadata
        pdf.set_font("Arial", 'B', 10)
        pdf.cell(0, 8, f"Target Area: {req_area if req_area and req_area != 'All' else 'All Areas'}", ln=1)
        pdf.cell(0, 8, f"Total Units Allocated: {units}", ln=1)
        pdf.cell(0, 8, f"Date Range: {req_start.strftime('%d-%m-%Y')} to {req_end.strftime('%d-%m-%Y')}", ln=1)
        pdf.ln(5)
        
        # Table Header
        cols = show.columns.tolist()
        col_widths = [65, 30, 40, 40, 15] # Total 190mm
        
        pdf.set_font("Arial", 'B', 10)
        for i, col in enumerate(cols):
            pdf.cell(col_widths[i], 10, str(col), border=1, align='C')
        pdf.ln()
        
        # Table Rows
        pdf.set_font("Arial", size=9)
        for _, row in show.iterrows():
            for i, item in enumerate(row):
                pdf.cell(col_widths[i], 10, str(item), border=1, align='C')
            pdf.ln()
            
        pdf_data = pdf.output(dest='S')
        if isinstance(pdf_data, str):
            pdf_data = pdf_data.encode('latin1')
        mem = io.BytesIO(pdf_data)
        mem.seek(0)
    except Exception as e:
        import logging
        logging.error(f"Failed to generate PDF: {e}")
        return jsonify({"error": "Failed to generate PDF"}), 500
    
    try:
        from database import db
        db.log_report("Deployment", "Resource Allocation", "Custom resource allocation deployment plan PDF export.")
    except Exception as e:
        import logging
        logging.error(f"Failed to log report: {e}")
    
    return send_file(
        mem,
        mimetype='application/pdf',
        as_attachment=True,
        download_name='crimeiq_deployment_plan.pdf'
    )

def _build_excel(scope_df, stats_df):
    lang = session.get("language", "English")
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
        
        # --- Apply Premium Styling ---
        workbook = xl.book
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        
        header_font = Font(bold=True, color="FFFFFF", size=12)
        header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid") # brand-900 color
        row_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        border = Border(bottom=Side(style='thin', color='E2E8F0'))
        
        for sheetname in workbook.sheetnames:
            ws = workbook[sheetname]
            
            # Format Headers
            for cell in ws[1]:
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal="left", vertical="center")
            
            # Format Data Rows
            for i, row in enumerate(ws.iter_rows(min_row=2)):
                fill = row_fill if i % 2 == 0 else PatternFill(fill_type=None)
                for cell in row:
                    cell.fill = fill
                    cell.border = border
                    cell.alignment = Alignment(vertical="center", wrap_text=True)
            
            # Auto-adjust column widths
            for col in ws.columns:
                max_length = 0
                col_letter = col[0].column_letter
                for cell in col:
                    try:
                        val = str(cell.value)
                        # Cap max length so long text wraps nicely instead of stretching forever
                        if len(val) > max_length:
                            max_length = min(len(val), 80)
                    except:
                        pass
                ws.column_dimensions[col_letter].width = max_length + 4
                
            # Freeze top row
            ws.freeze_panes = 'A2'
        
    buf.seek(0)
    return buf.getvalue()

def _build_pdf(report_type, s, summary_text, stats_df, dist_df=None):
    import os
    import inspect

    lang = session.get("language", "English")
    use_gujarati = (lang == "ગુજરાતી")

    font_name = "Helvetica"
    font_registered = False

    class PDF(FPDF):
        def footer(self):
            self.set_y(-15)
            self.set_font(font_name, "I" if not font_registered else "", 8)
            self.set_text_color(120, 120, 120)
            footer_text = (
                "CrimeIQ | ગુનાકીય પદ્ધતિ વિશ્લેષણ અને ઇન્ટેલિજન્સ | મશીન લર્નિંગ દ્વારા સંચાલિત"
                if use_gujarati else
                "CrimeIQ | Crime Pattern Analysis & Intelligence | Powered by Machine Learning"
            )
            self.cell(0, 6, footer_text, align="C")

    pdf = PDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    
    has_new_x = "new_x" in inspect.signature(pdf.cell).parameters
    nl_kwargs = {"new_x": "LMARGIN", "new_y": "NEXT"} if has_new_x else {"ln": 1}
    
    if use_gujarati:
        font_path = os.path.join("static", "fonts", "NotoSansGujarati-Regular.ttf")
        if os.path.exists(font_path):
            try:
                pdf.add_font("NotoSansGujarati", style="", fname=font_path)
                font_name = "NotoSansGujarati"
                font_registered = True
                if hasattr(pdf, 'set_text_shaping'):
                    pdf.set_text_shaping(True, script="gujr", language="guj")
            except Exception as e:
                import logging
                logging.error(f"Failed to load bundled Gujarati font: {e}")

    pdf.add_page()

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

    # native bar chart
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

    raw_pdf = pdf.output()
    if isinstance(raw_pdf, str):
        return raw_pdf.encode('latin-1')
    return bytes(raw_pdf)

def _summary_stats(df, scope_df, scope_label):
    total = len(scope_df)
    top_crime = (scope_df["crime_type"].value_counts().index[0] if total else "—")
    top_area = (scope_df["area"].value_counts().index[0] if total else "—")
    peak_hour = (int(scope_df["hour"].value_counts().index[0]) if total else 0)
    violent = (scope_df["category"] == "Violent").sum()
    violent_pct = (violent / total * 100) if total else 0
    
    risk_info = ""
    risk_info_gu = ""
    try:
        if total > 0:
            is_violent = scope_df["category"] == "Violent"
            prof = pd.DataFrame({
                "incidents": scope_df.groupby("area", observed=True).size(),
                "violent": is_violent.groupby(scope_df["area"], observed=True).sum()
            })
            prof["violent_share"] = prof["violent"] / prof["incidents"]
            prof["vol_norm"] = prof["incidents"] / prof["incidents"].max()
            prof["risk"] = 0.65 * prof["vol_norm"] + 0.35 * prof["violent_share"]
            prof = prof.sort_values("risk", ascending=False)
            top2 = prof.head(2).index.tolist()
            if len(top2) >= 2:
                risk_info = f" Hotspots Analysis: Zones {top2[0]} and {top2[1]} present the highest computed risk profile based on volume and severity."
                risk_info_gu = f" હોટસ્પોટ્સ એનાલિસિસ: {tr_data(top2[0])} અને {tr_data(top2[1])} ઝોન સૌથી વધુ જોખમી છે."
    except Exception as e:
        pass

    return {
        "total": total, "top_crime": top_crime, "top_area": top_area,
        "peak_hour": peak_hour, "violent": int(violent), "violent_pct": round(violent_pct, 1),
        "scope": scope_label,
        "risk_info": risk_info,
        "risk_info_gu": risk_info_gu
    }

def _exec_summary(s, period_label):
    lang = session.get("language", "English")
    if lang == "ગુજરાતી":
        period_gu = "સાપ્તાહિક" if period_label == "Weekly" else ("માસિક" if period_label == "Monthly" else "વિસ્તાર-વિશિષ્ટ")
        return (
            f"{period_gu} અહેવાલ સમયગાળા દરમિયાન, મોનિટર કરેલ વિસ્તાર ({tr_data(s['scope'])}) માં "
            f"કુલ {s['total']:,} ગુનાહિત ઘટનાઓ નોંધાઈ હતી. સૌથી વધુ વારંવાર નોંધાયેલો ગુનો "
            f"{tr_data(s['top_crime'])} હતો, જ્યારે {tr_data(s['top_area'])} એ કોઈપણ ઝોન કરતાં સૌથી વધુ ઘટનાઓ નોંધાવી છે. "
            f"ગુનાખોરીની પ્રવૃત્તિ મુખ્યત્વે {s['peak_hour']:02d}:00 આસપાસ પીક પર હતી, જે સ્થાપિત સમય રેખા સાથે સુસંગત છે. "
            f"કુલ ઘટનાઓમાંથી હિંસક ગુનાઓ {s['violent']:,} ({s['violent_pct']:.1f}%) હતા, આ ગુનાહિત વિગતો પેટ્રોલિંગ યુનિટ્સની "
            f"તૈનાતીની અગ્રતા નક્કી કરવામાં મદદ કરશે.{s.get('risk_info_gu', '')} ઉચ્ચ ગીચતા ધરાવતા વિસ્તારોમાં સતત દેખરેખ રાખવાની ભલામણ કરવામાં આવે છે."
        )
    return (
        f"During the {period_label.lower()} reporting period, a total of "
        f"{s['total']:,} criminal incidents were recorded across the monitored "
        f"jurisdiction ({s['scope']}). The most frequently reported offence was "
        f"{s['top_crime']}, while {s['top_area']} registered the highest incident "
        f"volume of any zone. Activity peaked around {s['peak_hour']:02d}:00, "
        f"consistent with established temporal patterns. Violent offences accounted "
        f"for {s['violent']:,} incidents ({s['violent_pct']:.1f}% of the total), a "
        f"figure that should inform tactical patrol prioritisation for the next "
        f"cycle.{s.get('risk_info', '')} Continued monitoring of high-density zones is recommended."
    )

@app.route("/api/generate_report_preview")
def api_generate_report_preview():
    df = get_data()
    if df is None or df.empty:
        return jsonify({"error": "No data available"}), 500
        
    rtype = request.args.get('type', 'Weekly')
    zone = request.args.get('zone', 'All')
    
    latest = df["date"].max()
    if rtype == "Weekly":
        scope_df = df[df["date"] >= latest - pd.Timedelta(days=7)]
        period_label = "Weekly"
        scope_label = "All zones (last 7 days)"
    elif rtype == "Monthly":
        scope_df = df[(df["date"].dt.month == latest.month) & (df["date"].dt.year == latest.year)]
        period_label = "Monthly"
        scope_label = f"All zones ({latest.strftime('%B %Y')})"
    else:
        scope_df = df[df["area"] == zone]
        period_label = "Zone-specific"
        scope_label = f"{zone} (full history)"
        
    if scope_df.empty:
        return jsonify({"error": tr("No data in the selected scope.")}), 404
        
    s = _summary_stats(df, scope_df, scope_label)
    summary_text = _exec_summary(s, period_label)
    
    return jsonify({
        "summary": summary_text,
        "stats": s
    })

@app.route("/api/export_csv")
def api_export_csv():
    df = get_data()
    if df is None or df.empty:
        return jsonify({"error": "No data available"}), 500
        
    rtype = request.args.get('type', 'Weekly')
    zone = request.args.get('zone', 'All')
    
    latest = df["date"].max()
    if rtype == "Weekly":
        scope_df = df[df["date"] >= latest - pd.Timedelta(days=7)]
        scope_label = "All zones (last 7 days)"
    elif rtype == "Monthly":
        scope_df = df[(df["date"].dt.month == latest.month) & (df["date"].dt.year == latest.year)]
        scope_label = f"All zones ({latest.strftime('%B %Y')})"
    else:
        scope_df = df[df["area"] == zone]
        scope_label = f"{zone} (full history)"
        
    if scope_df.empty:
        return jsonify({"error": "No data in the selected scope."}), 404
        
    csv_data = scope_df.to_csv(index=False)
    mem = io.BytesIO()
    mem.write(csv_data.encode('utf-8-sig'))
    mem.seek(0)
    
    try:
        from database import db
        db.log_report(rtype, scope_label, "CSV data export containing active intelligence dataset.")
    except Exception as e:
        logging.error(f"Failed to log report: {e}")
    
    return send_file(
        mem,
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'crimeiq_{rtype.lower()}_data.csv'
    )

@app.route("/api/export_excel")
def api_export_excel():
    df = get_data()
    if df is None or df.empty:
        return jsonify({"error": "No data available"}), 500
        
    rtype = request.args.get('type', 'Weekly')
    zone = request.args.get('zone', 'All')
    
    latest = df["date"].max()
    if rtype == "Weekly":
        scope_df = df[df["date"] >= latest - pd.Timedelta(days=7)]
        scope_label = "All zones (last 7 days)"
    elif rtype == "Monthly":
        scope_df = df[(df["date"].dt.month == latest.month) & (df["date"].dt.year == latest.year)]
        scope_label = f"All zones ({latest.strftime('%B %Y')})"
    else:
        scope_df = df[df["area"] == zone]
        scope_label = f"{zone} (full history)"
        
    if scope_df.empty:
        return jsonify({"error": "No data in the selected scope."}), 404
        
    s = _summary_stats(df, scope_df, scope_label)
    
    lang = session.get("language", "English")
    if lang == "ગુજરાતી":
        stats_df = pd.DataFrame({
            "મેટ્રિક": ["કુલ ઘટનાઓ", "સૌથી સામાન્ય ગુનો", "સૌથી વધુ પ્રમાણ ધરાવતો વિસ્તાર", "પીક સમય (કલાક)", "હિંસક ઘટનાઓ", "હિંસક ગુનાઓનો હિસ્સો"],
            "મૂલ્ય": [f"{s['total']:,}", tr_data(s["top_crime"]), tr_data(s["top_area"]),
                      f"{s['peak_hour']:02d}:00", f"{s['violent']:,}",
                      f"{s['violent_pct']:.1f}%"],
        })
    else:
        stats_df = pd.DataFrame({
            "Metric": ["Total Incidents", "Most Common Crime", "Highest-Volume Area", "Peak Hour", "Violent Incidents", "Violent Share"],
            "Value": [f"{s['total']:,}", s["top_crime"], s["top_area"],
                      f"{s['peak_hour']:02d}:00", f"{s['violent']:,}",
                      f"{s['violent_pct']:.1f}%"],
        })

    if s.get("risk_info"):
        if lang == "ગુજરાતી":
            stats_df.loc[len(stats_df)] = ["જોખમ નિષ્કર્ષ", s["risk_info_gu"]]
        else:
            stats_df.loc[len(stats_df)] = ["Risk Insights", s["risk_info"]]

    xlsx = _build_excel(scope_df, stats_df)
    mem = io.BytesIO(xlsx)
    
    try:
        from database import db
        db.log_report(rtype, scope_label, "Excel summary report containing aggregated metrics and breakdowns.")
    except Exception as e:
        logging.error(f"Failed to log report: {e}")
    
    return send_file(
        mem,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"crimeiq_{rtype.lower()}_data.xlsx"
    )

@app.route("/api/export_pdf")
def api_export_pdf():
    df = get_data()
    if df is None or df.empty:
        return jsonify({"error": "No data available"}), 500
        
    rtype = request.args.get('type', 'Weekly')
    zone = request.args.get('zone', 'All')
    
    latest = df["date"].max()
    if rtype == "Weekly":
        scope_df = df[df["date"] >= latest - pd.Timedelta(days=7)]
        period_label = "Weekly"
        scope_label = "All zones (last 7 days)"
    elif rtype == "Monthly":
        scope_df = df[(df["date"].dt.month == latest.month) & (df["date"].dt.year == latest.year)]
        period_label = "Monthly"
        scope_label = f"All zones ({latest.strftime('%B %Y')})"
    else:
        scope_df = df[df["area"] == zone]
        period_label = "Zone-specific"
        scope_label = f"{zone} (full history)"
        
    if scope_df.empty:
        return jsonify({"error": "No data in the selected scope."}), 404
        
    s = _summary_stats(df, scope_df, scope_label)
    summary_text = _exec_summary(s, period_label)
    
    lang = session.get("language", "English")
    if lang == "ગુજરાતી":
        stats_df = pd.DataFrame({
            "મેટ્રિક": ["કુલ ઘટનાઓ", "સૌથી સામાન્ય ગુનો", "સૌથી વધુ પ્રમાણ ધરાવતો વિસ્તાર", "પીક સમય (કલાક)", "હિંસક ઘટનાઓ", "હિંસક ગુનાઓનો હિસ્સો"],
            "મૂલ્ય": [f"{s['total']:,}", tr_data(s["top_crime"]), tr_data(s["top_area"]),
                      f"{s['peak_hour']:02d}:00", f"{s['violent']:,}",
                      f"{s['violent_pct']:.1f}%"],
        })
    else:
        stats_df = pd.DataFrame({
            "Metric": ["Total Incidents", "Most Common Crime", "Highest-Volume Area", "Peak Hour", "Violent Incidents", "Violent Share"],
            "Value": [f"{s['total']:,}", s["top_crime"], s["top_area"],
                      f"{s['peak_hour']:02d}:00", f"{s['violent']:,}",
                      f"{s['violent_pct']:.1f}%"],
        })

    dist_df = scope_df["crime_type"].value_counts().reset_index()
    dist_df.columns = ["crime_type", "count"]

    pdf_bytes = _build_pdf(rtype, s, summary_text, stats_df, dist_df)
    mem = io.BytesIO(pdf_bytes)
    
    try:
        from database import db
        db.log_report(rtype, scope_label, summary_text)
    except Exception as e:
        logging.error(f"Failed to log report: {e}")
    
    return send_file(
        mem,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"crimeiq_{rtype.lower().replace('-', '_')}_report.pdf"
    )

if __name__ == "__main__":
    app.run(debug=True, port=5001)
