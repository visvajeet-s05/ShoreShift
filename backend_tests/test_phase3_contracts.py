"""Regression contracts using only test settings and temporary fixtures."""
from dataclasses import replace
import json
import sqlite3
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from backend.api.routes import reliability
from backend.db import session
from backend.security import rate_limit
from backend.services import research_archive


@pytest.mark.parametrize(
    ("case", "status", "count"),
    [("missing", "unavailable", None), ("partial", "partial", 0),
     ("invalid", "invalid", None), ("zero", "available", 0),
     ("populated", "available", 1)],
)
def test_archive_summary_availability(tmp_path, monkeypatch, case, status, count):
    monkeypatch.setattr(research_archive, "settings", replace(research_archive.settings, data_dir=tmp_path))
    results = tmp_path / "results"
    results.mkdir()
    pairs = results / "final_pair_manifest.csv"
    if case != "missing":
        pairs.write_text(
            "wrong_column\n" if case == "invalid" else
            "comparison_status\nCOMPARISON_SUCCESS\n" if case == "populated" else "comparison_status\n",
            encoding="utf-8",
        )
    if case in {"zero", "populated"}:
        (results / "final_four_site_summary.csv").write_text("site_id\n", encoding="utf-8")
        (results / "final_site_validation.csv").write_text("site_id\n", encoding="utf-8")
        (results / "FINAL_SHORESHIFT_MANIFEST.json").write_text('{"entries":[]}', encoding="utf-8")
        (tmp_path / "processed").mkdir()
        (tmp_path / "processed" / "path_c_imagery_aoi.geojson").write_text(
            '{"type":"FeatureCollection","features":[]}', encoding="utf-8",
        )
    summary = research_archive.get_archive_summary()
    assert summary["availability"] == status
    assert summary["totals"]["candidate_pairs"] == count
    assert summary["totals"]["successful_comparisons"] == count
    assert summary["pairs"] == ([{"comparison_status": "COMPARISON_SUCCESS"}] if count else [])
    assert summary["totals"]["manifest_entries"] == (0 if status == "available" else None)
    assert summary["research_status"] == "IMPLEMENTED_WITH_LIMITATIONS"
    if case == "missing":
        pairs.write_text("comparison_status\n", encoding="utf-8")
        assert research_archive.get_archive_summary()["totals"]["candidate_pairs"] == 0
    if case == "invalid":
        (results / "FINAL_SHORESHIFT_MANIFEST.json").write_text("[]", encoding="utf-8")
        assert research_archive.get_archive_summary()["summary_files"]["results/FINAL_SHORESHIFT_MANIFEST.json"] == "invalid"


def test_reliability_decisions_use_assessment_fields():
    assessment = MagicMock()
    for key in ("explanation_codes_json", "evidence_json", "provenance_json"):
        setattr(assessment, key, None)
    assessment.reliability_status = "INSUFFICIENT_EVIDENCE"
    assessment.explanation_codes_json = '["QA_CODE"]'
    db = MagicMock()
    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [assessment]
    decision = reliability.list_insufficient_evidence(db=db)["decisions"][0]
    assert decision["reliability_status"] == "INSUFFICIENT_EVIDENCE"
    assert decision["explanation_codes"] == ["QA_CODE"]
    assert {"conclusion", "data_sufficiency_status", "n_observations"}.isdisjoint(decision)


def test_archive_crossing_counts_distinguish_missing_and_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(research_archive, "settings", replace(research_archive.settings, data_dir=tmp_path))
    assert research_archive.get_archive_site_detail("S1")["crossing_stats"] is None
    pilot = tmp_path / "processed" / "pilot" / "S1"
    pilot.mkdir(parents=True)
    (pilot / "shoreline_positions_all.csv").write_text("quality,gap_m\n", encoding="utf-8")
    crossings = research_archive.get_archive_site_detail("S1")["crossing_stats"]
    assert crossings["direct_crossings"] == crossings["bridged_crossings"] == 0
    assert crossings["pct_bridged"] is crossings["median_bridge_m"] is crossings["max_bridge_m"] is None


def test_database_diagnostics_sqlite_and_postgresql(client, admin_headers, monkeypatch):
    sqlite = client.get("/api/v1/admin/health", headers=admin_headers).json()["database"]
    assert sqlite == {"ok": True, "dialect": "sqlite", "postgis_version": None, "journal_mode": "wal"}
    fake_engine = MagicMock(dialect=SimpleNamespace(name="postgresql"))
    conn = fake_engine.connect.return_value.__enter__.return_value
    conn.execute.return_value.scalar.return_value = "mock-postgis"
    monkeypatch.setattr(session, "engine", fake_engine)
    assert session.check_db_health() == {
        "ok": True, "dialect": "postgresql", "postgis_version": "mock-postgis", "journal_mode": None,
    }
    assert [str(call.args[0]) for call in conn.execute.call_args_list] == ["SELECT 1", "SELECT PostGIS_Version()"]


