# Launch the DeckForge presentation from RStudio ("Run App") or shiny::runApp().
# With the package installed you can also simply run DeckForge::run_app().

if (requireNamespace("pkgload", quietly = TRUE) && file.exists("DESCRIPTION")) {
  pkgload::load_all(".", export_all = FALSE, helpers = FALSE, attach_testthat = FALSE, quiet = TRUE)
} else {
  library(DeckForge)
}

DeckForge::atal_app()
