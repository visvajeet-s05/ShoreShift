# ShoreShift Site-Adaptive Method Selection Engine
# Evaluates methods on independent selection-split metrics without validation leakage.

select_site_adaptive_method <- function(
  study_area_name,
  environment_type,
  method_evaluations,
  beach_slope_deg = NA_real_,
  tide_range_m = NA_real_,
  image_cloud_pct = NA_real_
) {
  if (length(method_evaluations) == 0) {
    stop("No evaluated extraction methods provided for site-adaptive selection.")
  }

  # Enforce leakage guard: exclude any record marked as 'final_test_holdout'
  selection_pool <- Filter(function(m) {
    role <- if (!is.null(m$split_role)) m$split_role else "selection"
    role != "final_test_holdout"
  }, method_evaluations)

  if (length(selection_pool) == 0) {
    stop("All provided evaluations belong to final_test_holdout. Provide selection-split evaluations to prevent data leakage.")
  }

  # Score each available method transparently using real validated metrics + environment priors
  scored <- lapply(selection_pool, function(m) {
    rmse <- as.numeric(m$positional_rmse_m)
    f1 <- as.numeric(m$f1_score)
    sep <- if (!is.null(m$ashman_d_separability)) as.numeric(m$ashman_d_separability) else NA_real_

    if (is.na(rmse) || is.na(f1)) {
      return(list(
        method = m$method,
        eligible = FALSE,
        reason = "Missing positional RMSE or F1 score.",
        composite_score = NA_real_
      ))
    }

    # Lower RMSE is better; higher F1 and separability are better
    # Environment-aware weighting documented explicitly:
    # Urban/engineered coastlines penalize NDWI shadow/asphalt confusion; MNDWI SWIR1 helps suppress built-up noise.
    env_bonus <- 0
    env_rationale <- ""
    if (grepl("Urban|Engineered", environment_type, ignore.case = TRUE) && grepl("MNDWI", m$method, ignore.case = TRUE)) {
      env_bonus <- 0.04
      env_rationale <- "SWIR1-based MNDWI reduces built-up / wet-sand spectral confusion on engineered coasts."
    } else if (grepl("River", environment_type, ignore.case = TRUE) && grepl("Otsu|MNDWI", m$method, ignore.case = TRUE)) {
      env_bonus <- 0.03
      env_rationale <- "Adaptive thresholding handles turbid estuarine sediment plumes."
    } else if (grepl("Sandy", environment_type, ignore.case = TRUE) && grepl("NDWI|Otsu", m$method, ignore.case = TRUE)) {
      env_bonus <- 0.02
      env_rationale <- "10m/30m Green-NIR contrast preserves sharp sandy swash boundary."
    }

    rmse_norm <- 1 / (1 + rmse / 10)
    sep_norm <- if (!is.na(sep)) min(1, sep / 3.0) else 0.5
    score <- round(0.45 * rmse_norm + 0.40 * f1 + 0.15 * sep_norm + env_bonus, 4)

    list(
      method = m$method,
      eligible = TRUE,
      positional_rmse_m = rmse,
      mae_m = m$mae_m,
      f1_score = f1,
      ashman_d_separability = sep,
      composite_score = score,
      env_rationale = env_rationale
    )
  })

  eligible <- Filter(function(x) isTRUE(x$eligible), scored)
  if (length(eligible) == 0) {
    stop("No eligible methods with complete validation metrics available for selection.")
  }

  ord <- order(sapply(eligible, function(x) x$composite_score), decreasing = TRUE)
  ranked <- eligible[ord]
  winner <- ranked[[1]]

  data_sufficiency <- if (length(eligible) >= 2 && !is.na(beach_slope_deg) && !is.na(tide_range_m)) {
    "Sufficient (multi-method validation + auxiliary slope/tide context)"
  } else {
    "Partial (missing slope/tide context or single-method evaluation; interpret with caution)"
  }

  confidence_limitations <- character(0)
  if (is.na(beach_slope_deg)) confidence_limitations <- c(confidence_limitations, "Beach slope missing; tidal run-up bias unquantified.")
  if (is.na(tide_range_m)) confidence_limitations <- c(confidence_limitations, "Tide height difference missing; instantaneous waterline may deviate from datum.")
  if (!is.na(image_cloud_pct) && image_cloud_pct > 15) confidence_limitations <- c(confidence_limitations, sprintf("Elevated cloud cover (%.1f%%).", image_cloud_pct))
  if (length(eligible) < 2) confidence_limitations <- c(confidence_limitations, "Only one method evaluated; comparative ranking limited.")

  explanation <- sprintf(
    "Selected %s for %s (%s) with composite selection score %.4f (Positional RMSE = %.2f m, F1 = %.3f). %s",
    winner$method, study_area_name, environment_type, winner$composite_score,
    winner$positional_rmse_m, winner$f1_score, winner$env_rationale
  )

  list(
    study_area = study_area_name,
    environment_type = environment_type,
    selected_method = winner$method,
    ranked_methods = ranked,
    selection_criteria = list(
      weights = list(positional_rmse = 0.45, f1_score = 0.40, separability = 0.15),
      leakage_guard = "Selection restricted strictly to selection-split observations; final_test_holdout excluded."
    ),
    data_sufficiency = data_sufficiency,
    confidence_limitations = confidence_limitations,
    explanation = explanation
  )
}
