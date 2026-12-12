"""Path C step 10 - evidence-based site and sub-stretch verification.

Primary source: Natural Earth 1:10m coastline (versioned local shapefile in
data/gis). This is a public, citable, reproducible dataset; its generalisation
is documented and the final waterline is always taken from imagery.

Supporting local layers: Natural Earth rivers and reefs (for feature context).
Optional enrichment: OpenStreetMap engineered structures via Overpass, which is
best-effort only and never blocks verification.

For each configured site box:
  1. load and clip coastline geometry to the box
  2. stitch into alongshore polylines, measure geodesic length
  3. choose a contiguous <=15 km sub-stretch, preferring distance from mapped
     engineered structures and the centre of the available coastline
  4. build an AOI polygon (2 km cross-shore corridor)
  5. write CSV + GeoJSON + provenance log

Every coordinate written here comes from the named dataset on this run.
"""
from __future__ import annotations

import csv
import json
import math
import re
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import shapefile
from pyproj import Geod, Transformer
from shapely.geometry import LineString, MultiLineString, Point, box, mapping
from shapely.ops import linemerge, transform as shp_transform, unary_union

ROOT = Path(__file__).resolve().parents[1]
SITES_YAML = ROOT / "config" / "sites.yaml"
GIS = ROOT / "data" / "gis"
EXTRACT = GIS / "extracted"
OUT_DIR = ROOT / "data" / "processed"
LOG_DIR = ROOT / "data" / "logs"
for d in (OUT_DIR, LOG_DIR, EXTRACT):
    d.mkdir(parents=True, exist_ok=True)

GEOD = Geod(ellps="WGS84")
RUN_TS = datetime.now(timezone.utc).isoformat()
HALF_WIDTH_KM = 1.0

NE_LAYERS = {
    "coastline": "ne_10m_coastline.zip",
    "rivers": "ne_10m_rivers_lake_centerlines_scale_rank.zip",
    "reefs": "ne_10m_reefs.zip",
}
OVERPASS_ENDPOINTS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]


# --------------------------------------------------------------------------- #
# config
# --------------------------------------------------------------------------- #
def load_sites() -> dict[str, dict]:
    text = SITES_YAML.read_text(encoding="utf-8")
    sites: dict[str, dict] = {}
    for block in re.split(r"\n  (?=S\d:)", "\n" + text):
        m = re.search(r"(S\d):", block)
        if not m:
            continue
        sid = m.group(1)
        lat = re.search(r"lat_range:\s*\[([\d.,\s]+)\]", block)
        lon = re.search(r"lon_range:\s*\[([\d.,\s]+)\]", block)
        desc = re.search(r'description:\s*"([^"]+)"', block)
        roi = re.search(r"roi_km:\s*([\d.]+)", block)
        if not (lat and lon):
            continue
        sites[sid] = {
            "sid": sid,
            "lat_range": [float(x) for x in lat.group(1).split(",")],
            "lon_range": [float(x) for x in lon.group(1).split(",")],
            "description": desc.group(1) if desc else "",
            "roi_km": float(roi.group(1)) if roi else 15.0,
        }
    return sites


# --------------------------------------------------------------------------- #
# Natural Earth readers
# --------------------------------------------------------------------------- #
def ensure_extracted() -> dict[str, Path]:
    paths = {}
    for key, zname in NE_LAYERS.items():
        zpath = GIS / zname
        if not zpath.exists():
            raise SystemExit(f"missing GIS input {zpath}")
        stem = zname.replace(".zip", "")
        shp = EXTRACT / f"{stem}.shp"
        if not shp.exists():
            with zipfile.ZipFile(zpath) as z:
                members = [n for n in z.namelist() if n.startswith(stem + ".")]
                z.extractall(EXTRACT, members)
        paths[key] = shp
    return paths


