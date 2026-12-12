"""Optional Celery + Redis worker entrypoint for containerized distributed execution."""
from __future__ import annotations

import os

try:
    from celery import Celery
except ImportError:  # Celery is optional locally when running the persistent DB worker pool
    Celery = None  # type: ignore

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")

if Celery is not None:
    celery_app = Celery("shoreshift", broker=REDIS_URL, backend=REDIS_URL)
    celery_app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        task_routes={
            "shoreshift.discover_aoi": {"queue": "discovery"},
            "shoreshift.process_job": {"queue": "processing"},
        },
    )

    @celery_app.task(name="shoreshift.discover_aoi", bind=True, max_retries=3)
    def discover_aoi_task(self, study_area_id: str, start_date: str | None = None, end_date: str | None = None):
        from backend.db.session import SessionLocal
        from backend.services.providers.catalogue import catalogue_service

        with SessionLocal() as db:
            return catalogue_service.discover_for_study_area(
                db, study_area_id, start_date=start_date, end_date=end_date, trigger_type="scheduled"
            )

    @celery_app.task(name="shoreshift.process_job", bind=True, max_retries=3)
    def process_job_task(self, job_id: str):
        from backend.db.models import ProcessingJob
        from backend.db.session import SessionLocal
        from backend.services.pipeline_runner import execute_processing_job

        with SessionLocal() as db:
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if not job:
                return {"error": f"Job {job_id} not found"}
            execute_processing_job(db, job)
            return {"job_id": job.id, "status": job.status}
else:
    celery_app = None
