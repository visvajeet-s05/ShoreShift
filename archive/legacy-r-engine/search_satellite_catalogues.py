"""Metadata-only STAC search for configured candidate site boxes.

Does not download assets. Inventories are bbox feasibility screens, not a
selected <=15 km AOI catalogue.
"""
from __future__ import annotations

import csv
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "catalogue" / "phase2_1"
OUT.mkdir(parents=True, exist_ok=True)
USGS = "https://landsatlook.usgs.gov/stac-server/search"
CDSE = "https://stac.dataspace.copernicus.eu/v1/search"
LIMIT = 100
SITES = {
    "S1": (80.25, 13.05, 80.45, 13.35),
    "S2": (79.75, 10.75, 80.00, 11.40),
    "S3": (77.85, 8.25, 78.20, 8.55),
    "S4": (78.15, 8.75, 78.85, 9.30),
}
SENSORS = {
    "LANDSAT_5": "Landsat 5 TM",
    "LANDSAT_7": "Landsat 7 ETM+",
    "LANDSAT_8": "Landsat 8 OLI",
    "LANDSAT_9": "Landsat 9 OLI-2",
}
FIELDS = [
    "site", "search_footprint_bbox_wgs84", "search_scope", "sensor",
    "scene_id", "product_id", "acquisition_datetime_utc", "cloud_cover_pct",
    "processing_level", "spatial_coverage_bbox_wgs84", "spatial_coverage_geojson",
    "catalogue_collection", "catalogue_endpoint", "data_access_status",
    "download_status", "search_timestamp_utc",
]
SEARCH_TIMESTAMP = datetime.now(timezone.utc).isoformat()


def post_json(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/geo+json, application/json",
            "User-Agent": "ShoreShift Phase 2.1 metadata-only STAC inventory",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.load(resp)


def collect(url: str, payload: dict) -> list[dict]:
    data = post_json(url, payload)
    items = list(data.get("features") or [])
    pages = 1
    while True:
        nxt = next((link for link in data.get("links", []) if link.get("rel") == "next"), None)
        if not nxt:
            return items
        method = (nxt.get("method") or "GET").upper()
        href = nxt["href"]
        if method == "POST":
            data = post_json(href, nxt.get("body") or {})
        else:
            req = urllib.request.Request(href, headers={"User-Agent": "ShoreShift Phase 2.1 metadata-only STAC inventory"})
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.load(resp)
        items.extend(data.get("features") or [])
        pages += 1
        if pages % 10 == 0:
            print(f"  {pages} pages, {len(items)} items", flush=True)
        time.sleep(0.15)


def product_id(props: dict, item_id: str) -> str:
    for key in (
        "landsat:product_id", "landsat:scene_id", "product_id",
        "productIdentifier", "s2:product_uri", "s2:datastrip_id",
    ):
        if props.get(key):
            return str(props[key])
    return item_id


def row(site: str, bbox: tuple[float, ...], sensor: str, item: dict,
        collection: str, endpoint: str, access_status: str) -> dict:
    props = item.get("properties") or {}
    return {
        "site": site,
        "search_footprint_bbox_wgs84": json.dumps(bbox, separators=(",", ":")),
        "search_scope": "CONFIGURED_BOX_SCREEN_NOT_FINAL_PILOT_AOI",
        "sensor": sensor,
        "scene_id": item.get("id", ""),
        "product_id": product_id(props, item.get("id", "")),
        "acquisition_datetime_utc": props.get("datetime", ""),
        "cloud_cover_pct": props.get("eo:cloud_cover", ""),
        "processing_level": props.get("processing:level") or props.get("landsat:processing_level") or "",
        "spatial_coverage_bbox_wgs84": json.dumps(item.get("bbox"), separators=(",", ":")),
        "spatial_coverage_geojson": json.dumps(item.get("geometry"), separators=(",", ":")),
        "catalogue_collection": collection,
        "catalogue_endpoint": endpoint,
        "data_access_status": access_status,
        "download_status": "NOT_DOWNLOADED",
        "search_timestamp_utc": SEARCH_TIMESTAMP,
    }


def write_csv(site: str, sensor_key: str, sensor_label: str, rows: list[dict]) -> None:
    out = OUT / f"{site}_{sensor_key.lower()}_inventory.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"{site} | {sensor_label}: {len(rows)} catalogue items -> {out}", flush=True)


def main() -> None:
    summary = []
    for site, bbox in SITES.items():
        print(f"Searching configured candidate box for {site}: {bbox}", flush=True)
        usgs_items = collect(USGS, {"collections": ["landsat-c2l2-sr"], "bbox": list(bbox), "limit": LIMIT})
        print(f"  USGS items received: {len(usgs_items)}", flush=True)
        for platform, label in SENSORS.items():
            selected = [x for x in usgs_items if (x.get("properties") or {}).get("platform") == platform]
            rows = [row(site, bbox, label, x, "landsat-c2l2-sr", USGS,
                        "STAC metadata available; asset download not tested") for x in selected]
            write_csv(site, platform, label, rows)
            summary.append({"site": site, "sensor": label, "collection": "landsat-c2l2-sr",
                            "catalogue_item_count": len(rows), "query_status": "SUCCESS",
                            "footprint_scope": "configured box; not final AOI"})

        s2_items = collect(CDSE, {"collections": ["sentinel-2-l2a"], "bbox": list(bbox), "limit": LIMIT})
        s2_rows = [row(site, bbox, "Sentinel-2 MSI", x, "sentinel-2-l2a", CDSE,
                       "STAC metadata available; asset access/download not tested") for x in s2_items]
        write_csv(site, "sentinel_2", "Sentinel-2 MSI", s2_rows)
        summary.append({"site": site, "sensor": "Sentinel-2 MSI", "collection": "sentinel-2-l2a",
                        "catalogue_item_count": len(s2_rows), "query_status": "SUCCESS",
                        "footprint_scope": "configured box; not final AOI"})
        time.sleep(0.5)

    summary_path = OUT / "catalogue_search_summary.csv"
    with summary_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    print("Summary:", summary_path)


if __name__ == "__main__":
    main()
