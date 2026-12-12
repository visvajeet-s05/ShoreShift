# syntax=docker/dockerfile:1
# ---------------------------------------------------------------------------
# Stage 1: build the operational React console with Vite.
# ---------------------------------------------------------------------------
FROM node:22-alpine AS web

WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html tsconfig.json vite.config.ts ./
COPY src ./src
RUN npm run build

# ---------------------------------------------------------------------------
# Stage 2: Python runtime serving the API and the built console.
# ---------------------------------------------------------------------------
FROM python:3.14-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# libgomp1 is required by the numpy/scipy wheels; curl backs the healthcheck.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-api.txt ./
RUN pip install --no-cache-dir -r requirements-api.txt

COPY backend ./backend
COPY pipeline ./pipeline
COPY config ./config
COPY scripts ./scripts
COPY --from=web /web/dist ./dist

# Runtime state lives on mounted volumes; the image itself stays read-mostly.
RUN groupadd --system shoreshift \
    && useradd --system --gid shoreshift --create-home shoreshift \
    && mkdir -p /app/data /app/storage \
    && chown -R shoreshift:shoreshift /app

USER shoreshift

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health >/dev/null || exit 1

# One uvicorn worker: the embedded DB worker pool owns processing concurrency
# and a single scheduler process must be the only discovery loop.
CMD ["uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
