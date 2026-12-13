# ShoreShift local development on Windows

The local console and tests were verified using Python 3.12.5 and Node.js 22.
Python 3.14 remains the documented research and deployment runtime. Use an
isolated environment for development dependencies.

```powershell
py -3.12 -m venv .venv\py312
$ssPython = '.\.venv\py312\Scripts\python.exe'
& $ssPython -m pip install -r requirements-api.txt -r pipeline/requirements.txt -r requirements-test.txt
npm ci
```

Create `.env` from `.env.example` if it is absent. Set a unique local JWT
signing secret and unique admin and analyst passwords. Keep the file private.
Seed passwords apply when the user is created. Changing `.env` later leaves
any existing account password in the database as it was.

From the repository root, start the API with process-scoped sandbox settings.

```powershell
$env:DATA_DIR = Join-Path $PWD 'data\dev_sandbox'
$env:STORAGE_DIR = Join-Path $PWD 'storage\dev_sandbox'
$ssDatabase = Join-Path $env:DATA_DIR 'shoreshift_sandbox.sqlite'
$env:DATABASE_URL = 'sqlite:///' + $ssDatabase.Replace('\', '/')
$env:ENABLE_SCHEDULER = 'false'
$env:ENABLE_EMBEDDED_WORKER = 'false'
$env:REDIS_URL = ''
.\.venv\py312\Scripts\python.exe -u -m uvicorn backend.app:app --host 127.0.0.1 --port 8001 --workers 1
```

In a second terminal, run `npm run dev` and open
<http://127.0.0.1:3000>. Vite proxies the API to port 8001. Check
<http://127.0.0.1:8001/health> for SQLite journal mode and stopped services.
Use only local credentials. The discovery control still permits manual
discovery for accounts with catalogue-search permission.

## Permissions and testing

Admin, analyst and viewer can read system health and configurations. The
accounts and audit trail require the admin role. Discovery requires
`catalogue:search`. Viewer can inspect supported read-only screens and
download existing exports. The API remains responsible for authorization.
Protected routes use the `Authorization: Bearer` request header.

```powershell
$ssPython = '.\.venv\py312\Scripts\python.exe'
& $ssPython -m pip check
& $ssPython -m pytest backend_tests -q
& $ssPython -m pytest pipeline/tests -q
npm run typecheck
npm run lint
npm run build
```

The backend tests use temporary SQLite and storage directories. The
test requirements add the HTTP transport used by Starlette's TestClient.

## Path C archive restoration

An empty sandbox can verify authentication, configuration and empty screens.
Archive summary availability is based on the readable summary inputs. It
is separate from the research status and does not certify scientific
validation. Unavailable totals are null. A readable file with zero records
reports zero. For partial archives, check the per-file summary states.

Obtain the original archive and a sanitized development database or verified
bootstrap procedure. Stage the files separately and verify hash prefixes
against the [Path C artifact manifest](PATH_C_OUTPUTS.md). Validate the
original AOIs, baselines, transects, results and provenance for S1–S4. Run a
read-only SQLite integrity check on a database copy and confirm schema,
migration history and referenced storage checksums before restoring it.

Migration 004 visits only existing study areas. It can record completion
with zero imports. The separate study-area ingestion script needs an
existing SQLite database. Confirm an approved order that creates the
schema, writes verified study-area rows, and imports the AOIs, baselines
and transects. For an existing database with a recorded but incomplete
004, use a reviewed additive repair. Keep sandbox records out of the
restoration and preserve original research files.
