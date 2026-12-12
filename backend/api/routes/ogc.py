"""OGC API Features compatible endpoints for ShoreShift geospatial collections."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from shapely.geometry import shape
from sqlalchemy.orm import Session

from backend.db.models import ExtractedShoreline, StudyArea, TransectRecord
from backend.db.session import get_db

router = APIRouter(prefix="/ogc", tags=["OGC API Features"])


@router.get("")
def ogc_landing(request: Request):
    base = str(request.base_url).rstrip("/")
    return {
        "title": "ShoreShift OGC API Features",
        "description": "Interoperable geospatial feature access for coastal study areas, extracted shorelines, and transects.",
        "links": [
            {"href": f"{base}/ogc", "rel": "self", "type": "application/json"},
            {"href": f"{base}/ogc/collections", "rel": "data", "type": "application/json"},
            {"href": f"{base}/openapi.json", "rel": "service-desc", "type": "application/vnd.oai.openapi+json;version=3.0"},
        ],
    }


@router.get("/collections")
def ogc_collections(request: Request):
    base = str(request.base_url).rstrip("/")
    cols = [
        ("study_areas", "Tamil Nadu Coastal Study Areas (AOIs)"),
        ("extracted_shorelines", "Satellite-Derived Operational Shorelines"),
        ("transects", "Shore-Normal Monitoring Transects"),
    ]
    return {
        "collections": [
            {
                "id": cid,
                "title": title,
                "crs": ["http://www.opengis.net/def/crs/OGC/1.3/CRS84"],
                "links": [
                    {"href": f"{base}/ogc/collections/{cid}/items", "rel": "items", "type": "application/geo+json"}
                ],
            }
            for cid, title in cols
        ]
    }


def _in_bbox(geom_dict: dict, bbox: tuple[float, float, float, float] | None) -> bool:
    if not bbox:
        return True
    try:
        minx, miny, maxx, maxy = shape(geom_dict).bounds
        return not (maxx < bbox[0] or minx > bbox[2] or maxy < bbox[1] or miny > bbox[3])
    except Exception:
        return False


@router.get("/collections/{collection_id}/items")
def ogc_collection_items(
    collection_id: str,
    bbox: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    parsed_bbox = None
    if bbox:
        try:
            parts = [float(x) for x in bbox.split(",")]
            if len(parts) != 4:
                raise ValueError
            parsed_bbox = (parts[0], parts[1], parts[2], parts[3])
        except Exception as exc:
            raise HTTPException(status_code=400, detail="bbox must be minx,miny,maxx,maxy") from exc

    features: list[dict] = []
    if collection_id == "study_areas":
        for sa in db.query(StudyArea).all():
            if not sa.boundary_geojson:
                continue
            gj = json.loads(sa.boundary_geojson)
            geom = gj["geometry"] if gj.get("type") == "Feature" else gj
            if _in_bbox(geom, parsed_bbox):
                features.append(
                    {
                        "type": "Feature",
                        "id": sa.id,
                        "properties": {"id": sa.id, "name": sa.name, "environment_type": sa.environment_type},
                        "geometry": geom,
                    }
                )
    elif collection_id == "extracted_shorelines":
        for sh in db.query(ExtractedShoreline).order_by(ExtractedShoreline.acquisition_date.desc()).all():
            gj = json.loads(sh.geometry_geojson)
            for f in gj.get("features", []):
                if _in_bbox(f["geometry"], parsed_bbox):
                    f["id"] = sh.id
                    features.append(f)
    elif collection_id == "transects":
        for tr in db.query(TransectRecord).all():
            f = json.loads(tr.geojson_text)
            if _in_bbox(f["geometry"], parsed_bbox):
                f["id"] = tr.id
                features.append(f)
    else:
        raise HTTPException(status_code=404, detail=f"Unknown OGC collection '{collection_id}'")

    sliced = features[offset : offset + limit]
    return {
        "type": "FeatureCollection",
        "numberMatched": len(features),
        "numberReturned": len(sliced),
        "features": sliced,
    }
