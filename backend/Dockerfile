FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# System dependencies for WeasyPrint (PDF generation) — rarely changes, cached first
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-xlib-2.0-0 libffi-dev libcairo2 \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies — pip with requirements.txt (reliable on constrained servers)
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code — changes frequently, goes last for best cache hits
COPY backend/ .
COPY packages/event-schemas/ ./packages/event-schemas/

ARG APP_VERSION=unknown
ARG APP_COMMIT=unknown
ARG APP_BUILD_DATE=
ENV APP_VERSION=${APP_VERSION} \
    APP_COMMIT=${APP_COMMIT} \
    APP_BUILD_DATE=${APP_BUILD_DATE}

# Only trust X-Forwarded-For from private (Docker network) peers; nginx overwrites it with the real client IP.
ENV FORWARDED_ALLOW_IPS="127.0.0.1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
