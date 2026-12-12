"""Path C step 95 - write the deliverable manifest from the files on disk.

Lists the five required Path C outputs with their producer command, size,
modification time and SHA-256 (first 20 hex characters). Nothing here is typed
by hand: a missing artefact is listed as MISSING instead of being described as
if it existed.

Output: docs/PATH_C_OUTPUTS.md
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
RES = ROOT / "data" / "results"
LOGS = ROOT / "data" / "logs"
DOCS = ROOT / "docs"

# (label, glob or path relative to the repo, producer command, what it is)
DELIVERABLES = [
    ("1. Verified AOI", "data/processed/path_c_imagery_aoi.geojson",
     "py pipeline\\15_aoi_from_imagery.py --start 2024-01-01 --end 2025-12-31",
     "One corridor polygon per site, built from a measured Sentinel-2 MNDWI waterline."),
    ("1. Verified AOI metrics", "data/processed/path_c_aoi_metrics.csv",
     "py pipeline\\15_aoi_from_imagery.py --start 2024-01-01 --end 2025-12-31",
     "Reference scene, Otsu threshold, waterline length, NE-coast anchor distance."),
    ("1. Coarse coastline evidence", "data/processed/path_c_verified_boundaries.geojson",
     "py pipeline\\10_verify_sites.py",
     "Natural Earth 1:10M substretches used only to select the open-coast water edge."),
    ("2. Scene inventory", "data/processed/path_c_scene_inventory.csv",
     "py pipeline\\20_scene_manifest.py --start 2020-01-01 --end 2025-12-31",
     "Every STAC item returned per site, with eligibility and rejection reason."),
    ("2. Scene summary", "data/processed/path_c_scene_summary.csv",
     "py pipeline\\20_scene_manifest.py --start 2020-01-01 --end 2025-12-31",
     "Per site and sensor: counts, date range, median cloud, query status."),
    ("2. Cross-sensor pairs", "data/processed/path_c_temporal_pairs.csv",
     "py pipeline\\20_scene_manifest.py --start 2020-01-01 --end 2025-12-31",
     "Landsat/Sentinel-2 pairs within the configured date window."),
    ("3. Pilot positions", "data/processed/pilot/S*/shoreline_positions_all.csv",
     "py pipeline\\30_pilot_extract.py --site <S> --max-scenes 8",
     "Per-transect shoreline position, quality flag, gradient, gap and threshold."),
    ("3. Pilot previews", "data/processed/pilot/S*/preview_*.png",
     "py pipeline\\30_pilot_extract.py --site <S> --max-scenes 8",
     "Index, masked water and accepted transect hits for the first scenes."),
    ("4. Cross-sensor metrics", "data/results/cross_sensor_metrics_*.csv",
     "py pipeline\\40_cross_sensor.py --site <S> --max-pairs 8",
     "Per-pair disagreement statistics between Landsat and Sentinel-2."),
    ("4. Cross-sensor transects", "data/results/cross_sensor_transects_*.csv",
     "py pipeline\\40_cross_sensor.py --site <S> --max-pairs 8",
     "Per-transect signed disagreement and the pre-outcome quality indicators."),
    ("4. Method sensitivity", "data/results/method_sensitivity_*.csv",
     "py pipeline\\45_method_sensitivity.py --site <S>",
     "Index-to-index disagreement: how much of a shift is method, not sensor."),
    ("4. Reliability screening", "data/results/reliability_screening_*.csv",
     "py pipeline\\70_reliability_screening.py --site <S>",
     "Per-pair accepted/rejected with the pre-outcome indicators that decided it."),
    ("4. Reliability summary", "data/results/reliability_summary_*.json",
     "py pipeline\\70_reliability_screening.py --site <S>",
     "Calibration/evaluation split counts and accepted-vs-rejected disagreement."),
    ("4. Reliability coverage risk", "data/results/reliability_coverage_risk_*.csv",
     "py pipeline\\70_reliability_screening.py --site <S>",
     "What the screened-out fraction could hide; a caveat, not a correction."),
    ("3. Change rates", "data/results/change_rates_*.csv",
     "py pipeline\\50_change_analysis.py --site <S>",
     "Per-transect rate with its detectable-change decision and uncertainty."),
    ("3. Change summary", "data/results/change_summary_*.json",
     "py pipeline\\50_change_analysis.py --site <S>",
     "Counts of detectable change, inconclusive and no-detectable-change transects."),
    ("5. Figures", "docs/figures/path_c_*.png",
     "py pipeline\\60_figures.py --sites S1,S2,S3,S4",
     "AOI map, scene timeline and per-site disagreement/change/coverage figures."),
    ("5. AOI build log", "data/logs/aoi_from_imagery_*.json",
     "py pipeline\\15_aoi_from_imagery.py --start 2024-01-01 --end 2025-12-31",
     "Candidate scenes, chosen reference, pass parameters and trim decisions."),
    ("5. Pilot log", "data/logs/pilot_*_*.json",
     "py pipeline\\30_pilot_extract.py --site <S> --max-scenes 8",
     "Assets read, Otsu threshold, cloud fraction and per-scene status."),
    ("5. Validation log", "data/logs/validation_*.json",
     "py pipeline\\80_validate_outputs.py",
     "Self-consistency checks; never an accuracy check."),
    ("5. Environment report", "data/logs/environment_report.json",
     "py pipeline\\verify_environment.py",
     "Package presence and live endpoint latency measured at run time."),
    ("6. Final site validation", "data/results/final_site_validation.csv",
     "py pipeline\\99_final_audit.py",
     "AOI stage, waterline length, alignment definition/result and coverage status."),
    ("6. Final pair manifest", "data/results/final_pair_manifest.csv",
     "py pipeline\\99_final_audit.py",
     "Every candidate pair with separate read status, comparison status and reason."),
    ("6. Final four-site summary", "data/results/final_four_site_summary.csv",
     "py pipeline\\99_final_audit.py",
     "Per-site scenes, observations, pairs, change counts and reliability counts."),
    ("6. S1 fallback validation", "data/results/s1_fallback_validation.csv",
     "py pipeline\\99_final_audit.py",
     "Per-scene S1 coarse fallback, bridged transects and bridge lengths."),
]

FINAL_REPORTS = [
    ("FINAL_DETACHED_REBUILD_EXECUTION_AUDIT.md", "Reconstructed execution and what 40->95 means."),
    ("FINAL_FOUR_SITE_AOI_AUDIT.md", "AOI geometry and the alignment definition."),
    ("FINAL_PAIRWISE_COMPARISON_AUDIT.md", "Every pair, including failures and the S1 s3:// case."),
    ("FINAL_S1_COARSE_FALLBACK_AUDIT.md", "S1 fallback reason, bridging and 30 m assessment."),
    ("FINAL_FALLBACK_CONSISTENCY_AUDIT.md", "Site fallback reasons, shared parameters and bridge share."),
    ("FINAL_CROSS_SENSOR_SCIENTIFIC_VALIDATION.md", "Consistency results, bootstrap CI and limits."),
    ("FINAL_UNCERTAINTY_AND_RELIABILITY_AUDIT.md", "Indicators, threshold split and category meaning."),
    ("FINAL_DATABASE_AND_FILE_INTEGRITY_AUDIT.md", "Database scope, integrity and manifest reconciliation."),
    ("FINAL_REPRODUCIBILITY_AUDIT.md", "Environment, commands, hashes and reproducibility limits."),
    ("FINAL_SOFTWARE_TEST_REPORT.md", "Unit tests, byte-compilation and output validation."),
    ("FINAL_FOUR_SITE_VALIDATION_REPORT.md", "Consolidated verdict, completion gates and limitations."),
]
for _name, _desc in FINAL_REPORTS:
    DELIVERABLES.append(("6. Final audit report", f"docs/{_name}",
                         "py pipeline\\99_final_audit.py", _desc))


def sha256_short(path: Path, n: int = 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:n]


def expand(pattern: str) -> list[Path]:
    if any(ch in pattern for ch in "*?["):
        # Let Path.glob walk every component; patterns such as
        # data/processed/pilot/S*/... have a wildcard in a parent directory,
        # so splitting into parent/name would silently match nothing.
        return sorted(p for p in ROOT.glob(pattern) if p.is_file())
    p = ROOT / pattern
    return [p] if p.exists() else []


def human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024.0
    return f"{n:.1f} GB"


def main() -> None:
    lines = [
        "# Path C deliverable manifest",
        "",
        f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} by "
        "`pipeline/95_output_manifest.py`. Sizes and hashes are read from disk.",
        "",
        "The five outputs required for Path C are listed below in order. Each file "
        "is produced by a command that can be re-run; the hash changes if the file "
        "changes, so a reader can confirm the report matches the artefact.",
        "",
        "## Standing limitations",
        "",
        "* Reference tiers S1-S4 are **UNCONFIRMED**. No survey, DGPS or lidar "
        "shoreline exists here, so absolute accuracy is **not** validated.",
        "* Tide (FES2022) and wave (ERA5) forcing are unavailable; positions are not "
        "tidally corrected and inter-sensor differences include water-level change.",
        "* Agreement between sensors is **consistency**, not ground truth.",
        "* Four sites is a small sample; any transfer-type reading is exploratory.",
        "* `DEMO_DATASET` rows are excluded from every scientific artefact and are "
        "checked for by `80_validate_outputs.py`.",
        "",
        "## Inventory of artefacts",
        "",
        "| output | file | size | modified (UTC) | sha256[:20] | producer | role |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    counts = {"present": 0, "missing": 0}
    for label, pattern, producer, role in DELIVERABLES:
        files = expand(pattern)
        if not files:
            counts["missing"] += 1
            lines.append(f"| {label} | `{pattern}` | MISSING | — | — | "
                         f"`{producer}` | {role} |")
            continue
        for path in files:
            rel = path.relative_to(ROOT).as_posix()
            mtime = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc) \
                .strftime("%Y-%m-%d %H:%M")
            lines.append(f"| {label} | `{rel}` | {human(path.stat().st_size)} | "
                         f"{mtime} | `{sha256_short(path)}` | `{producer}` | {role} |")
            counts["present"] += 1
    lines += [
        "",
        f"{counts['present']} artefact files present; {counts['missing']} deliverable "
        "patterns missing (a missing pattern is expected only before its step has "
        "run, and is reported rather than hidden).",
        "",
        "## Regenerating",
        "",
        "```powershell",
        "py pipeline\\verify_environment.py",
        "py pipeline\\15_aoi_from_imagery.py --start 2024-01-01 --end 2025-12-31",
        "py pipeline\\20_scene_manifest.py --start 2020-01-01 --end 2025-12-31",
        "$sites = 'S1','S2','S3','S4'",
        "foreach ($s in $sites) { py pipeline\\30_pilot_extract.py --site $s --max-scenes 8 }",
        "foreach ($s in $sites) { py pipeline\\40_cross_sensor.py --site $s --max-pairs 8 }",
        "foreach ($s in $sites) { py pipeline\\45_method_sensitivity.py --site $s }",
        "foreach ($s in $sites) { py pipeline\\50_change_analysis.py --site $s }",
        "foreach ($s in $sites) { py pipeline\\70_reliability_screening.py --site $s }",
        "py pipeline\\60_figures.py --sites S1,S2,S3,S4",
        "py pipeline\\80_validate_outputs.py",
        "py pipeline\\85_site_report.py",
        "py pipeline\\95_output_manifest.py",
        "```",
        "",
        "A single site can also be run end to end with "
        "`py pipeline\\run_all.py --site <S>`, which writes its own "
        "`data/logs/run_all_<S>_<stamp>.log`. `80_validate_outputs.py` and the "
        "report/manifest steps always cover every site present on disk, so the "
        "last site's run leaves the deliverables complete for all four.",
        "",
    ]
    out = DOCS / "PATH_C_OUTPUTS.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out}")
    if counts["missing"]:
        print(f"{counts['missing']} deliverable patterns missing; see the table")


if __name__ == "__main__":
    main()
