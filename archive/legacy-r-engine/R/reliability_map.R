# ShoreShift Reliability Map GeoJSON & ggplot2 Synthesis

suppressPackageStartupMessages({
  library(sf)
  library(ggplot2)
})

build_reliability_geojson <- function(transects_list) {
  features <- lapply(transects_list, function(t) {
    coords <- t$coordinates # list of 2 [lon, lat] pairs
    list(
      type = "Feature",
      properties = list(
        transect_id = t$transect_id,
        study_area = t$study_area,
        classification = t$classification,
        nsm_m = t$nsm_m,
        epr_m_yr = t$epr_m_yr,
        lrr_m_yr = t$lrr_m_yr,
        combined_uncertainty_m = t$combined_uncertainty_m
      ),
      geometry = list(
        type = "LineString",
        coordinates = coords
      )
    )
  })

  list(
    type = "FeatureCollection",
    features = features
  )
}

render_summary_plot <- function(transects_df, out_png_path) {
  p <- ggplot2::ggplot(transects_df, ggplot2::aes(x = transect_id, y = nsm_m, fill = classification)) +
    ggplot2::geom_col(width = 0.7) +
    ggplot2::geom_errorbar(
      ggplot2::aes(ymin = nsm_m - 1.96 * combined_uncertainty_m, ymax = nsm_m + 1.96 * combined_uncertainty_m),
      width = 0.25,
      color = "#0f172a"
    ) +
    ggplot2::scale_fill_manual(values = c(
      "Detectable erosion" = "#dc2626",
      "Detectable accretion" = "#0d9488",
      "Uncertain change" = "#d97706",
      "Insufficient data" = "#64748b"
    )) +
    ggplot2::labs(
      title = "ShoreShift Net Shoreline Movement with 95% Combined Uncertainty",
      x = "Cross-Shore Transect ID",
      y = "Net Shoreline Movement (m)",
      fill = "Reliability Class"
    ) +
    ggplot2::theme_minimal(base_size = 11) +
    ggplot2::theme(axis.text.x = ggplot2::element_text(angle = 45, hjust = 1))

  ggplot2::ggsave(out_png_path, plot = p, width = 10, height = 5, dpi = 150)
  out_png_path
}
