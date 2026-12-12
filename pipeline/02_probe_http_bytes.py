"""Diagnose remote raster access: HTTP bytes, GDAL drivers, /vsicurl support."""
from __future__ import annotations

import json
import urllib.request

import rasterio

S2 = ("https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/"
      "43/P/HK/2024/3/S2A_43PHK_20240318_0_L2A/B03.tif")
LS = ("https://landsatlook.usgs.gov/data/collection02/level-2/standard/oli-tirs/2024/143/054/"
      "LC09_L2SP_143054_20240327_20240328_02_T1/LC09_L2SP_143054_20240327_20240328_02_T1_SR_B3.TIF")

out: dict[str, object] = {}


def probe(url: str, label: str) -> None:
    info: dict[str, object] = {}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ShoreShift/PathC"})
        with urllib.request.urlopen(req, timeout=60) as r:
            info["status"] = r.status
            info["content_type"] = r.headers.get("Content-Type")
            info["content_length"] = r.headers.get("Content-Length")
            info["first16_hex"] = r.read(16).hex()
    except Exception as exc:  # noqa: BLE001
        info["error"] = f"{type(exc).__name__}: {exc}"
    # ranged read
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "ShoreShift/PathC", "Range": "bytes=0-1023"})
        with urllib.request.urlopen(req, timeout=60) as r:
            info["range_status"] = r.status
            info["range_len"] = len(r.read())
    except Exception as exc:  # noqa: BLE001
        info["range_error"] = f"{type(exc).__name__}: {exc}"
    out[label] = info


probe(S2, "s2_green")
probe(LS, "landsat_blue")

# GDAL capabilities
try:
    with rasterio.Env() as env:
        drivers = env.drivers()
    out["gdal_version"] = rasterio.__gdal_version__
    out["has_gtiff"] = "GTiff" in drivers
    out["rasterio_version"] = rasterio.__version__
except Exception as exc:  # noqa: BLE001
    out["gdal_error"] = f"{type(exc).__name__}: {exc}"

# /vsicurl sanity check against a known public COG (Natural Earth style small tif on S3)
try:
    with rasterio.open("/vsicurl/" + S2) as ds:
        out["vsicurl_s2"] = {"crs": str(ds.crs), "shape": list(ds.shape)}
except Exception as exc:  # noqa: BLE001
    out["vsicurl_s2_error"] = f"{type(exc).__name__}: {exc}"

# local write/read sanity
from pathlib import Path
import numpy as np
tmp = Path(__file__).parent / "_tmp_rasterio_test.tif"
try:
    with rasterio.open(tmp, "w", driver="GTiff", height=8, width=8, count=1, dtype="uint8") as ds:
        ds.write(np.ones((1, 8, 8), dtype="uint8"))
    with rasterio.open(tmp) as ds:
        out["local_roundtrip"] = int(ds.read(1).sum())
    tmp.unlink()
except Exception as exc:  # noqa: BLE001
    out["local_error"] = f"{type(exc).__name__}: {exc}"

print(json.dumps(out, indent=2))
