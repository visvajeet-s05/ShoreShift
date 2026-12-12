"""Path C step 15 - build the AOI corridor and transect baseline from real imagery.

Rationale
---------
A 1:10M generalised coastline is too coarse to define a 10-15 km working
corridor: its vertices are kilometres apart and windows land on hooked spits.
Here the corridor axis is the *measured* waterline of one reference scene,
which is exactly what DSAS-style workflows use a baseline for.

This script does not create reference truth. It defines geometry only:
  1. search Sentinel-2 L2A over the configured box and keep the least-cloudy
     scene whose footprint actually contains the box centre
  2. MNDWI + Otsu -> water mask, morphological cleanup
  3. vectorise water; keep boundary edges shared with land and away from the
     scene edge (no invented lines, no lines on masked pixels)
  4. keep the component on the open coast, using the 1:10M coastline reference
     when one exists, rather than the longest or the one nearest the box centre
     (either can be a lagoon, salt pan or harbour basin)
  5. anchor the corridor near the 1:10M coastline where one exists, then trim
     to at most `roi_km`
  6. a coarse 80 m pass locates the coast; a fine 20 m pass re-reads only a 3 km
     corridor around it, and is rejected if it turns across the coast direction
  7. AOI polygon = trimmed waterline buffered 1 km, clipped to the box
  8. the same trimmed waterline is the transect baseline

Outputs
  data/processed/path_c_imagery_aoi.geojson
  data/processed/path_c_aoi_metrics.csv
  data/processed/aoi_preview_<site>.png
  data/logs/aoi_from_imagery_<stamp>.json
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import csv
import json
import math
import re
from datetime import datetime, timezone

import numpy as np
from pyproj import Transformer
from rasterio.features import shapes as raster_shapes
from scipy import ndimage
from shapely.geometry import LineString, Point, box, mapping, shape
from shapely.ops import linemerge, nearest_points, transform as shp_transform, unary_union

from pipeline.shoreline import core

ROOT = core.ROOT
OUT = ROOT / "data" / "processed"
LOGS = ROOT / "data" / "logs"
NE_BOUNDARIES = OUT / "path_c_verified_boundaries.geojson"
OUT.mkdir(parents=True, exist_ok=True)
LOGS.mkdir(parents=True, exist_ok=True)

MIN_WATERLINE_KM = 5.0
MAX_FINE_ALIGN_DEG = 55.0   # fine baseline further off the coast direction is rejected
EDGE_MARGIN_PX = 4
MIN_WATER_BODY_PX = 20_000
MIN_COMPONENT_KM = 1.0
MAX_COVER_ATTEMPTS = 4
# A pixel-derived shoreline breaks at river mouths, islets and thin spits even
# when it describes one continuous coast. Pieces closer than this are chained.
CHAIN_GAP_PX = 8


def load_sites() -> dict[str, dict]:
    text = (ROOT / "config" / "sites.yaml").read_text(encoding="utf-8")
    sites: dict[str, dict] = {}
    for block in re.split(r"\n  (?=S\d:)", "\n" + text):
        m = re.search(r"(S\d):", block)
        if not m:
            continue
        lat = re.search(r"lat_range:\s*\[([\d.,\s]+)\]", block)
        lon = re.search(r"lon_range:\s*\[([\d.,\s]+)\]", block)
        if not (lat and lon):
            continue
        roi = re.search(r"roi_km:\s*([\d.]+)", block)
        sites[m.group(1)] = {
            "lat_range": [float(x) for x in lat.group(1).split(",")],
            "lon_range": [float(x) for x in lon.group(1).split(",")],
            "roi_km": float(roi.group(1)) if roi else 15.0,
        }
    return sites


def clean_water(mask: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Binary opening then closing; drop water bodies smaller than the threshold."""
    m = mask & valid
    m = ndimage.binary_opening(m, structure=np.ones((3, 3)), iterations=1)
    m = ndimage.binary_closing(m, structure=np.ones((5, 5)), iterations=1)
    lab, n = ndimage.label(m)
    if n == 0:
        return m
    sizes = ndimage.sum(m, lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= MIN_WATER_BODY_PX])
    return m & keep


def _merge_lines(geom):
    u = unary_union([geom])
    if getattr(u, "geom_type", "") == "MultiLineString":
        u = linemerge(u)
    return u


def _sqdist(a, b) -> float:
    dx, dy = a[0] - b[0], a[1] - b[1]
    return dx * dx + dy * dy


