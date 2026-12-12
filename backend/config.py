"""Central environment-driven configuration for ShoreShift operational backend."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env", override=False)


def _bool(val: str | None, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def _env(name: str, default: str) -> str:
    """Return the environment value, treating blank as unset.

    `.env.example` deliberately ships empty placeholders (e.g. DATABASE_URL=).
    Without this, an empty string would override the SQLite default and break
    create_engine("").
    """
    val = os.environ.get(name)
    return val.strip() if val is not None and val.strip() else default


@dataclass(frozen=True)
class Settings:
    root_dir: Path = ROOT_DIR
    data_dir: Path = Path(_env("DATA_DIR", str(ROOT_DIR / "data"))).resolve()
    storage_dir: Path = Path(_env("STORAGE_DIR", str(ROOT_DIR / "storage"))).resolve()

    # Database: SQLite WAL locally by default; PostgreSQL+PostGIS in containerized prod
    database_url: str = _env(
        "DATABASE_URL",
        f"sqlite:///{(Path(os.environ.get('DATA_DIR', str(ROOT_DIR / 'data'))).resolve() / 'shoreshift.sqlite').as_posix()}",
    )

    # Security / Auth
    jwt_secret: str = os.environ.get("JWT_SECRET", "shoreshift-dev-change-me-in-production")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))
    cors_origins: list[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.environ.get(
                "CORS_ORIGINS",
                "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:8001",
            ).split(",")
            if o.strip()
        ]
    )

    # Seeded initial accounts (override via env in production)
    seed_admin_username: str = os.environ.get("SHORESHIFT_ADMIN_USER", "admin")
    seed_admin_password: str = os.environ.get("SHORESHIFT_ADMIN_PASSWORD", "ShoreShiftAdmin!2026")
    seed_analyst_username: str = os.environ.get("SHORESHIFT_ANALYST_USER", "analyst")
    seed_analyst_password: str = os.environ.get("SHORESHIFT_ANALYST_PASSWORD", "ShoreShiftAnalyst!2026")

    # Satellite provider endpoints & credentials (env-only, never hardcoded secrets)
    cdse_stac_url: str = _env("CDSE_STAC_URL", "https://stac.dataspace.copernicus.eu/v1")
    cdse_token_url: str = _env(
        "CDSE_TOKEN_URL",
        "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token",
    )
    cdse_client_id: str = os.environ.get("CDSE_CLIENT_ID", "")
    cdse_client_secret: str = os.environ.get("CDSE_CLIENT_SECRET", "")
    cdse_username: str = os.environ.get("CDSE_USERNAME", "")
    cdse_password: str = os.environ.get("CDSE_PASSWORD", "")

    earth_search_url: str = _env("EARTH_SEARCH_URL", "https://earth-search.aws.element84.com/v1")

    usgs_stac_url: str = _env("USGS_STAC_URL", "https://landsatlook.usgs.gov/stac-server")
    usgs_m2m_url: str = _env("USGS_M2M_URL", "https://m2m.cr.usgs.gov/api/api/json/stable")
    usgs_username: str = os.environ.get("USGS_USERNAME", "")
    usgs_token: str = os.environ.get("USGS_TOKEN", "")

    planetary_computer_url: str = _env(
        "PLANETARY_COMPUTER_URL", "https://planetarycomputer.microsoft.com/api/stac/v1"
    )
    planetary_computer_sas_url: str = _env(
        "PLANETARY_COMPUTER_SAS_URL", "https://planetarycomputer.microsoft.com/api/sas/v1/sign"
    )

    # Background workers & scheduling
    redis_url: str = os.environ.get("REDIS_URL", "")
    worker_concurrency: int = int(os.environ.get("WORKER_CONCURRENCY", "2"))
    enable_embedded_worker: bool = _bool(os.environ.get("ENABLE_EMBEDDED_WORKER"), True)
    enable_scheduler: bool = _bool(os.environ.get("ENABLE_SCHEDULER"), True)
    scheduler_poll_seconds: int = int(os.environ.get("SCHEDULER_POLL_SECONDS", "300"))
    job_timeout_seconds: int = int(os.environ.get("JOB_TIMEOUT_SECONDS", "900"))
    max_job_retries: int = int(os.environ.get("MAX_JOB_RETRIES", "3"))

    # Scientific defaults (preserving Path C parameters)
    default_max_cloud_pct: float = float(os.environ.get("DEFAULT_MAX_CLOUD_PCT", "30.0"))
    default_min_aoi_coverage: float = float(os.environ.get("DEFAULT_MIN_AOI_COVERAGE", "0.95"))
    default_min_crossings_frac: float = float(os.environ.get("DEFAULT_MIN_CROSSINGS_FRAC", "0.50"))
    default_max_bridge_m: float = float(os.environ.get("DEFAULT_MAX_BRIDGE_M", "30.0"))
    default_pair_max_days: int = int(os.environ.get("DEFAULT_PAIR_MAX_DAYS", "3"))
    default_res_m: float = float(os.environ.get("DEFAULT_RES_M", "10.0"))
    default_spacing_m: float = float(os.environ.get("DEFAULT_SPACING_M", "100.0"))

    # Optional R Engine proxy
    r_api_base_url: str = os.environ.get("R_API_BASE_URL", "")
    r_api_token: str = os.environ.get("R_API_TOKEN", "")

    # Optional rate limiting
    rate_limit_per_minute: int = int(os.environ.get("RATE_LIMIT_PER_MINUTE", "240"))


settings = Settings()
