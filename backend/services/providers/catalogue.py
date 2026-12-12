"""Satellite Catalogue Service, Asset Resolver, Download Manager, and Observation Validator."""
from __future__ import annotations

import hashlib
import json
import secrets
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

from sqlalchemy.orm import Session

from backend.config import settings
from backend.db.models import (
    AOIGeometry,
    DiscoveryRun,
    QualityWarning,
    SatelliteAsset,
    SatelliteProviderRecord,
    SatelliteScene,
    StudyArea,
)
from backend.services.providers.base import ProviderHealth, SatelliteProvider, STACScene, utc_now_iso
from backend.services.providers.landsat import LandsatProvider
from backend.services.providers.sentinel2 import Sentinel2Provider
from backend.storage import confine_path, ensure_storage_tree, sha256_file
from pipeline.shoreline import core


class ObservationValidator:
    """Validates discovered STAC observations against AOI coverage, cloud cover, and required bands."""

    @staticmethod
    def compute_aoi_coverage(scene_bbox: list[float] | None, aoi_bbox: tuple[float, float, float, float]) -> float | None:
        if not scene_bbox or len(scene_bbox) < 4:
            return None
        area = (aoi_bbox[2] - aoi_bbox[0]) * (aoi_bbox[3] - aoi_bbox[1])
        if area <= 0:
            return 0.0
        ix = max(0.0, min(scene_bbox[2], aoi_bbox[2]) - max(scene_bbox[0], aoi_bbox[0]))
        iy = max(0.0, min(scene_bbox[3], aoi_bbox[3]) - max(scene_bbox[1], aoi_bbox[1]))
        return round((ix * iy) / area, 4)

    @classmethod
    def validate_scene(
        cls,
        scene: STACScene,
        aoi_bbox: tuple[float, float, float, float],
        max_cloud_pct: float,
        min_aoi_coverage: float,
        required_index: str = "MNDWI",
    ) -> tuple[bool, str | None, float | None]:
        cov = cls.compute_aoi_coverage(scene.bbox, aoi_bbox)
        if cov is not None and cov < min_aoi_coverage:
            return False, f"AOI coverage {cov:.1%} below minimum {min_aoi_coverage:.0%}", cov

        if scene.cloud_cover_pct is not None and scene.cloud_cover_pct > max_cloud_pct:
            return False, f"Scene cloud cover {scene.cloud_cover_pct:.1f}% exceeds {max_cloud_pct:.1f}%", cov

        needed = set(core.INDEX_REQUIREMENTS.get(required_index, ("green", "swir1")))
        missing = sorted(needed - set(scene.assets.keys()))
        if missing:
            return False, f"Missing required spectral bands for {required_index}: {','.join(missing)}", cov

        accessible = [scene.assets[k].is_accessible for k in needed]
        if not all(accessible):
            return False, "Assets require provider credentials not yet configured in environment", cov

        return True, None, cov


class SatelliteAssetResolver:
    """Resolves provider asset URLs into readable HTTPS/COG hrefs or local cached files."""

    def __init__(self, providers: dict[str, SatelliteProvider]) -> None:
        self.providers = providers

    def resolve(self, provider_id: str, asset_href: str, asset_key: str) -> str:
        from backend.services.providers.base import STACAsset

        prov = self.providers.get(provider_id)
        if not prov:
            return core.sign_href(asset_href)
        return prov.resolve_asset_href(STACAsset(key=asset_key, href=asset_href))


