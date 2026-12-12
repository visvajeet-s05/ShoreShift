"""Configuration bootstrap tests.

Guards the documented quick start: copying `.env.example` to `.env` must yield a
working configuration, not an empty DATABASE_URL that breaks create_engine("").
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _run_with_env_example(tmp_path: pathlib.Path, script: str) -> subprocess.CompletedProcess:
    values = dotenv_values(ROOT / ".env.example")
    env = {key: (value or "") for key, value in values.items()}
    env["DATA_DIR"] = str(tmp_path / "data")
    env["STORAGE_DIR"] = str(tmp_path / "storage")
    env["PATH"] = os.environ.get("PATH", "")
    env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_env_example_produces_a_usable_sqlite_configuration(tmp_path):
    script = (
        "import backend.config as c\n"
        "print(c.settings.database_url)\n"
        "print(c.settings.earth_search_url)\n"
        "print(c.settings.enable_embedded_worker)\n"
    )
    result = _run_with_env_example(tmp_path, script)
    assert result.returncode == 0, result.stderr

    database_url, earth_search, worker = result.stdout.strip().splitlines()

    # A blank DATABASE_URL placeholder must fall back to SQLite, never "".
    assert database_url, "database_url resolved to an empty string"
    assert database_url.startswith("sqlite:///"), database_url
    assert database_url.endswith("shoreshift.sqlite"), database_url

    # Blank provider placeholders must not blank out the real endpoints.
    assert earth_search.startswith("https://"), earth_search

    # Compose defaults keep the worker enabled.
    assert worker == "True", worker


def test_env_example_does_not_define_unknown_critical_keys(tmp_path):
    """Every path/database/security key must resolve to the documented default shape."""
    script = (
        "import backend.config as c\n"
        "s = c.settings\n"
        "print(s.data_dir.name)\n"
        "print(s.storage_dir.name)\n"
        "print(len(s.jwt_secret) > 0)\n"
        "print(s.scheduler_poll_seconds)\n"
        "print(s.worker_concurrency)\n"
    )
    result = _run_with_env_example(tmp_path, script)
    assert result.returncode == 0, result.stderr
    data_name, storage_name, has_secret, poll, concurrency = result.stdout.strip().splitlines()
    assert data_name == "data"
    assert storage_name == "storage"
    assert has_secret == "True"
    assert int(poll) > 0
    assert int(concurrency) >= 1
