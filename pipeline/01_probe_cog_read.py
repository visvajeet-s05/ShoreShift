"""Probe: can rasterio read remote Cloud-Optimised GeoTIFF windows directly?

Sentinel-2 L2A  : Earth Search public COGs (HTTPS)
Landsat C2 L2   : landsatlook.usgs.gov/data (HTTPS)
"""
from __future__ import annotations

import json
import urllib.request

import rasterio
from rasterio.windows import from_bounds

BBOX = (78.10, 8.45, 78.20, 8.55)  # lon_min, lat_min, lon_max, lat_max

EARTH_SEARCH_SEARCH = "https://earth-search.aws.element84.com/v1/search"
S2_ITEM = "S2A_43PHK_20240318_0_L2A"

LANDSAT_B3 = (
    "https://landsatlook.usgs.gov/data/collection02/level-2/standard/oli-tirs/2024/143/054/"
    "LC09_L2SP_143054_20240327_20240328_02_T1/LC09_L2SP_143054_20240327_20240328_02_T1_SR_B3.TIF"
)

out: dict[str, object] = {}

# --- Sentinel-2 asset href via STAC item ---
req = urllib.request.Request(
    f"{EARTH_SEARCH_SEARCH.replace('/search', '/collections/sentinel-2-l2a/items/' + S2_ITEM)}",
    headers={"User-Agent": "ShoreShift/PathC-probe"},
)
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        item = json.load(r)
    href = item["assets"]["green"]["href"]
    out["s2_asset_href"] = href
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
        with rasterio.open(href) as ds:
            win = from_bounds(*BBOX, transform=ds.transform)
            arr = ds.read(1, window=win, out_shape=(64, 64))
            out["s2_read"] = {
                "crs": str(ds.crs),
                "shape": list(ds.shape),
                "res": list(ds.res),
                "window_shape": list(arr.shape),
                "min": int(arr.min()),
                "max": int(arr.max()),
                "nodata": ds.nodata,
            }
except Exception as exc:  # noqa: BLE001
    out["s2_read_error"] = f"{type(exc).__name__}: {exc}"

# --- Landsat direct object ---
try:
    hreq = urllib.request.Request(LANDSAT_B3, method="HEAD",
                                  headers={"User-Agent": "ShoreShift/PathC-probe"})
    with urllib.request.urlopen(hreq, timeout=60) as r:
        out["landsat_head"] = {"status": r.status, "length": r.headers.get("Content-Length")}
except Exception as exc:  # noqa: BLE001
    out["landsat_head"] = f"{type(exc).__name__}: {exc}"

try:
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(LANDSAT_B3) as ds:
            win = from_bounds(*BBOX, transform=ds.transform)
            arr = ds.read(1, window=win, out_shape=(64, 64))
            out["landsat_read"] = {
                "crs": str(ds.crs),
                "shape": list(ds.shape),
                "res": list(ds.res),
                "min": int(arr.min()),
                "max": int(arr.max()),
            }
except Exception as exc:  # noqa: BLE001
    out["landsat_read_error"] = f"{type(exc).__name__}: {exc}"

print(json.dumps(out, indent=2))
