import re
import pandas as pd
from utils import data_loader

class DetectiveEngine:
    def __init__(self):
        # Known entity lists for matching
        self.categories = {
            "theft": "Theft",
            "stealing": "Theft",
            "violent": "Violent",
            "violence": "Violent",
            "other": "Other"
        }
        self.crime_types = {
            "cyber": "Cyber Fraud",
            "fraud": "Cyber Fraud",
            "robbery": "Robbery",
            "burglary": "House Burglary",
            "assault": "Assault",
            "murder": "Murder",
            "homicide": "Murder",
            "kidnapping": "Kidnapping",
            "vehicle": "Vehicle Theft",
            "snatching": "Chain Snatching",
            "narcotics": "Narcotics (NDPS)",
            "drugs": "Narcotics (NDPS)",
            "cheating": "Cheating",
            "nuisance": "Public Nuisance"
        }
        self.cities = [
            "ahmedabad", "surat", "rajkot", "vadodara", 
            "gandhinagar", "bhavnagar", "jamnagar", "junagadh"
        ]
        self.months = {
            "january": 1, "february": 2, "march": 3, "april": 4, 
            "may": 5, "june": 6, "july": 7, "august": 8, 
            "september": 9, "october": 10, "november": 11, "december": 12
        }

    def process_query(self, text: str) -> dict:
        text = text.lower()
        
        # 1. Extract Entities
        matched_crime_type = None
        for key, val in self.crime_types.items():
            if re.search(r'\b' + key + r'\b', text):
                matched_crime_type = val
                break
                
        matched_category = None
        if not matched_crime_type:
            for key, val in self.categories.items():
                if re.search(r'\b' + key + r'\b', text):
                    matched_category = val
                    break
                
        matched_month = None
        for month, val in self.months.items():
            if re.search(r'\b' + month + r'\b', text):
                matched_month = val
                break
                
        # Relative date matching (e.g. "last 10 days", "past 30 days")
        matched_days = None
        days_match = re.search(r'\b(?:last|past)\s+(\d+)\s+days\b', text)
        if days_match:
            matched_days = int(days_match.group(1))
                
        # Determine intent (Count vs List)
        is_count = bool(re.search(r'\b(how many|count|number of|total)\b', text))
        
        # Determine intent (Peak hour)
        is_peak = bool(re.search(r'\b(peak|what time|what hour|when|time of day)\b', text))
        
        # Determine intent (Trend/Increasing)
        is_trend = bool(re.search(r'\b(increasing|trend|growing|rising|decrease|decreasing|changing)\b', text))
        
        # Determine intent (Top/Mostly)
        is_top = bool(re.search(r'\b(mostly|most|frequent|highest|top|common|maximum|max|majority|often|which crime|reduce)\b', text)) and not is_peak
        
        # Determine intent (Safest Area)
        is_safest_area = bool(re.search(r'\b(safest|lowest|least|safest city|safest area)\b', text))
        
        # Determine intent (Dangerous Area)
        is_danger_area = bool(re.search(r'\b(dangerous|worst|highest crime area|highest crime city)\b', text))
        
        # Determine intent (Latest)
        is_latest = bool(re.search(r'\b(latest|newest|most recent)\b', text))

        # 2. Query the Data
        df = data_loader.load_data()
        
        if df.empty:
            return {
                "success": False,
                "message": "The active database is currently empty. Please upload data or select a feed."
            }

        # Apply filters
        query_parts = []
        filtered_df = df.copy()
        
        if matched_crime_type:
            filtered_df = filtered_df[filtered_df['crime_type'] == matched_crime_type]
            query_parts.append(f"type '{matched_crime_type}'")
        elif matched_category:
            filtered_df = filtered_df[filtered_df['category'] == matched_category]
            query_parts.append(f"category '{matched_category}'")
            
        # 1.5 Dynamic Area Matching
        matched_area = None
        user_text_norm = re.sub(r'[^a-z0-9]', '', text)
        for area in df['area'].dropna().unique():
            # Split "City - Area" format
            parts = [p.strip() for p in str(area).split('-')]
            parts.append(str(area)) # Also check the full string
            
            for part in parts:
                part_norm = re.sub(r'[^a-z0-9]', '', part.lower())
                if part_norm and len(part_norm) > 3 and part_norm in user_text_norm:
                    matched_area = area
                    break
            if matched_area:
                break
                
        matched_city = None
        if matched_area:
            filtered_df = filtered_df[filtered_df['area'] == matched_area]
            query_parts.append(f"in area '{matched_area}'")
        else:
            for city in self.cities:
                if re.search(r'\b' + city + r'\b', text):
                    matched_city = city.capitalize()
                    break
            if matched_city:
                filtered_df = filtered_df[filtered_df['area'].str.contains(matched_city, case=False, na=False)]
                query_parts.append(f"in city '{matched_city}'")
            
        if matched_month and 'date' in filtered_df.columns:
            filtered_df = filtered_df[filtered_df['date'].dt.month == matched_month]
            month_name = list(self.months.keys())[list(self.months.values()).index(matched_month)].capitalize()
            query_parts.append(f"in {month_name}")
            
        if matched_days and 'date' in filtered_df.columns:
            max_db_date = filtered_df['date'].max()
            cutoff = max_db_date - pd.Timedelta(days=matched_days)
            filtered_df = filtered_df[filtered_df['date'] >= cutoff]
            query_parts.append(f"in the last {matched_days} days")
            
        # Time of day extraction
        if re.search(r'\b(morning)\b', text) and 'hour' in filtered_df.columns:
            filtered_df = filtered_df[(filtered_df['hour'] >= 6) & (filtered_df['hour'] < 12)]
            query_parts.append("in the morning")
        elif re.search(r'\b(afternoon)\b', text) and 'hour' in filtered_df.columns:
            filtered_df = filtered_df[(filtered_df['hour'] >= 12) & (filtered_df['hour'] < 17)]
            query_parts.append("in the afternoon")
        elif re.search(r'\b(evening)\b', text) and 'hour' in filtered_df.columns:
            filtered_df = filtered_df[(filtered_df['hour'] >= 17) & (filtered_df['hour'] < 21)]
            query_parts.append("in the evening")
        elif re.search(r'\b(night|midnight)\b', text) and 'hour' in filtered_df.columns:
            filtered_df = filtered_df[(filtered_df['hour'] >= 21) | (filtered_df['hour'] < 6)]
            query_parts.append("at night")

        query_desc = "all crimes" if not query_parts else "crimes with " + " and ".join(query_parts)

        # 3. Generate Response
        if filtered_df.empty:
            return {
                "success": True,
                "message": f"I searched the database but could not find any records for {query_desc}.",
                "data": None,
                "type": "empty"
            }

        if is_peak:
            peak_hour = int(filtered_df['hour'].value_counts().idxmax())
            count = filtered_df['hour'].value_counts().max()
            return {
                "success": True,
                "message": f"The peak time block for {query_desc} is between **{peak_hour:02d}:00 and {(peak_hour+1)%24:02d}:00** with {count} incidents recorded.",
                "data": [],
                "type": "insight"
            }

        if is_count:
            total = len(filtered_df)
            return {
                "success": True,
                "message": f"I found **{total:,}** records for {query_desc}.",
                "data": None,
                "type": "insight"
            }
            
        if is_trend:
            # Check last 30 days vs previous
            if 'date' in filtered_df.columns:
                max_date = filtered_df['date'].max()
                recent_df = filtered_df[filtered_df['date'] >= (max_date - pd.Timedelta(days=30))]
                if not recent_df.empty:
                    top_recent_crime = recent_df['crime_type'].value_counts().idxmax()
                    return {
                        "success": True,
                        "message": f"Based on the last 30 days of data, **{top_recent_crime}** is the most rapidly increasing crime type for {query_desc}.",
                        "data": None,
                        "type": "insight"
                    }
            
        if is_top:
            if not filtered_df.empty:
                top_crime = filtered_df['crime_type'].value_counts().idxmax()
                return {
                    "success": True,
                    "message": f"The most frequently occurring crime for {query_desc} is **{top_crime}**.",
                    "data": None,
                    "type": "insight"
                }
                
        if is_safest_area:
            if 'area' in filtered_df.columns and not filtered_df.empty:
                safest_area = filtered_df['area'].value_counts().idxmin()
                min_count = filtered_df['area'].value_counts().min()
                return {
                    "success": True,
                    "message": f"Based on the data, the safest area for {query_desc} is **{safest_area}** with only {min_count} incidents.",
                    "data": None,
                    "type": "insight"
                }

        if is_danger_area:
            if 'area' in filtered_df.columns and not filtered_df.empty:
                danger_area = filtered_df['area'].value_counts().idxmax()
                max_count = filtered_df['area'].value_counts().max()
                return {
                    "success": True,
                    "message": f"The most dangerous area for {query_desc} is **{danger_area}** with {max_count} recorded incidents.",
                    "data": None,
                    "type": "insight"
                }

        if is_latest:
            if 'date' in filtered_df.columns and not filtered_df.empty:
                latest_record = filtered_df.sort_values(by='date', ascending=False).head(1)
                latest_case = latest_record['case_id'].values[0]
                latest_type = latest_record['crime_type'].values[0]
                latest_area = latest_record['area'].values[0]
                return {
                    "success": True,
                    "message": f"The most recent incident for {query_desc} is case **{latest_case}** ({latest_type}) in {latest_area}.",
                    "data": None,
                    "type": "insight"
                }

        # Default: Return a list/sample
        sample_size = min(5, len(filtered_df))
        sample_df = filtered_df[['case_id', 'date', 'crime_type', 'area']].head(sample_size).copy()
        if 'date' in sample_df.columns:
            sample_df['date'] = sample_df['date'].dt.strftime('%d-%m-%Y %H:%M')
        sample_records = sample_df.to_dict(orient='records')
        
        return {
            "success": True,
            "message": f"Here are the most recent {sample_size} records I found for {query_desc}:",
            "data": sample_records,
            "type": "table"
        }

# Singleton instance
detective = DetectiveEngine()
