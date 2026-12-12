# Read-only screening overlay of configured study extents against Natural Earth
# 1:10m coastlines. Run from r-engine with the project-local R library enabled.
suppressPackageStartupMessages({
  library(sf)
  library(ggplot2)
})

sf::sf_use_s2(TRUE)
project_root <- normalizePath("..", winslash = "/", mustWork = TRUE)
coast_zip <- file.path(project_root, "data/gis/ne_10m_coastline.zip")
if (!file.exists(coast_zip)) stop("Missing Natural Earth coastline ZIP: ", coast_zip)

sites <- data.frame(
  site = c("S1", "S2", "S3", "S4"),
  west = c(80.25, 79.75, 77.85, 78.15),
  south = c(13.05, 10.75, 8.25, 8.75),
  east = c(80.45, 80.00, 78.20, 78.85),
  north = c(13.35, 11.40, 8.55, 9.30),
  label = c(
    "Chennai-Ennore-Kattupalli",
    "Cauvery delta / Pazhayar-Poompuhar-Nagapattinam",
    "Uvari-Tiruchendur",
    "Gulf of Mannar / Thoothukudi-Keelakarai"
  ),
  stringsAsFactors = FALSE
)

coast <- sf::st_read(paste0("/vsizip/", coast_zip), quiet = TRUE)
if (is.na(sf::st_crs(coast))) stop("Coastline source has no CRS metadata")
coast <- sf::st_transform(coast, 4326)
river_zip <- file.path(project_root, "data/gis/ne_10m_rivers_lake_centerlines_scale_rank.zip")
reef_zip <- file.path(project_root, "data/gis/ne_10m_reefs.zip")
rivers <- sf::st_transform(sf::st_read(paste0("/vsizip/", river_zip), quiet = TRUE), 4326)
reefs <- sf::st_transform(sf::st_read(paste0("/vsizip/", reef_zip), quiet = TRUE), 4326)

boxes <- lapply(seq_len(nrow(sites)), function(i) {
  sf::st_as_sfc(sf::st_bbox(c(
    xmin = sites$west[i], ymin = sites$south[i],
    xmax = sites$east[i], ymax = sites$north[i]
  ), crs = sf::st_crs(4326))) |>
    sf::st_sf(site = sites$site[i], geometry = _)
})
boxes <- do.call(rbind, boxes)

rows <- lapply(seq_len(nrow(sites)), function(i) {
  b <- boxes[i, ]
  candidate <- sf::st_filter(coast, b, .predicate = sf::st_intersects)
  clipped <- suppressWarnings(sf::st_intersection(sf::st_geometry(candidate), sf::st_geometry(b)))
  len_km <- if (length(clipped)) sum(as.numeric(sf::st_length(clipped))) / 1000 else 0
  rivers_here <- sf::st_filter(rivers, b, .predicate = sf::st_intersects)
  reefs_here <- sf::st_filter(reefs, b, .predicate = sf::st_intersects)
  data.frame(
    site = sites$site[i], label = sites$label[i],
    west = sites$west[i], south = sites$south[i],
    east = sites$east[i], north = sites$north[i],
    coastline_intersects = length(clipped) > 0,
    source_coastline_features_intersecting = nrow(candidate),
    clipped_coastline_components = length(clipped),
    generalized_coastline_length_km = round(len_km, 2),
    generalized_river_features_intersecting = nrow(rivers_here),
    named_rivers = paste(unique(stats::na.omit(rivers_here$name)), collapse = "; "),
    generalized_reef_features_intersecting = nrow(reefs_here),
    stringsAsFactors = FALSE
  )
})
metrics <- do.call(rbind, rows)

out_csv <- file.path(project_root, "data/gis/site_bbox_overlay_metrics.csv")
write.csv(metrics, out_csv, row.names = FALSE)
plot_path <- file.path(project_root, "data/gis/site_bbox_coastline_overlay.png")
g <- ggplot() +
  geom_sf(data = coast, color = "#155e75", linewidth = 0.25) +
  geom_sf(data = boxes, fill = "#f59e0b", alpha = 0.15, color = "#b45309", linewidth = 0.5) +
  geom_sf_text(data = sf::st_centroid(boxes), aes(label = site), size = 3.5, fontface = "bold") +
  coord_sf(xlim = c(77.7, 80.6), ylim = c(8.1, 13.5), expand = FALSE) +
  labs(
    title = "Configured candidate boxes against Natural Earth coastline",
    subtitle = "1:10m generalized screening layer; boxes are not approved AOIs",
    x = "Longitude", y = "Latitude",
    caption = "Natural Earth coastline (10m); intersection verifies only that a generalized coastline crosses the rectangle."
  ) +
  theme_minimal(base_size = 10) +
  theme(panel.grid.minor = element_blank())
ggsave(plot_path, g, width = 12, height = 8, dpi = 180, bg = "white")
print(metrics)
cat("CSV:", out_csv, "\nPNG:", plot_path, "\n")
