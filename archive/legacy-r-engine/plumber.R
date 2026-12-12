# ShoreShift R Plumber REST API
# Exposes scientific coastal remote sensing & statistical workflows powered by
# terra, sf, dplyr, ggplot2, exactextractr, trend, and jsonlite.

suppressPackageStartupMessages({
  library(plumber)
  library(jsonlite)
  library(terra)
  library(sf)
})

source("R/common.R")
source("R/validation.R")
source("R/extraction.R")
source("R/reference_validation.R")
source("R/site_adaptive.R")
source("R/uncertainty.R")
source("R/change_rates.R")
source("R/detectability.R")
source("R/reliability_map.R")

#* @apiTitle ShoreShift R Scientific Engine API
#* @apiDescription Site-adaptive, uncertainty-aware shoreline extraction, validation, change rate, and detectability engine for Tamil Nadu coastal research.
#* @apiVersion 1.0.0

#* Optional Bearer Auth Filter (enforced only when R_API_TOKEN env var is set)
#* @filter auth
function(req, res) {
  expected_token <- Sys.getenv("R_API_TOKEN", unset = "")
  if (nzchar(expected_token) && req$PATH_INFO != "/health") {
    auth_header <- req$HTTP_AUTHORIZATION
    if (is.null(auth_header) || auth_header != paste("Bearer", expected_token)) {
      res$status <- 401
      return(list(ok = FALSE, error = list(code = "UNAUTHORIZED", message = "Invalid or missing R_API_TOKEN bearer credential.")))
    }
  }
  plumber::forward()
}

#* Health check & R environment diagnostics
#* @get /health
function() {
  log_event("INFO", "/health", "Health check requested")
  list(
    ok = TRUE,
    status = "healthy",
    service = "ShoreShift R Plumber Engine",
    provenance = get_provenance(),
    external_pipelines = list(
      unet = check_external_pipeline_status("U-Net", Sys.getenv("UNET_WEIGHTS_PATH", unset = "")),
      deeplabv3plus = check_external_pipeline_status("DeepLabV3+", Sys.getenv("DEEPLAB_WEIGHTS_PATH", unset = "")),
      coastsat = check_external_pipeline_status("CoastSat")
    )
  )
}

#* Validate and preprocess a satellite GeoTIFF image
#* @post /process/validate-image
function(req, res) {
  body <- tryCatch(jsonlite::fromJSON(req$postBody, simplifyVector = TRUE), error = function(e) NULL)
  if (is.null(body) || is.null(body$raster_path) || is.null(body$satellite_source)) {
    return(api_error(res, 400, "INVALID_INPUT", "raster_path and satellite_source are required."))
  }
  tryCatch({
    aid <- new_analysis_id("valimg")
    result <- validate_and_preprocess_raster(
      raster_path = body$raster_path,
      satellite_source = body$satellite_source,
      acquisition_date = body$acquisition_date,
      aoi_geojson = body$aoi_geojson,
      band_map = body$band_map,
      qa_band_index = body$qa_band_index,
      reference_raster_path = body$reference_raster_path,
      cloud_threshold_pct = if (!is.null(body$cloud_threshold_pct)) as.numeric(body$cloud_threshold_pct) else 20
    )
    save_analysis_record(aid, list(type = "validate-image", input = body, output = result))
    list(ok = TRUE, analysis_id = aid, result = result, provenance = get_provenance())
  }, error = function(e) {
    log_event("ERROR", "/process/validate-image", conditionMessage(e))
    api_error(res, 422, "RASTER_VALIDATION_FAILED", conditionMessage(e))
  })
}

