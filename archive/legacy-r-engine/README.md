# ShoreShift R Scientific Engine (`r-engine`)

This directory contains the complete R & RStudio scientific processing engine for **ShoreShift**, exposed via a `plumber` REST API.

## Required R Packages
- `plumber` (REST API)
- `terra` (raster processing, NDWI, MNDWI, QA_PIXEL/SCL masking, cropping, contours)
- `sf` & `lwgeom` & `geojsonsf` (vector shorelines, UTM Zone 44N metric validation, GeoJSON I/O)
- `dplyr` (tabular shoreline & seasonal summaries)
- `ggplot2` (diagnostic summary charts)
- `exactextractr` (zonal extraction)
- `trend` (non-parametric Sen's slope trend validation)
- `jsonlite` (JSON schema serialization)

## Installation
From the `/r-engine` directory, run:
```r
source("install_packages.R")
```
The installer records package versions/status in `package_installation_results.csv` and uses the project-local `r-engine/library/<R-major.minor>` library. It installs required runtime dependencies (`Depends`, `Imports`, `LinkingTo`) and excludes optional `Suggests`. No user-level R profile or global library is modified.

## Starting the R Plumber API
From the `/r-engine` directory:
```bash
Rscript start_api.R
```
The startup script uses the project-local library automatically. By default, it listens on `http://0.0.0.0:8000`; for a local-only development instance, set `R_API_HOST=127.0.0.1` before starting.

### Environment Variables
- `R_API_HOST` (default `0.0.0.0`)
- `R_API_PORT` (default `8000`)
- `R_API_TOKEN` (optional shared bearer token matching `R_API_TOKEN` in the Node.js server)
- `R_RESULTS_DIR` (default `./results`)
- `UNET_WEIGHTS_PATH` / `DEEPLAB_WEIGHTS_PATH` / `COASTSAT_REPO_PATH` (optional external pipeline paths)

## Connecting to the ShoreShift Web App
Set `R_API_BASE_URL=http://127.0.0.1:8000` in the ShoreShift Node.js environment (or configure it via the Secrets / Environment panel).

## Smoke Test
```bash
curl http://127.0.0.1:8000/health
```

The API health route can also be checked from Python 3 using only the standard library:
```powershell
python ..\scripts\check_r_api.py
```
