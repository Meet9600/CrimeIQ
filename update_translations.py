import re

NEW_TRANSLATIONS = {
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
    "HIGH": "ઉચ્ચ",
    "MEDIUM": "મધ્યમ",
    "LOW": "નીચું",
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
    "Deviation Score": "વિચલન સ્કોર",
    "Detected On": "શોધાયેલ તારીખ",
    "Narrative Analysis": "વર્ણનાત્મક વિશ્લેષણ",
    "View on Map": "નકશા પર જુઓ",
    "Allocate Resources": "સંસાધનો ફાળવો",
    "Close": "બંધ કરો",
    "to": "થી",
    "Temporal Trend Analysis": "ટેમ્પોરલ ટ્રેન્ડ વિશ્લેષણ",
    "Invalid credentials or unauthorized personnel.": "અમાન્ય ઓળખપત્રો અથવા બિનઅધિકૃત કર્મચારીઓ.",
    "High Priority": "ઉચ્ચ પ્રાથમિકતા",
    "Medium Priority": "મધ્યમ પ્રાથમિકતા"
}

with open('/Users/meetpatel/Desktop/Projects/CrimeIQ/CrimeIQ/utils/translation.py', 'r') as f:
    content = f.read()

# Append to English dict
eng_append = ""
for k in NEW_TRANSLATIONS.keys():
    if f'"{k}":' not in content:
        eng_append += f'        "{k}": "{k}",\n'

content = content.replace('        "High Density": "High Density",\n', f'        "High Density": "High Density",\n{eng_append}')

# Append to Gujarati dict
guj_append = ""
for k, v in NEW_TRANSLATIONS.items():
    if f'"{k}":' not in content[content.find('"ગુજરાતી"'):]:
        guj_append += f'        "{k}": "{v}",\n'

content = content.replace('        "High Density": "ઉચ્ચ ઘનતા",\n', f'        "High Density": "ઉચ્ચ ઘનતા",\n{guj_append}')

with open('/Users/meetpatel/Desktop/Projects/CrimeIQ/CrimeIQ/utils/translation.py', 'w') as f:
    f.write(content)

print("Translations updated!")
