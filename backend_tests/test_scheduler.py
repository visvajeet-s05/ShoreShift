"""Scheduler auto-processing tests.

The scheduler must enqueue only scenes registered by the current discovery run.
Enqueuing the whole historical eligible backlog the first time auto_process is
enabled would flood the queue with old observations.
"""
from __future__ import annotations

import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.db.models import (
    AOIGeometry,
    Base,
    SatelliteProviderRecord,
    SatelliteScene,
    StudyArea,
)
from backend.workers import scheduler as scheduler_module

NOW = "2026-12-10T00:00:00+00:00"


def _make_scene(scene_id: str, scene_db_id: str) -> SatelliteScene:
    return SatelliteScene(
        id=scene_db_id,
        provider_id="prov-test",
        collection_id="sentinel-2-l2a",
        study_area_id="T1",
        scene_id=scene_id,
        sensor="sentinel-2",
        acquisition_time=NOW,
        eligibility_status="ELIGIBLE",
        processing_status="DISCOVERED",
        created_at=NOW,
        updated_at=NOW,
    )


@pytest.fixture()
def session_factory(tmp_path):
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'scheduler.sqlite').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    with factory() as db:
        db.add(
            SatelliteProviderRecord(
                id="prov-test",
                name="Test provider",
                provider_type="stac",
                stac_url="https://example.test/stac",
            )
        )
        db.add(
            StudyArea(
                id="T1",
                name="Scheduler Test Site",
                latitude=13.0,
                longitude=80.3,
                environment_type="sandy beach",
                suitability_confirmed=0,
                created_at=NOW,
            )
        )
        db.add(
            AOIGeometry(
                id="aoi-T1",
                study_area_id="T1",
                version=1,
                kind="aoi",
                geojson_text=json.dumps({"type": "Polygon", "coordinates": []}),
                bbox_minx=80.29,
                bbox_miny=12.99,
                bbox_maxx=80.31,
                bbox_maxy=13.01,
                is_active=True,
                monitoring_enabled=True,
                auto_process=True,
                schedule_interval_minutes=60,
                created_at=NOW,
            )
        )
        # Historical backlog: eligible but already registered before this run.
        db.add(_make_scene("HISTORICAL_SCENE", "scn-old"))
        db.commit()
    return factory


def _fake_discovery(scene_id: str, scene_db_id: str):
    def discover(db, study_area_id, **kwargs):
        db.add(_make_scene(scene_id, scene_db_id))
        db.commit()
        return {
            "discovery_run_id": f"disc-{scene_db_id}",
            "study_area_id": study_area_id,
            "scenes_found": 1,
            "new_scenes": 1,
            "eligible_scenes": 1,
            "provider_errors": {},
        }

    return discover


def test_auto_process_enqueues_only_scenes_from_the_current_run(
    session_factory, monkeypatch
):
    enqueued: list[str] = []

    monkeypatch.setattr(scheduler_module, "SessionLocal", session_factory)
    monkeypatch.setattr(
        scheduler_module.catalogue_service,
        "discover_for_study_area",
        _fake_discovery("FRESH_SCENE", "scn-new"),
    )

    def fake_enqueue(db, study_area_id, scene_db_id, **kwargs):
        enqueued.append(scene_db_id)
        return {"id": f"job-{scene_db_id}"}, True

    monkeypatch.setattr(scheduler_module, "enqueue_scene_job", fake_enqueue)

    results = scheduler_module.NearRealTimeScheduler().run_due_discoveries(force_all=True)

    assert enqueued == ["scn-new"], "historical eligible scenes must not be enqueued"
    assert results[0]["jobs_queued"] == 1


def test_auto_process_disabled_registers_scenes_without_queueing(
    session_factory, monkeypatch
):
    calls: list[str] = []

    monkeypatch.setattr(scheduler_module, "SessionLocal", session_factory)
    monkeypatch.setattr(
        scheduler_module.catalogue_service,
        "discover_for_study_area",
        _fake_discovery("FRESH_SCENE_2", "scn-new-2"),
    )

    def fake_enqueue(*args, **kwargs):
        calls.append("called")
        return {}, False

    monkeypatch.setattr(scheduler_module, "enqueue_scene_job", fake_enqueue)

    with session_factory() as db:
        aoi = db.query(AOIGeometry).filter(AOIGeometry.id == "aoi-T1").first()
        aoi.auto_process = False
        db.commit()

    results = scheduler_module.NearRealTimeScheduler().run_due_discoveries(force_all=True)

    assert calls == []
    assert results[0]["jobs_queued"] == 0