def read_features(shp_path: Path) -> list[tuple[dict, LineString]]:
    sf = shapefile.Reader(str(shp_path), encoding="utf-8", encodingErrors="replace")
    fields = [f[0] for f in sf.fields[1:]]
    out: list[tuple[dict, LineString]] = []
    shapes = sf.shapes()
    for shp, rec in zip(shapes, sf.records()):
        pts = shp.points
        parts = list(shp.parts) + [len(pts)]
        for i in range(len(parts) - 1):
            seg = pts[parts[i]:parts[i + 1]]
            if len(seg) < 2:
                continue
            out.append((dict(zip(fields, rec)), LineString(seg)))
    sf.close()
    return out


def clip_features(features, bbox_geom) -> list[LineString]:
    out: list[LineString] = []
    for _, geom in features:
        if not geom.intersects(bbox_geom):
            continue
        part = geom.intersection(bbox_geom)
        if isinstance(part, LineString) and len(part.coords) >= 2:
            out.append(part)
        elif hasattr(part, "geoms"):
            out.extend(p for p in part.geoms if isinstance(p, LineString) and len(p.coords) >= 2)
    return out


def points_in_box(features, bbox_geom) -> list[tuple[dict, Point]]:
    out = []
    for props, geom in features:
        for x, y in geom.coords:
            if bbox_geom.contains(Point(x, y)):
                out.append((props, Point(x, y)))
                break
    return out


# --------------------------------------------------------------------------- #
# geometry helpers
# --------------------------------------------------------------------------- #
def stitch(lines: list[LineString]) -> MultiLineString:
    if not lines:
        return MultiLineString([])
    merged = linemerge(unary_union(lines)) if len(lines) > 1 else lines[0]
    return MultiLineString([merged]) if isinstance(merged, LineString) else merged


def geodesic_length_km(line: LineString) -> float:
    xs, ys = line.xy
    return sum(GEOD.inv(xs[i], ys[i], xs[i + 1], ys[i + 1])[2]
               for i in range(len(xs) - 1)) / 1000.0


def cum_distances(line: LineString) -> list[float]:
    xs, ys = line.xy
    cum = [0.0]
    for i in range(len(xs) - 1):
        cum.append(cum[-1] + GEOD.inv(xs[i], ys[i], xs[i + 1], ys[i + 1])[2] / 1000.0)
    return cum


def slice_along(line: LineString, d0: float, d1: float) -> LineString:
    xs, ys = line.xy
    cum = cum_distances(line)
    pts = [(x, y) for x, y, c in zip(xs, ys, cum) if d0 <= c <= d1]
    if len(pts) < 2:
        pts = []
        for target in (d0, d1):
            for i in range(len(cum) - 1):
                if cum[i] <= target <= cum[i + 1]:
                    f = (target - cum[i]) / max(cum[i + 1] - cum[i], 1e-12)
                    pts.append((xs[i] + f * (xs[i + 1] - xs[i]),
                                ys[i] + f * (ys[i + 1] - ys[i])))
                    break
    return LineString(pts) if len(pts) >= 2 else LineString()


