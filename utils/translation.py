"""
Translation module for CrimeIQ (English and Gujarati Unicode).
Provides UI text mapping, data-value translation, and format helpers.
"""

import pandas as pd
from flask import session, has_request_context

TRANSLATIONS = {
    "English": {
        # Navigation / Sidebar
        "Command Center": "Command Center",
        "Crime Analytics": "Crime Analytics",
        "Hotspot Map": "Hotspot Map",
        "Predictive Analysis": "Predictive Analysis",
        "Resource Allocation": "Resource Allocation",
        "Anomaly Detection": "Anomaly Detection",
        "Reports": "Reports",
        "Controls": "Controls",
        "AI Detective": "AI Detective",
        "Natural Language Intelligence Query Engine": "Natural Language Intelligence Query Engine",
        "AI: Find Serial M.O. Patterns": "AI: Find Serial M.O. Patterns",
        "AI Terminal": "AI Terminal",
        "NLP to SQL": "NLP to SQL",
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

        # General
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

        # Page 1: Command Center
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

        # Page 2: Crime Analytics
        "Weekly Crime Trend": "Weekly Crime Trend",
        "Crime Type Distribution": "Crime Type Distribution",
        "Incident Intensity (Hour × Day of Week)": "Incident Intensity (Hour × Day of Week)",
        "Month-wise Volume": "Month-wise Volume",
        "Year-over-Year Comparison": "Year-over-Year Comparison",
        "Top 10 Crime Areas": "Top 10 Crime Areas",
        "Crime types": "Crime types",

        # Page 3: Hotspot Map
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

        # Page 4: Predictive Analysis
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

        # Page 5: Resource Allocation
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

        # Page 6: Anomaly Detection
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

        # Page 7: Reports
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
        "Date Range": "Date Range",
        "All Types": "All Types",
        "All Areas": "All Areas",
        "Any Hour": "Any Hour",
        "Show Incident Points": "Show Incident Points",
        "Show Density Heatmap": "Show Density Heatmap",
        "Apply Filters": "Apply Filters",
        "Geospatial Hotspots": "Geospatial Hotspots",
        "Interactive crime density map highlighting critical zones.": "Interactive crime density map highlighting critical zones.",
        "High Density": "High Density",
        "CrimeIQ Dashboard": "CrimeIQ Dashboard",
        "Intelligence & Analytics": "Intelligence & Analytics",
        "Officer ID / Username": "Officer ID / Username",
        "Enter your ID": "Enter your ID",
        "Secure Password": "Secure Password",
        "Authenticate & Enter": "Authenticate & Enter",
        "Restricted Access. Authorized Personnel Only.": "Restricted Access. Authorized Personnel Only.",
        "Executive Summary": "Executive Summary",
        "Generated Report History": "Generated Report History",
        "Date Generated": "Date Generated",
        "Summary": "Summary",
        "Peak Hour": "Peak Hour",
        "Violent Incidents": "Violent Incidents",
        "Violent Share": "Violent Share",
        "Crime Category": "Crime Category",
        "All Categories": "All Categories",
        "Available Patrol Units": "Available Patrol Units",
        "units": "units",
        "Level": "Level",
        "Units": "Units",
        "CrimeIQ": "CrimeIQ",
        "Intelligence Suite": "Intelligence Suite",
        "Officer": "Officer",
        "Scan Configuration": "Scan Configuration",
        "Start Date": "Start Date",
        "End Date": "End Date",
        "Detection Sensitivity": "Detection Sensitivity",
        "Run Scan": "Run Scan",
        "Officer Name": "Officer Name",
        "Anomaly Deep Analysis": "Anomaly Deep Analysis",
        "Crime Type": "Crime Type",
        "Detected On": "Detected On",
        "Narrative Analysis": "Narrative Analysis",
        "View on Map": "View on Map",
        "Allocate Resources": "Allocate Resources",
        "Close": "Close",
        "to": "to",
        "Temporal Trend Analysis": "Temporal Trend Analysis",
        "Invalid credentials or unauthorized personnel.": "Invalid credentials or unauthorized personnel.",
    },
    "ગુજરાતી": {
        # Navigation / Sidebar
        "Command Center": "કમાન્ડ સેન્ટર",
        "Crime Analytics": "ગુનાકીય વિશ્લેષણ",
        "Hotspot Map": "હોટસ્પોટ નકશો",
        "Predictive Analysis": "અનુમાનિત વિશ્લેષણ",
        "Resource Allocation": "સંસાધન ફાળવણી",
        "Anomaly Detection": "અસાધારણ પ્રવૃત્તિ શોધ",
        "Reports": "અહેવાલો",
        "Controls": "નિયંત્રણો",
        "AI Detective": "AI ડિટેક્ટીવ",
        "Natural Language Intelligence Query Engine": "નેચરલ લેંગ્વેજ ઇન્ટેલિજન્સ ક્વેરી એન્જિન",
        "AI: Find Serial M.O. Patterns": "AI: સીરીયલ M.O. પેટર્ન શોધો",
        "AI Terminal": "AI ટર્મિનલ",
        "NLP to SQL": "NLP થી SQL",
        "Active Dataset Feed": "સક્રિય ડેટાસેટ ફીડ",
        "Preloaded Sample Feed": "પ્રીલોડેડ સેમ્પલ ફીડ",
        "PostgreSQL Database Feed": "PostgreSQL ડેટાબેઝ ફીડ",
        "Upload Custom CSV": "કસ્ટમ CSV અપલોડ કરો",
        "Preloaded Record Limit": "પ્રીલોડેડ રેકોર્ડ મર્યાદા",
        "Theme": "થીમ",
        "Dark": "ડાર્ક",
        "Light": "લાઇટ",
        "Language / ભાષા": "ભાષા / Language",
        "Select the interface language. / ઇન્ટરફેસ ભાષા પસંદ કરો.": "ઇન્ટરફેસ ભાષા પસંદ કરો. / Select the interface language.",
        "DB: ": "ડેટાબેઝ: ",

        # General
        "How to use this page": "આ પેજનો ઉપયોગ કેવી રીતે કરવો",
        "All": "બધા",
        "Date range": "તારીખ મર્યાદા",
        "Crime Categories": "ગુનાની શ્રેણીઓ",
        "Area / Zone": "વિસ્તાર / ઝોન",
        "Area": "વિસ્તાર",
        "No records match the current filters.": "વર્તમાન ફિલ્ટર્સ સાથે કોઈ રેકોર્ડ મેળ ખાતા નથી.",
        "No records found in the active dataset feed. Please upload a CSV file on the Command Center or select a different feed in the sidebar.": "સક્રિય ડેટાસેટ ફીડમાં કોઈ રેકોર્ડ મળ્યા નથી. કૃપા કરીને કમાન્ડ સેન્ટર પર એક CSV ફાઇલ અપલોડ કરો અથવા સાઇડબારમાં બીજી ફીડ પસંદ કરો.",
        "No records found in the active dataset feed. Please upload a CSV file, or select a different feed in the sidebar.": "સક્રિય ડેટાસેટ ફીડમાં કોઈ રેકોર્ડ મળ્યા નથી. કૃપા કરીને એક CSV ફાઇલ અપલોડ કરો અથવા સાઇડબારમાં બીજી ફીડ પસંદ કરો.",
        "Use the CSV uploader on the **Command Center** page to import your data.": "તમારા ડેટાને આયાત કરવા માટે **કમાન્ડ સેન્ટર** પેજ પરના CSV અપલોડરનો ઉપયોગ કરો.",

        # Page 1: Command Center
        "Operational overview & situational awareness": "કાર્યકારી વિહંગાવલોકન અને પરિસ્થિતિ જન્ય જાગૃતિ",
        "Load a custom dataset (CSV)": "કસ્ટમ ડેટાસેટ લોડ કરો (CSV)",
        "Filter Operational View": "કાર્યકારી દૃશ્ય ફિલ્ટર કરો",
        "Total Crimes (Month)": "કુલ ગુના (માસિક)",
        "Highest Crime Area": "સૌથી વધુ ગુનાવાળો વિસ્તાર",
        "Most Common Crime": "સૌથી સામાન્ય ગુનો",
        "Peak Crime Hour": "પીક ગુનાનો સમય (કલાક)",
        "Active Hotspots": "સક્રિય હોટસ્પોટ્સ",
        "Month-over-Month": "મહિના-દર-મહિના બદલાવ",
        "Scanning for anomalies…": "અસાધારણ પ્રવૃત્તિ માટે સ્કેનિંગ...",
        "All monitored zones within normal activity bands.": "બધા મોનિટર કરેલા વિસ્તારો સામાન્ય પ્રવૃત્તિ હેઠળ છે.",
        "Activity Heatmap (preview)": "પ્રવૃત્તિ હીટમેપ (પૂર્વાવલોકન)",
        "Recent Incidents": "તાજેતરની ઘટનાઓ",
        "Case ID": "કેસ ID",
        "Date / Time": "તારીખ / સમય",
        "Crime": "ગુનો",
        "Status": "સ્થિતિ",

        # Page 2: Crime Analytics
        "Weekly Crime Trend": "સાપ્તાહિક ગુનાનો ટ્રેન્ડ",
        "Crime Type Distribution": "ગુનાના પ્રકારનું વિતરણ",
        "Incident Intensity (Hour × Day of Week)": "incident તીવ્રતા (કલાક × અઠવાડિયાનો દિવસ)",
        "Month-wise Volume": "મહિનાવાર પ્રમાણ",
        "Year-over-Year Comparison": "વર્ષ-દર-વર્ષ સરખામણી",
        "Top 10 Crime Areas": "ટોચના ૧૦ ગુનાહિત વિસ્તારો",
        "Crime types": "ગુનાના પ્રકારો",

        # Page 3: Hotspot Map
        "Hotspot Map": "હોટસ્પોટ નકશો",
        "Filter Geographic View": "ભૌગોલિક દૃશ્ય ફિલ્ટર કરો",
        "Heatmap layer": "હીટમેપ સ્તર",
        "Cluster markers": "ક્લસ્ટર માર્કર્સ",
        "Incident points": "ઘટનાના બિંદુઓ",
        "Filter by hour": "કલાક દ્વારા ફિલ્ટર કરો",
        "Hour of day": "દિવસનો કલાક",
        "Top Hotspot Zones": "ટોચના હોટસ્પોટ વિસ્તારો",
        "No dense clusters detected.": "કોઈ ગીચ ક્લસ્ટરો મળ્યા નથી.",
        "Violent": "હિંસક",
        "Theft": "ચોરી",
        "Other": "અન્ય",

        # Page 4: Predictive Analysis
        "Model Performance (Champion: {champ})": "મોડેલ પ્રદર્શન (વિજેતા: {champ})",
        "Risk Prediction": "જોખમનું અનુમાન",
        "Top 3 Likely Crime Types": "ટોચના ૩ સંભવિત ગુનાના પ્રકારો",
        "Feature Importance": "સુવિધાનું મહત્વ (Feature Importance)",
        "Run Prediction": "અનુમાન કરો",
        "Scoring…": "જોખમ ગણતરી ચાલુ છે...",
        "Confidence": "આત્મવિશ્વાસ (Confidence)",
        "Probability (%)": "સંભાવના (%)",
        "Day of week": "અઠવાડિયાનો દિવસ",
        "Time slot": "સમય સ્લોટ",
        "Month": "મહિનો",

        # Page 5: Resource Allocation
        "Available patrol units": "ઉપલબ્ધ પેટ્રોલિંગ યુનિટ્સ",
        "Patrol Units": "પેટ્રોલિંગ યુનિટ્સ",
        "Zones Covered": "આવરી લેવાયેલ વિસ્તારો",
        "Est. Coverage": "અંદાજિત કવરેજ",
        "High-Risk Zones": "ઉચ્ચ જોખમ ધરાવતા વિસ્તારો",
        "Deployment Plan": "તૈનાતી યોજના",
        "Shift-wise Breakdown": "શિફ્ટવાર વિભાજન",
        "Zone Priority Overview": "વિસ્તાર અગ્રતા વિહંગાવલોકન",
        "Download deployment plan (CSV)": "તૈનાતી યોજના ડાઉનલોડ કરો (CSV)",
        "Recommended Units": "ભલામણ કરેલ એકમો",
        "Peak Hours": "પીક સમય (કલાકો)",
        "Priority": "અગ્રતા",
        "Zone": "ઝોન / વિસ્તાર",
        "Risk Level": "જોખમ સ્તર",
        "Morning Shift": "સવારની શિફ્ટ",
        "Evening Shift": "સાંજની શિફ્ટ",
        "Night Shift": "રાત્રિની શિફ્ટ",
        "Morning": "સવાર",
        "Afternoon": "બપોર",
        "Evening": "સાંજ",
        "Night": "રાત્રિ",

        # Page 6: Anomaly Detection
        "Detection sensitivity": "શોધ સંવેદનશીલતા",
        "Days Analysed": "વિશ્લેષણ કરેલ દિવસો",
        "Anomalies Found": "મળેલ અસાધારણ પ્રવૃત્તિઓ",
        "Sensitivity": "સંવેદનશીલતા",
        "Max Deviation": "મહત્તમ વિચલન",
        "Daily Incident Volume (Anomalies in Red)": "દૈનિક ઘટનાઓ (લાલ રંગમાં અસાધારણ પ્રવૃત્તિ)",
        "Active Alerts": "સક્રિય ચેતવણીઓ",
        "Historical Anomaly Log": "અસાધારણ પ્રવૃત્તિનો ઇતિહાસ લોગ",
        "No anomalies detected at the current sensitivity.": "વર્તમાન સંવેદનશીલતા પર કોઈ અસાધારણ પ્રવૃત્તિઓ શોધી શકાઈ નથી.",
        "Deviation Score": "વિચલન સ્કોર",
        "Incidents": "ઘટનાઓ",
        "Date": "તારીખ",
        "Log is empty at this sensitivity.": "આ સંવેદનશીલતા પર લોગ ખાલી છે.",

        # Page 7: Reports
        "Report type": "અહેવાલ પ્રકાર",
        "Zone-specific": "વિસ્તાર-વિશિષ્ટ",
        "Weekly": "સાપ્તાહિક",
        "Monthly": "માસિક",
        "Key Statistics": "મુખ્ય આંકડા",
        "Export": "નિકાસ કરો",
        "Generate PDF": "PDF બનાવો",
        "Download PDF": "PDF ડાઉનલોડ કરો",
        "Download Excel": "Excel ડાઉનલોડ કરો",
        "Save Report Database File (.db)": "અહેવાલ ડેટાબેઝ સેવ કરો (.db)",
        "Report History": "અહેવાલ ઇતિહાસ",
        "Generated At": "બનાવવામાં આવ્યું",
        "Type": "પ્રકાર",
        "Scope": "અવકાશ (Scope)",
        "No data in the selected scope.": "પસંદ કરેલા અવકાશમાં કોઈ ડેટા નથી.",
        "No reports generated yet.": "હજુ સુધી કોઈ અહેવાલ બનાવવામાં આવ્યો નથી.",
        "Date Range": "તારીખ મર્યાદા",
        "All Types": "બધા પ્રકારો",
        "All Areas": "બધા વિસ્તારો",
        "High-level operational overview and real-time anomaly detection.": "ઉચ્ચ-સ્તરની ઓપરેશનલ ઝાંખી અને રીઅલ-ટાઇમ વિસંગતતા શોધ.",
        "Medium Priority": "મધ્યમ પ્રાથમિકતા",
        "Series of robberies detected outside standard predictive windows (04:00 - 06:00).": "પ્રમાણભૂત સમયની બહાર લૂંટના બનાવો જોવા મળ્યા છે.",
        "Unusual Robbery Timing": "લૂંટનો અસામાન્ય સમય",
        "High Priority": "ઉચ્ચ પ્રાથમિકતા",
        "Zone C is experiencing a 34% higher volume of vehicle thefts compared to historical averages.": "Zone C માં વાહન ચોરીમાં 34% વધારો જોવા મળ્યો છે.",
        "Spike in Vehicle Thefts": "વાહન ચોરીમાં વધારો",
        "Recent Anomalies": "તાજેતરની વિસંગતતાઓ",
        "Export Report &rarr;": "રિપોર્ટ નિકાસ કરો &rarr;",
        "Incidents by Category": "શ્રેણી મુજબ બનાવો",
        "Estimated daily average": "અંદાજિત દૈનિક સરેરાશ",
        "Avg Daily Load": "સરેરાશ દૈનિક લોડ",
        "Requires immediate allocation": "તાત્કાલિક ફાળવણી જરૂરી છે",
        "Violent Crimes": "હિંસક ગુનાઓ",
        "Most frequent offense type": "સૌથી વધુ ગુનાનો પ્રકાર",
        "Top Category": "ટોચની શ્રેણી",
        "Live Feed Enabled": "લાઇવ ફીડ સક્ષમ છે",
        "Total Incidents": "કુલ બનાવો",
        "System Active": "સિસ્ટમ સક્રિય",
        "Any Hour": "કોઈપણ કલાક",
        "Show Incident Points": "ઘટના બિંદુઓ બતાવો",
        "Show Density Heatmap": "ઘનતા હીટમેપ બતાવો",
        "Apply Filters": "ફિલ્ટર લાગુ કરો",
        "Geospatial Hotspots": "ભૌગોલિક હોટસ્પોટ્સ",
        "Interactive crime density map highlighting critical zones.": "જોખમી વિસ્તારોને દર્શાવતો ઇન્ટરેક્ટિવ ગુના ઘનતા નકશો.",
        "High Density": "ઉચ્ચ ઘનતા",
        "CrimeIQ Dashboard": "CrimeIQ ડેશબોર્ડ",
        "Intelligence & Analytics": "ઇન્ટેલિજન્સ અને એનાલિટિક્સ",
        "Officer ID / Username": "ઓફિસર આઈડી / યુઝરનેમ",
        "Enter your ID": "તમારું ID દાખલ કરો",
        "Secure Password": "સુરક્ષિત પાસવર્ડ",
        "Authenticate & Enter": "પ્રમાણિત કરો અને દાખલ થાઓ",
        "Restricted Access. Authorized Personnel Only.": "પ્રતિબંધિત ઍક્સેસ. માત્ર અધિકૃત કર્મચારીઓ માટે.",
        "Executive Summary": "કાર્યકારી સારાંશ",
        "Generated Report History": "જનરેટ કરેલા અહેવાલોનો ઇતિહાસ",
        "Date Generated": "જનરેટ કરેલ તારીખ",
        "Summary": "સારાંશ",
        "Peak Hour": "પીક કલાક",
        "Violent Incidents": "હિંસક ઘટનાઓ",
        "Violent Share": "હિંસક હિસ્સો",
        "Crime Category": "ગુનાની શ્રેણી",
        "All Categories": "બધી શ્રેણીઓ",
        "Available Patrol Units": "ઉપલબ્ધ પેટ્રોલ યુનિટ્સ",
        "units": "યુનિટ્સ",
        "Level": "સ્તર",
        "Units": "યુનિટ્સ",
        "CrimeIQ": "CrimeIQ",
        "Intelligence Suite": "ઇન્ટેલિજન્સ સ્યુટ",
        "Officer": "ઓફિસર",
        "Scan Configuration": "સ્કેન રૂપરેખાંકન",
        "Start Date": "શરૂઆતની તારીખ",
        "End Date": "અંતિમ તારીખ",
        "Detection Sensitivity": "શોધ સંવેદનશીલતા",
        "Run Scan": "સ્કેન ચલાવો",
        "Officer Name": "ઓફિસરનું નામ",
        "Anomaly Deep Analysis": "અસાધારણ પ્રવૃત્તિનું ડીપ વિશ્લેષણ",
        "Crime Type": "ગુનાનો પ્રકાર",
        "Detected On": "શોધાયેલ તારીખ",
        "Narrative Analysis": "વર્ણનાત્મક વિશ્લેષણ",
        "View on Map": "નકશા પર જુઓ",
        "Allocate Resources": "સંસાધનો ફાળવો",
        "Close": "બંધ કરો",
        "to": "થી",
        "Temporal Trend Analysis": "ટેમ્પોરલ ટ્રેન્ડ વિશ્લેષણ",
        "Invalid credentials or unauthorized personnel.": "અમાન્ય ઓળખપત્રો અથવા બિનઅધિકૃત કર્મચારીઓ.",
    }
}

