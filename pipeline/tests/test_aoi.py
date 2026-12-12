"""Tests for the imagery-derived AOI geometry (synthetic rasters, no network)."""
from __future__ import annotations

import numpy as np
import pytest
from rasterio.crs import CRS
from rasterio.transform import Affine
from shapely.geometry import LineString

from pipeline.shoreline import core

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load_aoi_module():
    spec = importlib.util.spec_from_file_location(
        "shoreshift_aoi", ROOT / "pipeline" / "15_aoi_from_imagery.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["shoreshift_aoi"] = mod
    spec.loader.exec_module(mod)
    return mod


aoi = _load_aoi_module()


def _grid(width=200, height=200, res=10.0):
    return core.Grid(
        transform=Affine(res, 0.0, 400000.0, 0.0, -res, 900000.0 + res * height),
        crs=CRS.from_string("EPSG:32644"),
        width=width, height=height,
    )


def _center(grid=None):
    grid = grid or _grid()
    return (grid.transform.c + grid.transform.a * grid.width / 2.0,
            grid.transform.f + grid.transform.e * grid.height / 2.0)


def test_waterline_is_the_land_water_boundary():
    grid = _grid()
    water = np.zeros((grid.height, grid.width), dtype=bool)
    water[:, 50:] = True
    valid = np.ones_like(water)

    line, info = aoi.waterline_from_mask(water, valid, grid, _center(grid))

    assert line.geom_type == "LineString"
    # vertical water edge at x = 400000 + 50*10, minus the scene-edge trim
    expected = (grid.height - 2 * aoi.EDGE_MARGIN_PX) * grid.transform.a
    assert abs(line.length - expected) < 30.0
    xs = [x for x, _ in line.coords]
    assert max(xs) - min(xs) < 2 * grid.transform.a


def test_cloud_edges_are_not_treated_as_shoreline():
    """A water/invalid boundary is a data gap, never a measured shoreline."""
    grid = _grid()
    water = np.ones((grid.height, grid.width), dtype=bool)
    valid = np.ones_like(water)
    valid[:, :20] = False        # left block masked, water continues underneath
    water[:, 50:] = False        # land on the right

    line, _ = aoi.waterline_from_mask(water, valid, grid, _center(grid))

    xs = [x for x, _ in line.coords]
    left_edge = grid.transform.c + 20 * grid.transform.a
    # everything returned sits on the land/water edge, not on the mask edge
    assert min(xs) > left_edge + 100.0


def test_short_waterline_is_detected_by_length_rule():
    grid = _grid(width=40, height=40, res=10.0)
    water = np.zeros((grid.height, grid.width), dtype=bool)
    water[:, 20:] = True
    valid = np.ones_like(water)
    line, _ = aoi.waterline_from_mask(water, valid, grid, _center(grid))
    assert line.length / 1000.0 < aoi.MIN_WATERLINE_KM


def test_empty_classes_raise():
    grid = _grid(width=20, height=20)
    water = np.zeros((grid.height, grid.width), dtype=bool)
    valid = np.ones_like(water)
    with pytest.raises(ValueError):
        aoi.waterline_from_mask(water, valid, grid, _center(grid))


def test_coast_reference_overrides_centre_proximity():
    """With a coast reference the nearshore component wins over the nearest one."""
    grid = _grid()
    water = np.ones((grid.height, grid.width), dtype=bool)
    water[:, 20:40] = False    # land strip, waterline near x=400200-400400
    water[:, 140:160] = False  # land strip nearer the grid centre
    valid = np.ones_like(water)
    x_ref = grid.transform.c + 10 * 10  # just seaward of the left land strip
    reference = LineString([(x_ref, grid.transform.f - 100.0),
                            (x_ref, grid.transform.f - 1900.0)])

    no_ref, _ = aoi.waterline_from_mask(water, valid, grid, _center(grid))
    with_ref, info = aoi.waterline_from_mask(water, valid, grid, _center(grid),
                                             reference=reference)

    with_ref_xs = [x for x, _ in with_ref.coords]
    no_ref_xs = [x for x, _ in no_ref.coords]
    assert info["selection"] == "near_coarse_reference"
    assert max(with_ref_xs) < grid.transform.c + 500.0      # left strip
    assert min(no_ref_xs) > grid.transform.c + 1000.0       # centre strip
    assert abs(with_ref.length - 1920.0) < 120.0            # ~2 km waterline


# --------------------------------------------------------------------------- #
# deliberate sub-stretch selection
# --------------------------------------------------------------------------- #
def test_slice_by_distance_keeps_requested_length():
    from shapely.geometry import LineString
    line = LineString([(0, 0), (1000, 0), (2000, 0), (3000, 0)])
    seg = aoi.slice_by_distance(line, 500.0, 1500.0)
    assert abs(seg.length - 1000.0) < 1e-6
    assert seg.coords[0][0] == pytest.approx(500.0)
    assert seg.coords[-1][0] == pytest.approx(1500.0)


def test_slice_by_distance_clamps_beyond_ends():
    line = LineString([(0, 0), (1000, 0)])
    seg = aoi.slice_by_distance(line, -50.0, 5000.0)
    assert seg.coords[0][0] == pytest.approx(0.0)
    assert seg.coords[-1][0] == pytest.approx(1000.0)


def test_trim_about_centre_caps_length_and_centres_on_nearest_point():
    line = LineString([(0, 0), (4000, 0)])
    seg, d0 = aoi.trim_about_centre(line, (3900.0, 500.0), roi_km=2.0)
    assert abs(seg.length - 2000.0) < 1e-6
    # window shifted so it does not run past the end of the line
    assert d0 == pytest.approx(2000.0)
    assert seg.coords[-1][0] == pytest.approx(4000.0)


def test_trim_about_centre_keeps_short_line_whole():
    line = LineString([(0, 0), (3000, 0)])
    seg, d0 = aoi.trim_about_centre(line, (1500.0, 0.0), roi_km=15.0)
    assert seg.length == pytest.approx(3000.0)
    assert d0 == 0.0


def test_chain_components_bridges_small_gaps():
    a = LineString([(0.0, 0.0), (1000.0, 0.0)])
    b = LineString([(1050.0, 0.0), (3000.0, 0.0)])      # 50 m gap
    c = LineString([(5000.0, 0.0), (6000.0, 0.0)])      # 2 km gap
    chains = aoi.chain_components([a, b, c], tol_m=150.0, min_piece_m=1.0)
    chains.sort(key=lambda l: l.length, reverse=True)
    assert len(chains) == 2
    assert chains[0].length > 2900.0
    assert min(p[0] for p in chains[0].coords) == pytest.approx(0.0)
    assert max(p[0] for p in chains[0].coords) == pytest.approx(3000.0)


def test_chain_components_leaves_large_gaps_apart():
    a = LineString([(0.0, 0.0), (1000.0, 0.0)])
    b = LineString([(1400.0, 0.0), (2400.0, 0.0)])      # 400 m gap
    chains = aoi.chain_components([a, b], tol_m=150.0, min_piece_m=1.0)
    assert len(chains) == 2


def test_chain_components_reverses_pieces_as_needed():
    a = LineString([(0.0, 0.0), (1000.0, 0.0)])
    b = LineString([(2000.0, 0.0), (1050.0, 0.0)])      # stored end-to-start
    chains = aoi.chain_components([a, b], tol_m=150.0, min_piece_m=1.0)
    assert len(chains) == 1
    xs = [p[0] for p in chains[0].coords]
    assert xs == sorted(xs)


# --------------------------------------------------------------------------- #
# two-pass baseline location (coarse overview -> fine corridor)
# --------------------------------------------------------------------------- #
BBOX = (78.10, 8.40, 78.30, 8.70)


def _fake_scene():
    return core.Scene(
        sensor="sentinel-2", scene_id="S2A_FAKE", datetime_utc="2024-02-01T05:00:00Z",
        cloud_cover=1.0, assets={"green": "g", "swir1": "s", "scl": "c"},
        collection="sentinel-2-l2a", endpoint="https://example.invalid",
        extra={"scene_bbox": BBOX},
    )


def _water_field(grid, *args, **kwargs):
    """Water in the left third of the grid, land elsewhere: one straight shore."""
    index = np.full((grid.height, grid.width), -0.4, dtype="float32")
    index[:, : grid.width // 3] = 0.6
    valid = np.ones_like(index, dtype=bool)
    return index, valid, 0.0


def test_two_pass_uses_a_much_smaller_fine_grid(monkeypatch):
    shapes = []

    def spy(scene, grid, *a, **k):
        shapes.append((grid.width, grid.height, grid.transform.a))
        return _water_field(grid)

    monkeypatch.setattr(core, "load_index_scene", spy)
    found = aoi.locate_baseline(_fake_scene(), BBOX, coarse_m=80.0, fine_m=20.0,
                                corridor_m=1500.0, roi_km=15.0)

    assert found["stage"] == "fine"
    assert len(shapes) == 2
    coarse_area = shapes[0][0] * shapes[0][1] * shapes[0][2] ** 2
    fine_area = shapes[1][0] * shapes[1][1] * shapes[1][2] ** 2
    # the fine pass must read a small fraction of the box: that is the point of
    # the two-pass approach on a slow link
    assert fine_area < coarse_area / 3.0
    assert found["grid"].transform.a == pytest.approx(20.0)
    assert found["line"].geom_type == "LineString"


def test_two_pass_falls_back_to_coarse_when_fine_read_is_empty(monkeypatch):
    calls = {"n": 0}

    def spy(scene, grid, *a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            return _water_field(grid)
        index = np.zeros((grid.height, grid.width), dtype="float32")
        return index, np.zeros_like(index, dtype=bool), 0.9

    monkeypatch.setattr(core, "load_index_scene", spy)
    found = aoi.locate_baseline(_fake_scene(), BBOX, coarse_m=80.0, fine_m=20.0,
                                corridor_m=6000.0)

    assert found["stage"] == "coarse"
    assert "too few usable pixels" in found["fine_status"]
    assert found["line"].geom_type == "LineString"


def test_two_pass_reports_failure_when_the_box_has_no_usable_water(monkeypatch):
    def empty(scene, grid, *a, **k):
        index = np.zeros((grid.height, grid.width), dtype="float32")
        return index, np.zeros_like(index, dtype=bool), 1.0

    monkeypatch.setattr(core, "load_index_scene", empty)
    with pytest.raises(ValueError, match="too few usable coarse pixels"):
        aoi.locate_baseline(_fake_scene(), BBOX, coarse_m=80.0, fine_m=20.0,
                            corridor_m=6000.0)


def test_grid_from_bounds_matches_requested_extent():
    g = core.grid_from_bounds((400000.0, 900000.0, 401000.0, 901500.0),
                              CRS.from_string("EPSG:32644"), res_m=20.0)
    assert g.width == 50
    assert g.height == 75
    assert g.bbox_bounds == pytest.approx((400000.0, 900000.0, 401000.0, 901500.0))


def test_coverage_fraction_counts_box_area_inside_footprint(monkeypatch):
    scene = _fake_scene()
    box_ = (78.10, 8.40, 78.30, 8.70)
    # footprint covers exactly the left half of the box
    scene.extra["scene_bbox"] = (78.10, 8.40, 78.20, 8.70)
    assert aoi.coverage_fraction(scene, box_) == pytest.approx(0.5)
    scene.extra["scene_bbox"] = (78.00, 8.30, 78.40, 8.80)
    assert aoi.coverage_fraction(scene, box_) == pytest.approx(1.0)
    scene.extra["scene_bbox"] = (79.00, 9.00, 79.40, 9.50)
    assert aoi.coverage_fraction(scene, box_) == pytest.approx(0.0)


def test_reference_keeps_the_fine_baseline_on_the_same_coast():
    """Two parallel land/water edges: the one near the coarse reference wins,
    even when the other one is closer to the grid centre."""
    grid = _grid(width=200, height=200, res=10.0)
    water = np.zeros((grid.height, grid.width), dtype=bool)
    water[:, 10:30] = True          # left band of water
    water[:, 150:] = True           # right sea
    valid = np.ones_like(water)

    left_edge_x = grid.transform.c + 30 * grid.transform.a
    right_edge_x = grid.transform.c + 150 * grid.transform.a
    top_y = grid.transform.f
    bottom_y = grid.transform.f + grid.transform.e * grid.height
    reference = LineString([(right_edge_x + 20.0, bottom_y),
                            (right_edge_x + 20.0, top_y)])

    # centre is mid-grid, closest to neither edge in particular
    centre = (grid.transform.c + grid.transform.a * 90, grid.transform.f - 900.0)
    line, info = aoi.waterline_from_mask(water, valid, grid, centre, reference=reference)

    assert info["selection"] == "near_coarse_reference"
    xs = [x for x, _ in line.coords]
    assert abs(sum(xs) / len(xs) - right_edge_x) < 60.0
    assert abs(sum(xs) / len(xs) - left_edge_x) > 500.0


def test_coast_anchor_prefers_the_line_near_the_coast_reference():
    """An inland box centre must not drag the corridor onto an inland lagoon."""
    line = aoi.LineString([(0.0, 0.0), (0.0, 10000.0), (5000.0, 10000.0)])
    coast_ref = aoi.LineString([(5100.0, 0.0), (5100.0, 5000.0)])
    box_xy = (1000.0, 1000.0)
    anchor, source = aoi.coast_anchor(line, coast_ref, box_xy)
    assert source == "natural_earth_coastline"
    assert anchor[0] > 4000.0

    anchor2, source2 = aoi.coast_anchor(line, None, box_xy)
    assert source2 == "box_centre"
    assert anchor2 == box_xy


def test_alignment_folds_opposite_bearings_and_ignores_end_hooks():
    north_south = aoi.LineString([(0.0, 0.0), (0.0, 10_000.0)])
    south_north = aoi.LineString([(0.0, 0.0), (0.0, -10_000.0)])
    east_west = aoi.LineString([(0.0, 0.0), (10_000.0, 0.0)])

    assert aoi.alignment_deg(north_south, south_north) == pytest.approx(0.0, abs=0.5)
    assert aoi.alignment_deg(north_south, east_west) == pytest.approx(90.0, abs=0.5)

    # a hook at one end must not set the direction of the whole stretch
    hooked = aoi.LineString([(0.0, 0.0), (0.0, 10_000.0),
                             (0.0, 20_000.0), (8_000.0, 20_000.0)])
    assert aoi.alignment_deg(hooked, north_south) == pytest.approx(0.0, abs=0.5)


def test_fine_pass_perpendicular_to_the_coast_is_rejected(monkeypatch):
    """A cove or backwater that turns the corridor across the coast must not
    replace the coarse line that located the open shore."""
    coarse_grid = core.make_grid(BBOX, 80.0)
    edge_x = coarse_grid.transform.c + (coarse_grid.width // 3) * coarse_grid.transform.a
    coast_ref = aoi.LineString([(edge_x, coarse_grid.transform.f),
                                (edge_x, coarse_grid.transform.f - 30_000.0)])

    calls = {"n": 0}

    def spy(scene, grid, *a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            return _water_field(grid)          # water on the left: shore runs N-S
        index = np.full((grid.height, grid.width), -0.4, dtype="float32")
        index[: grid.height // 4, :] = 0.6     # water only at the top: shore runs E-W
        valid = np.ones_like(index, dtype=bool)
        return index, valid, 0.0

    monkeypatch.setattr(core, "load_index_scene", spy)
    found = aoi.locate_baseline(_fake_scene(), BBOX, coarse_m=80.0, fine_m=20.0,
                                corridor_m=3000.0, roi_km=15.0, coast_ref=coast_ref)

    assert found["stage"] == "coarse"
    assert "fine baseline rejected" in found["fine_status"]
    assert found["rejected_fine_alignment_deg"] > aoi.MAX_FINE_ALIGN_DEG
    assert found["rejected_fine_span_km"] <= found["rejected_fine_km"] + 1e-9
    assert found["line"].geom_type == "LineString"


def test_fine_covers_coast_rejects_a_short_hook_but_keeps_a_curving_coast():
    coarse = aoi.LineString([(0.0, 0.0), (0.0, 15_000.0)])
    # hook: 7 km of path up an inlet and back, ends 0.2 km apart (the S3 failure)
    hook = aoi.LineString([(0.0, 0.0), (0.0, 3_400.0), (200.0, 3_400.0), (200.0, 0.0)])
    assert aoi.fine_covers_coast(coarse, hook) is False

    # S4-like: coarse path 15.1 km with ends 5.6 km apart, fine path 8.7 km
    # with ends 3.3 km apart. The fine line is shorter but covers half the
    # coarse stretch, so it is kept.
    curving_coarse = aoi.LineString([(0.0, 0.0), (2_800.0, 7_000.0), (5_600.0, 0.0)])
    curving_fine = aoi.LineString([(0.0, 0.0), (1_650.0, 4_000.0), (3_300.0, 0.0)])
    assert aoi.fine_covers_coast(curving_coarse, curving_fine) is True

    # a short coarse fragment is not a stretch to protect
    fragment = aoi.LineString([(0.0, 0.0), (0.0, 2_000.0)])
    assert aoi.fine_covers_coast(fragment, hook) is True
