"""Unit tests for the Path C core numerical routines (no network, synthetic only)."""
from __future__ import annotations

import math

import numpy as np
import pytest
from rasterio.crs import CRS
from rasterio.transform import Affine

from pipeline.shoreline import core


# --------------------------------------------------------------------------- #
# grid + transects
# --------------------------------------------------------------------------- #
def test_make_grid_is_metric_and_covers_bbox():
    bbox = (78.10, 8.45, 78.20, 8.55)
    g = core.make_grid(bbox, res_m=10.0)
    assert g.crs.to_string() == "EPSG:32644"
    assert abs(g.transform.a - 10.0) < 1e-9
    assert abs(g.transform.e + 10.0) < 1e-9
    # ~11.1 km x 11.1 km at 10 m -> ~1110 px each way
    assert 1000 < g.width < 1200
    assert 1000 < g.height < 1200


def test_build_transects_spacing_and_normals_are_unit():
    baseline = np.array([[0.0, 0.0], [1000.0, 0.0]])
    ts = core.build_transects(baseline, spacing_m=100.0)
    assert len(ts) == 10
    for t in ts:
        assert abs(math.hypot(t.nx, t.ny) - 1.0) < 1e-9


def test_build_transects_orients_seaward():
    baseline = np.array([[0.0, 0.0], [1000.0, 0.0]])
    water = np.array([[0.0, 500.0], [500.0, 800.0]])  # water to the north (+y)
    ts = core.build_transects(baseline, spacing_m=100.0, seaward_reference=water)
    assert all(t.ny > 0 for t in ts)


# --------------------------------------------------------------------------- #
# Otsu
# --------------------------------------------------------------------------- #
def test_otsu_separates_bimodal_population():
    rng = np.random.default_rng(0)
    land = rng.normal(-0.2, 0.03, 5000)
    water = rng.normal(0.3, 0.03, 5000)
    thr = core.otsu_threshold(np.concatenate([land, water]))
    assert -0.1 < thr < 0.2


def test_otsu_rejects_tiny_sample():
    with pytest.raises(ValueError):
        core.otsu_threshold(np.array([0.1, 0.2]))


# --------------------------------------------------------------------------- #
# transect extraction on a known synthetic waterline
# --------------------------------------------------------------------------- #
def _synthetic_scene(grid, waterline_x_m: float, noise: float = 0.02, seed: int = 1):
    """Index array: land (low) west of waterline_x, water (high) east."""
    rng = np.random.default_rng(seed)
    cols = np.arange(grid.width) * grid.transform.a + grid.transform.c
    land_water = (cols[None, :] > waterline_x_m).astype("float32")
    index = np.where(land_water > 0, 0.35, -0.25) + rng.normal(0, noise, (grid.height, grid.width))
    valid = np.ones((grid.height, grid.width), dtype=bool)
    return index.astype("float32"), valid


def test_subsample_extraction_recovers_known_position():
    grid = core.make_grid((78.10, 8.45, 78.20, 8.55), res_m=10.0)
    # baseline runs north-south at a fixed x; transects run east-west (+x seaward)
    y_mid = grid.transform.f + grid.transform.e * grid.height / 2
    x0 = grid.transform.c + grid.transform.a * grid.width / 2
    baseline = np.array([[x0, y_mid - 2000], [x0, y_mid + 2000]])
    # waterline 300 m east of the baseline
    idx, valid = _synthetic_scene(grid, x0 + 150.0)
    thr = core.otsu_threshold(idx)
    ts = core.build_transects(baseline, spacing_m=250.0,
                              seaward_reference=np.array([[x0 + 3000, y_mid]]))
    rows = core.sample_along_transects(idx, valid, grid, ts, thr)
    pos = np.array([r["position_m"] for r in rows if r["quality"] == "OK"])
    assert pos.size >= 5
    assert abs(np.median(pos) - 150.0) < 15.0
    # orientation was resolved so positions are positive
    assert np.median(pos) > 0