DATA_TRANSLATIONS = {
    "ગુજરાતી": {
        # Categories
        "Violent": "હિંસક",
        "Theft": "ચોરી",
        "Other": "અન્ય",
        
        # Statuses
        "Open": "ખુલ્લી",
        "Under Investigation": "તપાસ હેઠળ",
        "Closed": "બંધ",
        "Arrest Made": "ધરપકડ કરાઈ",
        
        # Days
        "Monday": "સોમવાર",
        "Tuesday": "મંગળવાર",
        "Wednesday": "બુધવાર",
        "Thursday": "ગુરુવાર",
        "Friday": "શુક્રવાર",
        "Saturday": "શનિવાર",
        "Sunday": "રવિવાર",
        
        # Time Slots
        "Morning": "સવાર",
        "Afternoon": "બપોર",
        "Evening": "સાંજ",
        "Night": "રાત્રિ",

        # Areas
        "Ahmedabad City": "અમદાવાદ શહેર",
        "Surat City": "સુરત શહેર",
        "Vadodara City": "વડોદરા શહેર",
        "Rajkot City": "રાજકોટ શહેર",
        "Bhavnagar": "ભાવનગર",
        "Jamnagar": "જામનગર",
        "Gandhinagar": "ગાંધીનગર",
        "Junagadh": "જૂનાગઢ",
        "Anand": "આણંદ",
        "Mehsana": "મહેસાણા",
        "Bharuch": "ભરૂચ",
        "Kutch (Bhuj)": "કચ્છ (ભુજ)",
        "Unknown": "અજ્ઞાત",
        "All": "બધા",
        
        # Crime Types
        "Assault": "હુમલો",
        "Robbery": "લૂંટ",
        "Murder": "ખૂન / હત્યા",
        "Kidnapping": "અપહરણ",
        "Theft": "ચોરી",
        "House Burglary": "ઘરફોડ ચોરી",
        "Vehicle Theft": "વાહન ચોરી",
        "Chain Snatching": "ચેઈન સ્નેચિંગ",
        "Cyber Fraud": "સાયબર ફ્રોડ",
        "Narcotics (NDPS)": "માદક દ્રવ્યો (NDPS)",
        "Cheating": "છેતરપિંડી",
        "Public Nuisance": "જાહેર ઉપદ્રવ",

        # Risk Levels
        "LOW": "નીચું",
        "MEDIUM": "મધ્યમ",
        "HIGH": "ઉચ્ચ",
        "CRITICAL": "કટોકટીપૂર્ણ",
    }
}

