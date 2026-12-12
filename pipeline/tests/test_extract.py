"""Tests for the shared extraction helpers (geometry round-trip, no network)."""
from __future__ import annotations

import numpy as np

from pipeline.shoreline import extract


def test_transects_geojson_round_trip(transect_geojson):
    path, grid, original = transect_geojson
    loaded = extract.transects_from_geojson(path)
    assert len(loaded) == len(original)
    for a, b in zip(loaded, original):
        assert a.transect_id == b.transect_id
        assert abs(a.x - b.x) < 1e-6
        assert abs(a.y - b.y) < 1e-6
        assert abs(a.nx - b.nx) < 1e-9
        assert abs(a.ny - b.ny) < 1e-9


def test_transects_from_geojson_is_sorted_by_id(transect_geojson):
    path, _, _ = transect_geojson
    ids = [t.transect_id for t in extract.transects_from_geojson(path)]
    assert ids == sorted(ids)


def test_extract_raises_on_heavily_masked_scene(transect_geojson, monkeypatch):
    path, grid, transects = transect_geojson

    def fake_load(scene, g, index_name):
        shape = (g.height, g.width)
        return (np.full(shape, np.nan, dtype="float32"),
                np.zeros(shape, dtype=bool),
                1.0)

    monkeypatch.setattr(extract.core, "load_index_scene", fake_load)

    class S:
        scene_id = "FAKE"
        sensor = "sentinel-2"

    try:
        extract.extract(S(), grid, transects, "MNDWI")
    except ValueError as exc:
        assert "too few usable pixels" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError for fully masked scene")