def test_masked_transects_report_no_crossing():
    grid = core.make_grid((78.10, 8.45, 78.20, 8.55), res_m=20.0)
    idx = np.zeros((grid.height, grid.width), dtype="float32")
    valid = np.zeros_like(idx, dtype=bool)
    y = grid.transform.f + grid.transform.e * grid.height / 2
    x = grid.transform.c + grid.transform.a * grid.width / 2
    ts = core.build_transects(np.array([[x - 1000, y], [x + 1000, y]]), 200.0)
    rows = core.sample_along_transects(idx, valid, grid, ts, 0.0)
    assert all(r["quality"] == "NO_CROSSING" for r in rows)


def test_short_masked_gap_at_the_shoreline_is_bridged():
    grid = core.make_grid((78.10, 8.45, 78.20, 8.55), res_m=10.0)
    y_mid = grid.transform.f + grid.transform.e * grid.height / 2
    x0 = grid.transform.c + grid.transform.a * grid.width / 2
    idx, valid = _synthetic_scene(grid, x0 + 150.0, noise=0.0)
    # mask a 20 m band of shore pixels, as Sentinel-2 SCL does over surf
    shore_col = int(round((x0 + 150.0 - grid.transform.c) / grid.transform.a))
    valid[:, shore_col: shore_col + 2] = False
    ts = core.build_transects(np.array([[x0, y_mid - 1000], [x0, y_mid + 1000]]),
                              spacing_m=200.0,
                              seaward_reference=np.array([[x0 + 3000, y_mid]]))
    rows = core.sample_along_transects(idx, valid, grid, ts, 0.0)
    ok = [r for r in rows if r["quality"] == "OK"]
    assert ok
    assert all(0.0 < r["gap_m"] <= 30.0 for r in ok)
    assert abs(np.median([r["position_m"] for r in ok]) - 150.0) < 15.0


def test_wide_masked_gap_stays_no_crossing():
    grid = core.make_grid((78.10, 8.45, 78.20, 8.55), res_m=10.0)
    y_mid = grid.transform.f + grid.transform.e * grid.height / 2
    x0 = grid.transform.c + grid.transform.a * grid.width / 2
    idx, valid = _synthetic_scene(grid, x0 + 150.0, noise=0.0)
    shore_col = int(round((x0 + 150.0 - grid.transform.c) / grid.transform.a))
    valid[:, shore_col: shore_col + 8] = False   # 80 m cloud band
    ts = core.build_transects(np.array([[x0, y_mid - 1000], [x0, y_mid + 1000]]),
                              spacing_m=200.0,
                              seaward_reference=np.array([[x0 + 3000, y_mid]]))
    rows = core.sample_along_transects(idx, valid, grid, ts, 0.0)
    assert all(r["quality"] == "NO_CROSSING" for r in rows)


# --------------------------------------------------------------------------- #
# metrics
# --------------------------------------------------------------------------- #
def test_disagreement_stats_known_values():
    a = np.array([10.0, 20.0, 30.0, np.nan])
    b = np.array([8.0, 18.0, 26.0, 5.0])
    s = core.disagreement_stats(a, b)
    assert s["n"] == 3
    assert abs(s["mean_signed_m"] - 2.6667) < 1e-3
    assert abs(s["mean_abs_m"] - 2.6667) < 1e-3
    assert abs(s["median_abs_m"] - 2.0) < 1e-9


def test_linear_rate_recovers_slope():
    years = np.array([2015.0, 2016, 2017, 2018, 2019, 2020])
    positions = -2.0 * (years - 2015.0) + 100.0
    r = core.linear_rate(years, positions)
    assert abs(r["lrr_m_per_yr"] + 2.0) < 1e-9
    assert r["p_value"] < 1e-6
    assert r["r2"] > 0.999