#* Compute NDWI = (Green - NIR) / (Green + NIR) using terra
#* @post /process/ndwi
function(req, res) {
  body <- tryCatch(jsonlite::fromJSON(req$postBody, simplifyVector = TRUE), error = function(e) NULL)
  if (is.null(body) || is.null(body$raster_path)) {
    return(api_error(res, 400, "INVALID_INPUT", "raster_path is required."))
  }
  tryCatch({
    aid <- new_analysis_id("ndwi")
    out_dir <- file.path(get_results_dir(), aid)
    dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

    r <- terra::rast(body$raster_path)
    bands <- resolve_band_mapping(
      satellite_source = body$satellite_source,
      green_band = body$green_band,
      nir_band = body$nir_band
    )
    g_idx <- bands$green
    n_idx <- bands$nir
    if (g_idx > terra::nlyr(r) || n_idx > terra::nlyr(r)) {
      stop(sprintf("Specified Green (B%d) or NIR (B%d) band exceeds raster layer count (%d).", g_idx, n_idx, terra::nlyr(r)))
    }

    ndwi <- compute_ndwi(r[[g_idx]], r[[n_idx]])
    out_tif <- file.path(out_dir, "ndwi.tif")
    terra::writeRaster(ndwi, out_tif, overwrite = TRUE)

    vals <- terra::values(ndwi, mat = FALSE)
    otsu <- otsu_threshold(vals)
    stats_out <- list(
      min = round(min(vals, na.rm = TRUE), 4),
      max = round(max(vals, na.rm = TRUE), 4),
      mean = round(mean(vals, na.rm = TRUE), 4),
      sd = round(stats::sd(vals, na.rm = TRUE), 4),
      suggested_otsu = otsu,
      ndwi_tif = out_tif
    )
    save_analysis_record(aid, list(type = "ndwi", input = body, output = stats_out))
    list(ok = TRUE, analysis_id = aid, result = stats_out, provenance = get_provenance())
  }, error = function(e) {
    log_event("ERROR", "/process/ndwi", conditionMessage(e))
    api_error(res, 422, "NDWI_FAILED", conditionMessage(e))
  })
}

#* Compute MNDWI = (Green - SWIR1) / (Green + SWIR1) using terra
#* @post /process/mndwi
function(req, res) {
  body <- tryCatch(jsonlite::fromJSON(req$postBody, simplifyVector = TRUE), error = function(e) NULL)
  if (is.null(body) || is.null(body$raster_path)) {
    return(api_error(res, 400, "INVALID_INPUT", "raster_path is required."))
  }
  tryCatch({
    aid <- new_analysis_id("mndwi")
    out_dir <- file.path(get_results_dir(), aid)
    dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

    r <- terra::rast(body$raster_path)
    bands <- resolve_band_mapping(
      satellite_source = body$satellite_source,
      green_band = body$green_band,
      swir1_band = body$swir1_band
    )
    g_idx <- bands$green
    s_idx <- bands$swir1
    if (g_idx > terra::nlyr(r) || s_idx > terra::nlyr(r)) {
      stop(sprintf("Specified Green (B%d) or SWIR1 (B%d) band exceeds raster layer count (%d).", g_idx, s_idx, terra::nlyr(r)))
    }

    mndwi <- compute_mndwi(r[[g_idx]], r[[s_idx]])
    out_tif <- file.path(out_dir, "mndwi.tif")
    terra::writeRaster(mndwi, out_tif, overwrite = TRUE)

    vals <- terra::values(mndwi, mat = FALSE)
    otsu <- otsu_threshold(vals)
    stats_out <- list(
      min = round(min(vals, na.rm = TRUE), 4),
      max = round(max(vals, na.rm = TRUE), 4),
      mean = round(mean(vals, na.rm = TRUE), 4),
      sd = round(stats::sd(vals, na.rm = TRUE), 4),
      suggested_otsu = otsu,
      mndwi_tif = out_tif
    )
    save_analysis_record(aid, list(type = "mndwi", input = body, output = stats_out))
    list(ok = TRUE, analysis_id = aid, result = stats_out, provenance = get_provenance())
  }, error = function(e) {
    log_event("ERROR", "/process/mndwi", conditionMessage(e))
    api_error(res, 422, "MNDWI_FAILED", conditionMessage(e))
  })
}

#* Compute histogram-based Otsu threshold on a water index raster
#* @post /process/otsu
function(req, res) {
  body <- tryCatch(jsonlite::fromJSON(req$postBody, simplifyVector = TRUE), error = function(e) NULL)
  if (is.null(body) || is.null(body$index_raster_path)) {
    return(api_error(res, 400, "INVALID_INPUT", "index_raster_path is required."))
  }
  tryCatch({
    aid <- new_analysis_id("otsu")
    r <- terra::rast(body$index_raster_path)[[1]]
    vals <- terra::values(r, mat = FALSE)
    n_bins <- if (!is.null(body$n_bins)) as.integer(body$n_bins) else 256L
    result <- otsu_threshold(vals, n_bins = n_bins)
    save_analysis_record(aid, list(type = "otsu", input = body, output = result))
    list(ok = TRUE, analysis_id = aid, result = result, provenance = get_provenance())
  }, error = function(e) {
    api_error(res, 422, "OTSU_FAILED", conditionMessage(e))
  })
}

