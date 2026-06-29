# CrimeIQ

CrimeIQ is a comprehensive crime analytics and intelligence dashboard built with Python and Streamlit. It takes crime incident data and turns it into actionable insights through geographic hotspot mapping, machine learning risk predictions, resource allocation recommendations, and anomaly detection.

## Features

* **Command Center**: Real-time KPI tracking, activity heatmaps, and a quick overview of recent incidents.
* **Interactive Analytics**: Detailed data visualization for crime trends, type distribution, and seasonal patterns using Plotly.
* **Hotspot Mapping**: Dynamic mapping of crime density and clusters using Folium and DBSCAN.
* **Predictive ML Models**: Uses Random Forest and XGBoost to predict crime severity and type probabilities based on historical patterns.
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

Run the application:

```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`. By default, it runs in demo mode using a synthetic dataset so you can explore all features immediately without needing to configure a database.

## Using Custom Data

You can analyze your own datasets by uploading a CSV file through the Command Center page. The app will automatically map your columns as long as there is a date and crime type column. Simply upload the file and toggle off demo mode in the sidebar to start analyzing your own data.

## Technologies Used

* **Frontend**: Streamlit, Folium
* **Data Processing**: Pandas, NumPy
* **Visualization**: Plotly
* **Machine Learning**: Scikit-learn, XGBoost
* **Database & Export**: SQLAlchemy, SQLite, FPDF2, OpenPyXL
