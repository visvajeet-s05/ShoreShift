"""Landsat Collection 2 STAC adapter: USGS LandsatLook STAC + Planetary Computer COG SAS signing."""
from __future__ import annotations

import time
import urllib.parse
from typing import Iterable

from backend.config import settings
from backend.services.providers.base import (
    ProviderHealth,
    SatelliteProvider,
    STACAsset,
    STACScene,
    http_json_request,
    utc_now_iso,
)

LANDSAT_ASSET_MAP = {
    "blue": "blue",
    "green": "green",
    "red": "red",
    "nir": "nir08",
    "swir1": "swir16",
    "swir2": "swir22",
    "qa": "qa_pixel",
}


class LandsatProvider(SatelliteProvider):
    provider_id = "prov-landsat-usgs-pc"
    name = "USGS LandsatLook + Planetary Computer C2 L2"
    sensor_family = "landsat"

    def has_usgs_credentials(self) -> bool:
        return bool(settings.usgs_username and settings.usgs_token)

    def authenticate_usgs_m2m(self) -> str | None:
        """Authenticate against USGS M2M API using application token from environment."""
        if not self.has_usgs_credentials():
            return None
        res = http_json_request(
            f"{settings.usgs_m2m_url}/login-token",
            {"username": settings.usgs_username, "token": settings.usgs_token},
            timeout=20,
            attempts=2,
        )
        if res.get("errorCode"):
            raise RuntimeError(f"USGS M2M auth error: {res.get('errorMessage')}")
        return res.get("data")

    def health_check(self) -> ProviderHealth:
        t0 = time.time()
        usgs_ok = False
        pc_ok = False
        errors: list[str] = []

        try:
            http_json_request(f"{settings.usgs_stac_url}/collections/landsat-c2l2-sr", timeout=10, attempts=2)
            usgs_ok = True
        except Exception as exc:
            errors.append(f"USGS STAC: {exc}")

        try:
            http_json_request(f"{settings.planetary_computer_url}/collections/landsat-c2-l2", timeout=10, attempts=2)
            pc_ok = True
        except Exception as exc:
            errors.append(f"Planetary Computer STAC: {exc}")

        latency = int((time.time() - t0) * 1000)
        if usgs_ok and pc_ok:
            status = "AVAILABLE"
        elif usgs_ok or pc_ok:
            status = "DEGRADED"
        else:
            status = "UNAVAILABLE"

        return ProviderHealth(
            provider_id=self.provider_id,
            name=self.name,
            status=status,
            stac_url=settings.usgs_stac_url,
            auth_configured=self.has_usgs_credentials(),
            latency_ms=latency,
            error="; ".join(errors) if errors else None,
            checked_at=utc_now_iso(),
        )

    def _paginate_stac(self, url: str, body: dict, max_pages: int) -> list[dict]:
        feats: list[dict] = []
        page = http_json_request(url, body, timeout=25, attempts=3)
        feats.extend(page.get("features", []))
        pages = 1
        while pages < max_pages:
            nxt = next((l for l in page.get("links", []) if l.get("rel") == "next"), None)
            if not nxt or not nxt.get("href"):
                break
            method = (nxt.get("method") or "GET").upper()
            try:
                page = http_json_request(
                    nxt["href"],
                    nxt.get("body") or {} if method == "POST" else None,
                    timeout=25,
                    attempts=2,
                )
            except Exception:
                break
            feats.extend(page.get("features", []))
            pages += 1
        return feats

    def search(
        self,
        bbox: tuple[float, float, float, float],
        start_date: str,
        end_date: str,
        max_cloud_pct: float = 30.0,
        limit: int = 50,
        max_pages: int = 5,
        platforms: Iterable[str] = ("landsat-8", "landsat-9", "landsat-7", "landsat-5"),
    ) -> list[STACScene]:
        dt_range = f"{start_date}T00:00:00Z/{end_date}T23:59:59Z"
        wanted = {p.lower() for p in platforms}
        scenes_by_id: dict[str, STACScene] = {}

        # 1. Planetary Computer STAC (publicly readable SAS-signed Landsat C2 L2 COGs)
        try:
            pc_body = {
                "collections": ["landsat-c2-l2"],
                "bbox": list(bbox),
                "datetime": dt_range,
                "limit": min(limit, 200),
                "query": {"eo:cloud_cover": {"lt": max_cloud_pct}},
            }
            for f in self._paginate_stac(f"{settings.planetary_computer_url}/search", pc_body, max_pages):
                props = f.get("properties", {})
                platform = str(props.get("platform", "")).lower()
                if platform not in wanted:
                    continue
                raw_assets = f.get("assets", {})
                assets = {}
                for k, ak in LANDSAT_ASSET_MAP.items():
                    if ak in raw_assets and raw_assets[ak].get("href"):
                        assets[k] = STACAsset(
                            key=k,
                            href=raw_assets[ak]["href"],
                            media_type=raw_assets[ak].get("type"),
                            requires_auth=False,
                            is_accessible=True,
                        )
                acq = props.get("datetime", "")
                pub = props.get("created") or props.get("updated")
                scenes_by_id[f["id"]] = STACScene(
                    provider_id=self.provider_id,
                    provider_name="Planetary Computer (Landsat C2 L2)",
                    collection_id="landsat-c2-l2",
                    scene_id=f["id"],
                    sensor=platform,
                    acquisition_time=acq,
                    catalogue_publication_time=pub,
                    data_availability_time=pub or acq,
                    cloud_cover_pct=props.get("eo:cloud_cover"),
                    bbox=f.get("bbox"),
                    footprint_geojson=f.get("geometry"),
                    crs=f"EPSG:{props['proj:epsg']}" if props.get("proj:epsg") else None,
                    boa_offset_applied=None,
                    assets=assets,
                    extra={
                        "source_catalogue": "planetary-computer",
                        "landsat:wrs_path": props.get("landsat:wrs_path"),
                        "landsat:wrs_row": props.get("landsat:wrs_row"),
                        "scene_bbox": f.get("bbox"),
                    },
                )
        except Exception:
            pass

        # 2. USGS LandsatLook STAC (official USGS Collection 2 Level-2 SR catalogue)
        try:
            usgs_body = {
                "collections": ["landsat-c2l2-sr"],
                "bbox": list(bbox),
                "datetime": dt_range,
                "limit": min(limit, 100),
                "query": {"eo:cloud_cover": {"lt": max_cloud_pct}},
            }
            for f in self._paginate_stac(f"{settings.usgs_stac_url}/search", usgs_body, max_pages=min(2, max_pages)):
                props = f.get("properties", {})
                platform = str(props.get("platform", "")).lower().replace("_", "-")
                if platform not in wanted:
                    continue
                # USGS STAC ID ends with _SR (e.g., LC08_L2SP_142051_20250227_20250304_02_T1_SR)
                # whereas PC ID is product ID without _SR and without processing date segment.
                acq = props.get("datetime", "")
                wrs = f"{props.get('landsat:wrs_path', '')}{props.get('landsat:wrs_row', '')}"
                matched_pc = next(
                    (
                        sc
                        for sc in scenes_by_id.values()
                        if sc.acquisition_time[:10] == acq[:10]
                        and sc.sensor == platform
                        and f"{sc.extra.get('landsat:wrs_path', '')}{sc.extra.get('landsat:wrs_row', '')}" == wrs
                    ),
                    None,
                )
                pub = props.get("created") or props.get("updated")
                if matched_pc:
                    matched_pc.extra["usgs_scene_id"] = f["id"]
                    if pub:
                        matched_pc.catalogue_publication_time = pub
                    continue

                raw_assets = f.get("assets", {})
                assets = {}
                for k, ak in LANDSAT_ASSET_MAP.items():
                    if ak in raw_assets and raw_assets[ak].get("href"):
                        assets[k] = STACAsset(
                            key=k,
                            href=raw_assets[ak]["href"],
                            media_type=raw_assets[ak].get("type"),
                            requires_auth=True,
                            is_accessible=self.has_usgs_credentials(),
                        )
                scenes_by_id[f["id"]] = STACScene(
                    provider_id=self.provider_id,
                    provider_name="USGS LandsatLook (Landsat C2 L2)",
                    collection_id="landsat-c2l2-sr",
                    scene_id=f["id"],
                    sensor=platform,
                    acquisition_time=acq,
                    catalogue_publication_time=pub,
                    data_availability_time=pub or acq,
                    cloud_cover_pct=props.get("eo:cloud_cover"),
                    bbox=f.get("bbox"),
                    footprint_geojson=f.get("geometry"),
                    crs=f"EPSG:{props['proj:epsg']}" if props.get("proj:epsg") else None,
                    boa_offset_applied=None,
                    assets=assets,
                    extra={
                        "source_catalogue": "usgs-landsatlook",
                        "landsat:wrs_path": props.get("landsat:wrs_path"),
                        "landsat:wrs_row": props.get("landsat:wrs_row"),
                        "scene_bbox": f.get("bbox"),
                    },
                )
        except Exception:
            if not scenes_by_id:
                raise

        out = list(scenes_by_id.values())
        out.sort(key=lambda s: s.acquisition_time, reverse=True)
        return out

    def resolve_asset_href(self, asset: STACAsset) -> str:
        href = asset.href
        if "blob.core.windows.net" in href and "sig=" not in href:
            signed = http_json_request(
                f"{settings.planetary_computer_sas_url}?" + urllib.parse.urlencode({"href": href}),
                timeout=20,
                attempts=3,
            )
            return signed["href"]
        return href
