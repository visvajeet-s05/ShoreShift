# ShoreShift Transect Shoreline Change Analysis (NSM, EPR, LRR & Seasonal Grouping)

suppressPackageStartupMessages({
  library(dplyr)
  library(trend)
})

# Sign convention:
# Positive shoreline position / movement = Seaward advance (Accretion)
# Negative shoreline position / movement = Landward retreat (Erosion)

compute_transect_change_rates <- function(observations_df) {
  # observations_df columns: transect_id, study_area, date, position_m, uncertainty_m, satellite_source
  required_cols <- c("transect_id", "date", "position_m")
  if (!all(required_cols %in% names(observations_df))) {
    stop("observations must contain transect_id, date, and position_m.")
  }

  observations_df$parsed_date <- as.Date(observations_df$date)
  observations_df <- observations_df[!is.na(observations_df$parsed_date) & is.finite(observations_df$position_m), ]

  if (nrow(observations_df) == 0) {
    stop("No valid shoreline observations supplied.")
  }

  observations_df$year_decimal <- as.numeric(format(observations_df$parsed_date, "%Y")) +
    (as.numeric(format(observations_df$parsed_date, "%j")) - 1) / 365.25

  observations_df$season <- sapply(as.character(observations_df$parsed_date), function(d) {
    assign_tamil_nadu_season(d)$season
  })

  transects <- unique(observations_df$transect_id)

  results <- lapply(transects, function(tid) {
    sub <- observations_df[observations_df$transect_id == tid, ]
    sub <- sub[order(sub$parsed_date), ]
    n_obs <- nrow(sub)
    study_area <- if ("study_area" %in% names(sub)) as.character(sub$study_area[1]) else NA_character_

    if (n_obs < 2) {
      return(list(
        transect_id = tid,
        study_area = study_area,
        n_observations = n_obs,
        insufficient_data = TRUE,
        reason = "Fewer than 2 valid shoreline observations."
      ))
    }

    s_init <- sub$position_m[1]
    s_final <- sub$position_m[n_obs]
    elapsed_years <- sub$year_decimal[n_obs] - sub$year_decimal[1]

    nsm_m <- s_final - s_init
    epr_m_yr <- if (elapsed_years > 0) nsm_m / elapsed_years else NA_real_

    # Linear Regression Rate (LRR) requires >= 3 observations for meaningful SE & CI
    lrr_m_yr <- NA_real_
    lrr_se <- NA_real_
    ci95_low <- NA_real_
    ci95_high <- NA_real_
    r_squared <- NA_real_
    p_value <- NA_real_
    sens_slope <- NA_real_

    if (n_obs >= 3 && elapsed_years > 0) {
      fit <- stats::lm(position_m ~ year_decimal, data = sub)
      sm <- summary(fit)
      lrr_m_yr <- stats::coef(fit)[["year_decimal"]]
      lrr_se <- sm$coefficients["year_decimal", "Std. Error"]
      ci <- stats::confint(fit, "year_decimal", level = 0.95)
      ci95_low <- ci[1]
      ci95_high <- ci[2]
      r_squared <- sm$r.squared
      p_value <- sm$coefficients["year_decimal", "Pr(>|t|)"]
      sens <- tryCatch(trend::sens.slope(sub$position_m), error = function(e) NULL)
      if (!is.null(sens)) sens_slope <- as.numeric(sens$estimates)
    }

    # Seasonal variability summary (spread across Tamil Nadu seasons)
    seasonal_summary <- sub %>%
      dplyr::group_by(season) %>%
      dplyr::summarise(
        n = dplyr::n(),
        mean_pos_m = round(mean(position_m, na.rm = TRUE), 3),
        sd_pos_m = if (dplyr::n() > 1) round(stats::sd(position_m, na.rm = TRUE), 3) else NA_real_,
        .groups = "drop"
      )

    seasonal_amp <- if (nrow(seasonal_summary) >= 2) {
      round(max(seasonal_summary$mean_pos_m) - min(seasonal_summary$mean_pos_m), 3)
    } else {
      NA_real_
    }

    list(
      transect_id = tid,
      study_area = study_area,
      observation_years = sort(unique(as.integer(format(sub$parsed_date, "%Y")))),
      start_date = as.character(sub$parsed_date[1]),
      end_date = as.character(sub$parsed_date[n_obs]),
      elapsed_years = round(elapsed_years, 3),
      n_observations = n_obs,
      insufficient_data = FALSE,
      sign_convention = "Positive = Seaward accretion (m); Negative = Landward erosion (m)",
      nsm_m = round(nsm_m, 3),
      epr_m_yr = round(epr_m_yr, 3),
      lrr_m_yr = if (!is.na(lrr_m_yr)) round(lrr_m_yr, 3) else NULL,
      lrr_se_m_yr = if (!is.na(lrr_se)) round(lrr_se, 3) else NULL,
      lrr_ci95_low_m_yr = if (!is.na(ci95_low)) round(ci95_low, 3) else NULL,
      lrr_ci95_high_m_yr = if (!is.na(ci95_high)) round(ci95_high, 3) else NULL,
      r_squared = if (!is.na(r_squared)) round(r_squared, 4) else NULL,
      p_value = if (!is.na(p_value)) round(p_value, 5) else NULL,
      sens_slope_m_step = if (!is.na(sens_slope)) round(sens_slope, 3) else NULL,
      seasonal_amplitude_m = seasonal_amp,
      seasonal_breakdown = seasonal_summary
    )
  })

  results
}