def utm_epsg(lon: float, lat: float) -> str:
    zone = int((lon + 180) // 6) + 1
    return f"EPSG:{32600 + zone if lat >= 0 else 32700 + zone}"


def buffer_km(line: LineString, half_width_km: float):
    lon, lat = line.coords[len(line.coords) // 2]
    epsg = utm_epsg(lon, lat)
    fwd = Transformer.from_crs("EPSG:4326", epsg, always_xy=True)
    inv = Transformer.from_crs(epsg, "EPSG:4326", always_xy=True)
    poly = shp_transform(fwd.transform, line).buffer(half_width_km * 1000.0,
                                                     cap_style=2, join_style=2)
    return shp_transform(inv.transform, poly)


# --------------------------------------------------------------------------- #
# sub-stretch choice
# --------------------------------------------------------------------------- #
def choose_window(line: LineString, structures: MultiLineString, target_km: float) -> dict:
    total = geodesic_length_km(line)
    target = min(target_km, max(total * 0.6, 3.0))
    best = None
    step = 0.5
    d = 0.0
    while d + target <= total + 1e-9:
        cand = slice_along(line, d, d + target)
        if cand.is_empty:
            d += step
            continue
        if structures.is_empty:
            clearance = 9.99
        else:
            # degrees -> km (latitude scale; documented approximation)
            clearance = cand.distance(structures) * 111.0
        edge_penalty = abs((d + target / 2) / total - 0.5)
        score = clearance - 3.0 * edge_penalty
        if best is None or score > best["score"]:
            best = {"score": score, "d0": d, "d1": d + target,
                    "clearance_km": clearance, "geometry": cand}
        d += step
    if best is None:
        best = {"score": 0.0, "d0": 0.0, "d1": total, "clearance_km": 0.0, "geometry": line}
    best["total_km"] = total
    return best


# --------------------------------------------------------------------------- #
# optional OSM structures
# --------------------------------------------------------------------------- #
def fetch_osm_structures(bbox) -> list[LineString]:
    s, w, n, e = bbox
    q = f"""[out:json][timeout:25];
(
  way["man_made"~"^(breakwater|groyne|pier|jetty)$"]({s},{w},{n},{e});
  way["harbour"]({s},{w},{n},{e});
  way["landuse"="port"]({s},{w},{n},{e});
);
out geom;"""
    for ep in OVERPASS_ENDPOINTS:
        try:
            req = urllib.request.Request(
                ep, data=urllib.parse.urlencode({"data": q}).encode(),
                headers={"User-Agent": "ShoreShift-PathC-verification"})
            with urllib.request.urlopen(req, timeout=40) as r:
                data = json.load(r)
            lines = []
            for el in data.get("elements", []):
                if el.get("type") == "way" and "geometry" in el:
                    pts = [(p["lon"], p["lat"]) for p in el["geometry"] if p]
                    if len(pts) >= 2:
                        lines.append(LineString(pts))
            return lines
        except Exception as exc:  # noqa: BLE001
            print(f"    OSM structures unavailable at {ep}: {exc}", flush=True)
            time.sleep(1)
    return []


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main() -> None:
    sites = load_sites()
    layers = ensure_extracted()
    coast_feats = read_features(layers["coastline"])
    river_feats = read_features(layers["rivers"])
    reef_feats = read_features(layers["reefs"])
    print(f"Natural Earth coastline features loaded: {len(coast_feats)}")

    rows, features, log = [], [], {"run_timestamp_utc": RUN_TS,
                                   "coastline_source": "Natural Earth 1:10m coastline",
                                   "half_width_km": HALF_WIDTH_KM, "sites": {}}

    for sid, s in sites.items():
        lon0, lon1 = s["lon_range"]
        lat0, lat1 = s["lat_range"]
        bbox_geom = box(lon0, lat0, lon1, lat1)
        print(f"\n=== {sid} {s['description']} ===", flush=True)

        clipped = clip_features(coast_feats, bbox_geom)
        if not clipped:
            rows.append({"site_id": sid, "verification_status": "NO_COASTLINE_IN_BOX"})
            log["sites"][sid] = {"status": "NO_COASTLINE_IN_BOX"}
            continue
        stitched = stitch(clipped)
        parts = sorted((g for g in stitched.geoms if isinstance(g, LineString) and len(g.coords) > 1),
                       key=geodesic_length_km, reverse=True)
        main_line = parts[0]

        osm_struct = fetch_osm_structures((lat0, lon0, lat1, lon1))
        structures = unary_union(osm_struct) if osm_struct else MultiLineString([])
        chosen = choose_window(main_line, structures, s["roi_km"])
        seg = chosen["geometry"]
        aoi = buffer_km(seg, HALF_WIDTH_KM)
        b = aoi.bounds

        rivers = points_in_box(river_feats, bbox_geom)
        river_names = sorted({(p.get("name") or "").strip() for p, _ in rivers} - {""})
        reefs = points_in_box(reef_feats, bbox_geom)
        reef_names = sorted({(p.get("name") or "").strip() for p, _ in reefs} - {""})

        aoi_area = (aoi.area * 111.0 * 111.0 *
                    math.cos(math.radians((b[1] + b[3]) / 2)))

        rows.append({
            "site_id": sid,
            "label": s["description"],
            "configured_bbox_wgs84": f"{lon0},{lat0},{lon1},{lat1}",
            "ne_coastline_parts_in_box": len(clipped),
            "ne_coastline_length_in_box_km": round(sum(geodesic_length_km(q) for q in parts), 3),
            "selected_substretch_km": round(geodesic_length_km(seg), 3),
            "selected_start_km_along": round(chosen["d0"], 3),
            "selected_end_km_along": round(chosen["d1"], 3),
            "structure_clearance_km": round(chosen["clearance_km"], 3),
            "osm_engineered_structure_features": len(osm_struct),
            "ne_river_features_in_box": len(rivers),
            "ne_river_names": "; ".join(river_names),
            "ne_reef_features_in_box": len(reefs),
            "ne_reef_names": "; ".join(reef_names),
            "aoi_bbox_wgs84": f"{b[0]:.6f},{b[1]:.6f},{b[2]:.6f},{b[3]:.6f}",
            "aoi_area_sq_km": round(aoi_area, 3),
            "verification_source": "Natural Earth 1:10m coastline",
            "verification_timestamp_utc": RUN_TS,
            "verification_status": "VERIFIED_AGAINST_NE10M",
            "known_limitation": ("Natural Earth 1:10m is generalised; it defines the "
                                 "AOI corridor only. Shoreline positions are measured "
                                 "from imagery, never from this layer."),
        })

        for kind, geom in (("aoi", aoi), ("coastline_substretch", seg)):
            features.append({
                "type": "Feature",
                "properties": {"site_id": sid, "label": s["description"], "kind": kind,
                               "substretch_km": round(geodesic_length_km(seg), 3),
                               "source": "Natural Earth 1:10m coastline",
                               "run_timestamp_utc": RUN_TS},
                "geometry": mapping(geom),
            })

        log["sites"][sid] = {
            "status": "VERIFIED_AGAINST_NE10M",
            "coastline_parts": len(clipped),
            "coastline_total_km": round(sum(geodesic_length_km(q) for q in parts), 3),
            "substretch_km": round(geodesic_length_km(seg), 3),
            "structure_clearance_km": round(chosen["clearance_km"], 3),
            "osm_structures": len(osm_struct),
            "rivers": river_names, "reefs": reef_names,
            "aoi_bounds": [round(v, 6) for v in b],
            "endpoints_lonlat": [list(map(round, seg.coords[0])), list(map(round, seg.coords[-1]))],
        }
        print(f"  coastline in box: {log['sites'][sid]['coastline_total_km']} km; "
              f"selected {log['sites'][sid]['substretch_km']} km; "
              f"struct clearance {log['sites'][sid]['structure_clearance_km']} km; "
              f"rivers={len(rivers)} reefs={len(reefs)}", flush=True)

    with (OUT_DIR / "path_c_site_candidates.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    gj = OUT_DIR / "path_c_verified_boundaries.geojson"
    gj.write_text(json.dumps({"type": "FeatureCollection", "features": features}, indent=2),
                  encoding="utf-8")
    log_path = LOG_DIR / f"site_verification_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    log_path.write_text(json.dumps(log, indent=2), encoding="utf-8")
    print(f"\nwrote {OUT_DIR / 'path_c_site_candidates.csv'}\nwrote {gj}\nwrote {log_path}")


if __name__ == "__main__":
    main()
