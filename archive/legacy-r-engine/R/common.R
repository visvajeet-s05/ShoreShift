# ShoreShift Common Utilities, Provenance & Storage Helpers

suppressPackageStartupMessages({
  library(jsonlite)
})

get_results_dir <- function() {
  dir <- Sys.getenv("R_RESULTS_DIR", unset = "./results")
  if (!dir.exists(dir)) {
    dir.create(dir, recursive = TRUE)
  }
  dir
}

log_event <- function(level, endpoint, msg) {
  ts <- format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")
  cat(sprintf("[%s] [%s] [%s] %s\n", ts, toupper(level), endpoint, msg), file = stderr())
}

get_provenance <- function() {
  pkgs <- c("terra", "sf", "dplyr", "ggplot2", "exactextractr", "trend", "plumber", "jsonlite", "lwgeom", "geojsonsf")
  versions <- lapply(pkgs, function(p) {
    if (requireNamespace(p, quietly = TRUE)) as.character(packageVersion(p)) else NA_character_
  })
  names(versions) <- pkgs
  list(
    engine = "ShoreShift-R-Plumber",
    r_version = R.version.string,
    packages = versions,
    executed_at_utc = format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")
  )
}

new_analysis_id <- function(prefix = "shs") {
  paste0(prefix, "_", format(Sys.time(), "%Y%m%d_%H%M%S"), "_", paste(sample(c(0:9, letters[1:6]), 6, replace = TRUE), collapse = ""))
}

save_analysis_record <- function(analysis_id, record) {
  dir <- file.path(get_results_dir(), analysis_id)
  if (!dir.exists(dir)) {
    dir.create(dir, recursive = TRUE)
  }
  record$analysis_id <- analysis_id
  record$provenance <- get_provenance()
  out_path <- file.path(dir, "result.json")
  jsonlite::write_json(record, out_path, auto_unbox = TRUE, pretty = TRUE, digits = 6, na = "null")
  out_path
}

load_analysis_record <- function(analysis_id) {
  # Prevent path traversal by strictly allowing alphanumeric, underscore, and hyphen
  if (!grepl("^[A-Za-z0-9_-]+$", analysis_id)) {
    stop("Invalid analysis_id format.")
  }
  path <- file.path(get_results_dir(), analysis_id, "result.json")
  if (!file.exists(path)) {
    return(NULL)
  }
  jsonlite::fromJSON(path, simplifyVector = FALSE)
}

api_error <- function(res, status_code, code, message, details = NULL) {
  res$status <- status_code
  list(
    ok = FALSE,
    error = list(
      code = code,
      message = message,
      details = details
    ),
    provenance = get_provenance()
  )
}

assign_tamil_nadu_season <- function(date_str) {
  if (is.null(date_str) || !nzchar(date_str)) {
    return(list(season = NA_character_, basis = "Missing acquisition date"))
  }
  d <- tryCatch(as.Date(date_str), error = function(e) NA)
  if (is.na(d)) {
    return(list(season = NA_character_, basis = paste("Unparseable date:", date_str)))
  }
  m <- as.integer(format(d, "%m"))
  # Documented Tamil Nadu coastal climatology:
  # Pre-monsoon (Summer/Calm Transition): March - May (03-05)
  # Monsoon (SW Monsoon Jun-Sep + NE Monsoon Oct-Dec): June - December (06-12)
  # Post-monsoon (Winter Fair-Weather): January - February (01-02)
  season <- if (m %in% 3:5) {
    "Pre-monsoon"
  } else if (m %in% 6:12) {
    "Monsoon"
  } else {
    "Post-monsoon"
  }
  subseason <- if (m %in% 6:9) {
    "Southwest Monsoon"
  } else if (m %in% 10:12) {
    "Northeast Monsoon"
  } else if (m %in% 3:5) {
    "Pre-monsoon"
  } else {
    "Post-monsoon"
  }
  list(
    season = season,
    subseason = subseason,
    month = m,
    basis = "Tamil Nadu coastal monsoon calendar (Post-monsoon: Jan-Feb; Pre-monsoon: Mar-May; Monsoon [SW+NE]: Jun-Dec)"
  )
}

resolve_band_mapping <- function(
  satellite_source = NULL,
  band_map = NULL,
  green_band = NULL,
  nir_band = NULL,
  swir1_band = NULL
) {
  is_s2 <- !is.null(satellite_source) && grepl("Sentinel-2", satellite_source, ignore.case = TRUE)
  defaults <- if (is_s2) {
    list(green = 3L, nir = 8L, swir1 = 11L, green_nir_res_m = 10, swir1_res_m = 20, qa_name = "SCL (Scene Classification Layer)")
  } else {
    list(green = 3L, nir = 5L, swir1 = 6L, green_nir_res_m = 30, swir1_res_m = 30, qa_name = "Landsat Collection 2 QA_PIXEL")
  }

  g_val <- if (!is.null(green_band)) green_band else if (!is.null(band_map$green)) band_map$green else defaults$green
  n_val <- if (!is.null(nir_band)) nir_band else if (!is.null(band_map$nir)) band_map$nir else defaults$nir
  s_val <- if (!is.null(swir1_band)) swir1_band else if (!is.null(band_map$swir1)) band_map$swir1 else defaults$swir1

  list(
    green = as.integer(g_val),
    nir = as.integer(n_val),
    swir1 = as.integer(s_val),
    expected_green_nir_res_m = defaults$green_nir_res_m,
    expected_swir1_res_m = defaults$swir1_res_m,
    qa_name = defaults$qa_name,
    satellite_convention = if (is_s2) "Sentinel-2 (Green=B3, NIR=B8, SWIR1=B11)" else "Landsat 8/9 (Green=B3, NIR=B5, SWIR1=B6)"
  )
}

read_vector_safe <- function(vector_path) {
  if (is.null(vector_path) || !nzchar(vector_path) || !file.exists(vector_path)) {
    stop(sprintf("Vector file does not exist: %s", vector_path))
  }
  if (grepl("\\.zip$", vector_path, ignore.case = TRUE)) {
    tmp_dir <- tempfile("shoreshift_shp_")
    dir.create(tmp_dir, recursive = TRUE, showWarnings = FALSE)
    utils::unzip(vector_path, exdir = tmp_dir)
    shp_files <- list.files(tmp_dir, pattern = "\\.shp$", recursive = TRUE, full.names = TRUE, ignore.case = TRUE)
    if (length(shp_files) == 0) {
      stop("Uploaded ZIP archive does not contain a .shp shapefile layer.")
    }
    return(sf::st_read(shp_files[1], quiet = TRUE))
  }
  sf::st_read(vector_path, quiet = TRUE)
}

