"""Tests for the reliability screening decision rules (pure functions, no network)."""
from __future__ import annotations

import numpy as np


def _row(**kw):
    base = {
        "ok": True,
        "date_separation_days": 1.0,
        "landsat_valid_frac": 0.9,
        "sentinel2_valid_frac": 0.9,
        "landsat_gradient": 0.01,
        "sentinel2_gradient": 0.01,
    }
    base.update(kw)
    return base


def test_category_accepts_good_pair(rs):
    assert rs.category(_row(), 0.002) == "suitable"


def test_category_flags_weak_gradient(rs):
    assert rs.category(_row(landsat_gradient=0.0005, sentinel2_gradient=0.01),
                       0.002) == "insufficient_evidence"


def test_category_accepts_borderline_gradient(rs):
    assert rs.category(_row(landsat_gradient=0.0015, sentinel2_gradient=0.01),
                       0.002) == "suitable_with_limitations"


def test_category_rejects_invalid_geometry(rs):
    assert rs.category(_row(ok=False), 0.002) == "excluded_invalid_geometry"


def test_category_rejects_temporal_mismatch(rs):
    assert rs.category(_row(date_separation_days=9.0),
                       0.002) == "excluded_temporal_mismatch"


def test_category_rejects_heavy_masking(rs):
    assert rs.category(_row(landsat_valid_frac=0.2), 0.002) == "insufficient_evidence"


def test_category_handles_nan(rs):
    assert rs.category(_row(landsat_gradient=float("nan")), 0.002) == "insufficient_evidence"


def test_split_keeps_chronological_order_and_is_disjoint(rs):
    rows = [{"landsat_date": d} for d in
            ["2020-01-01", "2020-02-01", "2020-03-01", "2020-04-01"]]
    cal, evl = rs.split_pairs(rows)
    assert cal == {"2020-01-01", "2020-02-01"}
    assert evl == {"2020-03-01", "2020-04-01"}
    assert not (cal & evl)


def test_split_with_single_pair_puts_it_in_calibration(rs):
    cal, evl = rs.split_pairs([{"landsat_date": "2020-01-01"}])
    assert cal == {"2020-01-01"}
    assert evl == set()
