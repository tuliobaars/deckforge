#' Locate files inside the bundled DeckForge presentation deck
#'
#' Resolves paths inside `inst/deck/` whether the package is loaded from source
#' with `pkgload::load_all()` or installed via `devtools::install()`.
#'
#' @param ... Optional relative path components inside `inst/deck/`.
#'
#' @return A normalized file path to the deck directory or requested file.
#' @export
#'
#' @examples
#' deck_path()
#' deck_path("index.html")
deck_path <- function(...) {
  root <- system.file("deck", package = "DeckForge")
  if (!nzchar(root) && dir.exists(file.path("inst", "deck"))) {
    root <- normalizePath(file.path("inst", "deck"), winslash = "/", mustWork = TRUE)
  }
  if (!nzchar(root) || !dir.exists(root)) {
    stop("Could not locate the bundled 'inst/deck' directory.", call. = FALSE)
  }
  parts <- list(...)
  if (length(parts) == 0L) {
    return(root)
  }
  do.call(file.path, c(list(root), parts))
}

#' Build the DeckForge presentation Shiny application object
#'
#' Registers the local static resource paths (`css`, `js`, `assets`, `demos`)
#' from `inst/deck/` and wires the Shiny server to launch live sibling Shiny
#' apps (`teal_neue`, `BlockR`, `tealdeck`, `RockShiny + Creator`, `DirectoR`)
#' right inside the presentation's Live Demo Theatre.
#'
#' @param auto_prewarm Logical; when `TRUE` (default), silently starts
#'   `teal_neue`, `blockr`, `tealdeck`, and `rockshiny` in the background as
#'   soon as the presentation opens so they launch in 0 ms when clicked.
#'
#' @return A `shiny.appobj` object.
#' @export
#'
#' @examples
#' if (interactive()) {
#'   atal_app()
#' }
atal_app <- function(auto_prewarm = getOption("DeckForge.auto_prewarm", TRUE)) {
  deck_dir <- deck_path()
  shiny::addResourcePath("css",    file.path(deck_dir, "css"))
  shiny::addResourcePath("js",     file.path(deck_dir, "js"))
  shiny::addResourcePath("assets", file.path(deck_dir, "assets"))
  shiny::addResourcePath("demos",  file.path(deck_dir, "demos"))

  raw_html <- paste(readLines(file.path(deck_dir, "index.html"), warn = FALSE), collapse = "\n")
  shiny_html <- sub("</head>", "{{ headContent() }}\n</head>", raw_html, fixed = TRUE)

  # shiny::htmlTemplate() (NOT htmltools::htmlTemplate) ensures shiny.js + jQuery
  # are attached so Shiny.setInputValue() and custom message handlers work!
  ui <- shiny::htmlTemplate(text_ = shiny_html)

  server <- function(input, output, session) {
    if (isTRUE(auto_prewarm)) {
      prewarm_live_apps(c("teal_neue", "blockr", "tealdeck", "rockshiny"), async = TRUE)
    }

    shiny::observeEvent(input$launch_live_app, {
      req_data <- input$launch_live_app
      app_id <- if (is.list(req_data)) req_data$id else as.character(req_data)[1]
      res <- start_live_app(app_id, wait_sec = 30)
      session$sendCustomMessage("atal_live_app_result", res)
    })

    shiny::onStop(function() {
      stop_live_apps()
    })
  }

  shiny::shinyApp(ui = ui, server = server)
}

#' Launch the DeckForge interactive presentation via Shiny
#'
#' Starts a local Shiny server hosting the 18-slide DeckForge deck, all bundled
#' standalone HTML demos, and pre-warmed live sibling Shiny apps (`teal_neue`,
#' `BlockR`, `tealdeck`, `RockShiny + Creator` with B.B. King & Toto, and
#' `DirectoR`).
#'
#' @param launch.browser Logical; open the deck in the default web browser
#'   (defaults to `interactive()`).
#' @param port Optional TCP port number. `NULL` lets Shiny pick a free port.
#' @param host Host interface to bind (default `"127.0.0.1"`).
#' @param auto_prewarm Logical; silently pre-warm `teal_neue`, `blockr`,
#'   `tealdeck`, and `rockshiny` in the background (default `TRUE`).
#' @param ... Additional arguments forwarded to [shiny::runApp()].
#'
#' @return Invisibly returns the result of [shiny::runApp()].
#' @export
#'
#' @examples
#' if (interactive()) {
#'   run_app()
#' }
run_app <- function(launch.browser = interactive(),
                    port = NULL,
                    host = "127.0.0.1",
                    auto_prewarm = TRUE,
                    ...) {
  app <- atal_app(auto_prewarm = auto_prewarm)
  shiny::runApp(
    app,
    launch.browser = launch.browser,
    port = port,
    host = host,
    ...
  )
}

#' @rdname run_app
#' @export
run_deck <- run_app

