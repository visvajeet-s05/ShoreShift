"""Shared extraction helpers used by the pilot and experiment drivers."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely.geometry import shape

from pipeline.shoreline import core

ROOT = Path(__file__).resolve().parents[2]
VERIFIED = ROOT / "data" / "processed" / "path_c_verified_boundaries.geojson"
IMAGERY_AOI = ROOT / "data" / "processed" / "path_c_imagery_aoi.geojson"


def _read_features(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_verified(sid: str) -> tuple:
    """Return (aoi_polygon, baseline_line) for a site.

    The authoritative source is the imagery-derived AOI (15_aoi_from_imagery).
    The Natural Earth corridor (10_verify_sites) is used only if the imagery
    AOI is absent, and the caller's provenance records which one was used.
    """
    for path, kinds in ((IMAGERY_AOI, ("aoi", "transect_baseline")),
                        (VERIFIED, (None, "coastline_substretch"))):
        if not Path(path).exists():
            continue
        aoi = baseline = None
        for f in _read_features(path)["features"]:
            p = f["properties"]
            if p.get("site_id") != sid:
                continue
            if kinds[0] is not None and p.get("kind") == kinds[0]:
                aoi = shape(f["geometry"])
            elif p.get("kind") == kinds[1]:
                baseline = shape(f["geometry"])
        if aoi is not None and baseline is not None:
            return aoi, baseline
    raise SystemExit(f"no AOI/baseline for {sid}; run 15_aoi_from_imagery.py")


def grid_for(sid: str, res_m: float = 10.0) -> core.Grid:
    aoi, _ = load_verified(sid)
    return core.make_grid(tuple(aoi.bounds), res_m=res_m)


def baseline_xy(sid: str, grid: core.Grid) -> np.ndarray:
    _, baseline = load_verified(sid)
    tr = Transformer.from_crs(core.WGS84, grid.crs, always_xy=True)
    xs, ys = tr.transform(*zip(*list(baseline.coords)))
    return np.column_stack([xs, ys])


def transects_from_geojson(path: Path) -> list[core.Transect]:
    gj = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for f in gj["features"]:
        p = f["properties"]
        out.append(core.Transect(
            transect_id=int(p["transect_id"]),
            x=float(p["baseline_x"]), y=float(p["baseline_y"]),
            nx=float(p["seaward_nx"]), ny=float(p["seaward_ny"]),
        ))
    out.sort(key=lambda t: t.transect_id)
    return out


@dataclass
class Extraction:
    positions: list[dict]
    index: np.ndarray
    mask: np.ndarray
    valid: np.ndarray
    threshold: float
    cloud_fraction: float

    @property
    def n_ok(self) -> int:
        return sum(1 for r in self.positions if r["quality"] == "OK")


def extract(scene: core.Scene, grid: core.Grid, transects: list[core.Transect],
            index_name: str) -> Extraction:
    index, valid, cloud_fraction = core.load_index_scene(scene, grid, index_name)
    vals = index[valid]
    if vals.size < 500:
        raise ValueError(f"too few usable pixels for {scene.scene_id}: {vals.size}")
    thr = core.otsu_threshold(vals)
    positions = core.sample_along_transects(index, valid, grid, transects, thr,
                                            auto_orient=False)
    mask = (valid & (index > thr)).astype("uint8")
    return Extraction(positions=positions, index=index, mask=mask, valid=valid,
                      threshold=thr, cloud_fraction=cloud_fraction)


def load_manifest(sid: str) -> dict:
    path = ROOT / "data" / "manifests" / f"scene_manifest_{sid}.json"
    if not path.exists():
        raise SystemExit(f"missing {path}; run 20_scene_manifest.py")
    return json.loads(path.read_text(encoding="utf-8"))


def scenes_index(sid: str) -> dict[str, core.Scene]:
    data = load_manifest(sid)
    out: dict[str, core.Scene] = {}
    for key in ("sentinel2", "landsat"):
        for r in data.get(key, []):
            out[r["scene_id"]] = core.Scene(
                sensor=r["sensor"], scene_id=r["scene_id"], datetime_utc=r["datetime_utc"],
                cloud_cover=r.get("cloud_cover_pct"), assets=r["assets"],
                collection=r["collection"], endpoint=r["endpoint"],
                extra={"boa_offset_applied": r.get("boa_offset_applied")},
            )
    return out
