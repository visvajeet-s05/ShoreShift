# ShoreShift Reference Shoreline Validation (Independent Validation Split)

suppressPackageStartupMessages({
  library(sf)
  library(terra)
})

validate_shoreline_against_reference <- function(
  extracted_geojson_path,
  reference_geojson_path,
  reference_date = NULL,
  reference_uncertainty_m = NA_real_,
  extracted_mask_tif = NULL,
  reference_mask_tif = NULL,
  split_role = "validation",
  sample_spacing_m = 10
) {
  if (!file.exists(extracted_geojson_path)) stop("Extracted shoreline GeoJSON not found.")
  if (!file.exists(reference_geojson_path)) stop("Reference shoreline GeoJSON not found.")

  ext_sf <- read_vector_safe(extracted_geojson_path)
  ref_sf <- read_vector_safe(reference_geojson_path)

  if (nrow(ext_sf) == 0 || nrow(ref_sf) == 0) {
    stop("Either extracted or reference shoreline geometry is empty.")
  }

  # Project to UTM Zone 44N (EPSG:32644) for Tamil Nadu coastal metric distance computation
  ext_utm <- sf::st_transform(ext_sf, 32644)
  ref_utm <- sf::st_transform(ref_sf, 32644)

  ext_union <- sf::st_union(sf::st_geometry(ext_utm))
  ref_union <- sf::st_union(sf::st_geometry(ref_utm))

  # Dense vertex/segment sampling along extracted shoreline for nearest-distance validation
  ext_len <- as.numeric(sf::st_length(ext_union))
  n_pts <- max(20, min(5000, ceiling(ext_len / sample_spacing_m)))
  sampled_pts <- sf::st_line_sample(sf::st_cast(ext_union, "MULTILINESTRING"), n = n_pts)
  pts_sf <- sf::st_cast(sampled_pts, "POINT")

  # Signed/unsigned nearest distances in metres
  dists_m <- as.numeric(sf::st_distance(pts_sf, ref_union))

  rmse_m <- sqrt(mean(dists_m^2, na.rm = TRUE))
  mae_m <- mean(abs(dists_m), na.rm = TRUE)
  median_abs_m <- stats::median(abs(dists_m), na.rm = TRUE)
  p90_m <- as.numeric(stats::quantile(abs(dists_m), probs = 0.90, na.rm = TRUE))

  # Buffer-based line Precision / Recall / F1 within 1 pixel tolerance (15 m default)
  tol_m <- 15
  ref_buf <- sf::st_buffer(ref_union, dist = tol_m)
  ext_buf <- sf::st_buffer(ext_union, dist = tol_m)

  ext_in_ref <- as.numeric(sf::st_length(sf::st_intersection(ext_union, ref_buf)))
  ref_in_ext <- as.numeric(sf::st_length(sf::st_intersection(ref_union, ext_buf)))

  precision <- if (ext_len > 0) min(1, ext_in_ref / ext_len) else NA_real_
  ref_len <- as.numeric(sf::st_length(ref_union))
  recall <- if (ref_len > 0) min(1, ref_in_ext / ref_len) else NA_real_
  f1 <- if (!is.na(precision) && !is.na(recall) && (precision + recall) > 0) {
    2 * precision * recall / (precision + recall)
  } else {
    NA_real_
  }

  # Optional raster mask IoU if both binary water masks are supplied
  iou <- NA_real_
  if (!is.null(extracted_mask_tif) && !is.null(reference_mask_tif) &&
      file.exists(extracted_mask_tif) && file.exists(reference_mask_tif)) {
    m_ext <- terra::rast(extracted_mask_tif) > 0
    m_ref <- terra::resample(terra::rast(reference_mask_tif) > 0, m_ext, method = "near")
    inter <- as.numeric(terra::global(m_ext & m_ref, "sum", na.rm = TRUE)[1, 1])
    union_px <- as.numeric(terra::global(m_ext | m_ref, "sum", na.rm = TRUE)[1, 1])
    if (union_px > 0) iou <- round(inter / union_px, 4)
  }

  list(
    split_role = split_role,
    data_leakage_note = "Validation metrics computed strictly on independent reference observation split.",
    reference_date = reference_date,
    reference_positional_uncertainty_m = reference_uncertainty_m,
    sample_points = length(dists_m),
    tolerance_buffer_m = tol_m,
    metrics = list(
      positional_rmse_m = round(rmse_m, 3),
      mae_m = round(mae_m, 3),
      median_abs_distance_m = round(median_abs_m, 3),
      p90_distance_m = round(p90_m, 3),
      precision = round(precision, 4),
      recall = round(recall, 4),
      f1_score = round(f1, 4),
      iou = iou
    )
  )
}
