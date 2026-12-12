"""Shared pytest fixtures.

Pipeline step modules are files whose names start with a digit, so they cannot
be imported with normal syntax. They are loaded here by path.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(rel: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="session")
def rs():
    """The 70_reliability_screening module."""
    return _load("pipeline/70_reliability_screening.py", "shoreshift_reliability")


@pytest.fixture(scope="session")
def manifest():
    """The 20_scene_manifest module."""
    return _load("pipeline/20_scene_manifest.py", "shoreshift_manifest")


@pytest.fixture(autouse=True)
def isolate_read_cache(tmp_path, monkeypatch):
    """Keep unit tests from writing into (or reading) the real pixel cache."""
    from pipeline.shoreline import core

    monkeypatch.setattr(core, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.delenv("SHORESHIFT_CACHE", raising=False)


@pytest.fixture()
def transect_geojson(tmp_path):
    """A minimal transects.geojson produced by the same writer the pilot uses."""
    from rasterio.crs import CRS
    from rasterio.transform import Affine

    from pipeline.shoreline import core

    grid = core.Grid(transform=Affine(10.0, 0.0, 400000.0, 0.0, -10.0, 900000.0),
                     crs=CRS.from_string("EPSG:32644"), width=100, height=100)
    transects = core.build_transects(
        __import__("numpy").array([[400200.0, 899000.0], [400200.0, 899800.0]]),
        spacing_m=100.0,
    )
    path = tmp_path / "transects.geojson"
    path.write_text(json.dumps(core.transects_to_geojson(transects, grid)), encoding="utf-8")
    return path, grid, transects