def test_linear_rate_needs_three_points():
    r = core.linear_rate(np.array([2020.0, 2021.0]), np.array([1.0, 2.0]))
    assert r["status"] == "INSUFFICIENT_OBSERVATIONS"


def test_classify_change_respects_disagreement_floor():
    rate = {"status": "OK", "lrr_m_per_yr": -0.4, "se": 0.05, "p_value": 1e-4}
    out = core.classify_change(rate, disagreement_m=1.0)
    assert out["decision"] == "INCONCLUSIVE"
    out2 = core.classify_change(rate, disagreement_m=0.1)
    assert out2["decision"] == "DETECTABLE_EROSION"


def test_classify_change_non_significant_slope():
    rate = {"status": "OK", "lrr_m_per_yr": 0.5, "se": 0.5, "p_value": 0.4}
    assert core.classify_change(rate, 0.1)["decision"] == "NO_DETECTABLE_CHANGE"


# --------------------------------------------------------------------------- #
# sensor scaling
# --------------------------------------------------------------------------- #
def test_sentinel2_reflectance_with_and_without_offset():
    from datetime import datetime, timezone
    before = datetime(2021, 6, 1, tzinfo=timezone.utc)
    after = datetime(2023, 6, 1, tzinfo=timezone.utc)
    dn = np.array([2000.0], dtype="float32")
    # no provider flag: fall back to the acquisition-date rule
    assert abs(float(core.to_reflectance(dn, "sentinel-2", before)[0]) - 0.2) < 1e-6
    assert abs(float(core.to_reflectance(dn, "sentinel-2", after)[0]) - 0.1) < 1e-6
    # Earth Search already removed the +1000 offset: do not shift twice
    assert abs(float(core.to_reflectance(dn, "sentinel-2", after,
                                        boa_offset_applied=True)[0]) - 0.2) < 1e-6
    assert abs(float(core.to_reflectance(dn, "sentinel-2", after,
                                        boa_offset_applied=False)[0]) - 0.1) < 1e-6
    # Before 2022-01-25 the flag is False because no offset exists at all;
    # subtracting 1000 there turns every dark pixel negative.
    assert abs(float(core.to_reflectance(dn, "sentinel-2", before,
                                        boa_offset_applied=False)[0]) - 0.2) < 1e-6


def test_landsat_reflectance_scaling():
    from datetime import datetime, timezone
    dn = np.array([12727.0], dtype="float32")  # ~0.15 reflectance
    val = float(core.to_reflectance(dn, "landsat-8", datetime(2020, 1, 1, tzinfo=timezone.utc))[0])
    assert abs(val - 0.15) < 0.01


def test_cloud_masks():
    scl = np.array([0, 1, 2, 3, 5, 6, 8, 9, 10, 11], dtype="float32")
    ok = core.cloud_mask_sentinel2(scl)
    assert ok.tolist() == [False, False, True, False, True, True, False, False, False, False]
    qa = np.array([1, 2, 4, 8, 16, 32, 64, 0], dtype="uint16")
    ok2 = core.cloud_mask_landsat(qa)
    assert ok2.tolist() == [False, False, False, False, False, False, True, True]


# --------------------------------------------------------------------------- #
# windowed COG reading (fake dataset, no network)
# --------------------------------------------------------------------------- #
class _FakeDS:
    """Minimal rasterio dataset stand-in that lives in the grid's CRS."""

    def __init__(self, grid):
        self.crs = grid.crs
        self.transform = Affine(10.0, 0.0, grid.transform.c - 5000.0,
                                0.0, -10.0, grid.transform.f + 5000.0)
        self.width = grid.width + 3000
        self.height = grid.height + 3000
        self.read_windows = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def window_transform(self, win):
        return self.transform @ Affine.translation(win.col_off, win.row_off)

    def read(self, index, window=None, out_shape=None, resampling=None,
             boundless=False, fill_value=0):
        self.read_windows.append(window)
        return np.full(out_shape, 2000.0, dtype="float32")