#* Extract vector shoreline boundary and binary water/land masks
#* @post /process/extract-shoreline
function(req, res) {
  body <- tryCatch(jsonlite::fromJSON(req$postBody, simplifyVector = TRUE), error = function(e) NULL)
  if (is.null(body) || is.null(body$raster_path) || is.null(body$method)) {
    return(api_error(res, 400, "INVALID_INPUT", "raster_path and method are required."))
  }

  method <- body$method
  if (method %in% c("U-Net", "DeepLabV3+", "CoastSat")) {
    status <- check_external_pipeline_status(method, body$weights_path)
    if (!isTRUE(status$available)) {
      return(api_error(res, 501, "METHOD_UNAVAILABLE", status$reason, details = status))
    }
  }

  tryCatch({
    aid <- new_analysis_id("ext")
    out_dir <- file.path(get_results_dir(), aid)
    dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

    r <- terra::rast(body$raster_path)
    bands <- resolve_band_mapping(
      satellite_source = body$satellite_source,
      green_band = body$green_band,
      nir_band = body$nir_band,
      swir1_band = body$swir1_band
    )
    g_idx <- bands$green
    n_idx <- bands$nir
    s_idx <- bands$swir1
    if (g_idx > terra::nlyr(r) ||
        (grepl("MNDWI", method, ignore.case = TRUE) && s_idx > terra::nlyr(r)) ||
        (!grepl("MNDWI", method, ignore.case = TRUE) && n_idx > terra::nlyr(r))) {
      stop(sprintf("Mapped band index exceeds raster layer count (%d) for %s.", terra::nlyr(r), bands$satellite_convention))
    }

    idx_rast <- if (grepl("MNDWI", method, ignore.case = TRUE)) {
      compute_mndwi(r[[g_idx]], r[[s_idx]])
    } else {
      compute_ndwi(r[[g_idx]], r[[n_idx]])
    }

    otsu <- otsu_threshold(terra::values(idx_rast, mat = FALSE))
    thr <- if (!is.null(body$manual_threshold) && is.numeric(body$manual_threshold)) {
      as.numeric(body$manual_threshold)
    } else if (grepl("Otsu", method, ignore.case = TRUE)) {
      otsu$threshold
    } else {
      0.0
    }

    res_ext <- extract_shoreline_vector(idx_rast, thr, method, out_dir, file_prefix = tolower(gsub("[^A-Za-z0-9]", "_", method)))
    res_ext$otsu_diagnostics <- otsu

    save_analysis_record(aid, list(type = "extract-shoreline", input = body, output = res_ext))
    list(ok = TRUE, analysis_id = aid, result = res_ext, provenance = get_provenance())
  }, error = function(e) {
    log_event("ERROR", "/process/extract-shoreline", conditionMessage(e))
    api_error(res, 422, "EXTRACTION_FAILED", conditionMessage(e))
  })
}

#* Validate extracted shoreline against reference shoreline
#* @post /process/validate-shoreline
function(req, res) {
  body <- tryCatch(jsonlite::fromJSON(req$postBody, simplifyVector = TRUE), error = function(e) NULL)
  if (is.null(body) || is.null(body$extracted_geojson_path) || is.null(body$reference_geojson_path)) {
    return(api_error(res, 400, "INVALID_INPUT", "extracted_geojson_path and reference_geojson_path are required."))
  }
  tryCatch({
    aid <- new_analysis_id("valref")
    result <- validate_shoreline_against_reference(
      extracted_geojson_path = body$extracted_geojson_path,
      reference_geojson_path = body$reference_geojson_path,
      reference_date = body$reference_date,
      reference_uncertainty_m = if (!is.null(body$reference_uncertainty_m)) as.numeric(body$reference_uncertainty_m) else NA_real_,
      extracted_mask_tif = body$extracted_mask_tif,
      reference_mask_tif = body$reference_mask_tif,
      split_role = if (!is.null(body$split_role)) body$split_role else "validation"
    )
    save_analysis_record(aid, list(type = "validate-shoreline", input = body, output = result))
    list(ok = TRUE, analysis_id = aid, result = result, provenance = get_provenance())
  }, error = function(e) {
    api_error(res, 422, "SHORELINE_VALIDATION_FAILED", conditionMessage(e))
  })
}

