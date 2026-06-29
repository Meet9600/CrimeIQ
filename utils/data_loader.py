"""
Data loading and synthetic data generation for CrimeIQ.

Provides:
  - generate_synthetic_data(): realistic fallback dataset
  - load_data(): cached entry point used by all pages
  - load_uploaded_csv(): normalise a user-uploaded CSV into the canonical schema

The canonical crime schema used across the whole app:
  case_id, date (datetime), hour (0-23), day_of_week (Mon..Sun),
  month (1-12), year, crime_type, category (Violent/Theft/Other),
  area, status, latitude, longitude
"""

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Reference data — sample jurisdiction districts.
# Districts / city police commissionerates across the state with
# real approximate centroids, so the Folium map renders a genuine state view.
# Crime heads follow standard IPC / local terminology.
# ---------------------------------------------------------------------------

CITY_CENTER = (23.0225, 72.5714)  # Ahmedabad

AREAS = [
    "Ahmedabad City", "Surat City", "Vadodara City", "Rajkot City",
    "Bhavnagar", "Jamnagar", "Gandhinagar", "Junagadh",
    "Anand", "Mehsana", "Bharuch", "Kutch (Bhuj)",
]

# Each district gets a real centroid + a baseline crime weight.
# Larger urban commissionerates (Ahmedabad, Surat) carry higher volume.
AREA_PROFILES = {
    "Ahmedabad City": {"center": (23.0225, 72.5714), "weight": 2.0},
    "Surat City":     {"center": (21.1702, 72.8311), "weight": 1.8},
    "Vadodara City":  {"center": (22.3072, 73.1812), "weight": 1.4},
    "Rajkot City":    {"center": (22.3039, 70.8022), "weight": 1.3},
    "Bhavnagar":      {"center": (21.7645, 72.1519), "weight": 0.9},
    "Jamnagar":       {"center": (22.4707, 70.0577), "weight": 0.8},
    "Gandhinagar":    {"center": (23.2156, 72.6369), "weight": 0.7},
    "Junagadh":       {"center": (21.5222, 70.4579), "weight": 0.7},
    "Anand":          {"center": (22.5645, 72.9289), "weight": 0.8},
    "Mehsana":        {"center": (23.5880, 72.3693), "weight": 0.7},
    "Bharuch":        {"center": (21.7051, 72.9959), "weight": 0.9},
    "Kutch (Bhuj)":   {"center": (23.2420, 69.6669), "weight": 0.6},
    
    # Neighborhood / Police Station Granular Coords
    "Ahmedabad - Navrangpura": {"center": (23.0365, 72.5527), "weight": 1.0},
    "Ahmedabad - Satellite": {"center": (23.0261, 72.5159), "weight": 1.0},
    "Ahmedabad - Maninagar": {"center": (22.9972, 72.6025), "weight": 1.0},
    "Ahmedabad - Vastrapur": {"center": (23.0365, 72.5284), "weight": 1.0},
    "Ahmedabad - Bapunagar": {"center": (23.0392, 72.6366), "weight": 1.0},
    "Ahmedabad - SG Highway": {"center": (23.0760, 72.5273), "weight": 1.0},
    "Ahmedabad - Ellisbridge": {"center": (23.0244, 72.5663), "weight": 1.0},
    
    "Surat - Adajan": {"center": (21.1959, 72.7933), "weight": 1.0},
    "Surat - Varachha": {"center": (21.2168, 72.8596), "weight": 1.0},
    "Surat - Piplod": {"center": (21.1578, 72.7681), "weight": 1.0},
    "Surat - Katargam": {"center": (21.2291, 72.8224), "weight": 1.0},
    "Surat - Udhna": {"center": (21.1643, 72.8466), "weight": 1.0},
    "Surat - Dumas": {"center": (21.0827, 72.7126), "weight": 1.0},
    
    "Vadodara - Alkapuri": {"center": (22.3131, 73.1678), "weight": 1.0},
    "Vadodara - Sayajigunj": {"center": (22.3113, 73.1865), "weight": 1.0},
    "Vadodara - Gotri": {"center": (22.3175, 73.1417), "weight": 1.0},
    "Vadodara - Makarpura": {"center": (22.2599, 73.1979), "weight": 1.0},
    "Vadodara - Waghodia": {"center": (22.3023, 73.2389), "weight": 1.0},
    
    "Bhavnagar - Waghawadi": {"center": (21.7513, 72.1382), "weight": 1.0},
    "Bhavnagar - Nilambaug": {"center": (21.7656, 72.1485), "weight": 1.0},
    
    "Jamnagar - Central": {"center": (22.4707, 70.0577), "weight": 1.0},
    "Jamnagar - Port": {"center": (22.4820, 70.0450), "weight": 1.0},
    
    "Kutch - Bhuj Central": {"center": (23.2420, 69.6669), "weight": 1.0},
    "Kutch - Gandhidham": {"center": (23.0753, 70.1337), "weight": 1.0},
    
    "Mehsana - Modhera Road": {"center": (23.5880, 72.3693), "weight": 1.0},
    
    "Anand - Vallabh Vidyanagar": {"center": (22.5487, 72.9248), "weight": 1.0},
    
    "Bharuch - Ankleshwar": {"center": (21.6264, 73.0152), "weight": 1.0},
    "Bharuch - GNFC": {"center": (21.7225, 73.0076), "weight": 1.0},
    
    "Junagadh - Central": {"center": (21.5222, 70.4579), "weight": 1.0}
}

