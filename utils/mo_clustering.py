import pandas as pd
import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.preprocessing import StandardScaler
from utils import data_loader

def find_serial_patterns(df: pd.DataFrame = None):
    if df is None:
        from utils import data_loader
        df = data_loader.load_data()
        
    if df.empty:
        return {"success": False, "message": "No data available."}

    # Take a sample if STILL too large after filtering, but prioritize recent
    sample_df = df.sort_values("date", ascending=False).head(5000).copy()
    
    # We want to find crimes that are geographically very close AND happen at similar dates
    sample_df['day_of_year'] = sample_df['date'].dt.dayofyear
    
    clusters_output = []
    global_cluster_id = 0
    
    # We MUST cluster per crime type! A serial theft pattern should not include a murder.
    for ctype, group in sample_df.groupby('crime_type'):
        if len(group) < 3:
            continue
            
        features = group[['latitude', 'longitude', 'day_of_year']].dropna()
        if len(features) < 3:
            continue
            
        # 1 degree of latitude/longitude is ~111km.
        # Scale day_of_year by 0.01 so 1 day = 0.01 Euclidean units (roughly 1km equivalent)
        X = features.copy()
        X['day_of_year'] = X['day_of_year'] * 0.01
        
        # eps=0.015 means an approx 1.5km radius and 1.5 days time variance
        # min_samples=3 means at least 3 crimes make a serial pattern
        db = DBSCAN(eps=0.015, min_samples=3).fit(X)
        
        # Assign clusters securely
        cluster_labels = db.labels_
        clustered_indices = features.index[cluster_labels != -1]
        valid_labels = cluster_labels[cluster_labels != -1]
        
        # Build output objects directly
        unique_labels = set(valid_labels)
        for label in unique_labels:
            mask = valid_labels == label
            cluster_idx = clustered_indices[mask]
            
            # A true serial pattern is highly concentrated. If a cluster grows beyond 20 points, 
            # it is likely just ambient regional density (a hotspot), not a specific serial offender.
            if len(cluster_idx) > 20:
                continue
                
            cgroup = group.loc[cluster_idx].sort_values('date')
            
            points = []
            for _, row in cgroup.iterrows():
                points.append({
                    "lat": row['latitude'],
                    "lng": row['longitude'],
                    "case_id": row.get('case_id', 'UNKNOWN'),
                    "date": str(row.get('date', '')),
                    "type": row.get('crime_type', 'Unknown'),
                    "hour": int(row.get('hour', 0))
                })
                
            clusters_output.append({
                "cluster_id": global_cluster_id,
                "size": len(cgroup),
                "primary_type": ctype,
                "points": points
            })
            global_cluster_id += 1

    # Sort by size descending
    clusters_output = sorted(clusters_output, key=lambda x: x['size'], reverse=True)
    
    # Return top 5 patterns to avoid overwhelming the map
    return {
        "success": True,
        "clusters": clusters_output[:5]
    }