def chain_components(parts: list[LineString], tol_m: float,
                     min_piece_m: float = 200.0) -> list[LineString]:
    """Join collinear shoreline fragments separated by small gaps.

    A pixel-derived shoreline breaks at river mouths, islets and thin spits
    even when it describes one continuous coast. Gaps up to `tol_m` are bridged;
    larger breaks are kept, because they are real discontinuities.
    """
    coords = [list(p.coords) for p in parts if p.length >= min_piece_m]
    tol2 = tol_m * tol_m
    used = [False] * len(coords)
    chains: list[list[tuple[float, float]]] = []

    def length(cs):
        return sum(math.hypot(cs[i + 1][0] - cs[i][0], cs[i + 1][1] - cs[i][1])
                   for i in range(len(cs) - 1))

    while True:
        remaining = [i for i in range(len(coords)) if not used[i]]
        if not remaining:
            break
        i0 = max(remaining, key=lambda i: length(coords[i]))
        chain = coords[i0]
        used[i0] = True
        extended = True
        while extended:
            extended = False
            best = None
            for j, ln in enumerate(coords):
                if used[j]:
                    continue
                candidates = (
                    (_sqdist(chain[0], ln[-1]), True, False),
                    (_sqdist(chain[0], ln[0]), True, True),
                    (_sqdist(chain[-1], ln[0]), False, False),
                    (_sqdist(chain[-1], ln[-1]), False, True),
                )
                for d2, at_start, reverse in candidates:
                    if d2 <= tol2 and (best is None or d2 < best[0]):
                        best = (d2, j, at_start, reverse)
            if best is not None:
                _, j, at_start, reverse = best
                ln = coords[j][::-1] if reverse else coords[j]
                chain = ln[:-1] + chain if at_start else chain + ln[1:]
                used[j] = True
                extended = True
        chains.append(chain)

    return [LineString(c) for c in chains if len(c) >= 2]


def waterline_from_mask(water: np.ndarray, valid: np.ndarray, grid: core.Grid,
                        centre_xy: tuple[float, float],
                        reference: LineString | None = None,
                        largest_body: bool = True) -> tuple[LineString, dict]:
    """Land/water boundary used as the baseline, in grid CRS.

    Only boundaries between water and land are used. Boundaries between water
    and cloud-masked (invalid) pixels are data gaps, not shorelines, and are
    therefore never converted into a line.

    When `reference` is given (the trimmed coarse waterline, in the fine pass),
    components that lie within a few pixels of it are chained together and the
    longest resulting stretch is used. That keeps the fine baseline on the same
    coast instead of jumping to whichever fragment happens to be nearest the
    grid centre.
    """
    classes = np.zeros(water.shape, dtype="uint8")
    classes[valid & ~water] = 2          # land
    classes[valid & water] = 1           # water

    water_polys, land_polys = [], []
    for geom, val in raster_shapes(classes, transform=grid.transform):
        g = shape(geom)
        if not g.is_valid:
            g = g.buffer(0)
        if g.is_empty:
            continue
        if val == 1:
            water_polys.append(g)
        elif val == 2:
            land_polys.append(g)
    if not water_polys or not land_polys:
        raise ValueError("no water/land polygons after vectorisation")

    water_u = unary_union(water_polys)
    land_u = unary_union(land_polys)

    # The sea is the largest water body; salt pans, lagoons and ponds come next
    # and their edges are not the coast. Follow only the largest body's edge.
    bodies = ([water_u] if water_u.geom_type == "Polygon"
              else [g for g in getattr(water_u, "geoms", [])
                    if g.geom_type == "Polygon"])
    if not bodies:
        raise ValueError("no water polygons after union")
    bodies.sort(key=lambda g: -g.area)
    primary = bodies[0] if largest_body else unary_union(bodies)
    primary_area_km2 = round(primary.area / 1e6, 3)
    others = [round(g.area / 1e6, 3) for g in bodies[1:4]]

    shoreline = primary.boundary.intersection(land_u.buffer(grid.transform.a * 1.5))
    inner = box(grid.transform.c + EDGE_MARGIN_PX * grid.transform.a,
                grid.transform.f + grid.transform.e * grid.height
                + EDGE_MARGIN_PX * abs(grid.transform.e),
                grid.transform.c + grid.transform.a * grid.width
                - EDGE_MARGIN_PX * grid.transform.a,
                grid.transform.f - EDGE_MARGIN_PX * abs(grid.transform.e))
    shoreline = shoreline.intersection(inner)
    if shoreline.is_empty:
        raise ValueError("shoreline empty after edge trimming")

    merged = _merge_lines(shoreline)
    raw = [merged] if isinstance(merged, LineString) else [
        g for g in getattr(merged, "geoms", []) if isinstance(g, LineString)]
    raw = [p for p in raw if len(p.coords) >= 2]
    parts = chain_components(raw, tol_m=CHAIN_GAP_PX * grid.transform.a)
    parts = [p for p in parts if p.length >= MIN_COMPONENT_KM * 1000.0] or parts
    if not parts:
        raise ValueError("no line components in shoreline")

    centre = Point(*centre_xy)
    method = "nearest_to_box_centre"
    near_total_km = None
    if reference is not None:
        tol = max(300.0, 6.0 * grid.transform.a)
        near = [p for p in parts if p.distance(reference) <= tol]
        if near:
            near_merged = chain_components(near, tol_m=CHAIN_GAP_PX * grid.transform.a) or near
            best = max(near_merged, key=lambda p: p.length)
            parts = near_merged
            method = "near_coarse_reference"
            near_total_km = round(sum(p.length for p in near) / 1000.0, 3)
        else:
            best = min(parts, key=lambda p: p.distance(reference))
            method = "nearest_to_coarse_reference"
    else:
        parts.sort(key=lambda p: p.distance(centre))
        best = parts[0]
    info = {
        "n_water_polygons": len(water_polys),
        "n_land_polygons": len(land_polys),
        "n_line_components": len(parts),
        "selection": method,
        "primary_water_body_km2": primary_area_km2,
        "other_water_bodies_km2": others,
        "near_reference_km": near_total_km if reference is not None else None,
        "distance_to_box_centre_km": round(best.distance(centre) / 1000.0, 3),
        "other_components_km": [round(p.length / 1000.0, 2)
                                for p in sorted(parts, key=lambda p: -p.length)[1:6]],
        "water_area_km2": round(water_u.area / 1e6, 3),
    }
    return best, info


