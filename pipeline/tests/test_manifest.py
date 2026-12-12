"""Tests for scene-inventory eligibility rules (step 20)."""
from __future__ import annotations

from pipeline.shoreline import core

AOI = (78.10, 8.40, 78.20, 8.50)


def _scene(*, bbox=None, assets=None):
    return core.Scene(
        sensor="sentinel-2",
        scene_id="S2A_TEST",
        datetime_utc="2024-02-01T05:00:00Z",
        cloud_cover=5.0,
        assets=assets if assets is not None else {
            "green": "g", "swir1": "s1", "scl": "scl"},
        collection="sentinel-2-l2a",
        endpoint="https://example.invalid",
        extra={"scene_bbox": bbox},
    )


def test_scene_covering_aoi_is_eligible(manifest):
    ok, reason = manifest.scene_eligibility(
        _scene(bbox=(78.00, 8.30, 78.30, 8.60)), AOI)
    assert ok is True
    assert reason == ""


def test_scene_footprint_missing_aoi_is_rejected(manifest):
    """A scene that touches only an AOI corner leaves most of the corridor
    without data and cannot measure this shoreline."""
    ok, reason = manifest.scene_eligibility(
        _scene(bbox=(77.00, 7.00, 78.00, 8.00)), AOI)
    assert ok is False
    assert "covers 0%" in reason


def test_partially_covering_scene_is_rejected(manifest):
    """Half of the AOI missing is not usable: transect statistics would shift."""
    ok, reason = manifest.scene_eligibility(
        _scene(bbox=(78.10, 8.40, 78.15, 8.50)), AOI)
    assert ok is False
    assert "covers 50%" in reason


def test_missing_swir_band_is_rejected(manifest):
    ok, reason = manifest.scene_eligibility(
        _scene(bbox=(78.00, 8.30, 78.30, 8.60), assets={"green": "g"}), AOI)
    assert ok is False
    assert "missing required bands" in reason
    assert "swir1" in reason


def test_absent_scene_bbox_is_not_treated_as_a_mismatch(manifest):
    """No footprint recorded means unknown, not rejected: STAC already
    intersected the search box, so we do not invent a rejection."""
    ok, reason = manifest.scene_eligibility(
        _scene(bbox=None), AOI)
    assert ok is True
    assert reason == ""


def test_touching_extent_counts_as_overlap(manifest):
    """A scene bbox touching the AOI edge covers none of it, so it is rejected;
    touching alone is not coverage."""
    ok, _ = manifest.scene_eligibility(
        _scene(bbox=(77.90, 8.30, 78.10, 8.60)), AOI)
    assert ok is False
