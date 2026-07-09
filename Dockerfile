# syntax=docker/dockerfile:1
FROM python:3.13-slim

# Streamlit-friendly container defaults.
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501

WORKDIR /app

# Build tools for any packages without a prebuilt wheel; removed after install
# to keep the image small.
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && pip install --upgrade pip

COPY requirements.txt .
RUN pip install -r requirements.txt \
    && apt-get purge -y --auto-remove build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY . .

EXPOSE 8501

# Provide secrets at run time, e.g.:
#   docker run --env-file .env -p 8501:8501 ai-travel-company
CMD ["streamlit", "run", "frontend.py"]
