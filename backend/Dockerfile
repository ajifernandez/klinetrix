FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# System dependencies for WeasyPrint (PDF generation) — rarely changes, cached first
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-xlib-2.0-0 libffi-dev libcairo2 \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies — pip with requirements.txt (reliable on constrained servers)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code — changes frequently, goes last for best cache hits
COPY . .

ARG APP_VERSION=unknown
ARG APP_COMMIT=unknown
ARG APP_BUILD_DATE=
ENV APP_VERSION=${APP_VERSION} \
    APP_COMMIT=${APP_COMMIT} \
    APP_BUILD_DATE=${APP_BUILD_DATE}

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
