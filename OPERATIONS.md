# ShoreShift Operations Runbook

This runbook covers the operational monitoring service. Research-archive procedures live in `docs/PATH_C_RUNBOOK.md` and are out of scope here.

Guiding rule: **the system may report nothing, but it may never report something false.** `NO NEW SUITABLE OBSERVATION AVAILABLE`, `INSUFFICIENT_TEMPORAL_OBSERVATIONS` and `NO DEFENSIBLE CHANGE CONCLUSION` are correct outputs, not incidents.

---

## 1. Routine checks

| Cadence | Check |
|---|---|
| Every shift | `GET /health` → `ok: true`, database `ok`, workers alive, scheduler `running` |
| Every shift | Console dashboard: active sites, discovered scenes, pending/failed jobs |
| Daily | `GET /api/v1/admin/health` → provider status, queue depth, storage usage |
| Daily | `GET /api/v1/jobs?status=FAILED` and the Processing Centre failed filter |
| Weekly | `GET /api/v1/reliability/warnings` triage; audit-log review |
| Weekly | Backup database + `STORAGE_DIR` (see `DEPLOYMENT.md` §7) |
| Monthly | `py scripts\operational_smoke.py` against the live service |

Unauthenticated probes:

```powershell
Invoke-RestMethod http://<host>:8001/health | ConvertTo-Json -Depth 6
```

Authenticated checks:

```powershell
$tok = (Invoke-RestMethod -Method Post -Uri http://<host>:8001/api/v1/auth/login `
  -ContentType application/json -Body '{"username":"admin","password":"<password>"}').access_token
$H = @{ Authorization = "Bearer $tok" }
Invoke-RestMethod http://<host>:8001/api/v1/admin/health -Headers $H | ConvertTo-Json -Depth 8
```

---

## 2. The observation lifecycle

```
scene discovered (STAC)  →  job QUEUED  →  RUNNING (24 stages)
   → COMPLETED | COMPLETED_WITH_WARNINGS | FAILED | CANCELLED
   → extracted_shoreline (validity + direct/bridged counts)
   → reliability_assessment
   → shoreline_change_result (conclusion or explicit abstention)
```

Status meanings:

| Status | Meaning | Action |
|---|---|---|
| `DISCOVERED` / registered scene | Metadata stored; no pixels read | None |
| `ELIGIBLE` | Passes cloud/coverage screening | Await queueing |
| `QUEUED` | Persistent job waiting for a worker | Watch queue depth |
| `RUNNING` | Stage executing; `current_stage` and `progress_pct` update | None unless stalled beyond timeout |
| `COMPLETED_WITH_WARNINGS` | All stages finished; quality caveats recorded | Review warnings, not necessarily retry |
| `FAILED` | Terminal error with `error_code` / `error_message` | Diagnose, then retry |
| `CANCELLED` | Operator cancelled | None |

An extracted shoreline is **not** automatically a usable comparison. Read `validity_status`, `n_direct_crossings`, `n_bridged_positions` and `max_bridge_m` separately.

---

## 3. Triggering work

### Discovery

- Automatic: scheduler ticks every `SCHEDULER_POLL_SECONDS`.
- Manual, all due AOIs: console **Administration → Trigger discovery now**, or

```powershell
Invoke-RestMethod -Method Post http://<host>:8001/api/v1/admin/scheduler/trigger -Headers $H
```

- Manual, one AOI: `POST /api/v1/catalogue/search` with the study area and date window.
- Provider health: `POST /api/v1/catalogue/providers/check`.

A discovery run can legitimately return zero new scenes. It records a `discovery_runs` row with provider request/response counts so an empty result is auditable rather than invisible.

### Auto-processing rule

Sites with `auto_process=true` enqueue **only the scenes registered by that discovery run**. Historical eligible scenes are never bulk-enqueued; enabling auto-processing on an existing site cannot flood the queue. The four Path C sites (S1–S4) are enabled with a 360-minute interval; operator-created sites default to `auto_process=false` and require a manual job.

The scheduler therefore performs event-driven processing: discovery → eligibility screen → queue → 24-stage pipeline, with no human step once a site is configured. When no new scene qualifies, nothing is queued and the dashboard keeps `NO NEW SUITABLE OBSERVATION AVAILABLE`.

### Processing

```powershell
# Queue a published scene for a site
Invoke-RestMethod -Method Post http://<host>:8001/api/v1/jobs -Headers $H -ContentType application/json `
  -Body '{"study_area_id":"sa-marina-chennai","scene_db_id":"<scene id>","auto_confirm":true}'
