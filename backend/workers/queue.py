"""Persistent DB-backed job queue and worker pool with restart recovery and backoff."""
from __future__ import annotations

import json
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from backend.config import settings
from backend.db.models import (
    ProcessingConfiguration,
    ProcessingJob,
    QualityWarning,
    SatelliteScene,
)
from backend.db.session import SessionLocal
from backend.services.pipeline_runner import PIPELINE_STAGES, execute_processing_job

ACTIVE_STATES = {
    "QUEUED",
    "DISCOVERING",
    "DOWNLOADING",
    "VALIDATING",
    "PROCESSING",
    "EXTRACTING",
    "COMPARING",
    "ANALYSING",
    "VALIDATING_OUTPUT",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def enqueue_scene_job(
    db: Session,
    *,
    study_area_id: str,
    scene_db_id: str,
    config_id: str | None = None,
    priority: int = 5,
    triggered_by: str = "manual",
    force: bool = False,
) -> tuple[ProcessingJob, bool]:
    """Queue a processing job for a scene, preventing duplicate identical jobs."""
    sc = db.query(SatelliteScene).filter(SatelliteScene.id == scene_db_id).first()
    if not sc:
        raise ValueError(f"Satellite scene '{scene_db_id}' not found.")

    cfg = (
        db.query(ProcessingConfiguration).filter(ProcessingConfiguration.id == config_id).first()
        if config_id
        else db.query(ProcessingConfiguration).filter(ProcessingConfiguration.is_active.is_(True)).first()
    )
    if not cfg:
        raise ValueError("No active processing configuration found.")

    dedup_key = f"{study_area_id}|{sc.id}|{cfg.version}"
    if not force:
        existing = (
            db.query(ProcessingJob)
            .filter(
                ProcessingJob.dedup_key == dedup_key,
                ProcessingJob.status.in_(list(ACTIVE_STATES | {"COMPLETED", "COMPLETED_WITH_WARNINGS"})),
            )
            .order_by(ProcessingJob.queued_at.desc())
            .first()
        )
        if existing:
            return existing, False

    job = ProcessingJob(
        id=f"job-{secrets.token_hex(6)}",
        study_area_id=study_area_id,
        scene_db_id=sc.id,
        scene_ids_json=json.dumps([sc.scene_id]),
        sensor=sc.sensor,
        job_type="FULL_PIPELINE",
        config_id=cfg.id,
        config_version=cfg.version,
        status="QUEUED",
        current_stage="QUEUED",
        progress_pct=0,
        priority=priority,
        retry_count=0,
        max_retries=settings.max_job_retries,
        queued_at=_utc_now(),
        dedup_key=dedup_key,
        triggered_by=triggered_by,
    )
    db.add(job)
    sc.processing_status = "QUEUED"
    db.commit()
    return job, True


def retry_job(db: Session, job_id: str) -> ProcessingJob:
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise ValueError(f"Job '{job_id}' not found.")
    if job.status not in ("FAILED", "CANCELLED"):
        raise ValueError(f"Only FAILED or CANCELLED jobs can be retried (current status: {job.status}).")
    job.status = "QUEUED"
    job.current_stage = "QUEUED"
    job.progress_pct = 0
    job.error_code = None
    job.error_message = None
    job.next_retry_at = None
    job.cancel_requested = False
    job.worker_id = None
    job.queued_at = _utc_now()
    if job.scene_db_id:
        sc = db.query(SatelliteScene).filter(SatelliteScene.id == job.scene_db_id).first()
        if sc:
            sc.processing_status = "QUEUED"
    db.commit()
    return job


def cancel_job(db: Session, job_id: str) -> ProcessingJob:
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise ValueError(f"Job '{job_id}' not found.")
    if job.status in ("COMPLETED", "COMPLETED_WITH_WARNINGS", "CANCELLED"):
        return job
    if job.status == "QUEUED":
        job.status = "CANCELLED"
        job.current_stage = "CANCELLED"
        job.completed_at = _utc_now()
        if job.scene_db_id:
            sc = db.query(SatelliteScene).filter(SatelliteScene.id == job.scene_db_id).first()
            if sc:
                sc.processing_status = "CANCELLED"
    else:
        job.cancel_requested = True
    db.commit()
    return job


class WorkerPool:
    """In-process persistent worker pool (with restart recovery) for background jobs."""

    def __init__(self, concurrency: int | None = None) -> None:
        self.concurrency = max(1, concurrency or settings.worker_concurrency)
        self._stop_event = threading.Event()
        self._threads: list[threading.Thread] = []
        self._claim_lock = threading.Lock()
        self._worker_heartbeats: dict[str, str] = {}
        self._running = False

    def start(self) -> None:
        if self._running:
            return
        self._recover_interrupted_jobs()
        self._stop_event.clear()
        self._threads = []
        for idx in range(self.concurrency):
            wid = f"worker-{idx + 1}"
            t = threading.Thread(target=self._run_loop, args=(wid,), daemon=True, name=f"shoreshift-{wid}")
            t.start()
            self._threads.append(t)
        self._running = True

    def stop(self, timeout: float = 5.0) -> None:
        self._stop_event.set()
        for t in self._threads:
            t.join(timeout=timeout)
        self._running = False

    def status(self) -> dict:
        return {
            "running": self._running,
            "mode": "celery+redis" if settings.redis_url else "persistent-db-worker-pool",
            "concurrency": self.concurrency,
            "workers": [
                {"worker_id": wid, "last_heartbeat": hb, "alive": True}
                for wid, hb in sorted(self._worker_heartbeats.items())
            ],
        }

    def _recover_interrupted_jobs(self) -> None:
        """Re-queue any jobs left mid-flight when a previous process exited."""
        in_flight = list(ACTIVE_STATES - {"QUEUED"})
        with SessionLocal() as db:
            stuck = db.query(ProcessingJob).filter(ProcessingJob.status.in_(in_flight)).all()
            for j in stuck:
                j.status = "QUEUED"
                j.current_stage = "QUEUED (recovered after restart)"
                j.worker_id = None
                j.progress_pct = 0
            if stuck:
                db.commit()

    def _claim_next_job(self, worker_id: str) -> str | None:
        with self._claim_lock:
            now_iso = _utc_now()
            with SessionLocal() as db:
                candidates = (
                    db.query(ProcessingJob)
                    .filter(ProcessingJob.status == "QUEUED")
                    .order_by(ProcessingJob.priority.asc(), ProcessingJob.queued_at.asc())
                    .all()
                )
                for job in candidates:
                    if job.next_retry_at and job.next_retry_at > now_iso:
                        continue
                    job.status = "DISCOVERING"
                    job.worker_id = worker_id
                    job.started_at = job.started_at or now_iso
                    db.commit()
                    return job.id
        return None

    def _run_loop(self, worker_id: str) -> None:
        while not self._stop_event.is_set():
            self._worker_heartbeats[worker_id] = _utc_now()
            job_id = self._claim_next_job(worker_id)
            if not job_id:
                self._stop_event.wait(2.0)
                continue

            with SessionLocal() as db:
                job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                if not job:
                    continue
                try:
                    execute_processing_job(db, job)
                except InterruptedError as exc:
                    job.status = "CANCELLED"
                    job.current_stage = "CANCELLED"
                    job.error_message = str(exc)
                    job.completed_at = _utc_now()
                    db.commit()
                except Exception as exc:
                    job.retry_count += 1
                    err_str = f"{type(exc).__name__}: {exc}"
                    if job.retry_count < job.max_retries and "transient" in err_str.lower():
                        backoff_s = min(300, 15 * (2**job.retry_count))
                        job.status = "QUEUED"
                        job.next_retry_at = (datetime.now(timezone.utc) + timedelta(seconds=backoff_s)).isoformat()
                        job.error_message = f"Scheduled retry {job.retry_count}/{job.max_retries}: {err_str}"
                    else:
                        job.status = "FAILED"
                        job.error_code = type(exc).__name__
                        job.error_message = err_str
                        job.validation_status = "FAILED"
                        job.completed_at = _utc_now()
                        if job.scene_db_id:
                            sc = db.query(SatelliteScene).filter(SatelliteScene.id == job.scene_db_id).first()
                            if sc:
                                sc.processing_status = "FAILED"
                        db.add(
                            QualityWarning(
                                id=f"wrn-{secrets.token_hex(6)}",
                                study_area_id=job.study_area_id,
                                job_id=job.id,
                                scene_db_id=job.scene_db_id,
                                severity="CRITICAL",
                                warning_code="PROCESSING_JOB_FAILED",
                                message=err_str,
                                created_at=_utc_now(),
                            )
                        )
                    db.commit()


worker_pool = WorkerPool()
