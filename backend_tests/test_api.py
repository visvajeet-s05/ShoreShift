"""Operational API contract tests.

These run against a freshly migrated, empty SQLite database. They assert the
security boundary, the honest empty state, study-area lifecycle and export
integrity. No network provider calls and no fabricated observations.
"""
from __future__ import annotations

import hashlib

import pytest

PROTECTED = [
    "/api/v1/dashboard",
    "/api/v1/study-areas",
    "/api/v1/catalogue/providers",
    "/api/v1/jobs",
    "/api/v1/shorelines",
    "/api/v1/comparisons",
    "/api/v1/reliability",
    "/api/v1/changes",
    "/api/v1/exports",
    "/api/v1/archive/summary",
    "/api/v1/admin/health",
    "/ogc/collections",
]


def test_health_is_public_and_reports_research_status(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["research_status"] == "IMPLEMENTED_WITH_LIMITATIONS"
    assert body["database"]["dialect"] == "sqlite"


@pytest.mark.parametrize("path", PROTECTED)
def test_protected_routes_reject_anonymous(client, path):
    assert client.get(path).status_code == 401


def test_login_rejects_bad_password_and_writes_audit(client, admin_headers):
    bad = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "definitely-wrong"},
    )
    assert bad.status_code == 401
    assert "access_token" not in bad.json()

    logs = client.get("/api/v1/admin/audit-logs", headers=admin_headers).json()["audit_logs"]
    assert any(entry["action"] == "AUTH_LOGIN_FAILED" for entry in logs)


def test_me_returns_authenticated_identity(client, admin_headers):
    me = client.get("/api/v1/auth/me", headers=admin_headers)
    assert me.status_code == 200
    assert me.json()["username"] == "admin"
    assert me.json()["role"] == "admin"


def test_login_rolls_back_failed_timestamp_write(client, monkeypatch, caplog):
    from sqlalchemy.orm import Session
    from backend.api.routes import auth

    original_commit = Session.commit
    original_rollback = Session.rollback
    rolled_back = []

    def commit(session):
        if any(isinstance(row, auth.User) for row in session.dirty):
            raise RuntimeError("private database detail")
        return original_commit(session)

    def rollback(session):
        rolled_back.append(session)
        return original_rollback(session)

    monkeypatch.setattr(Session, "commit", commit)
    monkeypatch.setattr(Session, "rollback", rollback)
    response = client.post("/api/v1/auth/login", json={"username": "admin", "password": "TestAdmin!2026"})
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert rolled_back
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["role"] == "admin"
    assert "Could not persist last_login_at" in caplog.text
    assert "private database detail" not in caplog.text
    assert token not in caplog.text


def test_invalid_token_is_rejected(client):
    res = client.get("/api/v1/dashboard", headers={"Authorization": "Bearer not-a-real-token"})
    assert res.status_code == 401


def test_empty_dashboard_is_an_honest_no_observation_state(client, admin_headers):
    dash = client.get("/api/v1/dashboard", headers=admin_headers)
    assert dash.status_code == 200
    body = dash.json()
    assert body["observation_status"] == "NO NEW SUITABLE OBSERVATION AVAILABLE"
    assert body["latest_usable_observation"] is None
    assert body["counts"]["extracted_shorelines"] == 0
    assert body["counts"]["completed_jobs"] == 0
    assert body["counts"]["active_study_areas"] == 0


def test_study_area_lifecycle(client, admin_headers):
    boundary = {
        "type": "Polygon",
        "coordinates": [
            [
                [80.2900, 13.1000],
                [80.3000, 13.1000],
                [80.3000, 13.1100],
                [80.2900, 13.1100],
                [80.2900, 13.1000],
            ]
        ],
    }
    created = client.post(
        "/api/v1/study-areas",
        headers=admin_headers,
        json={
            "name": "Test Beach Segment",
            "latitude": 13.105,
            "longitude": 80.295,
            "environment_type": "sandy beach",
            "boundary_geojson": boundary,
            "beach_slope_deg": 3.0,
            "monitoring_enabled": True,
            "auto_process": False,
        },
    )
    assert created.status_code in (200, 201), created.text
    area = created.json()["study_area"]
    assert area["name"] == "Test Beach Segment"

    listing = client.get("/api/v1/study-areas", headers=admin_headers).json()["study_areas"]
    assert any(a["id"] == area["id"] for a in listing)

    validation = client.post(
        f"/api/v1/study-areas/{area['id']}/validate-aoi", headers=admin_headers
    )
    assert validation.status_code == 200
    assert validation.json()["valid"] is True

    patched = client.patch(
        f"/api/v1/study-areas/{area['id']}",
        headers=admin_headers,
        json={"monitoring_enabled": False, "researcher_notes": "test update"},
    )
    assert patched.status_code == 200

    dash = client.get("/api/v1/dashboard", headers=admin_headers).json()
    assert dash["counts"]["discovered_scenes"] == 0


def test_catalogue_starts_empty_but_providers_exist(client, admin_headers):
    providers = client.get("/api/v1/catalogue/providers", headers=admin_headers).json()["providers"]
    assert len(providers) >= 1
    scenes = client.get("/api/v1/catalogue/scenes", headers=admin_headers).json()
    assert scenes["total"] == 0


def test_unsupported_export_format_is_a_client_error(client, admin_headers):
    res = client.post(
        "/api/v1/exports",
        headers=admin_headers,
        json={"export_format": "shapefile_zip", "include_archive": False},
    )
    assert res.status_code == 400


def test_export_download_is_authenticated_and_checksum_matches(client, admin_headers):
    res = client.post(
        "/api/v1/exports",
        headers=admin_headers,
        json={"export_format": "geojson", "include_archive": False},
    )
    assert res.status_code == 201, res.text
    job = res.json()["export"]
    assert job["status"] == "COMPLETED"

    download = client.get(f"/api/v1/exports/{job['id']}/download", headers=admin_headers)
    assert download.status_code == 200
    assert hashlib.sha256(download.content).hexdigest() == job["sha256_checksum"]
    assert client.get(f"/api/v1/exports/{job['id']}/download").status_code == 401


def test_ogc_collections_are_valid_feature_metadata(client, admin_headers):
    res = client.get("/ogc/collections", headers=admin_headers)
    assert res.status_code == 200
    collections = res.json()["collections"]
    assert collections
    assert all("id" in c and "links" in c for c in collections)


def test_unknown_artifact_download_is_404(client, admin_headers):
    assert (
        client.get("/api/v1/exports/artifacts/art-does-not-exist/download", headers=admin_headers).status_code
        == 404
    )