def _interp(pts, cum, d):
    for i in range(len(cum) - 1):
        if cum[i] <= d <= cum[i + 1]:
            span = cum[i + 1] - cum[i]
            f = 0.0 if span == 0 else (d - cum[i]) / span
            return (pts[i][0] + f * (pts[i + 1][0] - pts[i][0]),
                    pts[i][1] + f * (pts[i + 1][1] - pts[i][1]))
    return pts[-1]


def slice_by_distance(line: LineString, d0: float, d1: float) -> LineString:
    """Sub-line between two distances measured along the line (projected units)."""
    pts = list(line.coords)
    cum = [0.0]
    for i in range(len(pts) - 1):
        cum.append(cum[-1] + math.hypot(pts[i + 1][0] - pts[i][0],
                                        pts[i + 1][1] - pts[i][1]))
    total = cum[-1]
    d0, d1 = max(0.0, min(d0, total)), max(0.0, min(d1, total))
    if d1 <= d0:
        raise ValueError("empty slice window")
    out = [_interp(pts, cum, d0)]
    out.extend((x, y) for (x, y), c in zip(pts, cum) if d0 < c < d1)
    out.append(_interp(pts, cum, d1))
    return LineString(out)


def trim_about_centre(line: LineString, centre_xy: tuple[float, float],
                      roi_km: float) -> tuple[LineString, float]:
    """Keep at most roi_km of line, centred on the point nearest the box centre."""
    roi = roi_km * 1000.0
    centre = Point(*centre_xy)
    d = line.project(centre)
    if line.length <= roi:
        return line, 0.0
    d0 = min(max(d - roi / 2.0, 0.0), line.length - roi)
    return slice_by_distance(line, d0, d0 + roi), d0


def to_lonlat(geom, grid: core.Grid):
    inv = Transformer.from_crs(grid.crs, core.WGS84, always_xy=True)
    return shp_transform(inv.transform, geom)


def geodesic_km(line: LineString) -> float:
    from pyproj import Geod
    geod = Geod(ellps="WGS84")
    xs, ys = line.xy
    return sum(geod.inv(xs[i], ys[i], xs[i + 1], ys[i + 1])[2]
               for i in range(len(xs) - 1)) / 1000.0


