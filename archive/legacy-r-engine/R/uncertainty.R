# ShoreShift Positional Uncertainty Analysis Module
# Never assumes missing measurements are zero. Reports incomplete status explicitly.

compute_positional_uncertainty <- function(
  delta_h_m = NA_real_,
  beach_slope_deg = NA_real_,
  slope_uncertainty_deg = NA_real_,
  u_registration_m = NA_real_,
  u_extraction_m = NA_real_,
  correlation_matrix = NULL,
  monte_carlo_n = 5000
) {
  missing_components <- character(0)
  if (is.null(delta_h_m) || is.na(delta_h_m)) missing_components <- c(missing_components, "tide_level_difference_m")
  if (is.null(beach_slope_deg) || is.na(beach_slope_deg) || beach_slope_deg <= 0 || beach_slope_deg >= 89) {
    missing_components <- c(missing_components, "beach_slope_deg")
  }
  if (is.null(slope_uncertainty_deg) || is.na(slope_uncertainty_deg)) missing_components <- c(missing_components, "slope_uncertainty_deg")
  if (is.null(u_registration_m) || is.na(u_registration_m)) missing_components <- c(missing_components, "registration_uncertainty_m")
  if (is.null(u_extraction_m) || is.na(u_extraction_m)) missing_components <- c(missing_components, "extraction_uncertainty_m")

  # Compute available individual terms without substituting zero for missing ones
  beta_rad <- if (!is.na(beach_slope_deg) && beach_slope_deg > 0) beach_slope_deg * pi / 180 else NA_real_
  sigma_beta_rad <- if (!is.na(slope_uncertainty_deg)) slope_uncertainty_deg * pi / 180 else NA_real_

  u_tide <- if (!is.na(delta_h_m) && !is.na(beta_rad)) {
    abs(delta_h_m) / tan(beta_rad)
  } else {
    NA_real_
  }

  # First-order Taylor propagation of slope uncertainty through U_tide = delta_h / tan(beta):
  # d(U_tide)/d(beta) = -delta_h / sin^2(beta)
  u_slope <- if (!is.na(delta_h_m) && !is.na(beta_rad) && !is.na(sigma_beta_rad)) {
    abs(delta_h_m) / (sin(beta_rad)^2) * sigma_beta_rad
  } else {
    NA_real_
  }

  complete <- length(missing_components) == 0

  if (!complete) {
    return(list(
      status = "incomplete",
      missing_components = missing_components,
      warning = sprintf(
        "Incomplete uncertainty estimation. Missing required inputs: %s. Missing components are NOT replaced with zero.",
        paste(missing_components, collapse = ", ")
      ),
      components_m = list(
        u_tide = if (!is.na(u_tide)) round(u_tide, 3) else NULL,
        u_slope = if (!is.na(u_slope)) round(u_slope, 3) else NULL,
        u_registration = if (!is.na(u_registration_m)) round(u_registration_m, 3) else NULL,
        u_extraction = if (!is.na(u_extraction_m)) round(u_extraction_m, 3) else NULL
      ),
      u_total_independent_m = NULL,
      independence_assumption = "Incomplete inputs; total uncertainty cannot be validly synthesized."
    ))
  }

  # Independent quadratic combination: U_total = sqrt(U_tide^2 + U_slope^2 + U_reg^2 + U_ext^2)
  u_vec <- c(u_tide, u_slope, u_registration_m, u_extraction_m)
  u_total_ind <- sqrt(sum(u_vec^2))

  # Covariance-aware propagation if 4x4 correlation matrix is supplied
  u_total_cov <- NA_real_
  if (!is.null(correlation_matrix)) {
    R_mat <- matrix(as.numeric(unlist(correlation_matrix)), nrow = 4, ncol = 4)
    if (all(dim(R_mat) == c(4, 4))) {
      Sigma <- diag(u_vec) %*% R_mat %*% diag(u_vec)
      u_total_cov <- sqrt(sum(Sigma))
    }
  }

  # Monte Carlo simulation (nonlinear propagation of beta and dh)
  set.seed(42)
  dh_draws <- stats::rnorm(monte_carlo_n, mean = delta_h_m, sd = abs(delta_h_m) * 0.15 + 1e-6)
  beta_draws <- pmax(0.2 * pi / 180, stats::rnorm(monte_carlo_n, mean = beta_rad, sd = sigma_beta_rad))
  reg_draws <- stats::rnorm(monte_carlo_n, mean = 0, sd = u_registration_m)
  ext_draws <- stats::rnorm(monte_carlo_n, mean = 0, sd = u_extraction_m)
  total_draws <- (dh_draws / tan(beta_draws)) + reg_draws + ext_draws
  mc_sd <- stats::sd(total_draws)
  mc_ci95 <- as.numeric(stats::quantile(total_draws, probs = c(0.025, 0.975)))

  contributions_pct <- round((u_vec^2 / sum(u_vec^2)) * 100, 2)
  names(contributions_pct) <- c("u_tide", "u_slope", "u_registration", "u_extraction")

  list(
    status = "complete",
    missing_components = list(),
    components_m = list(
      u_tide = round(u_tide, 3),
      u_slope = round(u_slope, 3),
      u_registration = round(u_registration_m, 3),
      u_extraction = round(u_extraction_m, 3)
    ),
    variance_contributions_pct = as.list(contributions_pct),
    u_total_independent_m = round(u_total_ind, 3),
    u_total_covariance_m = if (!is.na(u_total_cov)) round(u_total_cov, 3) else NULL,
    monte_carlo = list(
      iterations = monte_carlo_n,
      sd_m = round(mc_sd, 3),
      ci95_lower_m = round(mc_ci95[1], 3),
      ci95_upper_m = round(mc_ci95[2], 3)
    ),
    independence_assumption = "U_total_independent assumes zero covariance among tidal stage, beach slope error, image co-registration, and shoreline extraction errors. Use covariance or Monte Carlo estimates when slope and tidal run-up correlate."
  )
}