def test_read_onto_grid_transforms_from_grid_crs(monkeypatch):
    grid = core.make_grid((78.10, 8.45, 78.20, 8.55), res_m=30.0)
    seen = {}
    real = core.transform_bounds

    def spy(src_crs, dst_crs, *bounds, **kw):
        seen["src"] = src_crs
        seen["bounds"] = bounds
        return real(src_crs, dst_crs, *bounds, **kw)

    fake = _FakeDS(grid)
    monkeypatch.setattr(core, "transform_bounds", spy)
    monkeypatch.setattr(core.rasterio, "open", lambda href, **kw: fake)

    out = core.read_onto_grid("https://example.invalid/B03.tif", grid)

    assert out.shape == (grid.height, grid.width)
    assert out.dtype == np.float32
    assert np.isfinite(out).all()
    # the bounds handed to the reprojection must be the metric grid extent
    assert str(seen["src"]) == str(grid.crs)
    assert seen["bounds"] == pytest.approx(grid.bbox_bounds, rel=0, abs=1e-6)
    # a real (non-empty) window was requested
    assert fake.read_windows and fake.read_windows[0].width > 0


# --------------------------------------------------------------------------- #
# scene-level index gating
# --------------------------------------------------------------------------- #
def test_load_index_scene_excludes_degenerate_pixels(monkeypatch):
    grid = core.make_grid((78.10, 8.45, 78.20, 8.55), res_m=100.0)
    shape_ = (grid.height, grid.width)

    def fake_band(scene, key, g, resampling=None):
        if key == "scl":
            return np.full(shape_, 4.0, dtype="float32")     # vegetation, all usable
        if key == "green":
            return np.zeros(shape_, dtype="float32")         # 0/0 index
        return np.zeros(shape_, dtype="float32")             # swir1 == 0

    monkeypatch.setattr(core, "validated_band", fake_band)

    class S:
        scene_id = "FAKE"
        sensor = "sentinel-2"
        assets = {"scl": "x", "green": "x", "swir1": "x"}

    index, usable, cloud = core.load_index_scene(S(), grid, "MNDWI")
    assert cloud == 0.0
    assert not usable.any(), "zero-denominator pixels must not be usable"
    assert np.isnan(index).any()


def test_load_index_scene_excludes_near_zero_denominator(monkeypatch):
    """Physically valid bands can still produce a meaningless index ratio."""
    grid = core.make_grid((78.10, 8.45, 78.20, 8.55), res_m=250.0)
    shape_ = (grid.height, grid.width)

    def fake_band(scene, key, g, resampling=None):
        if key == "scl":
            return np.full(shape_, 4.0, dtype="float32")
        if key == "green":
            return np.full(shape_, 0.0005, dtype="float32")
        return np.full(shape_, -0.0004, dtype="float32")

    monkeypatch.setattr(core, "validated_band", fake_band)

    class S:
        scene_id = "FAKE"
        sensor = "sentinel-2"
        assets = {"scl": "x", "green": "x", "swir1": "x"}

    index, usable, _ = core.load_index_scene(S(), grid, "MNDWI")
    assert abs(float(index[0, 0])) > 2.0
    assert not usable.any()


def test_load_index_scene_excludes_out_of_range_reflectance(monkeypatch):
    grid = core.make_grid((78.10, 8.45, 78.20, 8.55), res_m=200.0)
    shape_ = (grid.height, grid.width)

    def fake_band(scene, key, g, resampling=None):
        if key == "scl":
            return np.full(shape_, 4.0, dtype="float32")
        if key == "green":
            v = np.full(shape_, 0.1, dtype="float32")
            v[0, 0] = 14000.0        # unreachable reflectance -> must be dropped
            return v
        return np.full(shape_, 0.05, dtype="float32")

    monkeypatch.setattr(core, "validated_band", fake_band)

    class S:
        scene_id = "FAKE"
        sensor = "sentinel-2"
        assets = {"scl": "x", "green": "x", "swir1": "x"}

    _, usable, _ = core.load_index_scene(S(), grid, "MNDWI")
    assert not usable[0, 0]
    assert usable[1:, 1:].all()




