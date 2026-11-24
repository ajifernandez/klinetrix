FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# System dependencies for WeasyPrint (PDF generation) — rarely changes, cached first
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-xlib-2.0-0 libffi-dev libcairo2 \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies — uv is faster than pip and handles pyproject.toml natively
COPY pyproject.toml README.md .
RUN pip install --no-cache-dir uv && uv pip install --system --no-cache-dir .

# Application code — changes frequently, goes last for best cache hits
COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
