"""Near-real-time scheduled satellite observation discovery & auto-processing service."""
from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone

from backend.config import settings
from backend.db.models import AOIGeometry, SatelliteScene
from backend.db.session import SessionLocal
from backend.services.providers.catalogue import catalogue_service
from backend.workers.queue import enqueue_scene_job


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DiscoveryAlreadyRunning(RuntimeError):
    """Raised when a discovery run is requested while another run is in progress."""


class NearRealTimeScheduler:
    """Polls active AOIs on their configured schedule and discovers new satellite observations."""

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._running = False
        self._run_lock = threading.Lock()
        self.last_tick_at: str | None = None
        self.last_error: str | None = None

    def start(self) -> None:
        if self._running:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="shoreshift-nrt-scheduler")
        self._thread.start()
        self._running = True

    def stop(self, timeout: float = 5.0) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=timeout)
        self._running = False

    def status(self) -> dict:
        return {
            "running": self._running,
            "poll_interval_seconds": settings.scheduler_poll_seconds,
            "last_tick_at": self.last_tick_at,
            "last_error": self.last_error,
        }

    def run_due_discoveries(self, force_all: bool = False) -> list[dict]:
        # A discovery run holds provider connections and a write transaction per
        # site, so concurrent runs (manual trigger + scheduled tick) must not
        # stack: they multiply provider load and SQLite lock contention.
        if not self._run_lock.acquire(blocking=False):
            raise DiscoveryAlreadyRunning(
                "A discovery run is already in progress; retry when it completes"
            )
        try:
            return self._run_due_discoveries_locked(force_all=force_all)
        finally:
            self._run_lock.release()

    def _run_due_discoveries_locked(self, force_all: bool = False) -> list[dict]:
        now = _utc_now()
        self.last_tick_at = now.isoformat()
        results: list[dict] = []

        # Phase 1: read the due AOIs and close the session immediately. No
        # network I/O may happen while a transaction is open.
        due_aois: list[dict] = []
        with SessionLocal() as db:
            aois = (
                db.query(AOIGeometry)
                .filter(AOIGeometry.is_active.is_(True), AOIGeometry.monitoring_enabled.is_(True))
                .all()
            )
            for aoi in aois:
                due = force_all or aoi.last_discovery_at is None
                if not due and aoi.last_discovery_at:
                    try:
                        last_dt = datetime.fromisoformat(aoi.last_discovery_at.replace("Z", "+00:00"))
                        due = (now - last_dt) >= timedelta(minutes=aoi.schedule_interval_minutes)
                    except Exception:
                        due = True
                if not due:
                    continue
                due_aois.append(
                    {
                        "study_area_id": aoi.study_area_id,
                        "auto_process": bool(aoi.auto_process),
                        "processing_priority": aoi.processing_priority,
                    }
                )

        # Phase 2: discover per AOI in its own short-lived session.
        for spec in due_aois:
            try:
                with SessionLocal() as db:
                    # Snapshot before discovery so auto-processing only enqueues
                    # scenes that this run actually registered. Without this, the
                    # first run after enabling auto_process would flood the queue
                    # with the whole historical eligible backlog.
                    known_scene_ids = {
                        row[0]
                        for row in db.query(SatelliteScene.id)
                        .filter(SatelliteScene.study_area_id == spec["study_area_id"])
                        .all()
                    }

                    res = catalogue_service.discover_for_study_area(
                        db,
                        spec["study_area_id"],
                        trigger_type="scheduled",
                        limit=25,
                    )
                    queued = 0
                    if spec["auto_process"] and res["eligible_scenes"] > 0:
                        eligible_q = db.query(SatelliteScene).filter(
                            SatelliteScene.study_area_id == spec["study_area_id"],
                            SatelliteScene.eligibility_status == "ELIGIBLE",
                            SatelliteScene.processing_status == "DISCOVERED",
                        )
                        if known_scene_ids:
                            eligible_q = eligible_q.filter(
                                ~SatelliteScene.id.in_(known_scene_ids)
                            )
                        for sc in eligible_q.all():
                            _, created = enqueue_scene_job(
                                db,
                                study_area_id=spec["study_area_id"],
                                scene_db_id=sc.id,
                                priority=spec["processing_priority"],
                                triggered_by="scheduler",
                            )
                            if created:
                                queued += 1
                    res["jobs_queued"] = queued
                    results.append(res)
            except Exception as exc:
                self.last_error = str(exc)
                results.append({"study_area_id": spec["study_area_id"], "error": str(exc)})
        return results

    def _loop(self) -> None:
        # Wait briefly on startup before first scheduled check
        self._stop_event.wait(10.0)
        while not self._stop_event.is_set():
            try:
                self.run_due_discoveries(force_all=False)
                self.last_error = None
            except DiscoveryAlreadyRunning:
                # A manual trigger is in flight; the next tick will pick up
                # whatever it discovered. This is not an error condition.
                pass
            except Exception as exc:
                self.last_error = str(exc)
            self._stop_event.wait(max(30, settings.scheduler_poll_seconds))


nrt_scheduler = NearRealTimeScheduler()