#' Open the standalone HTML deck directly in the system browser
#'
#' Opens `inst/deck/index.html` (or any bundled file such as `"DeckForge.html"` or
#' `"demos/lumen-story.html"`) directly via [utils::browseURL()] with no R server.
#'
#' @param file Relative file path inside `inst/deck/` (default `"index.html"`).
#'
#' @return Invisibly returns the normalized file path that was opened.
#' @export
#'
#' @examples
#' if (interactive()) {
#'   open_deck()
#' }
open_deck <- function(file = "index.html") {
  target <- deck_path(file)
  if (!file.exists(target)) {
    stop("Bundled deck file not found: ", target, call. = FALSE)
  }
  utils::browseURL(target)
  invisible(target)
}

#' List all locally bundled standalone HTML demos and live Shiny apps
#'
#' Returns a summary table of every standalone HTML app bundled in
#' `inst/deck/demos/` plus the live sibling Shiny apps registered for on-demand
#' launch.
#'
#' @return A `data.frame` with columns `name`, `kind`, `size_mb`, and `path`.
#' @export
#'
#' @examples
#' deck_demos()
deck_demos <- function() {
  html_files <- sort(list.files(deck_path("demos"), pattern = "\\.html$", full.names = TRUE))
  reg <- live_app_registry()

  html_df <- data.frame(
    name    = basename(html_files),
    kind    = rep("standalone_html", length(html_files)),
    size_mb = round(file.info(html_files)$size / (1024^2), 2),
    path    = html_files,
    stringsAsFactors = FALSE
  )

  live_df <- data.frame(
    name    = vapply(reg, `[[`, character(1), "id"),
    kind    = rep("live_shiny", length(reg)),
    size_mb = rep(NA_real_, length(reg)),
    path    = vapply(reg, `[[`, character(1), "dir"),
    stringsAsFactors = FALSE,
    row.names = NULL
  )

  rbind(html_df, live_df)
}

#' Export a standalone, self-contained copy of the presentation folder
#'
#' Copies `inst/deck/` (`index.html`, `css/`, `js/`, `assets/`, `demos/`, and
#' Quarto files) to `dest` so the full presentation can be shared on a USB
#' drive, intranet, or static host without R.
#'
#' @param dest Target directory path (default `"DeckForge-standalone"`).
#' @param overwrite Logical; overwrite existing files in `dest` if it exists.
#'
#' @return Invisibly returns the normalized path to `dest`.
#' @export
#'
#' @examples
#' \dontrun{
#' export_deck("~/Desktop/DeckForge-2026")
#' }
export_deck <- function(dest = "DeckForge-standalone", overwrite = FALSE) {
  if (dir.exists(dest) && !isTRUE(overwrite)) {
    stop("Destination already exists (set overwrite = TRUE to replace): ", dest, call. = FALSE)
  }
  dir.create(dest, recursive = TRUE, showWarnings = FALSE)
  items <- list.files(deck_path(), full.names = TRUE, all.files = FALSE)
  ok <- file.copy(items, dest, recursive = TRUE, overwrite = TRUE)
  if (!all(ok)) {
    stop("Some deck files could not be copied to: ", dest, call. = FALSE)
  }
  invisible(normalizePath(dest, winslash = "/", mustWork = TRUE))
}

#' Render the Quarto presentation wrapper
#'
#' Renders `inst/deck/DeckForge.qmd` using Quarto (auto-detecting `quarto` on `PATH`
#' or bundled inside RStudio on macOS).
#'
#' @param output_dir Optional directory to copy the rendered `DeckForge.html` into.
#'   When `NULL` (default), renders in place inside `inst/deck/`.
#'
#' @return Invisibly returns the path to the rendered `DeckForge.html`.
#' @export
#'
#' @examples
#' \dontrun{
#' render_quarto()
#' }
render_quarto <- function(output_dir = NULL) {
  qbin <- Sys.which("quarto")
  if (!nzchar(qbin)) {
    mac_q <- "/Applications/RStudio.app/Contents/Resources/app/quarto/bin/quarto"
    if (file.exists(mac_q)) qbin <- mac_q
  }
  if (!nzchar(qbin)) {
    stop("Quarto CLI was not found on PATH or inside RStudio.app.", call. = FALSE)
  }

  qmd <- deck_path("DeckForge.qmd")
  status <- system2(qbin, args = c("render", shQuote(qmd)))
  if (!identical(status, 0L)) {
    stop("Quarto render failed with exit status ", status, call. = FALSE)
  }

  out_html <- deck_path("DeckForge.html")
  if (!is.null(output_dir)) {
    dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
    dst <- file.path(output_dir, "DeckForge.html")
    file.copy(out_html, dst, overwrite = TRUE)
    return(invisible(normalizePath(dst, winslash = "/", mustWork = TRUE)))
  }
  invisible(out_html)
}
