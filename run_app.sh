#!/bin/bash

# Navigate to the project directory
cd "/Users/meetpatel/Desktop/Projects/CrimeIQ/CrimeIQ"

echo "========================================="
echo "        CrimeIQ Startup Assistant        "
echo "========================================="

# 1. Start PostgreSQL (Homebrew)
echo "[1/3] Checking/Starting PostgreSQL..."
if command -v brew &> /dev/null; then
    brew services start postgresql
else
    echo "Note: Homebrew not found. Please ensure PostgreSQL is running."
fi

# 2. Activate virtual environment
echo "[2/3] Activating Virtual Environment (.venv)..."
if [ -d ".venv" ]; then
    source .venv/bin/activate
else
    echo "Error: .venv folder not found! Make sure you run from the project root."
    exit 1
fi

# 3. Choose which app interface to launch
echo "[3/3] Choose the interface to run:"
echo "  1) Flask Web Application (Port 5001) -- [Active Interface]"
echo "  2) Streamlit Dashboard (Port 8501)"
read -p "Select option (1 or 2, default is 1): " choice

choice=${choice:-1}

if [ "$choice" = "1" ]; then
    echo "Starting Flask on port 5001..."
    flask run --port=5001 --debug
elif [ "$choice" = "2" ]; then
    echo "Starting Streamlit..."
    streamlit run main.py
else
    echo "Invalid option. Starting Flask by default..."
    flask run --port=5001 --debug
fi
