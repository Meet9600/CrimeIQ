# CrimeIQ

CrimeIQ is a comprehensive crime analytics and intelligence dashboard built with Flask and PostgreSQL. It takes crime incident data and turns it into actionable insights through geographic hotspot mapping, machine learning risk predictions, resource allocation recommendations, and anomaly detection.

## Features

* **Command Center**: Real-time KPI tracking, activity heatmaps, and a quick overview of recent incidents via a modern web dashboard.
* **Interactive Analytics**: Detailed data visualization for crime trends, type distribution, and seasonal patterns.
* **Hotspot Mapping**: Dynamic mapping of crime density and clusters using Folium and DBSCAN, rendered interactively within the browser.
* **Predictive ML Models**: Uses Random Forest and XGBoost to predict crime severity and type probabilities based on historical patterns, running via background services.
* **Resource Allocation**: Automatically recommends patrol deployments across different areas based on composite risk scores.
* **Anomaly Detection**: Flags unusual spikes in criminal activity using Isolation Forest algorithms.
* **Automated Reports**: Generates and exports detailed statistical reports in both PDF and Excel formats.

## Setup Instructions

First, clone the repository and navigate into the project directory:

```bash
git clone https://github.com/Meet9600/CrimeIQ.git
cd CrimeIQ
```

Set up a virtual environment and install the dependencies:

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Ensure your PostgreSQL database is running, or set your database URL environment variable:

```bash
export POSTGRES_URL="postgresql+psycopg2://user:password@localhost:5432/crimeiq"
```

Run the application:

```bash
./run_app.sh
```

Alternatively, you can run the Flask server directly:

```bash
flask run --host=0.0.0.0 --port=5000
```

The app will become available in your browser at `http://localhost:5000`. By default, it runs in demo mode using a synthetic dataset so you can explore all features immediately.

## Using Custom Data

You can analyze your own datasets by uploading a CSV file through the Command Center page. The app will automatically map your columns as long as there is a date and crime type column. The data will be ingested into the PostgreSQL database for robust, high-performance analytics.

## Technologies Used

* **Backend**: Flask
* **Database**: PostgreSQL (via SQLAlchemy)
* **Frontend**: HTML5, CSS3, JavaScript, Folium
* **Data Processing**: Pandas, NumPy
* **Visualization**: Plotly
* **Machine Learning**: Scikit-learn, XGBoost
* **Export Utilities**: FPDF2, OpenPyXL