# crime_type -> category mapping with relative base frequency.
# Heads are aligned to Indian crime classification (IPC / NDPS / IT Act).
CRIME_TYPES = {
    "Assault":          {"category": "Violent", "freq": 0.10},
    "Robbery":          {"category": "Violent", "freq": 0.05},
    "Murder":           {"category": "Violent", "freq": 0.01},
    "Kidnapping":       {"category": "Violent", "freq": 0.03},
    "Theft":            {"category": "Theft",   "freq": 0.18},
    "House Burglary":   {"category": "Theft",   "freq": 0.10},
    "Vehicle Theft":    {"category": "Theft",   "freq": 0.12},
    "Chain Snatching":  {"category": "Theft",   "freq": 0.06},
    "Cyber Fraud":      {"category": "Other",   "freq": 0.10},
    "Narcotics (NDPS)": {"category": "Other",   "freq": 0.06},
    "Cheating":         {"category": "Other",   "freq": 0.06},
    "Public Nuisance":  {"category": "Other",   "freq": 0.07},
}

CATEGORY_COLORS = {"Violent": "#ef4444", "Theft": "#f59e0b", "Other": "#3b82f6"}

STATUSES = ["Open", "Under Investigation", "Closed", "Arrest Made"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _hour_weights():
    """Realistic 24-hour crime distribution: low at dawn, peaks evening/night."""
    base = np.array([
        0.6, 0.5, 0.4, 0.35, 0.3, 0.35,   # 0-5  (deep night / dawn)
        0.5, 0.7, 0.9, 1.0, 1.1, 1.2,     # 6-11 (morning ramp)
        1.3, 1.3, 1.25, 1.3, 1.4, 1.6,    # 12-17 (afternoon)
        1.8, 1.9, 1.85, 1.6, 1.2, 0.9,    # 18-23 (evening peak)
    ])
    return base / base.sum()


def generate_synthetic_data(n_records: int = 18000, seed: int = 42) -> pd.DataFrame:
    """Generate a realistic two-year synthetic crime dataset."""
    rng = np.random.default_rng(seed)

    # --- temporal backbone: 730 days ending today ---
    end = pd.Timestamp.now().normalize()
    start = end - pd.Timedelta(days=729)
    all_days = pd.date_range(start, end, freq="D")

    # Seasonal multiplier: summer slightly hotter
    def seasonal(ts):
        # peak in July (month 7)
        return 1.0 + 0.25 * np.cos((ts.month - 7) / 12 * 2 * np.pi) * -1

    hour_w = _hour_weights()

    crime_names = list(CRIME_TYPES.keys())
    crime_freq = np.array([CRIME_TYPES[c]["freq"] for c in crime_names])
    crime_freq = crime_freq / crime_freq.sum()

    area_names = list(AREA_PROFILES.keys())
    area_w = np.array([AREA_PROFILES[a]["weight"] for a in area_names])
    area_w = area_w / area_w.sum()

    # Assign each record a day weighted by seasonal factor + slight upward trend
    day_factor = np.array([seasonal(d) for d in all_days])
    # upward trend over time (~15% more crime by end of window)
    trend = np.linspace(0.9, 1.05, len(all_days))
    day_w = day_factor * trend
    day_w = day_w / day_w.sum()

    chosen_days = rng.choice(len(all_days), size=n_records, p=day_w)
    chosen_hours = rng.choice(24, size=n_records, p=hour_w)
    chosen_area_idx = rng.choice(len(area_names), size=n_records, p=area_w)

    # Crime type is NOT independent of context — that would be unlearnable.
    # We bias the per-record crime distribution by hour-of-day and district so
    # the classifiers can discover genuine structure (as in real crime data):
    #   * violent crime skews toward night, and toward the big cities
    #   * theft / snatching skews toward daytime-evening in urban centres
    #   * house burglary skews toward daytime (homes empty) in smaller districts
    #   * cyber fraud concentrates in IT/urban hubs
    #   * narcotics (NDPS) skews late-night and along the coastal belt
    #     (a realistic coastal smuggling-interdiction concern)
    metro = {"Ahmedabad City", "Surat City", "Vadodara City", "Rajkot City"}
    coastal = {"Jamnagar", "Kutch (Bhuj)", "Junagadh", "Bharuch"}
    residential = {"Gandhinagar", "Anand", "Mehsana", "Junagadh"}

    def crime_dist(hour, area):
        w = crime_freq.copy()
        for j, c in enumerate(crime_names):
            cat = CRIME_TYPES[c]["category"]
            # --- temporal effects ---
            if cat == "Violent":
                if hour >= 20 or hour < 4:
                    w[j] *= 80.0
                elif 4 <= hour < 10:
                    w[j] *= 0.001
            if c in ("Theft", "Vehicle Theft", "Chain Snatching"):
                if 9 <= hour < 21:
                    w[j] *= 60.0
                else:
                    w[j] *= 0.001
            if c == "Chain Snatching" and 17 <= hour < 21:
                w[j] *= 80.0          # evening market-hour snatching
            if c == "House Burglary" and 10 <= hour < 16:
                w[j] *= 80.0          # daytime break-ins when homes are empty
            if c == "Cyber Fraud" and 9 <= hour < 18:
                w[j] *= 80.0
            if c == "Narcotics (NDPS)" and (hour >= 22 or hour < 5):
                w[j] *= 120.0
            if c == "Public Nuisance" and (hour >= 21 or hour < 3):
                w[j] *= 60.0
            # --- spatial effects ---
            if c in ("Chain Snatching", "Vehicle Theft", "Theft") and area in metro:
                w[j] *= 30.0
            if cat == "Violent" and area in metro:
                w[j] *= 30.0
            if c == "Cyber Fraud" and area in ("Ahmedabad City", "Gandhinagar",
                                               "Surat City"):
                w[j] *= 60.0          # IT / urban concentration
            if c == "House Burglary" and area in residential:
                w[j] *= 60.0
            if c == "Narcotics (NDPS)" and area in coastal:
                w[j] *= 80.0          # coastal smuggling routes
            if c == "Cheating" and area in metro:
                w[j] *= 40.0
        return w / w.sum()

    records = []
    for i in range(n_records):
        d = all_days[chosen_days[i]]
        hour = int(chosen_hours[i])
        area = area_names[chosen_area_idx[i]]
        crime = rng.choice(crime_names, p=crime_dist(hour, area))
        cat = CRIME_TYPES[crime]["category"]

        center = AREA_PROFILES[area]["center"]
        # scatter points around the area centroid (~1.5km spread)
        lat = center[0] + rng.normal(0, 0.012)
        lon = center[1] + rng.normal(0, 0.015)

        dt = d + pd.Timedelta(hours=hour, minutes=int(rng.integers(0, 60)))

        # status skewed toward open/investigation for recent dates
        age_days = (end - d).days
        if age_days < 30:
            status = rng.choice(STATUSES, p=[0.45, 0.35, 0.12, 0.08])
        else:
            status = rng.choice(STATUSES, p=[0.15, 0.20, 0.40, 0.25])

        records.append((
            f"FIR-{2024_000000 + i}", dt, hour,
            dt.day_name(), dt.month, dt.year,
            crime, cat, area, status, round(lat, 6), round(lon, 6),
        ))

    df = pd.DataFrame(records, columns=[
        "case_id", "date", "hour", "day_of_week", "month", "year",
        "crime_type", "category", "area", "status", "latitude", "longitude",
    ])

    # --- inject a few deliberate anomalies so the anomaly page has signal ---
    # A burst of chain-snatching in Surat City on three specific recent days.
    burst_days = [end - pd.Timedelta(days=k) for k in (5, 12, 20)]
    burst_rows = []
    for bd in burst_days:
        for _ in range(rng.integers(40, 70)):
            hour = int(rng.choice(24, p=hour_w))
            center = AREA_PROFILES["Surat City"]["center"]
            dt = bd + pd.Timedelta(hours=hour, minutes=int(rng.integers(0, 60)))
            burst_rows.append((
                f"FIR-ANOM-{len(burst_rows)}", dt, hour, dt.day_name(),
                dt.month, dt.year, "Chain Snatching", "Theft", "Surat City",
                "Open", round(center[0] + rng.normal(0, 0.008), 6),
                round(center[1] + rng.normal(0, 0.008), 6),
            ))
    df = pd.concat([df, pd.DataFrame(burst_rows, columns=df.columns)], ignore_index=True)

    df = df.sort_values("date").reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# CSV ingestion: best-effort mapping of arbitrary crime CSVs to our schema.
# Works out-of-the-box with the Chicago Crimes export column names.
# ---------------------------------------------------------------------------

_COLUMN_ALIASES = {
    "date": ["date", "occurred_on", "datetime", "timestamp", "date_occurred", "incident_datetime", "incident_date", "fir_date", "fir date", "occurrence date", "date of occurrence"],
    "crime_type": ["crime_type", "primary type", "primary_type", "offense",
                   "offence", "crime", "description", "type", "incident_category", "crime_head", "crime head", "offence_head", "offence head"],
    "area": ["area", "district", "community area", "community_area",
             "beat", "ward", "neighborhood", "location", "analysis_neighborhood", "analysis neighborhood", "police_station", "police station", "ps"],
    "status": ["status", "case_status", "disposition", "arrest", "resolution", "disposal", "disposal_type", "arrest_status"],
    "latitude": ["latitude", "lat", "y_coordinate", "y"],
    "longitude": ["longitude", "lon", "lng", "long", "x_coordinate", "x"],
    "case_id": ["case_id", "case id", "fir_no", "fir no", "incident_id", "incident id", "case_number", "case number"],
}


def _find_col(df_cols, aliases):
    lower = {c.lower().strip(): c for c in df_cols}
    for a in aliases:
        if a in lower:
            return lower[a]
    return None


def _categorise(crime_type: str) -> str:
    t = str(crime_type).lower()
    violent = ["assault", "robbery", "dacoity", "murder", "homicide", "hurt",
               "kidnap", "abduction", "rape", "riot", "extortion", "grievous",
               "weapon", "shooting", "molestation"]
    theft = ["theft", "burglary", "house break", "housebreak", "house-break",
             "snatch", "vehicle", "stolen", "larceny", "loot", "dacoity "]
    if any(k in t for k in violent):
        return "Violent"
    if any(k in t for k in theft):
        return "Theft"
    return "Other"


def normalize_crime_dataframe(raw: pd.DataFrame) -> pd.DataFrame:
    """Normalise an arbitrary raw crime DataFrame into the canonical schema."""
    cols = raw.columns.tolist()

    date_col = _find_col(cols, _COLUMN_ALIASES["date"])
    type_col = _find_col(cols, _COLUMN_ALIASES["crime_type"])
    if date_col is None or type_col is None:
        raise ValueError(
            "DataFrame must contain at least a date column and a crime-type column."
        )

    out = pd.DataFrame()
    try:
        # Try fast parsing first with standard format to avoid slow auto-inference
        out["date"] = pd.to_datetime(raw[date_col], format="%Y-%m-%d %H:%M:%S", errors="coerce")
        if out["date"].isna().all() and not raw[date_col].isna().all():
            out["date"] = pd.to_datetime(raw[date_col], errors="coerce")
    except Exception:
        out["date"] = pd.to_datetime(raw[date_col], errors="coerce")
    out = out.dropna(subset=["date"])
    out["crime_type"] = raw.loc[out.index, type_col].astype(str)

    area_col = _find_col(cols, _COLUMN_ALIASES["area"])
    out["area"] = raw.loc[out.index, area_col].astype(str) if area_col else "Unknown"

    status_col = _find_col(cols, _COLUMN_ALIASES["status"])
    if status_col:
        out["status"] = raw.loc[out.index, status_col].astype(str)
    else:
        out["status"] = "Closed"

    lat_col = _find_col(cols, _COLUMN_ALIASES["latitude"])
    lon_col = _find_col(cols, _COLUMN_ALIASES["longitude"])
    
    out["latitude"] = pd.to_numeric(raw.loc[out.index, lat_col], errors="coerce") if lat_col else np.nan
    out["longitude"] = pd.to_numeric(raw.loc[out.index, lon_col], errors="coerce") if lon_col else np.nan
    
    # Smart coordinate resolver for preloaded districts (highly optimized and vectorized)
    missing_mask = out["latitude"].isna() | out["longitude"].isna()
    if missing_mask.any():
        rng = np.random.default_rng(0)
        missing_areas = out.loc[missing_mask, "area"].unique()
        
        area_to_center = {}
        for area_str in missing_areas:
            area_str_clean = str(area_str).strip().lower()
            resolved = False
            for name, profile in AREA_PROFILES.items():
                if name.lower() in area_str_clean or area_str_clean in name.lower():
                    area_to_center[area_str] = profile["center"]
                    resolved = True
                    break
            if not resolved:
                area_to_center[area_str] = CITY_CENTER
                
        area_to_lat = {k: v[0] for k, v in area_to_center.items()}
        area_to_lon = {k: v[1] for k, v in area_to_center.items()}
        
        area_to_lat_std = {k: (0.012 if v != CITY_CENTER else 0.02) for k, v in area_to_center.items()}
        area_to_lon_std = {k: (0.015 if v != CITY_CENTER else 0.02) for k, v in area_to_center.items()}
        
        missing_area_series = out.loc[missing_mask, "area"]
        lat_centers = missing_area_series.map(area_to_lat).values
        lon_centers = missing_area_series.map(area_to_lon).values
        
        lat_std = missing_area_series.map(area_to_lat_std).values
        lon_std = missing_area_series.map(area_to_lon_std).values
        
        n_missing = len(lat_centers)
        noise_lat = rng.normal(0, lat_std, size=n_missing)
        noise_lon = rng.normal(0, lon_std, size=n_missing)
        
        out.loc[missing_mask, "latitude"] = lat_centers + noise_lat
        out.loc[missing_mask, "longitude"] = lon_centers + noise_lon

    # derive temporal features (highly optimized and vectorized)
    out["hour"] = out["date"].dt.hour
    
    # Speed up day_of_week mapping instead of slow day_name()
    days_map = {0: "Monday", 1: "Tuesday", 2: "Wednesday", 3: "Thursday", 4: "Friday", 5: "Saturday", 6: "Sunday"}
    out["day_of_week"] = out["date"].dt.dayofweek.map(days_map)
    
    out["month"] = out["date"].dt.month
    out["year"] = out["date"].dt.year
    
    # Vectorized crime type categorisation via unique values mapping to avoid 5M Python loop calls
    unique_types = out["crime_type"].unique()
    type_to_cat = {t: _categorise(t) for t in unique_types}
    out["category"] = out["crime_type"].map(type_to_cat)
    
    case_col = _find_col(cols, _COLUMN_ALIASES["case_id"])
    if case_col:
        out["case_id"] = raw.loc[out.index, case_col].astype(str)
    else:
        out["case_id"] = [f"REC-{i}" for i in range(len(out))]

    # Convert highly repetitive object columns to category dtype to reduce memory consumption
    for c in ["crime_type", "category", "area", "status", "day_of_week"]:
        if c in out.columns:
            out[c] = out[c].astype("category")

    out = out[[
        "case_id", "date", "hour", "day_of_week", "month", "year",
        "crime_type", "category", "area", "status", "latitude", "longitude",
    ]].sort_values("date").reset_index(drop=True)
    return out


def load_uploaded_csv(file) -> pd.DataFrame:
    """Normalise a user CSV into the canonical schema. Raises ValueError on failure."""
    # Read headers only to identify which columns to parse, reducing read time and RAM usage
    header_df = pd.read_csv(file, nrows=0)
    cols = header_df.columns.tolist()
    
    date_col = _find_col(cols, _COLUMN_ALIASES["date"])
    type_col = _find_col(cols, _COLUMN_ALIASES["crime_type"])
    if date_col is None or type_col is None:
        raise ValueError(
            "DataFrame must contain at least a date column and a crime-type column."
        )
        
    area_col = _find_col(cols, _COLUMN_ALIASES["area"])
    status_col = _find_col(cols, _COLUMN_ALIASES["status"])
    lat_col = _find_col(cols, _COLUMN_ALIASES["latitude"])
    lon_col = _find_col(cols, _COLUMN_ALIASES["longitude"])
    
    usecols = [c for c in [date_col, type_col, area_col, status_col, lat_col, lon_col] if c is not None]
    
    if hasattr(file, "seek"):
        file.seek(0)
        
    raw = pd.read_csv(file, usecols=usecols)
    return normalize_crime_dataframe(raw)


def load_live_feed(city: str, limit: int = 5000) -> pd.DataFrame:
    """Fetch live real-world crime data directly from SODA API endpoints."""
    if city == "chicago":
        url = f"https://data.cityofchicago.org/resource/ijzp-q8t2.csv?$limit={limit}&$order=date%20desc"
    elif city == "sf":
        url = f"https://data.sfgov.org/resource/wg3w-h783.csv?$limit={limit}&$order=incident_datetime%20desc"
    else:
        raise ValueError(f"Unknown city: {city}")
    
    raw = pd.read_csv(url)
    return normalize_crime_dataframe(raw)


def load_data(source_key: str = "synthetic", limit: int = 500000, n_records: int = 18000, *args, **kwargs) -> pd.DataFrame:
    """
    Cached data entry point. `source_key` lets the cache invalidate when the
    user uploads a new file or selects a different live data feed.
    """
    actual_limit = limit
    if "limit" in kwargs:
        actual_limit = kwargs["limit"]
        
    if source_key == "database":
        from database import db
        return db.fetch_crimes(limit=actual_limit)
    elif source_key == "synthetic":
        return generate_synthetic_data(n_records=18000)
    elif source_key == "chicago":
        return load_live_feed("chicago", limit=5000)
    elif source_key == "sf":
        return load_live_feed("sf", limit=5000)
    else:
        return generate_synthetic_data(n_records=actual_limit if actual_limit else 18000)