# --------------------------------------------------------------------------- #
# local read cache
# --------------------------------------------------------------------------- #
def test_sign_href_rewrites_public_sentinel2_s3_bucket():
    href = core.sign_href("s3://sentinel-s2-l2a/tiles/44/P/MV/2020/10/27/0/R10m/B03.jp2")
    assert href == ("https://sentinel-s2-l2a.s3.amazonaws.com/"
                    "tiles/44/P/MV/2020/10/27/0/R10m/B03.jp2")


def test_sign_href_leaves_plain_https_untouched():
    href = "https://example.invalid/B03.tif"
    assert core.sign_href(href) == href


def test_cache_path_is_stable_and_discriminating():
    grid = core.make_grid((78.10, 8.45, 78.20, 8.55), res_m=100.0)
    a = core.cache_path("https://example.invalid/B03.tif", grid,
                        core.Resampling.nearest, "float32")
    b = core.cache_path("https://example.invalid/B03.tif", grid,
                        core.Resampling.nearest, "float32")
    c = core.cache_path("https://example.invalid/B04.tif", grid,
                        core.Resampling.nearest, "float32")
    d = core.cache_path("https://example.invalid/B03.tif", grid,
                        core.Resampling.bilinear, "float32")
    other = core.make_grid((78.10, 8.45, 78.20, 8.56), res_m=100.0)
    e = core.cache_path("https://example.invalid/B03.tif", other,
                        core.Resampling.nearest, "float32")
    assert a == b
    assert len({a, c, d, e}) == 4


def test_cached_pixels_are_returned_without_any_network_read(monkeypatch, tmp_path):
    grid = core.make_grid((78.10, 8.45, 78.20, 8.55), res_m=100.0)
    href = "https://example.invalid/B03.tif"
    monkeypatch.setattr(core, "CACHE_DIR", tmp_path)
    monkeypatch.setenv("SHORESHIFT_CACHE", "1")

    path = core.cache_path(href, grid, core.Resampling.nearest, "float32")
    np.save(path, np.full((grid.height, grid.width), 7.0, dtype="float32"))

    def no_network(*args, **kwargs):
        raise AssertionError("network read attempted despite a cache hit")

    monkeypatch.setattr(core.rasterio, "open", no_network)

    arr = core.read_onto_grid(href, grid, resampling=core.Resampling.nearest)
    assert arr.shape == (grid.height, grid.width)
    assert np.allclose(arr, 7.0)


def test_cache_can_be_disabled_by_environment(monkeypatch):
    monkeypatch.setenv("SHORESHIFT_CACHE", "0")
    assert core._cache_enabled() is False
    monkeypatch.setenv("SHORESHIFT_CACHE", "1")
    assert core._cache_enabled() is True


def test_http_json_retries_transient_502(monkeypatch):
    import io
    import json

    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        if calls["n"] < 3:
            raise core.urllib.error.HTTPError(req.full_url, 502, "bad", {}, None)
        return io.BytesIO(json.dumps({"ok": True}).encode())

    monkeypatch.setattr(core.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(core.time, "sleep", lambda *_: None)
    assert core.http_json("https://example.invalid/search", {"q": 1}) == {"ok": True}
    assert calls["n"] == 3


def test_http_json_does_not_retry_client_errors(monkeypatch):
    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        raise core.urllib.error.HTTPError(req.full_url, 404, "missing", {}, None)

    monkeypatch.setattr(core.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(core.time, "sleep", lambda *_: None)
    with pytest.raises(core.urllib.error.HTTPError):
        core.http_json("https://example.invalid/search")
    assert calls["n"] == 1
