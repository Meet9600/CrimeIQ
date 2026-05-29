# ==========================================
# STAGE 1: Builder (Install dependencies)
# ==========================================
FROM python:3.11-slim AS builder

WORKDIR /build

# Install system compilation dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Upgrade pip and copy requirements
RUN pip install --no-cache-dir --upgrade pip
COPY requirements.txt .

# Install dependencies into a separate wheels/packages directory
RUN pip install --no-cache-dir --user -r requirements.txt

# ==========================================
# STAGE 2: Runner (Clean, slim environment)
# ==========================================
FROM python:3.11-slim AS runner

WORKDIR /app

# Install system dependencies (including runtime libraries for xgboost/numpy if needed)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from the builder stage
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

# Copy application source code
COPY . .

# Expose Streamlit's default port
EXPOSE 8501

# Configure Streamlit defaults for production deployment
ENV STREAMLIT_SERVER_PORT=8501
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0
ENV STREAMLIT_SERVER_HEADLESS=true
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# Start the application
ENTRYPOINT ["streamlit", "run", "main.py"]
