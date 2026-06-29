with open('utils/data_loader.py', 'r') as f:
    lines = f.readlines()

new_lines = []
for line in lines:
    if 'import streamlit as st' in line:
        continue
    if '@st.cache_data' in line:
        continue
    new_lines.append(line)

with open('utils/data_loader.py', 'w') as out:
    for line in new_lines:
        out.write(line)