```

Job creation is deduplicated. Retry and cancel:

```powershell
Invoke-RestMethod -Method Post http://<host>:8001/api/v1/jobs/<job_id>/retry  -Headers $H
Invoke-RestMethod -Method Post http://<host>:8001/api/v1/jobs/<job_id>/cancel -Headers $H
Invoke-RestMethod http://<host>:8001/api/v1/jobs/<job_id>/logs -Headers $H
```

Retry only after the cause is understood. Repeated retries of a scene that fails a data gate will fail identically and add noise.

### Change analysis

```powershell
Invoke-RestMethod -Method Post http://<host>:8001/api/v1/changes/analyze -Headers $H -ContentType application/json `
  -Body '{"study_area_id":"sa-marina-chennai"}'
```

Expect a resource, not always a conclusion. `data_sufficiency_status != SUFFICIENT` means the correct outcome is `NO DEFENSIBLE CHANGE CONCLUSION`.

---

## 4. Reading the failure modes

| Symptom | Likely cause | Response |
|---|---|---|
| Dashboard says `NO NEW SUITABLE OBSERVATION AVAILABLE` | No new scene passed cloud/coverage gates | Normal. Check provider status and the discovery-run log; do not force a stale scene. |
| Discovery run returns 0 scenes | Provider outage, credentials expired, or quiet revisit window | `POST /api/v1/catalogue/providers/check`; inspect `last_error`; verify credentials. |
| Provider `UNAVAILABLE` | Network, auth, or upstream catalogue error | Fix credentials/network; re-check. Do not substitute a different scene silently. |
| Job `FAILED` at asset read | Object-store access, expired signed URL, corrupt asset | Retry once; if persistent, mark the scene unusable and document it. |
| Job `FAILED` at water index / Otsu | Scene masked, low contrast, unsuitable water body | Leave failed; do not lower thresholds to force a result. |
| `COMPLETED_WITH_WARNINGS` with `REQUIRES_REVIEW` | Quality caveats (fallback baseline, bridging, cloud margin) | Review the warnings. This is a screening outcome, not a system fault. |
| `422` / `400` on job creation | Scene not eligible for that AOI or already processed | Inspect the response detail; do not bypass gates. |
| Scheduler `last_error` non-null | Provider or DB error during a tick | Read the message; the next tick retries automatically. |
| Workers `alive: false` | Process died or is wedged | Restart the API container/process; jobs are recovered from the persistent queue. |
| `database is locked` (SQLite) | A long read transaction combined with a write | Confirm no code holds a session across provider HTTP; the discovery path must roll back before network I/O. |

### SQLite write-concurrency rule

The known historical defect was a read transaction held open across provider HTTP calls, which blocked logins for the full 30 s busy timeout. The fix is structural:

- `catalogue.discover_for_study_area` ends its read transaction (`db.rollback()`) before network I/O and writes results in a short transaction.
- `NearRealTimeScheduler.run_due_discoveries` reads due AOIs in one short session and discovers each AOI in its own session.
- Audit writes use `record_audit_event_isolated`, which retries on lock and never fails a login.

Measured after the fix: a 185.5 s forced discovery with 8 concurrent logins, all `200`, at 0.50–0.55 s. If lock errors return, find the session that is still open across I/O — do not simply raise the timeout.

---

## 5. Data quality triage

```powershell
Invoke-RestMethod "http://<host>:8001/api/v1/reliability/warnings" -Headers $H | ConvertTo-Json -Depth 5
Invoke-RestMethod "http://<host>:8001/api/v1/reliability/insufficient-evidence" -Headers $H | ConvertTo-Json -Depth 5
Invoke-RestMethod "http://<host>:8001/api/v1/shorelines/<shoreline_id>/transects" -Headers $H
```

Triage order:

1. **Validity** — is the shoreline `OK`, or rejected/partial?
2. **Direct vs bridged** — a high bridged fraction (up to 30 m gap) is weaker evidence than direct crossings.
3. **Comparison status** — `COMPARISON_SUCCESS` only when enough common transects passed.
4. **Reliability** — descriptive category, not a probability.
5. **Change conclusion** — only meaningful when `data_sufficiency_status == SUFFICIENT` **and** the displacement exceeds the disagreement floor.

Do not upgrade a warning to a pass because a number looks plausible. Record the caveat.

---

## 6. Exports

Eight formats: `geojson`, `gpkg`, `transect_csv`, `comparison_csv`, `change_csv`, `processing_json`, `qc_report`, `site_summary`.

- `processing_json` — job and 24-stage execution manifest with artifacts and checksums.
- `qc_report` — warnings by severity/code, reliability counts, shoreline QC, explicit abstentions.
- `site_summary` — per-site aggregates, latest observation, comparison success, latest reliability and change state.

Every export stores a SHA-256 checksum; downloads are authenticated. Verify integrity after transfer:

```powershell
$job = (Invoke-RestMethod -Method Post http://<host>:8001/api/v1/exports -Headers $H `
  -ContentType application/json -Body '{"export_format":"geojson","include_archive":true}').export
