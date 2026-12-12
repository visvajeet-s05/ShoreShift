"""Test bootstrap: an isolated SQLite database, no workers, no scheduler.

The environment must be configured *before* `backend.config` is imported, which
is why this module does the setup at import time.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="shoreshift_api_test_"))
_DATA = _TMP / "data"
_STORAGE = _TMP / "storage"
_DATA.mkdir(parents=True, exist_ok=True)
_STORAGE.mkdir(parents=True, exist_ok=True)

os.environ["DATA_DIR"] = str(_DATA)
os.environ["STORAGE_DIR"] = str(_STORAGE)
os.environ["DATABASE_URL"] = f"sqlite:///{(_DATA / 'test.sqlite').as_posix()}"
os.environ["ENABLE_EMBEDDED_WORKER"] = "false"
os.environ["ENABLE_SCHEDULER"] = "false"
os.environ["JWT_SECRET"] = "test-only-secret-not-for-deployment"
os.environ["SHORESHIFT_ADMIN_USER"] = "admin"
os.environ["SHORESHIFT_ADMIN_PASSWORD"] = "TestAdmin!2026"
os.environ["SHORESHIFT_ANALYST_USER"] = "analyst"
os.environ["SHORESHIFT_ANALYST_PASSWORD"] = "TestAnalyst!2026"
os.environ["RATE_LIMIT_PER_MINUTE"] = "10000"

from fastapi.testclient import TestClient  # noqa: E402

from backend.app import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def admin_headers(client):
    res = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "TestAdmin!2026"},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}
