# ShoreShift Raster Validation, Cloud Masking, AOI Cropping & Co-Registration Diagnostics

suppressPackageStartupMessages({
  library(terra)
  library(sf)
})

validate_and_preprocess_raster <- function(
  raster_path,
  satellite_source,
  acquisition_date = NULL,
  aoi_geojson = NULL,
  band_map = NULL,
  qa_band_index = NULL,
  reference_raster_path = NULL,
  cloud_threshold_pct = 20
) {
  if (!file.exists(raster_path)) {
    stop(sprintf("Raster file does not exist: %s", raster_path))
  }

  r <- terra::rast(raster_path)
  n_layers <- terra::nlyr(r)
  crs_wkt <- terra::crs(r)
  crs_epsg <- terra::crs(r, describe = TRUE)
  res_xy <- terra::res(r)
  ext_vec <- as.vector(terra::ext(r))
  dim_rc <- dim(r)

  if (!nzchar(crs_wkt)) {
    stop("Raster has missing Coordinate Reference System (CRS). Reprojection or CRS definition required.")
  }

  resolved_bands <- resolve_band_mapping(satellite_source = satellite_source, band_map = band_map)
  g_idx <- resolved_bands$green
  n_idx <- resolved_bands$nir
  s_idx <- resolved_bands$swir1

  missing_bands <- character(0)
  if (g_idx > n_layers) missing_bands <- c(missing_bands, sprintf("Green (Band %d)", g_idx))
  if (n_idx > n_layers) missing_bands <- c(missing_bands, sprintf("NIR (Band %d)", n_idx))
  if (s_idx > n_layers) missing_bands <- c(missing_bands, sprintf("SWIR1 (Band %d)", s_idx))

  # No-data & pixel statistics
  total_cells <- terra::ncell(r[[1]])
  na_cells <- as.numeric(terra::global(is.na(r[[1]]), "sum", na.rm = TRUE)[1, 1])
  nodata_pct <- round((na_cells / total_cells) * 100, 3)

  # Cloud & cloud shadow masking using QA_PIXEL or SCL when available
  cloud_mask_applied <- FALSE
  cloud_pct <- NA_real_
  qa_notes <- "No quality band index supplied; cloud masking not executed."

  if (!is.null(qa_band_index) && as.integer(qa_band_index) <= n_layers) {
    qa <- r[[as.integer(qa_band_index)]]
    if (grepl("Sentinel-2", satellite_source, ignore.case = TRUE)) {
      # Sentinel-2 SCL classes: 3 = Cloud Shadows, 8 = Cloud Medium Prob, 9 = Cloud High Prob, 10 = Thin Cirrus
      invalid_mask <- qa %in% c(0, 1, 3, 8, 9, 10)
      cloud_cells <- as.numeric(terra::global(invalid_mask, "sum", na.rm = TRUE)[1, 1])
      cloud_pct <- round((cloud_cells / max(1, total_cells - na_cells)) * 100, 3)
      r <- terra::mask(r, invalid_mask, maskvalues = TRUE, updatevalue = NA)
      cloud_mask_applied <- TRUE
      qa_notes <- "Masked Sentinel-2 SCL classes {0:NoData, 1:Saturated, 3:CloudShadow, 8:CloudMed, 9:CloudHigh, 10:Cirrus}."
    } else {
      # Landsat Collection 2 QA_PIXEL bitmask: bit 1 (Dilated Cloud), bit 3 (Cloud), bit 4 (Cloud Shadow)
      qa_vals <- terra::values(qa, mat = FALSE)
      bit_mask <- bitwAnd(as.integer(ifelse(is.na(qa_vals), 0L, qa_vals)), bitwOr(2L, bitwOr(8L, 16L))) > 0L
      invalid_rast <- qa
      terra::values(invalid_rast) <- bit_mask
      cloud_cells <- sum(bit_mask, na.rm = TRUE)
      cloud_pct <- round((cloud_cells / max(1, total_cells - na_cells)) * 100, 3)
      r <- terra::mask(r, invalid_rast, maskvalues = TRUE, updatevalue = NA)
      cloud_mask_applied <- TRUE
      qa_notes <- "Masked Landsat C2 QA_PIXEL bits {1:DilatedCloud, 3:Cloud, 4:CloudShadow}."
    }
  }

  # AOI cropping & exactextractr zonal diagnostics if polygon provided
  cropped_to_aoi <- FALSE
  aoi_zonal_stats <- NULL
  if (!is.null(aoi_geojson) && nzchar(aoi_geojson)) {
    aoi_sf <- read_vector_safe(aoi_geojson)
    aoi_vect <- terra::vect(aoi_sf)
    if (!terra::same.crs(aoi_vect, r)) {
      aoi_vect <- terra::project(aoi_vect, terra::crs(r))
    }
    r <- terra::crop(r, aoi_vect)
    r <- terra::mask(r, aoi_vect)
    cropped_to_aoi <- TRUE

    if (requireNamespace("exactextractr", quietly = TRUE) && g_idx <= terra::nlyr(r)) {
      aoi_in_r <- sf::st_transform(aoi_sf, sf::st_crs(terra::crs(r)))
      aoi_zonal_stats <- tryCatch({
        z <- exactextractr::exact_extract(r[[g_idx]], aoi_in_r, c("mean", "stdev"), progress = FALSE)
        list(green_band_mean = round(as.numeric(z$mean[1]), 4), green_band_sd = round(as.numeric(z$stdev[1]), 4))
      }, error = function(e) NULL)
    }
  }

  # Co-registration diagnostics against reference image (never automatically claims perfect alignment)
  coreg <- list(
    checked = FALSE,
    dx_pixels = NA_real_,
    dy_pixels = NA_real_,
    dx_meters = NA_real_,
    dy_meters = NA_real_,
    radial_offset_m = NA_real_,
    requires_researcher_confirmation = TRUE,
    note = "No reference image provided for co-registration cross-correlation check."
  )

  if (!is.null(reference_raster_path) && nzchar(reference_raster_path) && file.exists(reference_raster_path)) {
    ref <- terra::rast(reference_raster_path)[[1]]
    target_band <- r[[min(g_idx, n_layers)]]
    if (!terra::same.crs(target_band, ref)) {
      target_band <- terra::project(target_band, terra::crs(ref))
    }
    common_ext <- terra::intersect(terra::ext(target_band), terra::ext(ref))
    if (!is.null(common_ext)) {
      t_crop <- terra::crop(target_band, common_ext)
      r_crop <- terra::resample(terra::crop(ref, common_ext), t_crop, method = "bilinear")
      # Evaluate sub-pixel shift over 3x3 pixel neighborhood via Pearson correlation
      offsets <- expand.grid(dx = -2:2, dy = -2:2)
      corrs <- apply(offsets, 1, function(row) {
        dx <- row[1]; dy <- row[2]
        shifted <- terra::shift(t_crop, dx = dx * terra::res(t_crop)[1], dy = dy * terra::res(t_crop)[2])
        s_res <- terra::resample(shifted, r_crop, method = "bilinear")
        suppressWarnings(stats::cor(terra::values(s_res)[, 1], terra::values(r_crop)[, 1], use = "complete.obs"))
      })
      best_idx <- which.max(corrs)
      best_dx_px <- offsets$dx[best_idx]
      best_dy_px <- offsets$dy[best_idx]
      dx_m <- best_dx_px * terra::res(t_crop)[1]
      dy_m <- best_dy_px * terra::res(t_crop)[2]
      coreg <- list(
        checked = TRUE,
        dx_pixels = best_dx_px,
        dy_pixels = best_dy_px,
        dx_meters = round(dx_m, 3),
        dy_meters = round(dy_m, 3),
        radial_offset_m = round(sqrt(dx_m^2 + dy_m^2), 3),
        peak_correlation = round(corrs[best_idx], 4),
        requires_researcher_confirmation = TRUE,
        note = "Researcher must review radial offset and confirm acceptable co-registration alignment."
      )
    }
  }

  season_info <- assign_tamil_nadu_season(acquisition_date)

  list(
    valid_raster = length(missing_bands) == 0 && nzchar(crs_wkt),
    satellite_source = satellite_source,
    acquisition_date = acquisition_date,
    season = season_info,
    layers = n_layers,
    dimensions = list(rows = dim_rc[1], cols = dim_rc[2], bands = dim_rc[3]),
    crs = list(
      name = crs_epsg$name,
      authority = crs_epsg$authority,
      code = crs_epsg$code,
      units = ifelse(terra::is.lonlat(r), "degrees", "meters"),
      is_geographic = terra::is.lonlat(r)
    ),
    resolution = list(
      x = res_xy[1],
      y = res_xy[2],
      expected_green_nir_m = resolved_bands$expected_green_nir_res_m,
      expected_swir1_m = resolved_bands$expected_swir1_res_m,
      resolution_warning = if (grepl("Sentinel-2", satellite_source, ignore.case = TRUE) && res_xy[1] == 10) {
        "Sentinel-2 Green/NIR are 10 m; ensure SWIR1 (20 m) is explicitly resampled or handled separately before MNDWI."
      } else {
        NULL
      }
    ),
    extent = list(xmin = ext_vec[1], xmax = ext_vec[2], ymin = ext_vec[3], ymax = ext_vec[4]),
    band_mapping = list(
      green = g_idx,
      nir = n_idx,
      swir1 = s_idx,
      convention = resolved_bands$satellite_convention,
      missing_bands = missing_bands
    ),
    nodata_pct = nodata_pct,
    cloud_mask = list(
      applied = cloud_mask_applied,
      cloud_pct = cloud_pct,
      threshold_pct = cloud_threshold_pct,
      exceeds_threshold = if (!is.na(cloud_pct)) cloud_pct > cloud_threshold_pct else NA,
      qa_scheme = resolved_bands$qa_name,
      notes = qa_notes
    ),
    cropped_to_aoi = cropped_to_aoi,
    aoi_zonal_stats = aoi_zonal_stats,
    coregistration = coreg
  )
}