Invoke-WebRequest "http://<host>:8001/api/v1/exports/$($job.id)/download" -Headers $H -OutFile out.geojson
(Get-FileHash out.geojson -Algorithm SHA256).Hash.ToLower() -eq $job.sha256_checksum
```

Exports are immutable once written. Regenerate rather than editing a file.

---

## 7. Accounts and audit

- Seed accounts are created only on an empty users table. There is no default-password reset endpoint.
- Change a password: `POST /api/v1/auth/change-password` with `current_password` and `new_password`.
- Create users: `POST /api/v1/admin/users` (admin role required).
- Audit trail: `GET /api/v1/admin/audit-logs`. Login success/failure, logout, password change, job lifecycle, exports and admin actions are recorded.
- Audit writes are best-effort: a locked database logs the failure but never blocks authentication.

Rotate `JWT_SECRET` to invalidate every session at once. Tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (default 720).

---

## 8. Storage and retention

- `DATA_DIR` holds the database, logs and manifests. `STORAGE_DIR` holds artifacts referenced by exports.
- Back up both together; a database restored without its storage yields broken checksums.
- The console shows storage totals by category (`GET /api/v1/admin/health`).
- The operational cache under `data/cache` grows with raster downloads. Prune only files not referenced by `output_files`/`output_artifacts`; when in doubt, leave them.
- **Never** delete or rewrite `outputs/`, `data/manifests/` or the archive tables. They are the research record.

---

## 9. Restart and recovery

```powershell
# Container
docker compose restart api

# Local process
Get-NetTCPConnection -LocalPort 8001 -State Listen | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
py -u -m uvicorn backend.app:app --host 127.0.0.1 --port 8001 --workers 1
```

On startup the service migrates the schema, seeds accounts if needed, recovers interrupted jobs, starts workers and starts the scheduler. A job that was `RUNNING` when the process died is reset for retry according to `MAX_JOB_RETRIES`.

Verify recovery: `/health` shows workers `alive: true` and a recent scheduler `last_tick_at`.

---

## 10. Known environment quirk

An unidentified local caller repeatedly sends `POST /api/auth/ws-ticket`, which returns `405`. It is **not** generated by this codebase. It is harmless but adds log noise; identify the client or block it at the proxy if it matters. Do not add an endpoint for it.

---

## 11. Escalation evidence

When reporting an incident, include:

- `/health` and `/api/v1/admin/health` output
- the affected job ID with `GET /api/v1/jobs/{id}` and its stage durations
- the discovery-run row and provider `last_error`
- relevant `data/logs/` lines with timestamps
- whether the state is an honest abstention or a genuine fault

An honest abstention is not escalated as a defect.
