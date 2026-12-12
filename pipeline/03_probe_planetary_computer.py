"""Probe Planetary Computer: public STAC search + SAS signing + COG read."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request

import rasterio
from rasterio.windows import from_bounds

PC = "https://planetarycomputer.microsoft.com/api/stac/v1"
BBOX = [78.10, 8.45, 78.20, 8.55]

out: dict[str, object] = {}


def post_json(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/geo+json"},
        method="POST")
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


try:
    res = post_json(f"{PC}/search", {
        "collections": ["landsat-c2-l2"],
        "bbox": BBOX,
        "datetime": "2024-01-01T00:00:00Z/2024-04-30T23:59:59Z",
        "limit": 5,
        "query": {"eo:cloud_cover": {"lt": 25}},
    })
    feats = res.get("features", [])
    out["pc_search"] = {"status": 200, "features": len(feats)}
    if feats:
        f = feats[0]
        out["pc_sample"] = {
            "id": f["id"],
            "platform": f["properties"].get("platform"),
            "datetime": f["properties"].get("datetime"),
            "cloud": f["properties"].get("eo:cloud_cover"),
            "assets": sorted(f.get("assets", {})),
            "red_href": f["assets"].get("red", {}).get("href"),
        }
        href = f["assets"]["red"]["href"]
        sign_url = f"{PC}/sas/v1/sign?" + urllib.parse.urlencode({"href": href})
        try:
            signed = get_json(sign_url)
            signed_href = signed.get("href")
            out["sas_sign"] = {"ok": True, "prefix": (signed_href or "")[:120]}
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
                with rasterio.open("/vsicurl/" + signed_href) as ds:
                    win = from_bounds(*BBOX, transform=ds.transform)
                    arr = ds.read(1, window=win, out_shape=(48, 48))
                    out["pc_cog_read"] = {
                        "crs": str(ds.crs), "shape": list(ds.shape),
                        "res": list(ds.res), "min": int(arr.min()), "max": int(arr.max()),
                    }
        except Exception as exc:  # noqa: BLE001
            out["sas_error"] = f"{type(exc).__name__}: {exc}"
except Exception as exc:  # noqa: BLE001
    out["pc_search_error"] = f"{type(exc).__name__}: {exc}"

print(json.dumps(out, indent=2))
