"""Diagnostic: which rasterio/GDAL HTTP settings can read the S2 B03 COG?

Compares the current read_onto_grid settings against simpler variants and
reports elapsed time plus any error. Not part of the pipeline.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import time

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import Window

from pipeline.shoreline import core

HREF = ("https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/"
        "44/P/MV/2024/10/S2B_44PMV_20241026_0_L2A/B03.tif")
BBOX = (80.25, 13.05, 80.45, 13.35)

VARIANTS = {
    "plain": {},
    "current": dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                    CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.TIF,.jp2",
                    GDAL_HTTP_MULTIPLEX="YES",
                    GDAL_HTTP_TIMEOUT="45",
                    GDAL_HTTP_CONNECTTIMEOUT="15",
                    GDAL_HTTP_MAX_RETRY="3",
                    GDAL_HTTP_RETRY_DELAY="2",
                    VSI_CACHE="TRUE"),
    "no_multiplex": dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                         GDAL_HTTP_TIMEOUT="180",
                         GDAL_HTTP_CONNECTTIMEOUT="20"),
    "no_allowed_ext": dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                           GDAL_HTTP_MULTIPLEX="YES",
                           GDAL_HTTP_TIMEOUT="180",
                           GDAL_HTTP_CONNECTTIMEOUT="20"),
}


def try_variant(name: str, opts: dict) -> None:
    grid = core.make_grid(BBOX, res_m=20.0)
    t0 = time.time()
    try:
        with rasterio.Env(**opts):
            with rasterio.open("/vsicurl/" + HREF) as ds:
                sb = transform_bounds(grid.crs, ds.crs, *grid.bbox_bounds, densify_pts=21)
                win = rasterio.windows.from_bounds(*sb, transform=ds.transform)
                win = win.round_offsets().round_lengths()
                win = Window(max(0, win.col_off), max(0, win.row_off),
                             min(win.width, ds.width - max(0, win.col_off)),
                             min(win.height, ds.height - max(0, win.row_off)))
                dst = np.full((grid.height, grid.width), np.nan, dtype="float32")
                src = ds.read(1, window=win,
                              out_shape=(int(grid.height * 1.5) + 8,
                                         int(grid.width * 1.5) + 8),
                              resampling=Resampling.nearest).astype("float32")
                st = ds.window_transform(win) @ rasterio.Affine.scale(
                    win.width / src.shape[1], win.height / src.shape[0])
                reproject(source=src, destination=dst, src_transform=st, src_crs=ds.crs,
                          dst_transform=grid.transform, dst_crs=grid.crs,
                          resampling=Resampling.nearest, src_nodata=None, dst_nodata=np.nan)
        ok = np.isfinite(dst)
        print(f"{name:16s} OK  {time.time() - t0:6.1f}s  src={src.shape} "
              f"finite={ok.mean():.3f} median={float(np.nanmedian(dst)):.1f}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"{name:16s} FAIL {time.time() - t0:6.1f}s  {type(exc).__name__}: {exc}",
              flush=True)


def main() -> None:
    wanted = [a for a in _sys.argv[1:]] or list(VARIANTS)
    for name in wanted:
        try_variant(name, VARIANTS[name])


if __name__ == "__main__":
    main()
