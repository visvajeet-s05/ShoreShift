"""Run the Path C pipeline end to end for one pilot site.

Each step is executed as a separate process; stdout/stderr, exit codes and
durations are logged to data/logs/run_all_<site>_<stamp>.log. A failing
optional step is recorded and the pipeline continues only where the next step
does not depend on it.

Usage:
    py pipeline/run_all.py --site S3 --start 2020-01-01 --end 2025-12-31
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "data" / "logs"
LOGS.mkdir(parents=True, exist_ok=True)


def run(step: str, args: list[str], log_fh, optional: bool = False) -> int:
    # -u keeps the child unbuffered so a long read still shows progress in the log
    cmd = [sys.executable, "-u", *args]
    print(f"\n$ {' '.join(cmd)}", flush=True)
    log_fh.write(f"\n$ {' '.join(cmd)}\n")
    log_fh.flush()
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    elapsed = time.time() - t0
    log_fh.write(proc.stdout or "")
    log_fh.write(proc.stderr or "")
    log_fh.write(f"[exit {proc.returncode} in {elapsed:.1f}s]\n")
    log_fh.flush()
    tail = "\n".join((proc.stdout or "").strip().splitlines()[-6:])
    print(tail)
    if proc.returncode != 0:
        print(f"!! step {step} failed with exit code {proc.returncode} after {elapsed:.1f}s")
        if proc.stderr:
            print("\n".join(proc.stderr.strip().splitlines()[-6:]))
        if not optional:
            return proc.returncode
    return 0


def finish(results: list[tuple[str, int]], log_path: Path) -> int:
    print("\n" + "=" * 60)
    print("PIPELINE SUMMARY")
    for name, rc in results:
        print(f"  {name:26s} {'OK' if rc == 0 else f'FAILED ({rc})'}")
    print(f"log: {log_path}")
    return 0 if all(rc == 0 for _, rc in results) else 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="S3")
    ap.add_argument("--start", default="2020-01-01")
    ap.add_argument("--end", default="2025-12-31")
    ap.add_argument("--pilot-scenes", type=int, default=8)
    ap.add_argument("--pairs", type=int, default=8)
    ap.add_argument("--skip-aoi", action="store_true",
                    help="reuse the existing imagery-derived AOI corridor (step 15)")
    ap.add_argument("--skip-manifest", action="store_true",
                    help="reuse the existing scene inventory (step 20)")
    args = ap.parse_args()

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_path = LOGS / f"run_all_{args.site}_{stamp}.log"
    results: list[tuple[str, int]] = []

    with log_path.open("w", encoding="utf-8") as fh:
        fh.write(f"ShoreShift Path C run {stamp}\n")
        fh.write(f"site={args.site} window={args.start}..{args.end}\n")
        fh.write(f"python={sys.version.split()[0]} exe={sys.executable}\n")
        fh.write(f"pixel_cache={'off' if os.environ.get('SHORESHIFT_CACHE') == '0' else 'on'}\n")

        if not args.skip_aoi:
            rc = run("15_aoi_from_imagery",
                     ["pipeline/15_aoi_from_imagery.py", "--start", args.start,
                      "--end", args.end, "--sites", args.site], fh)
            results.append(("15_aoi_from_imagery", rc))
            if rc:
                print("cannot continue without an AOI corridor")
                sys.exit(finish(results, log_path))
            # supporting evidence only; its failure never blocks the pipeline
            results.append(("10_verify_sites",
                            run("10_verify_sites", ["pipeline/10_verify_sites.py"],
                                fh, optional=True)))

        if not args.skip_manifest:
            rc = run("20_scene_manifest",
                     ["pipeline/20_scene_manifest.py", "--start", args.start,
                      "--end", args.end, "--sites", args.site], fh)
            results.append(("20_scene_manifest", rc))
            if rc:
                print("cannot continue without a scene manifest")
                sys.exit(finish(results, log_path))

        steps = [
            ("30_pilot_extract",
             ["pipeline/30_pilot_extract.py", "--site", args.site,
              "--max-scenes", str(args.pilot_scenes)], False),
            ("40_cross_sensor",
             ["pipeline/40_cross_sensor.py", "--site", args.site,
              "--max-pairs", str(args.pairs)], False),
            ("45_method_sensitivity",
             ["pipeline/45_method_sensitivity.py", "--site", args.site], True),
            ("50_change_analysis",
             ["pipeline/50_change_analysis.py", "--site", args.site], True),
            ("70_reliability_screening",
             ["pipeline/70_reliability_screening.py", "--site", args.site], True),
            ("60_figures", ["pipeline/60_figures.py", "--sites", args.site], True),
            ("80_validate_outputs", ["pipeline/80_validate_outputs.py"], False),
            ("85_site_report", ["pipeline/85_site_report.py"], True),
            ("90_ingest_study_areas", ["pipeline/90_ingest_study_areas.py"], True),
            ("95_output_manifest", ["pipeline/95_output_manifest.py"], True),
        ]
        for name, argv, optional in steps:
            rc = run(name, argv, fh, optional=optional)
            results.append((name, rc))

    raised = finish(results, log_path)
    if raised:
        sys.exit(raised)


if __name__ == "__main__":
    main()