def get_lang() -> str:
    """Safely get the active language from the Flask session."""
    if has_request_context():
        return session.get("language", "English")
    return "English"

def tr(text: str) -> str:
    """Translate UI text keys based on active language."""
    if not isinstance(text, str):
        return text
    lang = get_lang()
    if lang == "English":
        return text
    val = TRANSLATIONS.get(lang, {}).get(text)
    if val is not None:
        return val
    return text

def tr_data(text: str) -> str:
    """Translate data value keys based on active language."""
    if not isinstance(text, str):
        return text
    lang = get_lang()
    if lang == "English":
        return text
    val = DATA_TRANSLATIONS.get("ગુજરાતી", {}).get(text)
    if val is not None:
        return val
    return text

def translate_df(df: pd.DataFrame) -> pd.DataFrame:
    """Translate crime data columns in a copy for localized visual display (charts & tables)."""
    lang = get_lang()
    if lang == "English":
        return df
    
    tdf = df.copy()
    
    trans_dict = DATA_TRANSLATIONS.get("ગુજરાતી", {})
    
    for col in ["category", "status", "day_of_week", "area", "crime_type"]:
        if col in tdf.columns:
            if isinstance(tdf[col].dtype, pd.CategoricalDtype):
                tdf[col] = tdf[col].astype(str)
            # Vectorized mapping is hundreds of times faster
            tdf[col] = tdf[col].map(trans_dict).fillna(tdf[col])
            
    return tdf
