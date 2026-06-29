import os
import re

TRANSLATIONS = {
    "English": {
        "Command Center": "Command Center",
        "Crime Analytics": "Crime Analytics",
        "Hotspot Map": "Hotspot Map",
        "Predictive Analysis": "Predictive Analysis",
        "Resource Allocation": "Resource Allocation",
        "Anomaly Detection": "Anomaly Detection",
        "Reports": "Reports",
        "Controls": "Controls",
        "Active Dataset Feed": "Active Dataset Feed",
        "Preloaded Sample Feed": "Preloaded Sample Feed",
        "PostgreSQL Database Feed": "PostgreSQL Database Feed",
        "Upload Custom CSV": "Upload Custom CSV",
        "Preloaded Record Limit": "Preloaded Record Limit",
        "Theme": "Theme",
        "Dark": "Dark",
        "Light": "Light",
        "Language / ભાષા": "Language / ભાષા",
        "Select the interface language. / ઇન્ટરફેસ ભાષા પસંદ કરો.": "Select the interface language. / ઇન્ટરફેસ ભાષા પસંદ કરો.",
        "DB: ": "DB: ",
        "How to use this page": "How to use this page",
        "All": "All",
        "Date range": "Date range",
        "Crime Categories": "Crime Categories",
        "Area / Zone": "Area / Zone",
        "Area": "Area",
        "No records match the current filters.": "No records match the current filters.",
        "No records found in the active dataset feed. Please upload a CSV file on the Command Center or select a different feed in the sidebar.": "No records found in the active dataset feed. Please upload a CSV file on the Command Center or select a different feed in the sidebar.",
        "No records found in the active dataset feed. Please upload a CSV file, or select a different feed in the sidebar.": "No records found in the active dataset feed. Please upload a CSV file, or select a different feed in the sidebar.",
        "Use the CSV uploader on the **Command Center** page to import your data.": "Use the CSV uploader on the **Command Center** page to import your data.",
        "Operational overview & situational awareness": "Operational overview & situational awareness",
        "Load a custom dataset (CSV)": "Load a custom dataset (CSV)",
        "Filter Operational View": "Filter Operational View",
        "Total Crimes (Month)": "Total Crimes (Month)",
        "Highest Crime Area": "Highest Crime Area",
        "Most Common Crime": "Most Common Crime",
        "Peak Crime Hour": "Peak Crime Hour",
        "Active Hotspots": "Active Hotspots",
        "Month-over-Month": "Month-over-Month",
        "Scanning for anomalies…": "Scanning for anomalies…",
        "All monitored zones within normal activity bands.": "All monitored zones within normal activity bands.",
        "Activity Heatmap (preview)": "Activity Heatmap (preview)",
        "Recent Incidents": "Recent Incidents",
        "Case ID": "Case ID",
        "Date / Time": "Date / Time",
        "Crime": "Crime",
        "Status": "Status",
        "Weekly Crime Trend": "Weekly Crime Trend",
        "Crime Type Distribution": "Crime Type Distribution",
        "Incident Intensity (Hour × Day of Week)": "Incident Intensity (Hour × Day of Week)",
        "Month-wise Volume": "Month-wise Volume",
        "Year-over-Year Comparison": "Year-over-Year Comparison",
        "Top 10 Crime Areas": "Top 10 Crime Areas",
        "Crime types": "Crime types",
        "Hotspot Map": "Hotspot Map",
        "Filter Geographic View": "Filter Geographic View",
        "Heatmap layer": "Heatmap layer",
        "Cluster markers": "Cluster markers",
        "Incident points": "Incident points",
        "Filter by hour": "Filter by hour",
        "Hour of day": "Hour of day",
        "Top Hotspot Zones": "Top Hotspot Zones",
        "No dense clusters detected.": "No dense clusters detected.",
        "Violent": "Violent",
        "Theft": "Theft",
        "Other": "Other",
        "Model Performance (Champion: {champ})": "Model Performance (Champion: {champ})",
        "Risk Prediction": "Risk Prediction",
        "Top 3 Likely Crime Types": "Top 3 Likely Crime Types",
        "Feature Importance": "Feature Importance",
        "Run Prediction": "Run Prediction",
        "Scoring…": "Scoring…",
        "Confidence": "Confidence",
        "Probability (%)": "Probability (%)",
        "Day of week": "Day of week",
        "Time slot": "Time slot",
        "Month": "Month",
        "Available patrol units": "Available patrol units",
        "Patrol Units": "Patrol Units",
        "Zones Covered": "Zones Covered",
        "Est. Coverage": "Est. Coverage",
        "High-Risk Zones": "High-Risk Zones",
        "Deployment Plan": "Deployment Plan",
        "Shift-wise Breakdown": "Shift-wise Breakdown",
        "Zone Priority Overview": "Zone Priority Overview",
        "Download deployment plan (CSV)": "Download deployment plan (CSV)",
        "Recommended Units": "Recommended Units",
        "Peak Hours": "Peak Hours",
        "Priority": "Priority",
        "Zone": "Zone",
        "Risk Level": "Risk Level",
        "Morning Shift": "Morning Shift",
        "Evening Shift": "Evening Shift",
        "Night Shift": "Night Shift",
        "Morning": "Morning",
        "Afternoon": "Afternoon",
        "Evening": "Evening",
        "Night": "Night",
        "Detection sensitivity": "Detection sensitivity",
        "Days Analysed": "Days Analysed",
        "Anomalies Found": "Anomalies Found",
        "Sensitivity": "Sensitivity",
        "Max Deviation": "Max Deviation",
        "Daily Incident Volume (Anomalies in Red)": "Daily Incident Volume (Anomalies in Red)",
        "Active Alerts": "Active Alerts",
        "Historical Anomaly Log": "Historical Anomaly Log",
        "No anomalies detected at the current sensitivity.": "No anomalies detected at the current sensitivity.",
        "Deviation Score": "Deviation Score",
        "Incidents": "Incidents",
        "Date": "Date",
        "Log is empty at this sensitivity.": "Log is empty at this sensitivity.",
        "Report type": "Report type",
        "Zone-specific": "Zone-specific",
        "Weekly": "Weekly",
        "Monthly": "Monthly",
        "Key Statistics": "Key Statistics",
        "Export": "Export",
        "Generate PDF": "Generate PDF",
        "Download PDF": "Download PDF",
        "Download Excel": "Download Excel",
        "Save Report Database File (.db)": "Save Report Database File (.db)",
        "Report History": "Report History",
        "Generated At": "Generated At",
        "Type": "Type",
        "Scope": "Scope",
        "No data in the selected scope.": "No data in the selected scope.",
        "No reports generated yet.": "No reports generated yet.",
        "Crime Type": "Crime Type"
    }
}

