# ShoreShift R Plumber API Startup Script
# Usage:
#   Rscript start_api.R
# Environment variables:
#   R_API_HOST (default: 0.0.0.0)
#   R_API_PORT (default: 8000)
#   R_API_TOKEN (optional bearer token checked by plumber.R filter)
#   R_RESULTS_DIR (default: ./results)

# Prefer the project-local library installed by install_packages.R, without
# modifying global R startup files or requiring a caller-set R_LIBS_USER.
project_lib <- file.path(
  getwd(), "library",
  paste(R.version$major, strsplit(R.version$minor, "\\.")[[1]][1], sep = ".")
)
if (dir.exists(project_lib)) {
  .libPaths(c(project_lib, .libPaths()))
}

suppressPackageStartupMessages(library(plumber))

host <- Sys.getenv("R_API_HOST", unset = "0.0.0.0")
port <- as.integer(Sys.getenv("R_API_PORT", unset = "8000"))
results_dir <- Sys.getenv("R_RESULTS_DIR", unset = "./results")

if (!dir.exists(results_dir)) {
  dir.create(results_dir, recursive = TRUE)
}

message(sprintf("[ShoreShift R Engine] Starting Plumber API on http://%s:%d", host, port))
message(sprintf("[ShoreShift R Engine] R version: %s", R.version.string))
message(sprintf("[ShoreShift R Engine] Results directory: %s", normalizePath(results_dir, mustWork = FALSE)))

pr <- plumber::plumb("plumber.R")
pr$run(host = host, port = port)
