# syntax=docker/dockerfile:1

FROM python:3.12-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
        libexpat1 \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GEOTWIN_ROOT=/app \
    JOBS_REPO_ROOT=/app \
    CRON_REPO_ROOT=/app \
    JOBS_STATE_SUBDIR=.geotwin \
    CRON_STATE_SUBDIR=.geotwin

COPY requirements.txt requirements-constraints.txt ./
COPY scripts/install-python-deps.sh scripts/
COPY . .

RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir "torch>=2.2" --index-url https://download.pytorch.org/whl/cpu \
    && chmod +x scripts/install-python-deps.sh docker/app/bootstrap.sh docker/app/entrypoint.sh \
    && PYTHONPATH= INSTALL_DEV=0 bash scripts/install-python-deps.sh \
    && mkdir -p /app/.geotwin

ENV PYTHONPATH=/app:/app/storage:/app/rest

HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=5 \
    CMD curl -fsS "http://127.0.0.1:${BACKEND_PORT:-8000}/health" || exit 1

ENTRYPOINT ["/app/docker/app/entrypoint.sh"]
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${BACKEND_PORT:-8000}"]