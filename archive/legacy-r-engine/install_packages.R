# ShoreShift R Scientific Engine - controlled local package installer
# Run from r-engine (or set the working directory to this folder):
#   source("install_packages.R")
# Required packages and their runtime dependencies are installed into the
# project-local library ./library/<R major.minor>; Suggested packages are
# excluded to avoid an unnecessary, non-reproducible dependency expansion.

required_packages <- c(
  "plumber",
  "jsonlite",
  "terra",
  "sf",
  "dplyr",
  "ggplot2",
  "exactextractr",
  "trend",
  "lwgeom",
  "geojsonsf"
)

project_lib <- file.path(
  getwd(), "library",
  paste(R.version$major, strsplit(R.version$minor, "\\.")[[1]][1], sep = ".")
)
dir.create(project_lib, recursive = TRUE, showWarnings = FALSE)
.libPaths(c(project_lib, .libPaths()))

install_warnings <- character()
install_error <- NULL
install_if_missing <- function(pkgs) {
  installed <- rownames(installed.packages(lib.loc = project_lib))
  missing <- pkgs[!pkgs %in% installed]
  if (length(missing) > 0) {
    message("Installing missing ShoreShift R dependencies: ", paste(missing, collapse = ", "))
    tryCatch(
      withCallingHandlers(
        install.packages(
          missing,
          lib = project_lib,
          repos = "https://cloud.r-project.org",
          dependencies = c("Depends", "Imports", "LinkingTo")
        ),
        warning = function(w) {
          install_warnings <<- c(install_warnings, conditionMessage(w))
          invokeRestart("muffleWarning")
        }
      ),
      error = function(e) install_error <<- conditionMessage(e)
    )
  } else {
    message("All required ShoreShift R packages are already installed.")
  }
}

install_if_missing(required_packages)

# Print installed package versions for reproducibility provenance
pkg_versions <- sapply(required_packages, function(p) {
  if (requireNamespace(p, quietly = TRUE)) {
    as.character(packageVersion(p))
  } else {
    "NOT INSTALLED"
  }
})
print(pkg_versions)

pkg_status <- data.frame(
  package = required_packages,
  version = unname(pkg_versions),
  status = ifelse(unname(pkg_versions) == "NOT INSTALLED", "FAILED_OR_MISSING", "INSTALLED"),
  stringsAsFactors = FALSE
)
write.csv(pkg_status, file.path(getwd(), "package_installation_results.csv"), row.names = FALSE)
if (!is.null(install_error)) message("Installation error: ", install_error)
if (length(install_warnings)) {
  message("Installation warnings:")
  message(paste(unique(install_warnings), collapse = "\n"))
}
message("Project-local R library: ", normalizePath(project_lib, winslash = "/", mustWork = FALSE))
message("Package status CSV: ", normalizePath(file.path(getwd(), "package_installation_results.csv"), winslash = "/", mustWork = FALSE))
