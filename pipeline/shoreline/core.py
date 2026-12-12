"""ShoreShift Path C core library.

Real satellite shoreline processing:
  * STAC search (Earth Search for Sentinel-2, Planetary Computer for Landsat)
  * windowed COG reading and reprojection onto a common metric grid
  * per-sensor surface-reflectance scaling and cloud/shadow masking
  * spectral water indices (NDWI, MNDWI, AWEI) + Otsu thresholding
  * transect-based sub-pixel shoreline extraction
  * cross-sensor disagreement metrics and shoreline-change statistics

No synthetic data is produced here. Every array comes from a COG asset whose
href is recorded alongside the output.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Iterable

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.transform import Affine, from_bounds
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import from_bounds as win_from_bounds
from scipy.ndimage import map_coordinates

WGS84 = "EPSG:4326"
EARTH_SEARCH = "https://earth-search.aws.element84.com/v1"
PLANETARY_COMPUTER = "https://planetarycomputer.microsoft.com/api/stac/v1"
SAS_ENDPOINT = "https://planetarycomputer.microsoft.com/api/sas/v1/sign"

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "data" / "cache" / "reflective_arrays"

# Sentinel-2 L2A baseline 04.00 offset applies from this date onwards.
S2_OFFSET_DATE = datetime(2022, 1, 25, tzinfo=timezone.utc)


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def utm_epsg(lon: float, lat: float) -> str:
    zone = int((lon + 180) // 6) + 1
    return f"EPSG:{32600 + zone if lat >= 0 else 32700 + zone}"


def bbox_center(bbox: tuple[float, float, float, float]) -> tuple[float, float]:
    return ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)


def http_json(url: str, payload: dict | None = None, timeout: int = 90,
              attempts: int = 6) -> dict:
    """JSON request with retry on transient failures.

    STAC endpoints intermittently return 502/503 under load. A catalogue query
    that dies on the first 502 leaves a half-written inventory, so transient
    server errors are retried with a short exponential backoff.
    """
    last: Exception | None = None
    for attempt in range(attempts):
        if payload is None:
            req = urllib.request.Request(url, headers={"Accept": "application/json",
                                                       "User-Agent": "ShoreShift-PathC"})
        else:
            req = urllib.request.Request(
                url, data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json", "Accept": "application/geo+json",
                         "User-Agent": "ShoreShift-PathC"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last = exc
            if attempt == attempts - 1:
                raise
        time.sleep(min(1.5 * (2 ** attempt), 30.0))
    raise last  # pragma: no cover - loop always returns or raises


# --------------------------------------------------------------------------- #
# STAC search
# --------------------------------------------------------------------------- #
@dataclass
class Scene:
    sensor: str
    scene_id: str
    datetime_utc: str
    cloud_cover: float | None
    assets: dict[str, str]
    collection: str
    endpoint: str
    extra: dict = field(default_factory=dict)

    @property
    def date(self) -> str:
        return self.datetime_utc[:10]

    @property
    def dt(self) -> datetime:
        return datetime.fromisoformat(self.datetime_utc.replace("Z", "+00:00"))

    def to_row(self) -> dict:
        return {
            "sensor": self.sensor,
            "scene_id": self.scene_id,
            "datetime_utc": self.datetime_utc,
            "date": self.date,
            "cloud_cover_pct": self.cloud_cover,
            "collection": self.collection,
            "endpoint": self.endpoint,
        }


S2_ASSET_MAP = {
    "blue": "blue", "green": "green", "red": "red",
    "nir": "nir", "swir1": "swir16", "swir2": "swir22", "scl": "scl",
}
LANDSAT_ASSET_MAP = {
    "blue": "blue", "green": "green", "red": "red",
    "nir": "nir08", "swir1": "swir16", "swir2": "swir22", "qa": "qa_pixel",
}


def _paginate(url: str, body: dict, max_pages: int = 20) -> list[dict]:
    """Follow STAC `next` links, returning all features."""
    features: list[dict] = []
    page = http_json(url, body)
    features.extend(page.get("features", []))
    pages = 1
    while pages < max_pages:
        nxt = next((l for l in page.get("links", []) if l.get("rel") == "next"), None)
        if not nxt:
            break
        method = (nxt.get("method") or "GET").upper()
        href = nxt["href"]
        try:
            if method == "POST":
                page = http_json(href, nxt.get("body") or {})
            else:
                page = http_json(href)
        except Exception:  # noqa: BLE001 - pagination failure must not lose the first page
            break
        features.extend(page.get("features", []))
        pages += 1
    return features


def search_sentinel2(bbox, start: str, end: str, max_cloud: float = 30.0,
                     limit: int = 200, max_pages: int = 40) -> list[Scene]:
    body = {
        "collections": ["sentinel-2-l2a"],
        "bbox": list(bbox),
        "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
        "limit": min(limit, 1000),
        "query": {"eo:cloud_cover": {"lt": max_cloud}},
    }
    feats = _paginate(f"{EARTH_SEARCH}/search", body, max_pages=max_pages)
    out: list[Scene] = []
    for f in feats:
        a = f.get("assets", {})
        assets = {k: a[v]["href"] for k, v in S2_ASSET_MAP.items() if v in a}
        out.append(Scene(
            sensor="sentinel-2",
            scene_id=f["id"],
            datetime_utc=f["properties"]["datetime"],
            cloud_cover=f["properties"].get("eo:cloud_cover"),
            assets=assets,
            collection="sentinel-2-l2a",
            endpoint=EARTH_SEARCH,
            extra={"platform": f["properties"].get("platform"),
                   "epsg": f["properties"].get("proj:epsg"),
                   "boa_offset_applied": f["properties"].get("earthsearch:boa_offset_applied"),
                   "scene_bbox": f.get("bbox")},
        ))
    out.sort(key=lambda s: s.datetime_utc)
    return out


def search_landsat(bbox, start: str, end: str, max_cloud: float = 30.0,
                   limit: int = 200, platforms: Iterable[str] = ("landsat-8", "landsat-9"),
                   max_pages: int = 40) -> list[Scene]:
    body = {
        "collections": ["landsat-c2-l2"],
        "bbox": list(bbox),
        "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
        "limit": min(limit, 1000),
        "query": {"eo:cloud_cover": {"lt": max_cloud}},
    }
    feats = _paginate(f"{PLANETARY_COMPUTER}/search", body, max_pages=max_pages)
    wanted = {p.lower() for p in platforms}
    out: list[Scene] = []
    for f in feats:
        platform = str(f["properties"].get("platform", "")).lower()
        if platform not in wanted:
            continue
        a = f.get("assets", {})
        assets = {k: a[v]["href"] for k, v in LANDSAT_ASSET_MAP.items() if v in a}
        out.append(Scene(
            sensor=platform,
            scene_id=f["id"],
            datetime_utc=f["properties"]["datetime"],
            cloud_cover=f["properties"].get("eo:cloud_cover"),
            assets=assets,
            collection="landsat-c2-l2",
            endpoint=PLANETARY_COMPUTER,
            extra={"platform": f["properties"].get("platform"),
                   "landsat:wrs_path": f["properties"].get("landsat:wrs_path"),
                   "landsat:wrs_row": f["properties"].get("landsat:wrs_row"),
                   "scene_bbox": f.get("bbox")},
        ))
    out.sort(key=lambda s: s.datetime_utc)
    return out


@lru_cache(maxsize=512)
def sign_href(href: str) -> str:
    """Make an asset href readable. Non-Planetary-Computer hrefs pass through.

    Earth Search normally returns pre-signed HTTPS hrefs, but a minority of
    items still advertise the raw ``s3://sentinel-s2-l2a/...`` object. That
    bucket is publicly readable over HTTPS, so rewrite it instead of failing
    the read with ``Protocol "s3" not supported``.
    """
    if href.startswith("s3://sentinel-s2-l2a/"):
        return ("https://sentinel-s2-l2a.s3.amazonaws.com/"
                + href[len("s3://sentinel-s2-l2a/"):])
    if "blob.core.windows.net" not in href:
        return href
    signed = http_json(f"{SAS_ENDPOINT}?" + urllib.parse.urlencode({"href": href}))
    return signed["href"]


# --------------------------------------------------------------------------- #
# raster reading onto a common grid
# --------------------------------------------------------------------------- #
@dataclass
class Grid:
    transform: Affine
    crs: CRS
    width: int
    height: int

    @property
    def bbox_bounds(self) -> tuple[float, float, float, float]:
        return (self.transform.c, self.transform.f + self.transform.e * self.height,
                self.transform.c + self.transform.a * self.width, self.transform.f)


def grid_from_bounds(bounds: tuple[float, float, float, float], crs: CRS,
                     res_m: float = 10.0) -> Grid:
    """Grid snapped to a metric bounds rectangle (same CRS as the source)."""
    x0, y0, x1, y1 = bounds
    width = max(2, int(math.ceil((x1 - x0) / res_m)))
    height = max(2, int(math.ceil((y1 - y0) / res_m)))
    return Grid(transform=Affine(res_m, 0.0, x0, 0.0, -res_m, y1),
                crs=crs, width=width, height=height)


def make_grid(bbox_wgs84, res_m: float = 10.0) -> Grid:
    lon0, lat0, lon1, lat1 = bbox_wgs84
    epsg = utm_epsg(*bbox_center(bbox_wgs84))
    crs = CRS.from_string(epsg)
    tr = Transformer.from_crs(WGS84, epsg, always_xy=True)
    xs, ys = [], []
    for lon, lat in [(lon0, lat0), (lon1, lat0), (lon0, lat1), (lon1, lat1)]:
        x, y = tr.transform(lon, lat)
        xs.append(x)
        ys.append(y)
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    width = max(2, int(math.ceil((x1 - x0) / res_m)))
    height = max(2, int(math.ceil((y1 - y0) / res_m)))
    transform = Affine(res_m, 0.0, x0, 0.0, -res_m, y1)
    return Grid(transform=transform, crs=crs, width=width, height=height)


def _grid_signature(grid: Grid) -> str:
    t = grid.transform
    return (f"{grid.crs}|{t.a:.6f},{t.b:.6f},{t.c:.6f},{t.d:.6f},{t.e:.6f},{t.f:.6f}"
            f"|{grid.width}x{grid.height}")


def cache_path(href: str, grid: Grid, resampling: Resampling, dtype: str) -> Path:
    key = hashlib.sha1(
        f"{href}|{_grid_signature(grid)}|{resampling!r}|{dtype}".encode()
    ).hexdigest()[:24]
    return CACHE_DIR / f"{key}.npy"


def _cache_enabled() -> bool:
    return os.environ.get("SHORESHIFT_CACHE", "1") not in ("0", "false", "no")


def read_onto_grid(href: str, grid: Grid, resampling: Resampling = Resampling.bilinear,
                   dtype: str = "float32", nodata: float = np.nan,
                   attempts: int = 4) -> np.ndarray:
    """Read one band onto the metric grid, with a local array cache.

    The cache stores the *real* reprojected pixels, keyed by the signed asset
    URL, grid geometry, resampling and dtype, with a JSON sidecar naming the
    source. It only avoids re-downloading the same window; it never substitutes
    values. Set SHORESHIFT_CACHE=0 to bypass it.
    """
    href = sign_href(href)
    cpath = cache_path(href, grid, resampling, dtype)
    if _cache_enabled() and cpath.exists():
        try:
            arr = np.load(cpath)
            if arr.shape == (grid.height, grid.width):
                return arr.astype(dtype, copy=False)
        except Exception:  # noqa: BLE001 - a corrupt cache entry is just ignored
            pass

    # CPL_VSIL_CURL_USE_HEAD=NO: some object stores stall on HEAD requests, and
    # /vsicurl/ probes the file size with HEAD by default. A range GET works.
    env = rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                       CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.tif,.TIF,.jp2",
                       CPL_VSIL_CURL_USE_HEAD="NO",
                       GDAL_HTTP_MULTIPLEX="YES",
                       GDAL_HTTP_TIMEOUT="90",
                       GDAL_HTTP_CONNECTTIMEOUT="20",
                       GDAL_HTTP_MAX_RETRY="4",
                       GDAL_HTTP_RETRY_DELAY="2",
                       VSI_CACHE="TRUE")

    last: Exception | None = None
    for attempt in range(attempts):
        dst = np.full((grid.height, grid.width), nodata, dtype=dtype)
        try:
            with env:
                with rasterio.open("/vsicurl/" + href) as ds:
                    src_bounds = transform_bounds(grid.crs, ds.crs, *grid.bbox_bounds,
                                                  densify_pts=21)
                    win = win_from_bounds(*src_bounds, transform=ds.transform)
                    win = win.round_offsets().round_lengths()
                    win = rasterio.windows.Window(
                        max(0, win.col_off), max(0, win.row_off),
                        min(win.width, ds.width - max(0, win.col_off)),
                        min(win.height, ds.height - max(0, win.row_off)),
                    )
                    if win.width <= 0 or win.height <= 0:
                        raise ValueError(f"scene does not intersect AOI: {href}")
                    # read enough source pixels to sample the target grid faithfully
                    out_w = max(2, min(int(win.width), int(grid.width * 1.5) + 8))
                    out_h = max(2, min(int(win.height), int(grid.height * 1.5) + 8))
                    src = ds.read(1, window=win, out_shape=(out_h, out_w),
                                  resampling=resampling, boundless=True,
                                  fill_value=0).astype("float32")
                    src_transform = (ds.window_transform(win)
                                     @ Affine.scale(win.width / out_w, win.height / out_h))
                    reproject(
                        source=src, destination=dst,
                        src_transform=src_transform, src_crs=ds.crs,
                        dst_transform=grid.transform, dst_crs=grid.crs,
                        resampling=resampling, src_nodata=None, dst_nodata=nodata,
                    )
        except Exception as exc:  # noqa: BLE001 - network reads are retried
            last = exc
            if attempt + 1 < attempts:
                time.sleep(min(30, 4 * (attempt + 1)))
            continue

        if _cache_enabled():
            try:
                CACHE_DIR.mkdir(parents=True, exist_ok=True)
                tmp = cpath.with_suffix(".tmp.npy")
                np.save(tmp, dst)
                os.replace(tmp, cpath)
                write_json(cpath.with_suffix(".json"), {
                    "source_href": href,
                    "grid_crs": str(grid.crs),
                    "grid_transform": list(grid.transform)[:6],
                    "width": grid.width, "height": grid.height,
                    "resampling": repr(resampling), "dtype": dtype,
                    "created_utc": utc_stamp(),
                    "note": "cached pixels read from the named source asset",
                })
            except Exception:  # noqa: BLE001 - caching must never break a run
                pass
        return dst
    raise RuntimeError(f"failed to read {href} after {attempts} attempts: {last}")


# --------------------------------------------------------------------------- #
# per-sensor preprocessing
# --------------------------------------------------------------------------- #
def to_reflectance(arr: np.ndarray, sensor: str, scene_dt: datetime,
                   boa_offset_applied: bool | None = None) -> np.ndarray:
    """Convert stored DN to surface reflectance (0-1 scale).

    For Sentinel-2 the baseline-04.00 +1000 BOA offset must be removed *once*.
    `boa_offset_applied` reports whether the provider already removed it
    (Earth Search publishes this per item); when it is unknown we fall back to
    the acquisition-date rule.
    """
    a = arr.astype("float32")
    if sensor == "sentinel-2":
        # The baseline-04.00 +1000 BOA offset only exists for acquisitions on or
        # after S2_OFFSET_DATE. Before that date the flag is False because there
        # is no offset to apply, NOT because a shift is required; subtracting
        # 1000 there makes every dark pixel negative and masks most of the scene.
        if scene_dt < S2_OFFSET_DATE:
            return a / 10000.0
        # `boa_offset_applied=True` means the provider already removed the
        # offset, so the DN must NOT be shifted again.
        if boa_offset_applied is not None:
            needs_shift = not bool(boa_offset_applied)
        else:
            needs_shift = True
        if needs_shift:
            a = a - 1000.0
        return a / 10000.0
    if sensor.startswith("landsat"):
        return a * 0.0000275 - 0.2
    raise ValueError(f"unsupported sensor {sensor}")


def cloud_mask_sentinel2(scl: np.ndarray) -> np.ndarray:
    """True = usable. SCL: 0 nodata,1 saturated,3 shadow,8/9/10 cloud,11 snow."""
    bad = np.isin(np.rint(np.nan_to_num(scl, nan=0)).astype("int16"),
                  [0, 1, 3, 8, 9, 10, 11])
    return ~bad


def cloud_mask_landsat(qa_pixel: np.ndarray) -> np.ndarray:
    """True = usable. Mask fill/cloud/shadow/cirrus/snow bits of qa_pixel."""
    q = np.nan_to_num(qa_pixel, nan=0).astype("uint16")
    mask_bits = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5)
    return (q & mask_bits) == 0


def validated_band(scene: Scene, key: str, grid: Grid,
                   resampling: Resampling = Resampling.bilinear) -> np.ndarray:
    if key not in scene.assets:
        raise KeyError(f"{scene.sensor} {scene.scene_id} missing asset '{key}'")
    arr = read_onto_grid(scene.assets[key], grid, resampling=resampling)
    if key in ("scl", "qa"):
        return arr
    return to_reflectance(arr, scene.sensor, scene.dt,
                          boa_offset_applied=scene.extra.get("boa_offset_applied"))


def compute_index(bands: dict[str, np.ndarray], index: str) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        if index == "NDWI":
            g, n = bands["green"], bands["nir"]
            return (g - n) / (g + n)
        if index == "MNDWI":
            g, s1 = bands["green"], bands["swir1"]
            return (g - s1) / (g + s1)
        if index == "AWEI":
            g, n, s1, s2 = bands["green"], bands["nir"], bands["swir1"], bands["swir2"]
            return 4.0 * (g - s1) - (0.25 * n + 2.75 * s2)
    raise ValueError(f"unknown index {index}")


INDEX_REQUIREMENTS = {
    "NDWI": ("green", "nir"),
    "MNDWI": ("green", "swir1"),
    "AWEI": ("green", "nir", "swir1", "swir2"),
}


# --------------------------------------------------------------------------- #
# thresholding
# --------------------------------------------------------------------------- #
def otsu_threshold(values: np.ndarray, bins: int = 256) -> float:
    v = values[np.isfinite(values)]
    if v.size < 50:
        raise ValueError("not enough valid pixels for Otsu threshold")
    lo, hi = np.nanpercentile(v, [0.5, 99.5])
    if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
        lo, hi = float(np.min(v)), float(np.max(v))
    hist, edges = np.histogram(v, bins=bins, range=(lo, hi))
    hist = hist.astype("float64")
    total = hist.sum()
    if total == 0:
        raise ValueError("empty histogram")
    p = hist / total
    omega = np.cumsum(p)
    mu = np.cumsum(p * np.arange(bins))
    mu_t = mu[-1]
    denom = omega * (1.0 - omega)
    denom[denom == 0] = np.nan
    sigma_b = (mu_t * omega - mu) ** 2 / denom

    # For well separated classes the between-class variance forms a plateau.
    # Take the midpoint of the plateau rather than its first element.
    finite = np.isfinite(sigma_b)
    if not finite.any():
        raise ValueError("could not compute Otsu threshold")
    best = np.nanmax(sigma_b)
    tol = max(abs(best) * 1e-9, 1e-12)
    plateau = np.where(finite & (sigma_b >= best - tol))[0]
    k = int(plateau[len(plateau) // 2])
    return float(edges[k] + (edges[k + 1] - edges[k]) / 2)


# --------------------------------------------------------------------------- #
# transects
# --------------------------------------------------------------------------- #
@dataclass
class Transect:
    transect_id: int
    x: float          # baseline point, target CRS
    y: float
    nx: float         # seaward unit normal
    ny: float

    def point_at(self, distance_m: float) -> tuple[float, float]:
        return self.x + self.nx * distance_m, self.y + self.ny * distance_m

    def sample(self, distance_m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return (self.x + self.nx * distance_m, self.y + self.ny * distance_m)


def build_transects(baseline_xy: np.ndarray, spacing_m: float = 100.0,
                    seaward_reference: np.ndarray | None = None) -> list[Transect]:
    """Sample a polyline (Nx2, target CRS) at fixed spacing and build normals.

    Normals are oriented seaward: the side whose sample direction points toward
    `seaward_reference` (a water pixel cloud) is chosen when supplied, otherwise
    the right-hand normal is used.
    """
    if len(baseline_xy) < 2:
        raise ValueError("baseline needs >=2 vertices")
    diffs = np.diff(baseline_xy, axis=0)
    seg_len = np.hypot(diffs[:, 0], diffs[:, 1])
    cum = np.concatenate([[0.0], np.cumsum(seg_len)])
    total = cum[-1]
    if total < spacing_m:
        distances = np.array([total / 2])
    else:
        distances = np.arange(spacing_m / 2, total, spacing_m)

    out: list[Transect] = []
    ref = seaward_reference if seaward_reference is not None else np.empty((0, 2))
    ref_center = ref.mean(axis=0) if len(ref) else None

    for i, d in enumerate(distances):
        j = int(np.searchsorted(cum, d, side="right") - 1)
        j = min(max(j, 0), len(diffs) - 1)
        frac = (d - cum[j]) / seg_len[j] if seg_len[j] > 0 else 0.0
        x = baseline_xy[j, 0] + frac * diffs[j, 0]
        y = baseline_xy[j, 1] + frac * diffs[j, 1]
        tx, ty = diffs[j] / (seg_len[j] or 1.0)
        nx, ny = -ty, tx  # right-hand normal
        if ref_center is not None:
            seaward = np.array([ref_center[0] - x, ref_center[1] - y])
            if nx * seaward[0] + ny * seaward[1] < 0:
                nx, ny = -nx, -ny
        out.append(Transect(i, x, y, nx, ny))
    return out


def sample_along_transects(index: np.ndarray, valid: np.ndarray, grid: Grid,
                           transects: list[Transect], threshold: float,
                           half_length_m: float = 300.0,
                           step_m: float = 2.5,
                           auto_orient: bool = True,
                           max_gap_m: float = 30.0) -> list[dict]:
    """Sub-pixel shoreline position along each transect.

    Position is signed distance in metres from the baseline point; positive is
    seaward. Returns one record per transect with quality flags.

    A shoreline pixel is often masked at a surf beach: Sentinel-2 SCL can label
    the white water as cloud, so the profile reads valid land, a masked band,
    then valid water, and no adjacent valid pair straddles the threshold. When
    that happens and the masked band is at most `max_gap_m` wide, the crossing
    is interpolated between the last valid land sample and the first valid water
    sample; the width of that band is reported as `gap_m` so it is visible and
    can be screened. Wider gaps stay `NO_CROSSING`.
    """
    inv = ~grid.transform
    dist = np.arange(-half_length_m, half_length_m + 1e-9, step_m)
    idx_filled = np.nan_to_num(index, nan=0.0)
    valid_f = valid.astype("float32")

    rows_out: list[dict] = []
    for t in transects:
        xs, ys = t.sample(dist)
        cols = inv.a * xs + inv.b * ys + inv.c
        rows = inv.d * xs + inv.e * ys + inv.f
        vals = map_coordinates(idx_filled, [rows, cols], order=1, mode="constant", cval=np.nan)
        val_ok = map_coordinates(valid_f, [rows, cols], order=0, mode="constant", cval=0.0) > 0.5

        # seaward orientation check: water index should be higher seaward
        sign = 1.0
        if auto_orient:
            plus = np.nanmean(vals[dist > 100])
            minus = np.nanmean(vals[dist < -100])
            if np.isfinite(plus) and np.isfinite(minus) and plus < minus:
                sign = -1.0

        diff = vals - threshold
        # (crossing distance, bridged gap width, secant gradient across the gap)
        crossings: list[tuple[float, float, float | None]] = []
        for k in range(len(dist) - 1):
            if not (val_ok[k] and val_ok[k + 1]):
                continue
            a, b = diff[k], diff[k + 1]
            if np.isfinite(a) and np.isfinite(b) and a == a and b == b and a * b <= 0 and not (a == 0 and b == 0):
                if b != a:
                    frac = a / (a - b)
                else:
                    frac = 0.0
                crossings.append((float(dist[k] + frac * step_m), 0.0, None))
        if not crossings:
            last = None
            for k in range(len(dist)):
                if not val_ok[k] or not np.isfinite(diff[k]):
                    continue
                if last is not None and k > last + 1:
                    gap = float(dist[k] - dist[last])
                    a, b = diff[last], diff[k]
                    if gap <= max_gap_m and a * b <= 0 and not (a == 0 and b == 0):
                        frac = a / (a - b) if b != a else 0.0
                        secant = abs((vals[k] - vals[last]) / gap) if gap else np.nan
                        crossings.append((float(dist[last] + frac * gap), gap,
                                          float(secant) if np.isfinite(secant) else None))
                last = k
        if not crossings:
            rows_out.append({"transect_id": t.transect_id, "position_m": np.nan,
                             "n_crossings": 0, "quality": "NO_CROSSING",
                             "gradient": np.nan, "valid_frac": float(val_ok.mean()),
                             "gap_m": np.nan})
            continue

        # choose the crossing nearest the baseline that lies on the seaward side
        chosen = min(crossings, key=lambda c: abs(c[0]))
        pos = chosen[0] * sign
        # local gradient of the index (per metre); fall back to the secant over
        # a bridged gap when the interpolated position falls inside the gap
        k = int(np.argmin(np.abs(dist - pos * sign)))
        k0, k1 = max(0, k - 2), min(len(dist) - 1, k + 2)
        if dist[k1] != dist[k0] and np.isfinite(vals[k0]) and np.isfinite(vals[k1]):
            grad = abs((vals[k1] - vals[k0]) / (dist[k1] - dist[k0]))
        elif chosen[2] is not None:
            grad = chosen[2]
        else:
            grad = np.nan
        quality = "OK"
        if abs(pos) > half_length_m * 0.9:
            quality = "EDGE"
        elif len(crossings) > 3:
            quality = "MULTIPLE_CROSSINGS"
        elif not np.isfinite(grad) or grad < 1e-4:
            quality = "WEAK_GRADIENT"
        rows_out.append({
            "transect_id": t.transect_id,
            "position_m": float(pos),
            "n_crossings": len(crossings),
            "quality": quality,
            "gradient": float(grad) if np.isfinite(grad) else np.nan,
            "valid_frac": float(val_ok.mean()),
            "gap_m": chosen[1],
        })
    return rows_out


def transect_lonlat(transects: list[Transect], grid: Grid) -> np.ndarray:
    tr = Transformer.from_crs(grid.crs, WGS84, always_xy=True)
    lon, lat = tr.transform([t.x for t in transects], [t.y for t in transects])
    return np.column_stack([lon, lat])


def load_index_scene(scene: Scene, grid: Grid, index_name: str,
                     resampling_native: Resampling = Resampling.bilinear
                     ) -> tuple[np.ndarray, np.ndarray, float]:
    """Read the bands needed for one index, apply cloud masking.

    Returns (index_array, usable_mask, cloud_fraction_in_aoi).

    `usable_mask` requires all of: unmasked by the sensor QA layer, finite
    reflectance inside the physically plausible range, and a non-degenerate
    index value. Pixels failing these tests are excluded rather than clipped.
    """
    needed = INDEX_REQUIREMENTS[index_name]
    bands: dict[str, np.ndarray] = {}
    for key in needed:
        rs = Resampling.nearest if key in ("scl", "qa") else resampling_native
        bands[key] = validated_band(scene, key, grid, resampling=rs)

    if "scl" in scene.assets:
        scl = validated_band(scene, "scl", grid, resampling=Resampling.nearest)
        cloud_ok = cloud_mask_sentinel2(scl)
    elif "qa" in scene.assets:
        qa = validated_band(scene, "qa", grid, resampling=Resampling.nearest)
        cloud_ok = cloud_mask_landsat(qa)
    else:
        cloud_ok = np.ones((grid.height, grid.width), dtype=bool)

    spectral_ok = np.ones((grid.height, grid.width), dtype=bool)
    for key in needed:
        v = bands[key]
        spectral_ok &= np.isfinite(v) & (v >= -0.05) & (v <= 1.5)

    index = compute_index(bands, index_name)

    # near-zero denominators produce huge but "finite" indices; require the
    # normalising sum to carry at least 5% total reflectance (below that the
    # ratio is noise) and keep only physical index values
    if index_name in ("NDWI", "MNDWI"):
        second = bands["nir"] if index_name == "NDWI" else bands["swir1"]
        denom_ok = np.abs(bands["green"] + second) >= 0.05
    else:
        denom_ok = np.ones((grid.height, grid.width), dtype=bool)

    finite = np.isfinite(index) & (np.abs(index) <= 1.5)
    usable = cloud_ok & spectral_ok & denom_ok & finite
    cloud_fraction = float(1.0 - np.mean(cloud_ok))
    return index, usable, cloud_fraction


def water_reference_points(index: np.ndarray, valid: np.ndarray, grid: Grid,
                           threshold: float, max_points: int = 4000,
                           seed: int = 0) -> np.ndarray:
    """Return a subsample of water pixel centres (target CRS) for seaward orientation."""
    mask = valid & (index > threshold)
    rows, cols = np.nonzero(mask)
    if rows.size == 0:
        return np.empty((0, 2))
    rng = np.random.default_rng(seed)
    if rows.size > max_points:
        pick = rng.choice(rows.size, max_points, replace=False)
        rows, cols = rows[pick], cols[pick]
    xs = grid.transform.a * (cols + 0.5) + grid.transform.b * (rows + 0.5) + grid.transform.c
    ys = grid.transform.d * (cols + 0.5) + grid.transform.e * (rows + 0.5) + grid.transform.f
    return np.column_stack([xs, ys])


def transects_to_geojson(transects: list[Transect], grid: Grid, half_length_m: float = 300.0) -> dict:
    tr = Transformer.from_crs(grid.crs, WGS84, always_xy=True)
    feats = []
    for t in transects:
        (x0, y0), (x1, y1) = t.point_at(-half_length_m), t.point_at(half_length_m)
        lon0, lat0 = tr.transform(x0, y0)
        lon1, lat1 = tr.transform(x1, y1)
        feats.append({
            "type": "Feature",
            "properties": {"transect_id": t.transect_id, "baseline_x": t.x, "baseline_y": t.y,
                           "seaward_nx": t.nx, "seaward_ny": t.ny},
            "geometry": {"type": "LineString", "coordinates": [[lon0, lat0], [lon1, lat1]]},
        })
    return {"type": "FeatureCollection", "features": feats}


# --------------------------------------------------------------------------- #
# metrics
# --------------------------------------------------------------------------- #
def disagreement_stats(a: np.ndarray, b: np.ndarray) -> dict:
    m = np.isfinite(a) & np.isfinite(b)
    d = a[m] - b[m]
    if d.size == 0:
        return {"n": 0}
    return {
        "n": int(d.size),
        "mean_signed_m": float(np.mean(d)),
        "median_signed_m": float(np.median(d)),
        "mean_abs_m": float(np.mean(np.abs(d))),
        "median_abs_m": float(np.median(np.abs(d))),
        "rmse_m": float(np.sqrt(np.mean(d ** 2))),
        "p05_m": float(np.percentile(d, 5)),
        "p95_m": float(np.percentile(d, 95)),
        "sd_m": float(np.std(d, ddof=1)) if d.size > 1 else float("nan"),
    }


def linear_rate(years: np.ndarray, positions: np.ndarray) -> dict:
    m = np.isfinite(years) & np.isfinite(positions)
    x, y = years[m], positions[m]
    n = x.size
    if n < 3:
        return {"n": n, "lrr_m_per_yr": np.nan, "se": np.nan, "p_value": np.nan,
                "r2": np.nan, "status": "INSUFFICIENT_OBSERVATIONS"}
    slope, intercept = np.polyfit(x, y, 1)
    yhat = slope * x + intercept
    resid = y - yhat
    sxx = np.sum((x - x.mean()) ** 2)
    dof = n - 2
    s2 = np.sum(resid ** 2) / dof if dof > 0 else np.nan
    se = math.sqrt(s2 / sxx) if sxx > 0 and np.isfinite(s2) else np.nan
    t = slope / se if se and np.isfinite(se) else np.nan
    # two-sided p from Student t via scipy
    from scipy import stats
    p = float(2 * stats.t.sf(abs(t), dof)) if np.isfinite(t) else np.nan
    ss_tot = np.sum((y - y.mean()) ** 2)
    r2 = 1 - np.sum(resid ** 2) / ss_tot if ss_tot > 0 else np.nan
    return {"n": n, "lrr_m_per_yr": float(slope), "se": float(se) if np.isfinite(se) else np.nan,
            "p_value": p, "r2": float(r2) if np.isfinite(r2) else np.nan,
            "status": "OK"}


def classify_change(rate: dict, disagreement_m: float | None,
                    alpha: float = 0.05, disagreement_factor: float = 2.0) -> dict:
    """Four-way decision. No detectable change is NOT proof of stability."""
    if rate.get("status") != "OK":
        return {"decision": "INCONCLUSIVE", "reason": "insufficient_observations"}
    slope = rate["lrr_m_per_yr"]
    se = rate["se"]
    p = rate["p_value"]
    if not np.isfinite(slope) or not np.isfinite(se):
        return {"decision": "INCONCLUSIVE", "reason": "undefined_statistics"}
    # annualised disagreement floor: a slope smaller than cross-sensor
    # disagreement per year cannot be separated from measurement disagreement
    floor = (disagreement_m / 1.0) if disagreement_m else 0.0
    if p is not None and np.isfinite(p) and p < alpha:
        if abs(slope) <= floor:
            return {"decision": "INCONCLUSIVE",
                    "reason": "slope_exceeds_noise_but_below_cross_sensor_disagreement"}
        return {"decision": "DETECTABLE_EROSION" if slope < 0 else "DETECTABLE_ACCRETION",
                "reason": "significant_slope_exceeds_disagreement_floor"}
    return {"decision": "NO_DETECTABLE_CHANGE",
            "reason": "slope_not_significant_at_alpha"}


# --------------------------------------------------------------------------- #
# provenance
# --------------------------------------------------------------------------- #
def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
