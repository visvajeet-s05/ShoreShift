"""Probe public satellite data endpoints actually reachable from this machine.

Read-only. Records HTTP status and latency for:
  * Earth Search (AWS) STAC  - public Sentinel-2 L2A COGs
  * USGS landsatlook STAC    - Landsat Collection 2 metadata
  * AWS usgs-landsat bucket  - public Landsat COG objects (HTTPS)
  * Overpass API             - OpenStreetMap coastline geometry
  * Nominatim                - place geocoding
"""
from __future__ import annotations

import json
import ssl
import time
import urllib.parse
import urllib.request

CTX = ssl.create_default_context()


def head(url: str, timeout: int = 45) -> tuple[int, str, float]:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "ShoreShift/PathC-probe"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            return r.status, r.headers.get("Content-Length", ""), round(time.time() - t0, 2)
    except Exception as exc:  # noqa: BLE001
        return -1, f"{type(exc).__name__}: {exc}", round(time.time() - t0, 2)


def get_json(url: str, timeout: int = 60) -> tuple[int, object]:
    req = urllib.request.Request(
        url, headers={"User-Agent": "ShoreShift/PathC-probe", "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            return r.status, json.load(r)
    except Exception as exc:  # noqa: BLE001
        return -1, f"{type(exc).__name__}: {exc}"


def post_json(url: str, payload: dict, timeout: int = 60) -> tuple[int, object]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "User-Agent": "ShoreShift/PathC-probe",
            "Content-Type": "application/json",
            "Accept": "application/geo+json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            return r.status, json.load(r)
    except Exception as exc:  # noqa: BLE001
        return -1, f"{type(exc).__name__}: {exc}"


results: dict[str, object] = {}

# 1. Earth Search STAC (public Sentinel-2 L2A)
status, body = get_json("https://earth-search.aws.element84.com/v1")
results["earth_search_root"] = {"status": status, "ok": isinstance(body, dict)}

status, body = post_json(
    "https://earth-search.aws.element84.com/v1/search",
    {
        "collections": ["sentinel-2-l2a"],
        "bbox": [78.10, 8.45, 78.20, 8.55],
        "datetime": "2024-01-01T00:00:00Z/2024-03-31T23:59:59Z",
        "limit": 3,
        "query": {"eo:cloud_cover": {"lt": 20}},
    },
)
n = len(body.get("features", [])) if isinstance(body, dict) else None
results["earth_search_s2"] = {"status": status, "features": n}
if isinstance(body, dict) and body.get("features"):
    f = body["features"][0]
    results["earth_search_s2_sample"] = {
        "id": f["id"],
        "datetime": f["properties"].get("datetime"),
        "cloud": f["properties"].get("eo:cloud_cover"),
        "assets": sorted(f.get("assets", {})),
    }

# 2. USGS landsatlook STAC
status, body = post_json(
    "https://landsatlook.usgs.gov/stac-server/search",
    {
        "collections": ["landsat-c2l2-sr"],
        "bbox": [78.10, 8.45, 78.20, 8.55],
        "datetime": "2024-01-01T00:00:00Z/2024-03-31T23:59:59Z",
        "limit": 3,
    },
)
n = len(body.get("features", [])) if isinstance(body, dict) else None
results["usgs_stac"] = {"status": status, "features": n}
if isinstance(body, dict) and body.get("features"):
    f = body["features"][0]
    assets = f.get("assets", {})
    results["usgs_stac_sample"] = {
        "id": f["id"],
        "platform": f["properties"].get("platform"),
        "datetime": f["properties"].get("datetime"),
        "asset_keys": sorted(assets)[:12],
        "example_asset_href": (sorted(assets.items())[0][1].get("href") if assets else None),
    }

# 3. Public AWS Landsat COG object (known-path HEAD probe)
aws = (
    "https://usgs-landsat.s3.us-west-2.amazonaws.com/collection02/level-2/standard/"
    "oli-tirs/2024/142/051/LC08_L2SP_142051_20240101_20240110_02_T1/"
    "LC08_L2SP_142051_20240101_20240110_02_T1_SR_B3.TIF"
)
s, size, dt = head(aws)
results["aws_landsat_object"] = {"status": s, "content_length": size, "seconds": dt}

# 4. Overpass API - OSM coastline in a small box near Tiruchendur
q = """[out:json][timeout:60];
way["natural"="coastline"](8.45,78.10,8.55,78.20);
out geom;"""
req = urllib.request.Request(
    "https://overpass-api.de/api/interpreter",
    data=urllib.parse.urlencode({"data": q}).encode(),
    headers={"User-Agent": "ShoreShift/PathC-probe"},
)
try:
    with urllib.request.urlopen(req, timeout=120, context=CTX) as r:
        ov = json.load(r)
    results["overpass_osm"] = {"status": r.status, "elements": len(ov.get("elements", []))}
except Exception as exc:  # noqa: BLE001
    results["overpass_osm"] = {"status": -1, "error": f"{type(exc).__name__}: {exc}"}

# 5. Nominatim geocode
url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
    {"q": "Tiruchendur, Tamil Nadu, India", "format": "json", "limit": 1}
)
status, body = get_json(url)
results["nominatim"] = {
    "status": status,
    "hit": bool(body) if isinstance(body, list) else False,
    "first": (body[0].get("lat"), body[0].get("lon")) if isinstance(body, list) and body else None,
}

print(json.dumps(results, indent=2))
