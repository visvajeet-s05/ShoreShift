# ShoreShift Statistical Reliability & Detectability Engine

assess_detectability <- function(transect_records, z_critical = 1.96) {
  lapply(transect_records, function(rec) {
    tid <- rec$transect_id
    n_obs <- if (!is.null(rec$n_observations)) as.integer(rec$n_observations) else 0L

    if (n_obs < 2 || isTRUE(rec$insufficient_data)) {
      return(list(
        transect_id = tid,
        classification = "Insufficient data",
        observed_movement_m = NULL,
        combined_uncertainty_m = NULL,
        ci95_m = NULL,
        seasonal_variability_m = NULL,
        statistically_detectable = FALSE,
        explanation = "Fewer than 2 valid shoreline observations; statistical detectability cannot be evaluated."
      ))
    }

    u1 <- if (!is.null(rec$u_initial_m)) as.numeric(rec$u_initial_m) else NA_real_
    u2 <- if (!is.null(rec$u_final_m)) as.numeric(rec$u_final_m) else NA_real_
    delta_s <- as.numeric(rec$nsm_m)
    seasonal_sd <- if (!is.null(rec$seasonal_variability_m) && !is.na(rec$seasonal_variability_m)) {
      as.numeric(rec$seasonal_variability_m)
    } else {
      0
    }

    if (is.na(u1) || is.na(u2)) {
      return(list(
        transect_id = tid,
        classification = "Insufficient data",
        observed_movement_m = delta_s,
        combined_uncertainty_m = NULL,
        ci95_m = NULL,
        seasonal_variability_m = if (seasonal_sd > 0) seasonal_sd else NULL,
        statistically_detectable = FALSE,
        explanation = "Endpoint positional uncertainties (U1 or U2) are missing; missing uncertainty is never replaced with zero."
      ))
    }

    # Independent endpoint error propagation + seasonal variance term
    u_delta <- sqrt(u1^2 + u2^2)
    u_effective <- sqrt(u1^2 + u2^2 + seasonal_sd^2)
    threshold_m <- z_critical * u_effective
    ci_low <- delta_s - threshold_m
    ci_high <- delta_s + threshold_m

    # For multi-date transects with LRR 95% CI, also verify CI does not straddle zero
    lrr_ci_clear <- TRUE
    if (!is.null(rec$lrr_ci95_low_m_yr) && !is.null(rec$lrr_ci95_high_m_yr)) {
      lrr_ci_clear <- (rec$lrr_ci95_low_m_yr > 0 && rec$lrr_ci95_high_m_yr > 0) ||
                      (rec$lrr_ci95_low_m_yr < 0 && rec$lrr_ci95_high_m_yr < 0)
    }

    detectable <- abs(delta_s) > threshold_m && lrr_ci_clear

    classification <- if (!detectable) {
      "Uncertain change"
    } else if (delta_s < 0) {
      "Detectable erosion"
    } else {
      "Detectable accretion"
    }

    explanation <- if (classification == "Uncertain change") {
      sprintf(
        "Observed net movement (%.2f m) does not exceed the 95%% combined uncertainty and seasonal threshold (%.2f m). Treated strictly as uncertain change.",
        delta_s, threshold_m
      )
    } else {
      sprintf(
        "Observed net movement (%.2f m) exceeds the 95%% combined uncertainty and seasonal threshold (%.2f m); classified as %s.",
        delta_s, threshold_m, tolower(classification)
      )
    }

    list(
      transect_id = tid,
      classification = classification,
      observed_movement_m = round(delta_s, 3),
      u_delta_endpoint_m = round(u_delta, 3),
      combined_uncertainty_m = round(u_effective, 3),
      threshold_95_m = round(threshold_m, 3),
      ci95_m = list(lower = round(ci_low, 3), upper = round(ci_high, 3)),
      seasonal_variability_m = round(seasonal_sd, 3),
      statistically_detectable = detectable,
      explanation = explanation
    )
  })
}
