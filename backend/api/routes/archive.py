"""Immutable Path C Research Archive routes."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from backend.services.research_archive import (
    get_archive_aois_geojson,
    get_archive_inventory,
    get_archive_site_detail,
    get_archive_summary,
)

router = APIRouter(prefix="/api/v1/archive", tags=["Research Archive (Path C)"])


@router.get("/summary")
def archive_summary():
    return get_archive_summary()


@router.get("/sites/{site_id}")
def archive_site_detail(site_id: str):
    try:
        return get_archive_site_detail(site_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/aois.geojson")
def archive_aois_geojson():
    return get_archive_aois_geojson()


@router.get("/inventory")
def archive_inventory(
    site_id: str | None = None,
    sensor: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    return get_archive_inventory(site_id=site_id, sensor=sensor, limit=limit, offset=offset)