#* Site-adaptive extraction method selection
#* @post /process/select-method
function(req, res) {
  body <- tryCatch(jsonlite::fromJSON(req$postBody, simplifyVector = FALSE), error = function(e) NULL)
  if (is.null(body) || is.null(body$study_area_name) || is.null(body$environment_type) || is.null(body$method_evaluations)) {
    return(api_error(res, 400, "INVALID_INPUT", "study_area_name, environment_type, and method_evaluations are required."))
  }
  tryCatch({
    aid <- new_analysis_id("sel")
    result <- select_site_adaptive_method(
      study_area_name = body$study_area_name,
      environment_type = body$environment_type,
      method_evaluations = body$method_evaluations,
      beach_slope_deg = if (!is.null(body$beach_slope_deg)) as.numeric(body$beach_slope_deg) else NA_real_,
      tide_range_m = if (!is.null(body$tide_range_m)) as.numeric(body$tide_range_m) else NA_real_,
      image_cloud_pct = if (!is.null(body$image_cloud_pct)) as.numeric(body$image_cloud_pct) else NA_real_
    )
    save_analysis_record(aid, list(type = "select-method", input = body, output = result))
    list(ok = TRUE, analysis_id = aid, result = result, provenance = get_provenance())
  }, error = function(e) {
    api_error(res, 422, "METHOD_SELECTION_FAILED", conditionMessage(e))
  })
}

#* Positional uncertainty budget & Monte Carlo propagation
#* @post /process/uncertainty
function(req, res) {
  body <- tryCatch(jsonlite::fromJSON(req$postBody, simplifyVector = FALSE), error = function(e) NULL)
  if (is.null(body)) {
    return(api_error(res, 400, "INVALID_INPUT", "JSON body is required."))
  }
  tryCatch({
    aid <- new_analysis_id("unc")
    result <- compute_positional_uncertainty(
      delta_h_m = if (!is.null(body$delta_h_m)) as.numeric(body$delta_h_m) else NA_real_,
      beach_slope_deg = if (!is.null(body$beach_slope_deg)) as.numeric(body$beach_slope_deg) else NA_real_,
      slope_uncertainty_deg = if (!is.null(body$slope_uncertainty_deg)) as.numeric(body$slope_uncertainty_deg) else NA_real_,
      u_registration_m = if (!is.null(body$u_registration_m)) as.numeric(body$u_registration_m) else NA_real_,
      u_extraction_m = if (!is.null(body$u_extraction_m)) as.numeric(body$u_extraction_m) else NA_real_,
      correlation_matrix = body$correlation_matrix,
      monte_carlo_n = if (!is.null(body$monte_carlo_n)) as.integer(body$monte_carlo_n) else 5000L
    )
    save_analysis_record(aid, list(type = "uncertainty", input = body, output = result))
    list(ok = TRUE, analysis_id = aid, result = result, provenance = get_provenance())
  }, error = function(e) {
    api_error(res, 422, "UNCERTAINTY_FAILED", conditionMessage(e))
  })
}

#* Calculate transect shoreline change rates (NSM, EPR, LRR, Seasonal)
#* @post /process/change-rates
function(req, res) {
  body <- tryCatch(jsonlite::fromJSON(req$postBody, simplifyVector = TRUE), error = function(e) NULL)
  if (is.null(body) || is.null(body$observations)) {
    return(api_error(res, 400, "INVALID_INPUT", "observations array is required."))
  }
  tryCatch({
    aid <- new_analysis_id("chg")
    obs_df <- as.data.frame(body$observations, stringsAsFactors = FALSE)
    result <- compute_transect_change_rates(obs_df)
    save_analysis_record(aid, list(type = "change-rates", input = body, output = result))
    list(ok = TRUE, analysis_id = aid, result = result, provenance = get_provenance())
  }, error = function(e) {
    api_error(res, 422, "CHANGE_RATE_FAILED", conditionMessage(e))
  })
}