def coverage_fraction(scene: core.Scene, bbox: tuple[float, float, float, float]) -> float:
    """Share of the site box that falls inside the scene footprint.

    A Sentinel-2 scene is 110 km across, so a large box can be only partly
    covered. Reading an uncovered area yields no data there, and a waterline
    built from a mostly-masked box is not a site baseline.
    """
    sb = scene.extra.get("scene_bbox")
    site_area = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])
    if not sb or site_area <= 0:
        return 0.0
    ix = max(0.0, min(sb[2], bbox[2]) - max(sb[0], bbox[0]))
    iy = max(0.0, min(sb[3], bbox[3]) - max(sb[1], bbox[1]))
    return (ix * iy) / site_area


def centre_xy(bbox: tuple[float, float, float, float], crs) -> tuple[float, float]:
    """Box centre in the working CRS."""
    clon, clat = (bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0
    tr = Transformer.from_crs(core.WGS84, crs, always_xy=True)
    return tr.transform(clon, clat)


def ne_substretch(sid: str):
    """Natural Earth 1:10M coastline stretch for a site, in WGS84.

    Used only to say *which* water edge is the open coast when the box centre is
    inland (a lagoon, salt pan or backwater can otherwise be closer to the
    centre than the sea). The corridor axis itself is still measured from
    satellite pixels; this line never becomes the baseline.
    """
    if not NE_BOUNDARIES.exists():
        return None
    try:
        data = json.loads(NE_BOUNDARIES.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    parts = []
    for f in data.get("features", []):
        p = f.get("properties", {})
        if p.get("site_id") == sid and p.get("kind") == "coastline_substretch":
            g = shape(f["geometry"])
            parts.append(g)
    if not parts:
        return None
    return unary_union(parts)


def coast_anchor(line: LineString, coast_ref, box_xy: tuple[float, float]) -> tuple[tuple[float, float], str]:
    """Pick the along-line anchor used to trim the corridor.

    If a coastline reference exists, the anchor is the waterline point nearest
    it, so the corridor follows the open coast rather than an inland water body
    that happens to be nearer the box centre. A 60 km sanity bound prevents a
    misplaced reference from dragging the axis across the site.
    """
    if coast_ref is None or coast_ref.is_empty or line.is_empty:
        return box_xy, "box_centre"
    p = nearest_points(coast_ref, line)[1]
    if p.distance(Point(*box_xy)) > 60_000.0:
        return box_xy, "box_centre"
    return (p.x, p.y), "natural_earth_coastline"


def line_bearing_deg(line: LineString) -> float | None:
    """Dominant bearing of a line, clockwise from north.

    The central 40 % of the line (by length, not by vertex index) sets the
    direction. Measuring by arc length keeps a densely digitised stretch from
    dominating a sparsely digitised one, and dropping both ends means a hook,
    spit or cove at either end cannot swing the whole stretch.
    """
    if line is None or line.is_empty or len(line.coords) < 2:
        return None
    if line.length <= 0.0:
        return None
    p0 = line.interpolate(0.3, normalized=True)
    p1 = line.interpolate(0.7, normalized=True)
    dx = p1.x - p0.x
    dy = p1.y - p0.y
    if dx == 0.0 and dy == 0.0:
        return None
    return math.degrees(math.atan2(dx, dy)) % 360.0


def alignment_deg(line: LineString, coast_ref) -> float | None:
    """Angle between a line and the coast reference, folded to 0-90 degrees.

    A shoreline may run in either direction along the same coast, so opposite
    bearings (0 vs 180) count as aligned.
    """
    if coast_ref is None or coast_ref.is_empty:
        return None
    a = line_bearing_deg(line)
    b = line_bearing_deg(coast_ref)
    if a is None or b is None:
        return None
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def fine_covers_coast(coarse_trim: LineString, fine_trim: LineString) -> bool:
    """Whether the fine line follows the stretch the coarse pass located.

    A fine pass that returns a short hook (a cove, inlet or pond edge) covers
    little of the coarse stretch and has ends close together. Both conditions
    must hold so a genuinely long, curving coast is still accepted.
    """
    if coarse_trim.length < MIN_WATERLINE_KM * 1000.0:
        return True
    c_span = Point(*coarse_trim.coords[0]).distance(Point(*coarse_trim.coords[-1]))
    f_span = Point(*fine_trim.coords[0]).distance(Point(*fine_trim.coords[-1]))
    return not (fine_trim.length < 0.5 * coarse_trim.length and f_span < 0.5 * c_span)


def locate_baseline(scene: core.Scene, bbox, coarse_m: float, fine_m: float,
                    corridor_m: float, roi_km: float = 15.0, coast_ref=None):
    """Two-pass waterline: coarse locate over the box, then a fine read of the
    corridor around it.

    The coarse pass reads overview levels of the COG (a few MB). Its waterline is
    trimmed to `roi_km` about the point nearest the coastline reference (or the
    box centre when no reference is available) before the fine pass, so the fine
    read covers only that stretch plus `corridor_m` either side. Both passes
    threshold real MNDWI pixels; the coarse result is the fallback if the fine
    read has too few valid pixels.
    """
    coarse = core.make_grid(bbox, res_m=coarse_m)
    c_xy = centre_xy(bbox, coarse.crs)
    idx, valid, cf = core.load_index_scene(scene, coarse, "MNDWI")
    vals = idx[valid]
    if vals.size < 200:
        raise ValueError(f"too few usable coarse pixels ({vals.size})")
    thr = core.otsu_threshold(vals)
    water = clean_water(idx > thr, valid)
    # The sea edge is often fragmented into several pieces by whitecaps, cloud
    # shadows or thin spits, so "largest water body" alone can select a lagoon or
    # salt pan near the box centre (observed at S1: a 2 km creek edge instead of
    # the open coast). When a Natural Earth stretch exists, use it to say which
    # edge is the open coast *before* choosing a component; the anchor below then
    # trims the stretch consistently with the fine pass.
    line, info = waterline_from_mask(water, valid, coarse, c_xy, reference=coast_ref)
    anchor_xy, anchor_src = coast_anchor(line, coast_ref, c_xy)
    roi_line, _ = trim_about_centre(line, anchor_xy, roi_km)
    result = {"stage": "coarse", "grid": coarse, "line": line, "valid": valid,
              "cloud_fraction": cf, "threshold": thr, "index": idx, "water": water,
              "coarse_threshold": thr, "coarse_pixels": int(vals.size),
              "coarse_m": coarse_m,
              "coarse_waterline_km": round(line.length / 1000.0, 3),
              "anchor_xy": anchor_xy, "anchor_source": anchor_src, **info}
    if fine_m >= coarse_m:
        return result

    corridor = roi_line.buffer(corridor_m, cap_style=2, join_style=2)
    fine = core.grid_from_bounds(corridor.bounds, coarse.crs, fine_m)
    if fine.width * fine.height > 12_000_000:
        return result
    f_xy = centre_xy(bbox, fine.crs)
    idx2, valid2, cf2 = core.load_index_scene(scene, fine, "MNDWI")
    vals2 = idx2[valid2]
    if vals2.size < 1000:
        result["fine_status"] = f"too few usable pixels ({vals2.size})"
        return result
    thr2 = core.otsu_threshold(vals2)
    water2 = clean_water(idx2 > thr2, valid2)
    try:
        line2, info2 = waterline_from_mask(water2, valid2, fine, f_xy, reference=roi_line)
    except ValueError as exc:
        result["fine_status"] = str(exc)
        return result

    # A fine pass can lock onto a cove, backwater or salt pan that happens to sit
    # near the corridor end, giving a short hook instead of the open coast. The
    # coarse line already located the coast, so reject the fine result when it
    # covers less than half of the coarse stretch and its ends are less than
    # half as far apart, or when it turns away from the coast reference.
    anchor_xy = result.get("anchor_xy")
    if anchor_xy:
        coarse_trim, _ = trim_about_centre(result["line"], anchor_xy, roi_km)
        fine_trim, _ = trim_about_centre(line2, anchor_xy, roi_km)
        a_c = alignment_deg(coarse_trim, coast_ref) if coast_ref is not None else None
        a_f = alignment_deg(fine_trim, coast_ref) if coast_ref is not None else None
        c_span = Point(*coarse_trim.coords[0]).distance(Point(*coarse_trim.coords[-1]))
        f_span = Point(*fine_trim.coords[0]).distance(Point(*fine_trim.coords[-1]))
        reason = None
        if not fine_covers_coast(coarse_trim, fine_trim):
            reason = (f"fine baseline rejected: it followed {fine_trim.length / 1000.0:.1f} km"
                      f" of a {coarse_trim.length / 1000.0:.1f} km coarse stretch "
                      f"(ends {f_span / 1000.0:.1f} km apart vs {c_span / 1000.0:.1f} km)")
        elif (a_c is not None and a_f is not None
              and a_f > MAX_FINE_ALIGN_DEG and a_f > a_c + 15.0):
            reason = (f"fine baseline rejected: {a_f:.0f} deg from the coast reference "
                      f"vs {a_c:.0f} deg for the coarse line")
        if reason is not None:
            result["fine_status"] = reason
            if a_c is not None:
                result["coarse_alignment_deg"] = round(a_c, 1)
            if a_f is not None:
                result["rejected_fine_alignment_deg"] = round(a_f, 1)
            result["rejected_fine_km"] = round(fine_trim.length / 1000.0, 3)
            result["rejected_fine_span_km"] = round(f_span / 1000.0, 3)
            return result

    result.update({"stage": "fine", "grid": fine, "line": line2, "valid": valid2,
                   "cloud_fraction": cf2, "threshold": thr2,
                   "index": idx2, "water": water2,
                   "fine_pixels": int(vals2.size),
                   "fine_grid_width_px": fine.width, "fine_grid_height_px": fine.height,
                   **info2})
    result["coarse_info"] = info
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2025-12-31")
    ap.add_argument("--res-m", type=float, default=20.0,
                    help="fine grid resolution for the corridor waterline")
    ap.add_argument("--coarse-m", type=float, default=80.0,
                    help="coarse pass resolution; reads COG overviews, few MB")
    ap.add_argument("--corridor-m", type=float, default=3000.0,
                    help="half-width of the fine read around the trimmed coarse waterline")
    ap.add_argument("--buffer-m", type=float, default=1000.0)
    ap.add_argument("--max-cloud", type=float, default=10.0)
    ap.add_argument("--sites", default="")
    args = ap.parse_args()

    sites = load_sites()
    wanted = [s.strip() for s in args.sites.split(",") if s.strip()] or sorted(sites)
    rows, feats = [], []
    log = {"run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
           "reference_window": [args.start, args.end],
           "grid_res_m": args.res_m, "buffer_m": args.buffer_m,
           "method": "MNDWI + Otsu on a scene covering the box centre", "sites": {}}

    for sid in wanted:
        s = sites[sid]
        lon0, lon1 = s["lon_range"]
        lat0, lat1 = s["lat_range"]
        clon, clat = (lon0 + lon1) / 2.0, (lat0 + lat1) / 2.0
        bbox = (lon0, lat0, lon1, lat1)
        print(f"\n=== {sid} bbox={bbox} centre=({clat:.3f},{clon:.3f}) ===", flush=True)

        candidates: list[core.Scene] = []
        covering: list[core.Scene] = []
        try:
            for max_cloud in (args.max_cloud, 25.0, 40.0):
                candidates = core.search_sentinel2(bbox, args.start, args.end,
                                                   max_cloud=max_cloud, limit=200)
                scored = [(coverage_fraction(sc, bbox), sc) for sc in candidates]
                covering = [sc for cov, sc in scored if cov >= 0.90]
                if covering:
                    break
                if scored:
                    best_cov = max(cov for cov, _ in scored)
                    covering = [sc for cov, sc in scored if cov >= best_cov - 1e-6]
                    if covering:
                        break
        except Exception as exc:  # noqa: BLE001
            print(f"  STAC search failed for {sid}: {type(exc).__name__}: {exc}")
            rows.append({"site_id": sid, "status": "SEARCH_FAILED"})
            log["sites"][sid] = {"status": "SEARCH_FAILED", "error": str(exc)}
            continue
        if not covering:
            rows.append({"site_id": sid, "status": "NO_SCENE_COVERING_CENTRE"})
            log["sites"][sid] = {"status": "NO_SCENE_COVERING_CENTRE"}
            print("  no scene footprint covers the site box", flush=True)
            continue
        covering.sort(key=lambda sc: (sc.cloud_cover if sc.cloud_cover is not None else 999))
        scene = covering[0]
        cov = coverage_fraction(scene, bbox)
        print(f"  reference scene {scene.scene_id} {scene.date} cloud={scene.cloud_cover} "
              f"box coverage={cov:.2f} ({len(covering)} candidates at this coverage)",
              flush=True)
        if cov < 0.90:
            print(f"  warning: best available scene covers only {cov:.0%} of the box",
                  flush=True)

        print(f"  coarse pass at {args.coarse_m:.0f} m, fine pass at {args.res_m:.0f} m",
              flush=True)
        coast_ref = ne_substretch(sid)
        if coast_ref is not None:
            tr = Transformer.from_crs(core.WGS84, core.utm_epsg((lon0 + lon1) / 2, (lat0 + lat1) / 2),
                                      always_xy=True)
            coast_ref = shp_transform(tr.transform, coast_ref)
        try:
            found = locate_baseline(scene, bbox, args.coarse_m, args.res_m,
                                    args.corridor_m, s["roi_km"], coast_ref=coast_ref)
        except ValueError as exc:
            print(f"  waterline extraction failed: {exc}")
            rows.append({"site_id": sid, "status": f"WATERLINE_FAILED: {exc}",
                         "reference_scene": scene.scene_id})
            log["sites"][sid] = {"status": "WATERLINE_FAILED", "error": str(exc),
                                 "scene": scene.scene_id}
            continue
        except Exception as exc:  # noqa: BLE001 - a network failure must not abort other sites
            print(f"  imagery read failed for {sid}: {type(exc).__name__}: {exc}")
            rows.append({"site_id": sid, "status": f"READ_FAILED: {type(exc).__name__}",
                         "reference_scene": scene.scene_id})
            log["sites"][sid] = {"status": "READ_FAILED", "error": str(exc),
                                 "scene": scene.scene_id}
            continue
        line, grid = found["line"], found["grid"]
        thr, valid = found["threshold"], found["valid"]
        cloud_frac = found["cloud_fraction"]
        info = {k: v for k, v in found.items()
                if k not in ("line", "grid", "valid", "threshold", "cloud_fraction",
                             "index", "water", "coarse_info")}
        print(f"  {found['stage']} waterline {line.length / 1000.0:.1f} km, "
              f"thr={thr:.4f}, grid {grid.width}x{grid.height}, "
              f"cloud={cloud_frac:.3f}", flush=True)

        c_xy = centre_xy(bbox, grid.crs)
        roi_km = s["roi_km"]
        anchor_xy = found.get("anchor_xy") or c_xy
        trimmed, d0 = trim_about_centre(line, anchor_xy, roi_km)
        # A coarse fallback is pixel-level at 80 m; smooth it before it becomes
        # the transect baseline, otherwise 100 m spaced transects inherit an
        # 80 m zigzag and their bearings swing wildly.
        simplify_m = 2.0
        if found.get("stage") == "coarse":
            simplify_m = max(2.0, found.get("coarse_m", 80.0) * 0.75)
        simplified = trimmed.simplify(simplify_m, preserve_topology=False)
        align = alignment_deg(simplified, coast_ref)
        baseline_ll = to_lonlat(simplified, grid)
        aoi_ll = to_lonlat(simplified.buffer(args.buffer_m, cap_style=2, join_style=2), grid)
        aoi_clip = aoi_ll.intersection(box(lon0, lat0, lon1, lat1))
        if aoi_clip.is_empty:
            aoi_clip = aoi_ll

        km = geodesic_km(baseline_ll)
        b = aoi_clip.bounds
        status = "OK" if km >= MIN_WATERLINE_KM else "SHORT_WATERLINE"
        ne_km = None
        if coast_ref is not None and not coast_ref.is_empty:
            ne_km = round(float(np.median([coast_ref.distance(Point(x, y))
                                           for x, y in simplified.coords])) / 1000.0, 3)
        align_txt = f", align={align:.1f} deg" if align is not None else ""
        print(f"  trimmed to {km:.2f} km (from {line.length / 1000.0:.1f} km, "
              f"start {d0 / 1000.0:.1f} km), anchor={found.get('anchor_source')}, "
              f"distance to NE={ne_km} km{align_txt}, {status}", flush=True)
        if found.get("fine_status"):
            print(f"  fine pass: {found['fine_status']}", flush=True)

        for kind, geom in (("aoi", aoi_clip), ("transect_baseline", baseline_ll),
                           ("reference_waterline", baseline_ll)):
            feats.append({
                "type": "Feature",
                "properties": {
                    "site_id": sid, "kind": kind,
                    "reference_scene": scene.scene_id, "reference_date": scene.date,
                    "reference_cloud_pct": scene.cloud_cover,
                    "buffer_m": args.buffer_m if kind == "aoi" else None,
                    "source": "Sentinel-2 L2A MNDWI waterline (this run)",
                    "run_timestamp_utc": log["run_timestamp_utc"],
                },
                "geometry": mapping(geom),
            })

        rows.append({
            "site_id": sid,
            "status": status,
            "reference_scene": scene.scene_id,
            "reference_date": scene.date,
            "reference_cloud_pct": scene.cloud_cover,
            "scene_coverage_frac": round(cov, 3),
            "otsu_threshold": round(thr, 5),
            "stage": found["stage"],
            "coarse_threshold": round(found["coarse_threshold"], 5),
            "coarse_m": args.coarse_m,
            "corridor_m": args.corridor_m,
            "cloud_fraction_aoi": round(cloud_frac, 4),
            "usable_pixel_fraction": round(float(valid.mean()), 4),
            "component_km": round(line.length / 1000.0, 3),
            "waterline_km": round(km, 3),
            "waterline_vertices": len(baseline_ll.coords),
            "roi_km": roi_km,
            "aoi_bbox_wgs84": ",".join(f"{v:.6f}" for v in b),
            "aoi_bbox_width_km": round((b[2] - b[0]) * 111.0 *
                                       np.cos(np.radians((b[1] + b[3]) / 2)), 3),
            "aoi_bbox_height_km": round((b[3] - b[1]) * 111.0, 3),
            "grid_width_px": grid.width, "grid_height_px": grid.height,
            "grid_crs": str(grid.crs),
            "anchor_source": found.get("anchor_source"),
            "baseline_distance_to_ne_km": ne_km,
            "baseline_alignment_deg": round(align, 1) if align is not None else None,
            "fine_status": found.get("fine_status"),
            **info,
        })
        log["sites"][sid] = {
            "status": status, "scene": scene.scene_id, "date": scene.date,
            "scene_coverage_frac": round(cov, 3),
            "waterline_km": round(km, 3), "component_km": round(line.length / 1000.0, 3),
            "threshold": round(thr, 5), "cloud_fraction": round(cloud_frac, 4),
            "aoi_bounds": [round(v, 6) for v in b],
            "anchor_source": found.get("anchor_source"),
            "baseline_distance_to_ne_km": ne_km,
            "baseline_alignment_deg": round(align, 1) if align is not None else None,
            "fine_status": found.get("fine_status"),
            "endpoints_lonlat": [list(map(lambda v: round(v, 6), baseline_ll.coords[0])),
                                 list(map(lambda v: round(v, 6), baseline_ll.coords[-1]))],
            **info,
        }

        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(11, 6))
        ax.imshow(np.where(valid, found["index"], np.nan), cmap="RdBu", vmin=-0.7, vmax=0.7)
        ax.imshow(np.ma.masked_where(~found["water"], found["water"]),
                  cmap="Blues", alpha=0.45)
        xs, ys = trimmed.xy
        inv = ~grid.transform
        cols = inv.a * np.array(xs) + inv.b * np.array(ys) + inv.c
        rr = inv.d * np.array(xs) + inv.e * np.array(ys) + inv.f
        ax.plot(cols, rr, "k-", lw=1.6)
        ax.plot([grid.width / 2], [grid.height / 2], "k+", ms=10)
        ax.set_title(f"{sid} baseline {km:.1f} km ({found['stage']} pass) - "
                     f"{scene.scene_id} {scene.date}")
        ax.set_xticks([]); ax.set_yticks([])
        fig.savefig(OUT / f"aoi_preview_{sid}.png", dpi=120, bbox_inches="tight")
        plt.close(fig)

    if not feats:
        raise SystemExit("no AOIs produced; check the log")

    gj = OUT / "path_c_imagery_aoi.geojson"
    # A subset run (--sites) must not delete the other sites' corridors.
    kept = []
    if gj.exists():
        try:
            old = json.loads(gj.read_text(encoding="utf-8"))
            kept = [f for f in old.get("features", [])
                    if f.get("properties", {}).get("site_id") not in wanted]
        except Exception:  # noqa: BLE001 - an unreadable old file is simply replaced
            kept = []
    gj.write_text(json.dumps({"type": "FeatureCollection", "features": kept + feats},
                             indent=2), encoding="utf-8")

    if rows:
        fields = sorted({k for r in rows for k in r})
        mpath = OUT / "path_c_aoi_metrics.csv"
        old_rows = []
        if mpath.exists():
            with mpath.open(encoding="utf-8") as f:
                old_rows = [r for r in csv.DictReader(f) if r.get("site_id") not in wanted]
        for r in old_rows:
            fields = sorted(set(fields) | set(r))
        with mpath.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(old_rows + rows)
    log_path = LOGS / f"aoi_from_imagery_{core.utc_stamp()}.json"
    core.write_json(log_path, log)
    print(f"\nwrote {gj}\nwrote {OUT / 'path_c_aoi_metrics.csv'}\nwrote {log_path}")


if __name__ == "__main__":
    main()