def test_rate_limiter_uses_client_windows_and_expires_inactive_buckets(monkeypatch):
    now = 100
    monkeypatch.setattr(rate_limit, "monotonic", lambda: now)
    limiter = rate_limit.RateLimiter(2, max_clients=2)
    assert limiter.allow("first")
    now += 10
    assert limiter.allow("first")
    assert not limiter.allow("first")
    assert limiter.allow("second")
    assert not limiter.allow("third")
    now += 51
    assert limiter.allow("first")
    assert not limiter.allow("third")
    now += 10
    assert limiter.allow("third")
    assert "second" not in limiter._buckets


def test_rate_limiter_applies_to_http_requests(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from fastapi.testclient import TestClient
    from backend import app as app_module

    monkeypatch.setattr(app_module, "settings", replace(app_module.settings, rate_limit_per_minute=2))
    with TestClient(app_module.create_app()) as client:
        with ThreadPoolExecutor(max_workers=4) as pool:
            statuses = list(pool.map(lambda _: client.get("/health").status_code, range(4)))
    assert sorted(statuses) == [200, 200, 429, 429]


def test_query_tokens_disabled_and_bearer_still_works(client, admin_headers):
    for path in ("/api/v1/auth/me", "/ogc/collections", "/api/v1/exports"):
        response = client.get(path, params={"token": "ignored-test-marker"})
        assert response.status_code == 401
        assert response.json()["detail"].startswith("Authentication required")
        assert client.get(path, headers=admin_headers).status_code == 200


def test_read_only_roles_and_admin_sections(client, admin_headers):
    created = client.post("/api/v1/admin/users", headers=admin_headers, json={
        "username": "qa-contract-viewer", "password": "test-only-viewer-password", "role_name": "viewer",
    })
    assert created.status_code == 201
    for name, password, discovery in (
        ("analyst", "TestAnalyst!2026", True), ("qa-contract-viewer", "test-only-viewer-password", False),
    ):
        login = client.post("/api/v1/auth/login", json={"username": name, "password": password}).json()
        assert ("catalogue:search" in login["user"]["permissions"]) == discovery
        headers = {"Authorization": f"Bearer {login['access_token']}"}
        for resource in ("health", "configs"):
            assert client.get(f"/api/v1/admin/{resource}", headers=headers).status_code == 200
        for resource in ("users", "roles", "audit-logs"):
            assert client.get(f"/api/v1/admin/{resource}", headers=headers).status_code == 403
        if not discovery:
            assert client.post("/api/v1/admin/scheduler/trigger", headers=headers).status_code == 403
            assert client.post("/api/v1/exports", headers=headers, json={"export_format": "geojson"}).status_code == 403


def test_boundary_upload_formats_permissions_and_size(client, admin_headers, tmp_path):
    from shapely.geometry import shape
    result = client.post("/api/v1/study-areas", headers=admin_headers, json={
        "name": "QA boundary form fixture", "latitude": 13, "longitude": 80,
        "environment_type": "sandy coastline",
    })
    assert result.status_code == 201
    area = result.json()["study_area"]["id"]
    url = f"/api/v1/study-areas/{area}/upload-boundary"
    boundary = json.dumps({"type": "Polygon", "coordinates": [[
        [80, 13], [80.01, 13], [80.01, 13.01], [80, 13.01], [80, 13],
    ]]}).encode()
    limit = 25 * 1024 * 1024
    assert client.post(url, files={"file": ("a.geojson", boundary)}).status_code == 401
    cases = (
        ("a.txt", boundary, 400),
        ("a.geojson", b'{"type":"Point","coordinates":[80,13]}', 400),
        ("a.geojson", b'{', 400),
        ("a.geojson", boundary, 200),
        ("a.geojson", boundary.ljust(limit, b" "), 200),
        ("a.geojson", boundary.ljust(limit + 1, b" "), 400),
    )
    for filename, content, expected in cases:
        response = client.post(url, headers=admin_headers, files={"file": (filename, content)})
        assert response.status_code == expected, response.text
    gpkg = tmp_path / "qa.gpkg"
    with closing(sqlite3.connect(gpkg)) as db:
        db.execute("CREATE TABLE gpkg_geometry_columns (table_name TEXT, column_name TEXT)")
        db.execute("CREATE TABLE boundaries (geom BLOB)")
        db.execute("INSERT INTO gpkg_geometry_columns VALUES ('boundaries', 'geom')")
        wkb = shape(json.loads(boundary)).wkb
        header = b"GP\x00\x01" + (4326).to_bytes(4, "little")
        db.execute("INSERT INTO boundaries VALUES (?)", (header + wkb,))
        db.commit()
    response = client.post(url, headers=admin_headers, files={"file": ("qa.gpkg", gpkg.read_bytes())})
    assert response.status_code == 200, response.text