#* Statistical reliability and detectability classification
#* @post /process/detectability
function(req, res) {
  body <- tryCatch(jsonlite::fromJSON(req$postBody, simplifyVector = FALSE), error = function(e) NULL)
  if (is.null(body) || is.null(body$transects)) {
    return(api_error(res, 400, "INVALID_INPUT", "transects array is required."))
  }
  tryCatch({
    aid <- new_analysis_id("det")
    z_crit <- if (!is.null(body$z_critical)) as.numeric(body$z_critical) else 1.96
    result <- assess_detectability(body$transects, z_critical = z_crit)
    save_analysis_record(aid, list(type = "detectability", input = body, output = result))
    list(ok = TRUE, analysis_id = aid, result = result, provenance = get_provenance())
  }, error = function(e) {
    api_error(res, 422, "DETECTABILITY_FAILED", conditionMessage(e))
  })
}

#* Generate reliability map GeoJSON & optional ggplot2 PNG
#* @post /process/reliability-map
function(req, res) {
  body <- tryCatch(jsonlite::fromJSON(req$postBody, simplifyVector = FALSE), error = function(e) NULL)
  if (is.null(body) || is.null(body$transects)) {
    return(api_error(res, 400, "INVALID_INPUT", "transects array is required."))
  }
  tryCatch({
    aid <- new_analysis_id("map")
    out_dir <- file.path(get_results_dir(), aid)
    dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
    geojson <- build_reliability_geojson(body$transects)
    geojson_path <- file.path(out_dir, "reliability_transects.geojson")
    jsonlite::write_json(geojson, geojson_path, auto_unbox = TRUE, pretty = TRUE)

    plot_path <- NULL
    plot_df <- tryCatch({
      df <- do.call(rbind, lapply(body$transects, function(t) {
        data.frame(
          transect_id = as.character(t$transect_id),
          nsm_m = if (!is.null(t$nsm_m)) as.numeric(t$nsm_m) else NA_real_,
          combined_uncertainty_m = if (!is.null(t$combined_uncertainty_m)) as.numeric(t$combined_uncertainty_m) else NA_real_,
          classification = as.character(t$classification),
          stringsAsFactors = FALSE
        )
      }))
      df[!is.na(df$nsm_m) & !is.na(df$combined_uncertainty_m), , drop = FALSE]
    }, error = function(e) NULL)

    if (!is.null(plot_df) && nrow(plot_df) > 0) {
      png_candidate <- file.path(out_dir, "reliability_summary.png")
      plot_path <- tryCatch(render_summary_plot(plot_df, png_candidate), error = function(e) NULL)
    }

    out_obj <- list(geojson = geojson, geojson_path = geojson_path, summary_plot_png = plot_path)
    save_analysis_record(aid, list(type = "reliability-map", input = body, output = out_obj))
    list(ok = TRUE, analysis_id = aid, result = out_obj, provenance = get_provenance())
  }, error = function(e) {
    api_error(res, 422, "RELIABILITY_MAP_FAILED", conditionMessage(e))
  })
}

#* Retrieve saved analysis result by analysis_id
#* @get /results/<analysis_id>
function(analysis_id, res) {
  rec <- tryCatch(load_analysis_record(analysis_id), error = function(e) NULL)
  if (is.null(rec)) {
    return(api_error(res, 404, "NOT_FOUND", sprintf("Analysis ID '%s' not found.", analysis_id)))
  }
  list(ok = TRUE, record = rec)
}

#* Download analysis result artifact (JSON or GeoJSON)
#* @get /results/<analysis_id>/download
function(analysis_id, format = "json", res) {
  rec <- tryCatch(load_analysis_record(analysis_id), error = function(e) NULL)
  if (is.null(rec)) {
    return(api_error(res, 404, "NOT_FOUND", sprintf("Analysis ID '%s' not found.", analysis_id)))
  }
  if (tolower(format) == "geojson" && !is.null(rec$output$geojson)) {
    res$setHeader("Content-Type", "application/geo+json")
    res$setHeader("Content-Disposition", sprintf('attachment; filename="%s.geojson"', analysis_id))
    return(rec$output$geojson)
  }
  res$setHeader("Content-Type", "application/json")
  res$setHeader("Content-Disposition", sprintf('attachment; filename="%s.json"', analysis_id))
  rec
}
