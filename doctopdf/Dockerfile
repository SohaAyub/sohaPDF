# ── Stage: base ──────────────────────────────────────────────────────────────
# python:3.11-slim + LibreOffice headless for the conversion engine
FROM python:3.11-slim AS base

# Prevent .pyc files and enable unbuffered stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Install LibreOffice headless and minimal font support
# --no-install-recommends keeps the image lean (~650 MB total)
RUN apt-get update && apt-get install -y --no-install-recommends \
        libreoffice-writer \
        libreoffice-common \
        fonts-liberation \
        fonts-dejavu-core \
        && apt-get clean \
        && rm -rf /var/lib/apt/lists/*

# Verify soffice is on PATH
RUN soffice --version

WORKDIR /app

# ── Stage: dependencies ───────────────────────────────────────────────────────
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir -r requirements.txt

# ── Stage: application ────────────────────────────────────────────────────────
COPY . .

# Create folders in case they don't exist (they're gitignored)
RUN mkdir -p uploads converted

# Expose port
EXPOSE 8000

# ── Entrypoint ────────────────────────────────────────────────────────────────
# Run DB migrations then start gunicorn
# The DATABASE_URL must be set via environment variable / Render secret
CMD ["sh", "-c", "flask db upgrade && gunicorn 'run:app' --bind 0.0.0.0:8000 --workers 2 --timeout 120"]
