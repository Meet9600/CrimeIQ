# CrimeIQ — Crime Pattern Analysis & Intelligence Dashboard

A crime-analytics dashboard built with Python and Streamlit. It ingests crime
data (synthetic sample data, or your own CSV), then provides interactive
analytics, geographic hotspot mapping, machine-learning risk prediction,
resource allocation, anomaly detection, and exportable reports.

The sample dataset models crime across major cities and districts with realistic spatial and temporal patterns. The data is fully synthetic and is provided only for demonstration.

---

## Quick start (local)

```bash
cd app
python -m venv .venv && source .venv/bin/activate     # optional
pip install -r requirements.txt
streamlit run main.py
```

Open http://localhost:8501. Demo mode is on by default, so the app generates a
realistic two-year synthetic dataset instantly — no database setup required.

---

## Deployment

The app is deploy-ready and runs on a file-based SQLite database by default, so
it works on any host with no external services.

### Streamlit Community Cloud (free, recommended)

1. Push this project to a GitHub repository.
2. Go to https://share.streamlit.io and create a new app.
3. Set the main file path to `app/main.py`.
4. Streamlit installs `app/requirements.txt` automatically and starts the app.

### Other platforms (Render, Railway, a VM, Docker, etc.)

Run the same start command behind the platform's process manager:

```bash
streamlit run app/main.py --server.port $PORT --server.address 0.0.0.0
```

`.streamlit/config.toml` already sets a dark theme and sensible server defaults.

### Database

By default the app uses **SQLite** (a local `crimeiq.db` file, with an automatic
fall back to a temp directory and finally an in-memory database if the
filesystem is read-only). This is the recommended setup for deployment — it
needs no server and persists report/prediction/anomaly logs between runs on a
persistent disk.

To use **MySQL** instead, set an environment variable (or a Streamlit secret)
and the app switches automatically, falling back to SQLite if it can't connect:

```bash
export MYSQL_URL="mysql+mysqlconnector://user:password@host:3306/crimeiq"
```

The sidebar shows which backend is active. Tables used: `crimes`, `hotspots`,
`anomalies`, `predictions`, `reports`.

---

## Pages

1. **Command Center** — live clock, KPI cards, automatic anomaly banner, an
   activity heatmap preview, a recent-incidents table, and a CSV uploader.
2. **Crime Analytics** — date / type / area filters driving a weekly trend, type
   distribution, hour-by-day heatmap, monthly volume, year-over-year lines, and
   the top areas. All charts are interactive (Plotly).
3. **Hotspot Map** — a Folium map with toggleable heatmap, DBSCAN cluster
   markers, and individual colour-coded incident points, plus an hour slider and
   a top-5 hotspot sidebar.
4. **Predictive Analysis** — trains Random Forest and XGBoost, keeps the stronger
   model, and produces a risk gauge (0–100), severity level, top-3 likely crime
   types, confidence, feature importance, and performance metrics.
5. **Resource Allocation** — distributes patrol units across areas by composite
   risk, with a deployment table, shift breakdown, coverage estimate, priority
   chart, and CSV download.
6. **Anomaly Detection** — an Isolation Forest scanner with a sensitivity slider,
   a time-series with flagged days, alert cards, and a historical log.
7. **Reports** — Weekly / Monthly / Area-specific reports with a dynamic
   summary, statistics, PDF export (FPDF2), and Excel export (openpyxl), plus a
   report-history log.

---

## Using your own data

On the Command Center, expand "Load a custom dataset (CSV)" and upload a file.
The loader auto-detects common column names, so it works with NCRB-style or
other crime exports. At minimum it needs a date column and a crime-type column;
missing coordinates are synthesised around the dataset centroid so the map still
renders. Toggle "Use uploaded dataset" in the sidebar to switch off demo mode.

---

## Project structure

```
app/
  main.py                 entry point and sidebar navigation
  views/                  one module per page (home, analytics, map, ...)
  models/train.py         ML training, prediction, clustering, anomalies
  models/saved/           persisted joblib models (created at runtime)
  database/db.py          SQLAlchemy layer (SQLite default, MySQL optional)
  utils/data_loader.py    synthetic data generator and CSV ingestion
  utils/helpers.py        styling, theming, KPI helpers, components
  assets/style.css        supplementary stylesheet
  .streamlit/config.toml  theme and server configuration
  requirements.txt
```

Note: the page modules live in `views/`, not `pages/`. Streamlit reserves the
folder name `pages/` for its built-in multi-page navigation, which would
conflict with the custom sidebar menu used here.

---

## Implementation notes

- Classification uses Random Forest vs XGBoost, with the champion chosen by
  weighted F1. Predicting one of twelve crime heads from context is intentionally
  hard; the value is in the ranked top-3 probabilities and the risk
  concentration rather than raw single-label accuracy.
- The risk score measures violent-crime concentration for a given context, not
  raw volume, so a quieter area can still flag high when serious crime is
  concentrated there. Volume is reflected separately in the KPIs and hotspots.
- Clustering uses DBSCAN (haversine metric) as the primary method with KMeans as
  a comparison baseline.
- Anomaly detection uses an Isolation Forest on daily per-area counts plus
  day-of-week and a per-area z-score.
- Data loading is cached with `st.cache_data`; models with `st.cache_resource`
  and persisted to `models/saved/`. Folium is imported lazily on the Map page.

---

## Tech stack

streamlit, streamlit-option-menu, pandas, numpy, scikit-learn, xgboost, folium,
streamlit-folium, plotly, sqlalchemy, mysql-connector-python, fpdf2, openpyxl,
joblib.
