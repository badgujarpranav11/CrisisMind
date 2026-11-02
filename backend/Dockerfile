# ==============================================================================
# CrisisMind 3.0 — Production Backend Dockerfile (Phase 8)
# Multi-disaster decision-support API service with non-root security.
# ==============================================================================

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CRISIS_ENV=production \
    CRISIS_DB_PATH=/app/data/crisismind.db

# Install essential system dependencies (curl for healthchecks)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create dedicated non-root application user
RUN groupadd -g 1000 crisismind && \
    useradd -u 1000 -g crisismind -s /bin/bash -m crisismind

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Create persistent data and backup directories with proper ownership
RUN mkdir -p /app/data /app/backups && \
    chown -R crisismind:crisismind /app

# Copy application source code
COPY --chown=crisismind:crisismind . .

# Switch to non-root user
USER crisismind

EXPOSE 8000

# Container liveness and readiness probe
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://127.0.0.1:8000/api/v3/monitoring/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--no-access-log"]
