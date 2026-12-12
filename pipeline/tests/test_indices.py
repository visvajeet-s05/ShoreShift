"""Unit tests for the spectral indices and their band requirements."""
from __future__ import annotations

import numpy as np
import pytest

from pipeline.shoreline import core


def _bands(**kw):
    base = {
        "green": np.array([0.10, 0.20], dtype="float32"),
        "nir": np.array([0.30, 0.05], dtype="float32"),
        "swir1": np.array([0.25, 0.02], dtype="float32"),
        "swir2": np.array([0.20, 0.01], dtype="float32"),
    }
    base.update(kw)
    return base


def test_ndwi_matches_definition():
    b = _bands()
    out = core.compute_index(b, "NDWI")
    expected = (b["green"] - b["nir"]) / (b["green"] + b["nir"])
    assert np.allclose(out, expected)
    assert out[0] < 0 < out[1]


def test_mndwi_matches_definition():
    b = _bands()
    out = core.compute_index(b, "MNDWI")
    expected = (b["green"] - b["swir1"]) / (b["green"] + b["swir1"])
    assert np.allclose(out, expected)


def test_awei_matches_definition_and_separates_water():
    b = _bands()
    out = core.compute_index(b, "AWEI")
    expected = 4.0 * (b["green"] - b["swir1"]) - (0.25 * b["nir"] + 2.75 * b["swir2"])
    assert np.allclose(out, expected)
    assert out[1] > 0 > out[0]


def test_mndwi_does_not_require_nir():
    b = _bands()
    b.pop("nir")
    assert np.isfinite(core.compute_index(b, "MNDWI")).all()


def test_ndwi_requires_nir():
    b = _bands()
    b.pop("nir")
    with pytest.raises(KeyError):
        core.compute_index(b, "NDWI")


def test_awei_requires_all_four_bands():
    b = _bands()
    b.pop("swir2")
    with pytest.raises(KeyError):
        core.compute_index(b, "AWEI")


def test_index_requirements_are_declared_for_every_index():
    assert set(core.INDEX_REQUIREMENTS) == {"NDWI", "MNDWI", "AWEI"}
    for name, keys in core.INDEX_REQUIREMENTS.items():
        assert "green" in keys, name
        assert len(set(keys)) == len(keys), f"{name} has duplicate bands"


def test_division_by_zero_yields_nan_not_exception():
    b = _bands(green=np.array([0.0], dtype="float32"),
               swir1=np.array([0.0], dtype="float32"))
    out = core.compute_index(b, "MNDWI")
    assert np.isnan(out[0])
