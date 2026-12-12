"""Environment, dependency, network and database verification.

Writes data/logs/environment_report.json and prints a summary. Read-only with
respect to research data (sqlite is opened read-only).
"""
from __future__ import annotations

import importlib.util
import json
import platform
import sqlite3
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "shoreshift.sqlite"
OUT = ROOT / "data" / "logs"
OUT.mkdir(parents=True, exist_ok=True)

PY_PACKAGES = ["numpy", "pandas", "scipy", "sklearn", "matplotlib", "rasterio", "shapely",
               "pyproj", "geopandas", "xarray", "rioxarray", "pystac_client", "requests",
               "pytest", "shapefile", "fiona"]


def pkg_versions() -> dict:
    out = {}
    for name in PY_PACKAGES:
        if importlib.util.find_spec(name) is None:
            out[name] = "MISSING"
            continue
        try:
            mod = __import__(name)
            out[name] = getattr(mod, "__version__", "present")
        except Exception as exc:  # noqa: BLE001
            out[name] = f"IMPORT_ERROR: {exc}"
    return out


def r_status() -> dict:
    for exe in ("Rscript", "R"):
        try:
            res = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30)
            if res.returncode == 0:
                version = (res.stdout or res.stderr).splitlines()[0]
                libs = subprocess.run(
                    [exe, "-e", 'cat(paste(rownames(installed.packages()), collapse=","))'],
                    capture_output=True, text=True, timeout=120)
                installed = sorted(x for x in (libs.stdout or "").split(",") if x)
                return {"available": True, "executable": exe, "version": version,
                        "package_count": len(installed),
                        "has_plumber": "plumber" in installed,
                        "has_sf": "sf" in installed,
                        "has_terra": "terra" in installed}
        except Exception:  # noqa: BLE001
            continue
    return {"available": False, "note": "Rscript/R not found on PATH"}


def db_status() -> dict:
    if not DB.exists():
        return {"exists": False}
    out: dict = {"exists": True, "size_bytes": DB.stat().st_size}
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        cur = con.cursor()
        cur.execute("PRAGMA integrity_check")
        out["integrity_check"] = cur.fetchone()[0]
        cur.execute("PRAGMA foreign_key_check")
        out["foreign_key_violations"] = len(cur.fetchall())
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = [r[0] for r in cur.fetchall()]
        out["tables"] = {}
        for t in tables:
            try:
                cur.execute(f"SELECT COUNT(*) FROM '{t}'")
                out["tables"][t] = cur.fetchone()[0]
            except sqlite3.Error as exc:
                out["tables"][t] = f"ERROR: {exc}"
        cur.execute("PRAGMA journal_mode")
        out["journal_mode"] = cur.fetchone()[0]
        con.close()
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def net_status() -> dict:
    """Reachability with a real GET.

    HEAD is deliberately avoided: at least one of these object stores stalls or
    rejects HEAD while answering ranged GETs, which made an earlier environment
    report claim a healthy endpoint was down.
    """
    endpoints = {
        "earth_search_s2": "https://earth-search.aws.element84.com/v1",
        "planetary_computer": "https://planetarycomputer.microsoft.com/api/stac/v1",
        "usgs_stac": "https://landsatlook.usgs.gov/stac-server",
        "sentinel_cogs_bucket": ("https://sentinel-cogs.s3.us-west-2.amazonaws.com/"
                                 "?list-type=2&max-keys=1"),
    }
    out = {}
    for k, url in endpoints.items():
        t0 = time.time()
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "ShoreShift/verify", "Accept": "application/json, */*"},
                method="GET")
            with urllib.request.urlopen(req, timeout=40) as r:
                body = r.read(4096)
                out[k] = {"status": r.status, "seconds": round(time.time() - t0, 2),
                          "bytes_sampled": len(body)}
        except Exception as exc:  # noqa: BLE001
            out[k] = {"error": f"{type(exc).__name__}: {exc}",
                      "seconds": round(time.time() - t0, 2)}
    return out


def main() -> None:
    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "python": sys.version,
        "python_executable": sys.executable,
        "packages": pkg_versions(),
        "r": r_status(),
        "database": db_status(),
        "network": net_status(),
    }
    path = OUT / "environment_report.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"python      : {report['python'].splitlines()[0]}")
    missing = [k for k, v in report["packages"].items() if v == "MISSING"]
    print(f"packages    : {len(PY_PACKAGES) - len(missing)}/{len(PY_PACKAGES)} present"
          + (f"; missing: {', '.join(missing)}" if missing else ""))
    print(f"R           : {'available' if report['r'].get('available') else 'not found'}")
    print(f"database    : {report['database'].get('integrity_check', 'n/a')}, "
          f"FK violations={report['database'].get('foreign_key_violations', 'n/a')}")
    print(f"network     : {json.dumps(report['network'])}")
    print(f"\nwrote {path}")


if __name__ == "__main__":
    main()
