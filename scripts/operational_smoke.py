"""End-to-end operational smoke test against a running ShoreShift API.

Every check hits the real HTTP API and asserts on stored results. No mocks.
Exit code 0 means all checks passed; 1 means at least one failed.

Usage:
    py scripts/operational_smoke.py [--base http://127.0.0.1:8001]
"""
from __future__ import annotations

import argparse
import hashlib
import sys

import requests

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""), flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8001")
    ap.add_argument("--username", default="admin")
    ap.add_argument("--password", default="ShoreShiftAdmin!2026")
    args = ap.parse_args()
    base = args.base.rstrip("/")

    # --- Unauthenticated surface -------------------------------------------
    r = requests.get(f"{base}/health", timeout=30)
    h = r.json() if r.ok else {}
    check("GET /health -> 200", r.status_code == 200, str(r.status_code))
    check(
        "health reports research_status IMPLEMENTED_WITH_LIMITATIONS",
        h.get("research_status") == "IMPLEMENTED_WITH_LIMITATIONS",
        str(h.get("research_status")),
    )
    check("health reports database ok", bool(h.get("database", {}).get("ok")), str(h.get("database")))

    r = requests.get(f"{base}/", timeout=30)
    check("GET / serves the built SPA", r.status_code == 200 and "ShoreShift" in r.text, str(r.status_code))
    r = requests.get(f"{base}/api/v1/dashboard", timeout=30)
    check("GET /api/v1/dashboard without token -> 401", r.status_code == 401, str(r.status_code))
    r = requests.get(f"{base}/ogc/collections", timeout=30)
    check("GET /ogc/collections without token -> 401", r.status_code == 401, str(r.status_code))
    r = requests.get(f"{base}/api/v1/exports", timeout=30)
    check("GET /api/v1/exports without token -> 401", r.status_code == 401, str(r.status_code))

    # --- Login --------------------------------------------------------------
    r = requests.post(
        f"{base}/api/v1/auth/login",
        json={"username": args.username, "password": args.password},
        timeout=60,
    )
    check("POST /api/v1/auth/login -> 200", r.status_code == 200, str(r.status_code))
    if not r.ok:
        return report()
    token = r.json()["access_token"]
    H = {"Authorization": f"Bearer {token}"}

    # --- Reader surface used by the UI -------------------------------------
    endpoints = [
        "/api/v1/auth/me",
        "/api/v1/dashboard",
        "/api/v1/study-areas",
        "/api/v1/catalogue/providers",
        "/api/v1/catalogue/scenes?limit=5",
        "/api/v1/catalogue/discovery-runs",
        "/api/v1/jobs",
        "/api/v1/shorelines",
        "/api/v1/comparisons",
        "/api/v1/reliability",
        "/api/v1/reliability/warnings",
        "/api/v1/reliability/insufficient-evidence",
        "/api/v1/changes",
        "/api/v1/exports",
        "/api/v1/archive/summary",
        "/api/v1/archive/inventory",
        "/api/v1/archive/aois.geojson",
        "/api/v1/admin/health",
        "/api/v1/admin/configs",
        "/api/v1/admin/users",
        "/api/v1/admin/roles",
        "/api/v1/admin/audit-logs",
        "/ogc",
        "/ogc/collections",
    ]
    for ep in endpoints:
        rr = requests.get(base + ep, headers=H, timeout=60)
        check(f"GET {ep} -> 200", rr.status_code == 200, str(rr.status_code))

    dash = requests.get(f"{base}/api/v1/dashboard", headers=H, timeout=60).json()
    counts = dash["counts"]
    check("dashboard has >=1 extracted shoreline", counts["extracted_shorelines"] >= 1, str(counts["extracted_shorelines"]))
    check("dashboard has >=1 completed job", counts["completed_jobs"] >= 1, str(counts["completed_jobs"]))
    check(
        "observation_status is an explicit operational state",
        isinstance(dash.get("observation_status"), str) and dash["observation_status"] != "",
        str(dash.get("observation_status")),
    )

    # --- Job stages ---------------------------------------------------------
    jobs = requests.get(f"{base}/api/v1/jobs", headers=H, timeout=60).json()["jobs"]
    done = [j for j in jobs if j["status"] in ("COMPLETED", "COMPLETED_WITH_WARNINGS")]
    check("at least one completed job exists", len(done) >= 1, str(len(done)))
    if done:
        job = done[0]
        detail = requests.get(f"{base}/api/v1/jobs/{job['id']}", headers=H, timeout=60).json()
        stages = detail["stages"]
        check("completed job records 24 pipeline stages", len(stages) == 24, str(len(stages)))
        check(
            "every stage is COMPLETED",
            all(s["status"] == "COMPLETED" for s in stages),
            ",".join(s["status"] for s in stages if s["status"] != "COMPLETED") or "all complete",
        )
        check(
            "job carries a config version",
            bool(job.get("config_version")),
            str(job.get("config_version")),
        )
        check("job records output references", bool(job.get("output_refs")), str(len(job.get("output_refs") or {})))

    # --- Shorelines and bridged positions -----------------------------------
    sh = requests.get(f"{base}/api/v1/shorelines", headers=H, timeout=60).json()
    check("shoreline list is non-empty", sh["total"] >= 1, str(sh["total"]))
    if sh["shorelines"]:
        sid = sh["shorelines"][0]["id"]
        tr = requests.get(f"{base}/api/v1/shorelines/{sid}/transects", headers=H, timeout=60).json()
        check("transect observations persisted", tr["total"] > 0, str(tr["total"]))
        br = tr["bridged_positions"]
        check(
            "bridged positions are persisted separately with positive gap",
            all(float(b.get("gap_m") or 0) > 0 for b in br),
            f"{len(br)} bridged rows",
        )
        geo = requests.get(f"{base}/api/v1/shorelines?include_geojson=true", headers=H, timeout=60).json()
        check(
            "shoreline GeoJSON geometry is available",
            bool(geo["shorelines"] and geo["shorelines"][0].get("geojson")),
            "geojson present",
        )

    # --- Change analysis (honest abstention with one observation) ----------
    areas = requests.get(f"{base}/api/v1/study-areas", headers=H, timeout=60).json()["study_areas"]
    target = next((a for a in areas if a["id"] == "S1"), areas[0] if areas else None)
    if target:
        rr = requests.post(
            f"{base}/api/v1/changes/analyze",
            headers=H,
            json={"study_area_id": target["id"], "mode": "historical"},
            timeout=120,
        )
        check("POST /api/v1/changes/analyze -> 201", rr.status_code in (200, 201), str(rr.status_code))
        if rr.ok:
            ch = rr.json()["change"]
            check(
                "change analysis reports a data-sufficiency status",
                bool(ch.get("data_sufficiency_status")),
                str(ch.get("data_sufficiency_status")),
            )
            check(
                "change analysis stores an explicit conclusion (never a silent zero)",
                bool(ch.get("conclusion")),
                str(ch.get("conclusion"))[:70],
            )

    # --- Exports: generate, download, verify checksum -----------------------
    formats = [
        "geojson",
        "gpkg",
        "transect_csv",
        "comparison_csv",
        "change_csv",
        "processing_json",
        "qc_report",
        "site_summary",
    ]
    bodies: dict[str, bytes] = {}
    for fmt in formats:
        rr = requests.post(
            f"{base}/api/v1/exports",
            headers=H,
            json={"export_format": fmt, "study_area_id": None, "include_archive": True},
            timeout=180,
        )
        ok = rr.status_code == 201
        check(f"POST /api/v1/exports ({fmt}) -> 201", ok, str(rr.status_code))
        if not ok:
            continue
        job = rr.json()["export"]
        dl = requests.get(f"{base}/api/v1/exports/{job['id']}/download", headers=H, timeout=120)
        check(f"download {fmt} -> 200", dl.status_code == 200, str(dl.status_code))
        if dl.ok:
            digest = hashlib.sha256(dl.content).hexdigest()
            check(
                f"{fmt} download matches stored SHA-256",
                digest == job["sha256_checksum"],
                f"{len(dl.content)} bytes",
            )
            check(f"{fmt} download requires authentication", requests.get(
                f"{base}/api/v1/exports/{job['id']}/download", timeout=30
            ).status_code == 401, "401 without token")
            if fmt in ("processing_json", "qc_report", "site_summary"):
                bodies[fmt] = dl.content

    # The three JSON reports must be genuinely different documents.
    if len(bodies) == 3:
        check(
            "processing_json / qc_report / site_summary are distinct documents",
            len(set(bodies.values())) == 3,
            "byte-identical" if len(set(bodies.values())) < 3 else "distinct",
        )
        import json as _json

        pj = _json.loads(bodies["processing_json"])
        qc = _json.loads(bodies["qc_report"])
        ss = _json.loads(bodies["site_summary"])
        check("processing_json carries job + stage records", "jobs" in pj and bool(pj["jobs"]), f"{len(pj.get('jobs', []))} jobs")
        check("qc_report carries QC summary + abstentions", "summary" in qc and "abstentions" in qc, "")
        check(
            "site_summary carries per-site aggregates",
            "sites" in ss and all("shoreline_count" in s for s in ss.get("sites", [])),
            f"{len(ss.get('sites', []))} sites",
        )

    # --- OGC items ----------------------------------------------------------
    cols = requests.get(f"{base}/ogc/collections", headers=H, timeout=60).json()
    collections = cols.get("collections", [])
    check("OGC exposes at least one collection", len(collections) >= 1, str(len(collections)))
    if collections:
        cid = collections[0]["id"]
        items = requests.get(f"{base}/ogc/collections/{cid}/items?limit=5", headers=H, timeout=60)
        check(f"OGC items for {cid} -> 200", items.status_code == 200, str(items.status_code))
        if items.ok:
            fc = items.json()
            check("OGC items is a valid FeatureCollection", fc.get("type") == "FeatureCollection", str(fc.get("type")))

    return report()


def report() -> int:
    failed = [r for r in RESULTS if not r[1]]
    print()
    print(f"checks={len(RESULTS)} pass={len(RESULTS) - len(failed)} fail={len(failed)}")
    if failed:
        for name, _, detail in failed:
            print(f"  FAILED: {name} [{detail}]")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
