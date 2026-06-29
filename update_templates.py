import os
import glob

replacements = {
    "Executive Summary": "{{ tr('Executive Summary') }}",
    "Generated Report History": "{{ tr('Generated Report History') }}",
    "Date Generated": "{{ tr('Date Generated') }}",
    "Summary": "{{ tr('Summary') }}",
    "Peak Hour": "{{ tr('Peak Hour') }}",
    "Violent Incidents": "{{ tr('Violent Incidents') }}",
    "Violent Share": "{{ tr('Violent Share') }}",
    "Crime Category": "{{ tr('Crime Category') }}",
    "All Categories": "{{ tr('All Categories') }}",
    "Available Patrol Units": "{{ tr('Available Patrol Units') }}",
    "Level": "{{ tr('Level') }}",
    "Units": "{{ tr('Units') }}",
    "CrimeIQ": "{{ tr('CrimeIQ') }}",
    "Intelligence Suite": "{{ tr('Intelligence Suite') }}",
    "Scan Configuration": "{{ tr('Scan Configuration') }}",
    "Start Date": "{{ tr('Start Date') }}",
    "End Date": "{{ tr('End Date') }}",
    "Detection Sensitivity": "{{ tr('Detection Sensitivity') }}",
    "Run Scan": "{{ tr('Run Scan') }}",
    "Officer Name": "{{ tr('Officer Name') }}",
    "Temporal Trend Analysis": "{{ tr('Temporal Trend Analysis') }}",
}

template_dir = '/Users/meetpatel/Desktop/Projects/CrimeIQ/CrimeIQ/templates'

for filepath in glob.glob(os.path.join(template_dir, '*.html')):
    with open(filepath, 'r') as f:
        content = f.read()
        
    for text, translated in replacements.items():
        content = content.replace(f">{text}<", f">{translated}<")
        
    # specific manual fixes for things not wrapped in ><
    content = content.replace("<span>5 units</span>", "<span>5 {{ tr('units') }}</span>")
    content = content.replace("<span>120 units</span>", "<span>120 {{ tr('units') }}</span>")
    content = content.replace("<span class=\"text-sm font-medium text-gray-500\">units</span>", "<span class=\"text-sm font-medium text-gray-500\">{{ tr('units') }}</span>")
    content = content.replace("<span class=\"text-gray-500\">to</span>", "<span class=\"text-gray-500\">{{ tr('to') }}</span>")
    content = content.replace(">HIGH<", ">{{ tr('HIGH') }}<")
    content = content.replace(">MEDIUM<", ">{{ tr('MEDIUM') }}<")
    content = content.replace(">LOW<", ">{{ tr('LOW') }}<")
    content = content.replace("Officer</p>", "{{ tr('Officer') }}</p>")
    content = content.replace(">All Areas<", ">{{ tr('All Areas') }}<")
    
    with open(filepath, 'w') as f:
        f.write(content)
        
print("Templates updated with translations.")
