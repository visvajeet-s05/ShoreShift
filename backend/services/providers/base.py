"""Base abstractions for interoperable STAC satellite data providers."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def http_json_request(
    url: str,
    payload: dict | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
    attempts: int = 4,
) -> dict[str, Any]:
    """HTTP JSON helper with exponential backoff retry on transient errors."""
    req_headers = {
        "Accept": "application/geo+json, application/json",
        "User-Agent": "ShoreShift-Operational/1.0",
    }
    if headers:
        req_headers.update(headers)

    data_bytes = None
    method = "GET"
    if payload is not None:
        data_bytes = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
        method = "POST"

    last_exc: Exception | None = None
    for attempt in range(attempts):
        req = urllib.request.Request(url, data=data_bytes, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last_exc = exc
            if attempt == attempts - 1:
                raise
        time.sleep(min(1.5 * (2**attempt), 15.0))
    raise last_exc  # pragma: no cover


@dataclass
class STACAsset:
    key: str
    href: str
    media_type: str | None = None
    requires_auth: bool = False
    is_accessible: bool = True


@dataclass
class STACScene:
    provider_id: str
    provider_name: str
    collection_id: str
    scene_id: str
    sensor: str
    acquisition_time: str
    catalogue_publication_time: str | None
    data_availability_time: str | None
    cloud_cover_pct: float | None
    bbox: list[float] | None
    footprint_geojson: dict | None
    crs: str | None
    boa_offset_applied: bool | None
    assets: dict[str, STACAsset] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class ProviderHealth:
    provider_id: str
    name: str
    status: str  # AVAILABLE | DEGRADED | UNAVAILABLE | AUTH_REQUIRED
    stac_url: str
    auth_configured: bool
    latency_ms: int | None = None
    error: str | None = None
    checked_at: str = field(default_factory=utc_now_iso)


class SatelliteProvider(ABC):
    provider_id: str
    name: str
    sensor_family: str

    @abstractmethod
    def health_check(self) -> ProviderHealth:
        """Verify live STAC endpoint connectivity and auth readiness."""

    @abstractmethod
    def search(
        self,
        bbox: tuple[float, float, float, float],
        start_date: str,
        end_date: str,
        max_cloud_pct: float = 30.0,
        limit: int = 50,
        max_pages: int = 5,
    ) -> list[STACScene]:
        """Search catalogue spatially and temporally with pagination."""

    @abstractmethod
    def resolve_asset_href(self, asset: STACAsset) -> str:
        """Resolve signed/accessible URL or OAuth headers for reading an asset."""