english_keys = TRANSLATIONS["English"].keys()
template_dir = "templates"
keys_sorted = sorted(english_keys, key=len, reverse=True)

for fname in os.listdir(template_dir):
    if not fname.endswith(".html"): continue
    filepath = os.path.join(template_dir, fname)
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    
    original = content
    
    for key in keys_sorted:
        if key in ["English", "Dark", "Light", "Theme"]:
            continue
            
        escaped_key = re.escape(key)
        
        # Replace >Key< with >{{ tr('Key') }}<
        pattern1 = r'>\s*' + escaped_key + r'\s*<'
        def repl1(m):
            return m.group(0).replace(key, f"{{{{ tr('{key}') }}}}")
        content = re.sub(pattern1, repl1, content)
        
        # Replace placeholder="Key"
        pattern2 = r'placeholder="' + escaped_key + r'"'
        content = re.sub(pattern2, f'placeholder="{{{{ tr(\'{key}\') }}}}"', content)
        
        # Replace bare text in between lines
        pattern3 = r'^\s*' + escaped_key + r'\s*$'
        def repl3(m):
            return m.group(0).replace(key, f"{{{{ tr('{key}') }}}}")
        content = re.sub(pattern3, repl3, content, flags=re.MULTILINE)

    content = content.replace(">Apply Filters<", ">{{ tr('Apply Filters') }}<")
    content = content.replace("Apply Filters\n", "{{ tr('Apply Filters') }}\n")

    if original != content:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Updated {fname}")

print("Done!")
