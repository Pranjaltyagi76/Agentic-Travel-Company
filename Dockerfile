# syntax=docker/dockerfile:1
FROM python:3.13-slim

# Streamlit-friendly container defaults.
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501 \
    DATA_DIR=/data

WORKDIR /app

# Build tools for any packages without a prebuilt wheel; removed after install
# to keep the image small. curl stays for the healthcheck.
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl \
    && pip install --upgrade pip

COPY requirements.txt .
RUN pip install -r requirements.txt \
    && apt-get purge -y --auto-remove build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY . .

# Run as an unprivileged user: a container escape shouldn't start as root.
# /data holds the SQLite stores and must be writable by that user; declaring
# it a VOLUME means an anonymous volume is used if the operator forgets to
# mount one, so a restart doesn't silently discard saved trips.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data

VOLUME ["/data"]

USER appuser

EXPOSE 8501

# Streamlit's own liveness endpoint — reports the script's health, not just
# that the port is open.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS http://localhost:8501/_stcore/health || exit 1

# Provide secrets at run time, and mount a volume so state survives restarts:
#   docker run --env-file .env -v travel-data:/data -p 8501:8501 ai-travel-company
CMD ["streamlit", "run", "frontend.py"]