class SatelliteDownloadManager:
    """Checks remote COG availability or downloads local asset copies with checksum tracking."""

    def __init__(self, resolver: SatelliteAssetResolver) -> None:
        self.resolver = resolver

    def verify_remote_asset(self, provider_id: str, asset_href: str, asset_key: str) -> tuple[bool, str]:
        resolved = self.resolve_for_read(provider_id, asset_href, asset_key)
        try:
            req = urllib.request.Request(
                resolved,
                headers={"Range": "bytes=0-1023", "User-Agent": "ShoreShift-Operational/1.0"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                chunk = resp.read(1024)
                return len(chunk) > 0, resolved
        except Exception as exc:
            return False, str(exc)

    def resolve_for_read(self, provider_id: str, asset_href: str, asset_key: str) -> str:
        return self.resolver.resolve(provider_id, asset_href, asset_key)

    def download_asset(self, provider_id: str, scene_id: str, asset_key: str, asset_href: str) -> tuple[Path, str, int]:
        root = ensure_storage_tree()
        resolved = self.resolve_for_read(provider_id, asset_href, asset_key)
        safe_scene = "".join(c if c.isalnum() or c in "._-" else "_" for c in scene_id)
        dest = confine_path(root / "satellite" / safe_scene / f"{asset_key}.tif", root)
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(resolved, headers={"User-Agent": "ShoreShift-Operational/1.0"})
        with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as out:
            while True:
                buf = resp.read(1024 * 256)
                if not buf:
                    break
                out.write(buf)
        return dest, sha256_file(dest), dest.stat().st_size


class SatelliteCatalogueService:
    """Orchestrates multi-provider STAC discovery, duplicate detection, and DB scene registration."""

    def __init__(self) -> None:
        self.s2 = Sentinel2Provider()
        self.ls = LandsatProvider()
        self.providers: dict[str, SatelliteProvider] = {
            self.s2.provider_id: self.s2,
            self.ls.provider_id: self.ls,
        }
        self.resolver = SatelliteAssetResolver(self.providers)
        self.download_manager = SatelliteDownloadManager(self.resolver)

    def check_all_providers(self, db: Session) -> list[dict]:
        results: list[dict] = []
        now = utc_now_iso()
        for pid, prov in self.providers.items():
            health: ProviderHealth = prov.health_check()
            rec = db.query(SatelliteProviderRecord).filter(SatelliteProviderRecord.id == pid).first()
            if rec:
                rec.status = health.status
                rec.auth_configured = health.auth_configured
                rec.last_checked_at = now
                if health.status in ("AVAILABLE", "DEGRADED"):
                    rec.last_success_at = now
                    rec.last_error = health.error
                else:
                    rec.last_error = health.error
            results.append(
                {
                    "provider_id": health.provider_id,
                    "name": health.name,
                    "status": health.status,
                    "stac_url": health.stac_url,
                    "auth_configured": health.auth_configured,
                    "latency_ms": health.latency_ms,
                    "error": health.error,
                    "checked_at": health.checked_at,
                }
            )
        db.commit()
        return results

    def discover_for_study_area(
        self,
        db: Session,
        study_area_id: str,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
        sensors: Iterable[str] | None = None,
        max_cloud_pct: float | None = None,
        min_aoi_coverage: float | None = None,
        trigger_type: str = "manual",
        limit: int = 50,
    ) -> dict:
        sa = db.query(StudyArea).filter(StudyArea.id == study_area_id).first()
        if not sa:
            raise ValueError(f"Study area '{study_area_id}' not found.")

        aoi = (
            db.query(AOIGeometry)
            .filter(AOIGeometry.study_area_id == study_area_id, AOIGeometry.is_active.is_(True))
            .order_by(AOIGeometry.version.desc())
            .first()
        )
        if not aoi:
            raise ValueError(f"No active AOI geometry configured for study area '{study_area_id}'.")

        bbox = (aoi.bbox_minx, aoi.bbox_miny, aoi.bbox_maxx, aoi.bbox_maxy)
        now_dt = datetime.now(timezone.utc)
        eff_end = end_date or aoi.date_end or now_dt.strftime("%Y-%m-%d")
        eff_start = start_date or aoi.date_start or (now_dt - timedelta(days=90)).strftime("%Y-%m-%d")
        eff_cloud = max_cloud_pct if max_cloud_pct is not None else aoi.max_cloud_pct
        eff_cov = min_aoi_coverage if min_aoi_coverage is not None else aoi.min_aoi_coverage

        if sensors is None:
            try:
                sensor_list = json.loads(aoi.sensors_json or '["sentinel-2","landsat-8","landsat-9"]')
            except Exception:
                sensor_list = ["sentinel-2", "landsat-8", "landsat-9"]
        else:
            sensor_list = list(sensors)

        want_s2 = any("sentinel" in s.lower() for s in sensor_list)
        want_ls = any("landsat" in s.lower() for s in sensor_list)
        ls_platforms = [s.lower() for s in sensor_list if "landsat" in s.lower()] or ["landsat-8", "landsat-9"]

        # End the read transaction before any slow catalogue I/O. Holding a
        # SQLite transaction open across HTTP calls blocks every other writer
        # (logins, audit events, job updates) for the duration of the search.
        db.rollback()

        discovered: list[STACScene] = []
        provider_errors: dict[str, str] = {}
        provider_status: dict[str, tuple[str, str | None]] = {}

        if want_s2:
            try:
                discovered.extend(self.s2.search(bbox, eff_start, eff_end, eff_cloud, limit=limit))
                provider_status[self.s2.provider_id] = ("AVAILABLE", None)
            except Exception as exc:
                provider_errors[self.s2.provider_id] = str(exc)
                provider_status[self.s2.provider_id] = ("UNAVAILABLE", str(exc))

        if want_ls:
            try:
                discovered.extend(
                    self.ls.search(bbox, eff_start, eff_end, eff_cloud, limit=limit, platforms=ls_platforms)
                )
                provider_status[self.ls.provider_id] = ("AVAILABLE", None)
            except Exception as exc:
                provider_errors[self.ls.provider_id] = str(exc)
                provider_status[self.ls.provider_id] = ("UNAVAILABLE", str(exc))

        # Short write transaction: record the run, provider health and scenes.
        run = DiscoveryRun(
            id=f"disc-{secrets.token_hex(6)}",
            study_area_id=study_area_id,
            trigger_type=trigger_type,
            status="RUNNING",
            started_at=utc_now_iso(),
        )
        db.add(run)
        db.flush()
        for pid, (status_str, err) in provider_status.items():
            self._mark_provider(db, pid, status_str, err)

        new_count = 0
        eligible_count = 0
        registered_scenes: list[SatelliteScene] = []
        now_iso = utc_now_iso()

        for sc in discovered:
            eligible, reason, cov = ObservationValidator.validate_scene(
                sc, bbox, max_cloud_pct=eff_cloud, min_aoi_coverage=eff_cov, required_index="MNDWI"
            )
            if eligible:
                eligible_count += 1

            checksum = hashlib.sha256(
                f"{sc.provider_id}|{sc.scene_id}|{sc.acquisition_time}".encode("utf-8")
            ).hexdigest()[:24]

            existing = (
                db.query(SatelliteScene)
                .filter(
                    SatelliteScene.study_area_id == study_area_id,
                    SatelliteScene.provider_id == sc.provider_id,
                    SatelliteScene.scene_id == sc.scene_id,
                )
                .first()
            )
            if existing:
                # Update metadata if not yet processed, preserving processing_status
                existing.cloud_cover_pct = sc.cloud_cover_pct
                existing.aoi_coverage_frac = cov
                existing.eligibility_status = "ELIGIBLE" if eligible else "REJECTED"
                existing.rejection_reason = reason
                existing.updated_at = now_iso
                registered_scenes.append(existing)
                continue

            new_count += 1
            sc_row = SatelliteScene(
                id=f"scn-{secrets.token_hex(6)}",
                provider_id=sc.provider_id,
                collection_id=sc.collection_id,
                study_area_id=study_area_id,
                scene_id=sc.scene_id,
                sensor=sc.sensor,
                acquisition_time=sc.acquisition_time,
                catalogue_publication_time=sc.catalogue_publication_time,
                data_availability_time=sc.data_availability_time,
                cloud_cover_pct=sc.cloud_cover_pct,
                aoi_coverage_frac=cov,
                bbox_json=json.dumps(sc.bbox) if sc.bbox else None,
                footprint_geojson=json.dumps(sc.footprint_geojson) if sc.footprint_geojson else None,
                crs=sc.crs,
                boa_offset_applied=sc.boa_offset_applied,
                checksum=checksum,
                eligibility_status="ELIGIBLE" if eligible else "REJECTED",
                rejection_reason=reason,
                download_status="REMOTE_COG" if eligible else "UNAVAILABLE",
                processing_status="DISCOVERED",
                extra_json=json.dumps(sc.extra, default=str),
                created_at=now_iso,
                updated_at=now_iso,
            )
            db.add(sc_row)
            db.flush()

            for ak, asset in sc.assets.items():
                db.add(
                    SatelliteAsset(
                        id=f"ast-{secrets.token_hex(6)}",
                        satellite_scene_id=sc_row.id,
                        asset_key=ak,
                        href=asset.href,
                        media_type=asset.media_type,
                        is_available=asset.is_accessible,
                    )
                )

            if not eligible and reason:
                db.add(
                    QualityWarning(
                        id=f"wrn-{secrets.token_hex(6)}",
                        study_area_id=study_area_id,
                        scene_db_id=sc_row.id,
                        severity="INFO",
                        warning_code="SCENE_DISCOVERY_REJECTED",
                        message=f"{sc.scene_id}: {reason}",
                        details_json=json.dumps({"scene_id": sc.scene_id, "sensor": sc.sensor, "reason": reason}),
                        created_at=now_iso,
                    )
                )
            registered_scenes.append(sc_row)

        aoi.last_discovery_at = now_iso
        run.scenes_found = len(discovered)
        run.new_scenes = new_count
        run.eligible_scenes = eligible_count
        run.provider_errors_json = json.dumps(provider_errors)
        run.status = "PARTIAL" if provider_errors and discovered else ("FAILED" if provider_errors else "COMPLETED")
        run.completed_at = now_iso
        db.commit()

        return {
            "discovery_run_id": run.id,
            "study_area_id": study_area_id,
            "date_window": [eff_start, eff_end],
            "scenes_found": len(discovered),
            "new_scenes": new_count,
            "eligible_scenes": eligible_count,
            "provider_errors": provider_errors,
            "message": (
                "NO NEW SUITABLE OBSERVATION AVAILABLE"
                if eligible_count == 0
                else f"Found {eligible_count} eligible scene(s) ({new_count} newly registered)."
            ),
        }

    @staticmethod
    def _mark_provider(db: Session, provider_id: str, status: str, err: str | None) -> None:
        now = utc_now_iso()
        rec = db.query(SatelliteProviderRecord).filter(SatelliteProviderRecord.id == provider_id).first()
        if rec:
            rec.status = status
            rec.last_checked_at = now
            if status == "AVAILABLE":
                rec.last_success_at = now
                rec.last_error = None
            else:
                rec.last_error = err


catalogue_service = SatelliteCatalogueService()
