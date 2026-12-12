"""Sentinel-2 STAC adapter: Copernicus Data Space Ecosystem (CDSE) + Earth Search COG access."""
from __future__ import annotations

import time
import urllib.parse
import urllib.request
import json

from backend.config import settings
from backend.services.providers.base import (
    ProviderHealth,
    SatelliteProvider,
    STACAsset,
    STACScene,
    http_json_request,
    utc_now_iso,
)

EARTH_SEARCH_ASSET_MAP = {
    "blue": "blue",
    "green": "green",
    "red": "red",
    "nir": "nir",
    "swir1": "swir16",
    "swir2": "swir22",
    "scl": "scl",
}

CDSE_ASSET_MAP = {
    "blue": "B02_10m",
    "green": "B03_10m",
    "red": "B04_10m",
    "nir": "B08_10m",
    "swir1": "B11_20m",
    "swir2": "B12_20m",
    "scl": "SCL_20m",
}


class Sentinel2Provider(SatelliteProvider):
    provider_id = "prov-sentinel2-cdse-es"
    name = "Copernicus CDSE + Earth Search Sentinel-2"
    sensor_family = "sentinel-2"

    def __init__(self) -> None:
        self._cdse_token: str | None = None
        self._cdse_token_expires_at: float = 0.0

    def has_cdse_credentials(self) -> bool:
        return bool(
            (settings.cdse_client_id and settings.cdse_client_secret)
            or (settings.cdse_username and settings.cdse_password)
        )

    def get_cdse_access_token(self) -> str | None:
        if not self.has_cdse_credentials():
            return None
        if self._cdse_token and time.time() < self._cdse_token_expires_at - 30:
            return self._cdse_token

        form: dict[str, str]
        if settings.cdse_client_id and settings.cdse_client_secret:
            form = {
                "grant_type": "client_credentials",
                "client_id": settings.cdse_client_id,
                "client_secret": settings.cdse_client_secret,
            }
        else:
            form = {
                "grant_type": "password",
                "client_id": "cdse-public",
                "username": settings.cdse_username,
                "password": settings.cdse_password,
            }

        data = urllib.parse.urlencode(form).encode("utf-8")
        req = urllib.request.Request(
            settings.cdse_token_url,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "ShoreShift-Operational/1.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            tok = json.load(resp)
        self._cdse_token = tok["access_token"]
        self._cdse_token_expires_at = time.time() + int(tok.get("expires_in", 300))
        return self._cdse_token

    def health_check(self) -> ProviderHealth:
        t0 = time.time()
        cdse_ok = False
        es_ok = False
        errors: list[str] = []

        try:
            http_json_request(f"{settings.cdse_stac_url}/collections/sentinel-2-l2a", timeout=10, attempts=2)
            cdse_ok = True
        except Exception as exc:
            errors.append(f"CDSE STAC: {exc}")

        try:
            http_json_request(f"{settings.earth_search_url}/collections/sentinel-2-l2a", timeout=10, attempts=2)
            es_ok = True
        except Exception as exc:
            errors.append(f"Earth Search STAC: {exc}")

        latency = int((time.time() - t0) * 1000)
        if cdse_ok and es_ok:
            status = "AVAILABLE"
        elif cdse_ok or es_ok:
            status = "DEGRADED"
        else:
            status = "UNAVAILABLE"

        return ProviderHealth(
            provider_id=self.provider_id,
            name=self.name,
            status=status,
            stac_url=settings.cdse_stac_url,
            auth_configured=self.has_cdse_credentials(),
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
            if not nxt:
                break
            href = nxt.get("href")
            if not href:
                break
            method = (nxt.get("method") or "GET").upper()
            try:
                page = http_json_request(href, nxt.get("body") or {} if method == "POST" else None, timeout=25, attempts=2)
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
    ) -> list[STACScene]:
        # Earth Search provides directly readable COGs; CDSE STAC provides official Copernicus catalogue metadata.
        # Query Earth Search first for COG-accessible scenes, then enrich/supplement from Copernicus CDSE STAC.
        dt_range = f"{start_date}T00:00:00Z/{end_date}T23:59:59Z"
        scenes_by_key: dict[str, STACScene] = {}

        # 1. Earth Search STAC (Sentinel-2 L2A COGs)
        try:
            es_body = {
                "collections": ["sentinel-2-l2a"],
                "bbox": list(bbox),
                "datetime": dt_range,
                "limit": min(limit, 200),
                "query": {"eo:cloud_cover": {"lt": max_cloud_pct}},
            }
            for f in self._paginate_stac(f"{settings.earth_search_url}/search", es_body, max_pages):
                props = f.get("properties", {})
                raw_assets = f.get("assets", {})
                assets = {}
                for k, ak in EARTH_SEARCH_ASSET_MAP.items():
                    if ak in raw_assets and raw_assets[ak].get("href"):
                        assets[k] = STACAsset(
                            key=k,
                            href=self.resolve_asset_href(STACAsset(key=k, href=raw_assets[ak]["href"])),
                            media_type=raw_assets[ak].get("type"),
                            requires_auth=False,
                            is_accessible=True,
                        )
                acq = props.get("datetime", "")
                pub = props.get("created") or props.get("updated") or props.get("published")
                sc = STACScene(
                    provider_id=self.provider_id,
                    provider_name="Earth Search (Sentinel-2 L2A COG)",
                    collection_id="sentinel-2-l2a",
                    scene_id=f["id"],
                    sensor="sentinel-2",
                    acquisition_time=acq,
                    catalogue_publication_time=pub,
                    data_availability_time=pub or acq,
                    cloud_cover_pct=props.get("eo:cloud_cover"),
                    bbox=f.get("bbox"),
                    footprint_geojson=f.get("geometry"),
                    crs=f"EPSG:{props['proj:epsg']}" if props.get("proj:epsg") else None,
                    boa_offset_applied=props.get("earthsearch:boa_offset_applied"),
                    assets=assets,
                    extra={
                        "source_catalogue": "earth-search",
                        "platform": props.get("platform"),
                        "grid:code": props.get("s2:mgrs_tile"),
                        "scene_bbox": f.get("bbox"),
                    },
                )
                dedup = f"{acq[:10]}_{props.get('s2:mgrs_tile') or f['id']}"
                scenes_by_key[f["id"]] = sc
                scenes_by_key.setdefault(dedup, sc)
        except Exception:
            pass

        # 2. Copernicus CDSE STAC (official Copernicus catalogue)
        try:
            cdse_body = {
                "collections": ["sentinel-2-l2a"],
                "bbox": list(bbox),
                "datetime": dt_range,
                "limit": min(limit, 100),
            }
            cdse_feats = self._paginate_stac(f"{settings.cdse_stac_url}/search", cdse_body, max_pages=min(2, max_pages))
            has_creds = self.has_cdse_credentials()
            for f in cdse_feats:
                props = f.get("properties", {})
                cc = props.get("eo:cloud_cover")
                if cc is not None and float(cc) >= max_cloud_pct:
                    continue
                acq = props.get("datetime", "")
                grid_code = str(props.get("grid:code", "")).replace("MGRS-", "")
                dedup = f"{acq[:10]}_{grid_code}" if grid_code else f["id"]

                # If Earth Search already returned the directly readable COG for this exact tile/date,
                # enrich it with official Copernicus publication timestamp rather than duplicating it.
                if dedup in scenes_by_key:
                    existing = scenes_by_key[dedup]
                    existing.extra["cdse_scene_id"] = f["id"]
                    existing.extra["cdse_published"] = props.get("published") or props.get("created")
                    if props.get("published"):
                        existing.catalogue_publication_time = props.get("published")
                    continue

                raw_assets = f.get("assets", {})
                assets = {}
                for k, ak in CDSE_ASSET_MAP.items():
                    if ak in raw_assets and raw_assets[ak].get("href"):
                        assets[k] = STACAsset(
                            key=k,
                            href=raw_assets[ak]["href"],
                            media_type=raw_assets[ak].get("type"),
                            requires_auth=True,
                            is_accessible=has_creds,
                        )
                pub = props.get("published") or props.get("created")
                scenes_by_key[f["id"]] = STACScene(
                    provider_id=self.provider_id,
                    provider_name="Copernicus CDSE (Sentinel-2 L2A)",
                    collection_id="sentinel-2-l2a",
                    scene_id=f["id"],
                    sensor="sentinel-2",
                    acquisition_time=acq,
                    catalogue_publication_time=pub,
                    data_availability_time=pub or acq,
                    cloud_cover_pct=cc,
                    bbox=f.get("bbox"),
                    footprint_geojson=f.get("geometry"),
                    crs=None,
                    boa_offset_applied=False if acq >= "2022-01-25" else None,
                    assets=assets,
                    extra={
                        "source_catalogue": "copernicus-cdse",
                        "platform": props.get("platform"),
                        "grid:code": grid_code,
                        "scene_bbox": f.get("bbox"),
                        "auth_required_for_download": True,
                        "auth_configured": has_creds,
                    },
                )
        except Exception:
            if not scenes_by_key:
                raise

        # Deduplicate keeping unique scene_id objects
        unique: dict[str, STACScene] = {}
        for sc in scenes_by_key.values():
            unique[sc.scene_id] = sc
        out = list(unique.values())
        out.sort(key=lambda s: s.acquisition_time, reverse=True)
        return out

    def resolve_asset_href(self, asset: STACAsset) -> str:
        href = asset.href
        if href.startswith("s3://sentinel-s2-l2a/"):
            return "https://sentinel-s2-l2a.s3.amazonaws.com/" + href[len("s3://sentinel-s2-l2a/") :]
        return href
