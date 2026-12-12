"""ShoreShift FastAPI Operational & Geospatial API Application."""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.security.auth import get_current_user

from backend.api.routes import (
    admin,
    archive,
    auth,
    catalogue,
    changes,
    comparisons,
    exports,
    jobs,
    ogc,
    reliability,
    shorelines,
    study_areas,
)
from backend.config import settings
from backend.db.migrations import run_migrations
from backend.db.session import check_db_health
from backend.storage import ensure_storage_tree
from backend.workers.queue import worker_pool
from backend.workers.scheduler import nrt_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("shoreshift.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_storage_tree()
    run_migrations()
    if settings.enable_embedded_worker:
        worker_pool.start()
        logger.info("Started embedded worker pool (concurrency=%d)", settings.worker_concurrency)
    if settings.enable_scheduler:
        nrt_scheduler.start()
        logger.info("Started near-real-time observation discovery scheduler")
    try:
        yield
    finally:
        nrt_scheduler.stop()
        worker_pool.stop()
        logger.info("Gracefully stopped ShoreShift workers and scheduler")


def create_app() -> FastAPI:
    AUTH_REQUIRED = [Depends(get_current_user)]
    app = FastAPI(
        title="ShoreShift Operational Coastal Monitoring API",
        description=(
            "Near-real-time, event-driven satellite shoreline monitoring API preserving "
            "the immutable Path C Tamil Nadu research archive (IMPLEMENTED_WITH_LIMITATIONS)."
        ),
        version="2.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    # Lightweight per-IP sliding window rate limiter
    rate_buckets: dict[str, deque[float]] = defaultdict(deque)

    @app.middleware("http")
    async def request_logging_and_rate_limit(request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        bucket = rate_buckets[client_ip]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= settings.rate_limit_per_minute and not request.url.path.startswith("/assets"):
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Try again shortly."})
        bucket.append(now)

        t0 = time.time()
        response = await call_next(request)
        ms = int((time.time() - t0) * 1000)
        if request.url.path.startswith("/api") or request.url.path.startswith("/ogc"):
            logger.info("%s %s -> %d (%dms)", request.method, request.url.path, response.status_code, ms)
        return response

    @app.get("/health")
    def root_health():
        db_h = check_db_health()
        return {
            "ok": db_h.get("ok", False),
            "service": "ShoreShift Operational API",
            "database": db_h,
            "workers": worker_pool.status(),
            "scheduler": nrt_scheduler.status(),
            "research_status": "IMPLEMENTED_WITH_LIMITATIONS",
        }

    # Every data router requires a bearer token. Enforcing it once here means a
    # new read endpoint cannot accidentally ship unauthenticated. Authentication
    # itself (login) and /health stay open.
    app.include_router(auth.router)
    app.include_router(study_areas.router, dependencies=AUTH_REQUIRED)
    app.include_router(catalogue.router, dependencies=AUTH_REQUIRED)
    app.include_router(jobs.router, dependencies=AUTH_REQUIRED)
    app.include_router(shorelines.router, dependencies=AUTH_REQUIRED)
    app.include_router(comparisons.router, dependencies=AUTH_REQUIRED)
    app.include_router(reliability.router, dependencies=AUTH_REQUIRED)
    app.include_router(changes.router, dependencies=AUTH_REQUIRED)
    app.include_router(exports.router, dependencies=AUTH_REQUIRED)
    app.include_router(archive.router, dependencies=AUTH_REQUIRED)
    app.include_router(admin.router, dependencies=AUTH_REQUIRED)
    app.include_router(ogc.router, dependencies=AUTH_REQUIRED)
    # Serve built Vite frontend if present (single-container or standalone Python prod mode)
    dist_dir = Path(settings.root_dir) / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa_fallback(full_path: str):
            if full_path.startswith(("api/", "ogc/", "docs", "openapi.json", "redoc")):
                return JSONResponse(status_code=404, content={"detail": "Endpoint not found."})
            candidate = (dist_dir / full_path).resolve()
            if full_path and dist_dir.resolve() in candidate.parents and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
