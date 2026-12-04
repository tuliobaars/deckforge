# Live sibling Shiny app manager for zero-latency live demos during the DeckForge talk.

.live_state <- new.env(parent = emptyenv())
.live_state$procs <- list()

#' Locate the DeckForge songs directory (B.B. King & Toto)
#'
#' Resolves the `songs/` folder either in the project root (when running from
#' source / RStudio) or inside `inst/deck/songs/` if installed.
#'
#' @return Normalized path to the songs directory, or `NULL` if not found.
#' @export
atal_songs_dir <- function() {
  candidates <- c(
    file.path(getwd(), "songs"),
    file.path(dirname(dirname(deck_path())), "songs"),
    deck_path("songs"),
    "/Users/Presenter/projects/DeckForge/songs"
  )
  for (d in unique(candidates)) {
    if (nzchar(d) && dir.exists(d)) {
      return(normalizePath(d, winslash = "/", mustWork = TRUE))
    }
  }
  NULL
}

#' Registry of live sibling Shiny apps launchable from the DeckForge deck
#'
#' Clinical apps that run live R computation (`teal_neue`, `BlockR`, `tealdeck`
#' with full ARD/TLG/SAS support) plus `RockShiny + Creator` (with B.B. King &
#' Toto songs) and `DirectoR` can be started on demand or silently pre-warmed
#' in the background when `run_app()` launches.
#'
#' @param projects_root Parent folder containing sibling projects (defaults to
#'   the parent of the `DeckForge` folder or `getOption("DeckForge.projects_root")`).
#' @return A named list describing each live Shiny demo app.
#' @export
live_app_registry <- function(projects_root = getOption("DeckForge.projects_root", NULL)) {
  if (is.null(projects_root) || !dir.exists(projects_root)) {
    guess <- normalizePath(file.path(getwd(), ".."), winslash = "/", mustWork = FALSE)
    if (dir.exists(file.path(guess, "RockShiny Creator")) || dir.exists(file.path(guess, "teal_neue"))) {
      projects_root <- guess
    } else {
      projects_root <- "/Users/Presenter/projects"
    }
  }

  songs_dir <- atal_songs_dir()

  list(
    teal_neue = list(
      id    = "teal_neue",
      title = "teal_neue — Modern Clinical Instrument",
      dir   = file.path(projects_root, "teal_neue"),
      port  = 3902L,
      setup = ""
    ),
    blockr = list(
      id    = "blockr",
      title = "BlockR — Visual R & SAS Canvas",
      dir   = file.path(projects_root, "BlockR"),
      port  = 3903L,
      setup = ""
    ),
    tealdeck = list(
      id    = "tealdeck",
      title = "tealdeck — Full ARD, TLG Catalog & R/SAS Deck",
      dir   = file.path(projects_root, "tealdeck"),
      port  = 3906L,
      setup = ""
    ),
    rockshiny = list(
      id    = "rockshiny",
      title = "RockShiny + Creator (B.B. King & Toto)",
      dir   = file.path(projects_root, "RockShiny Creator"),
      port  = 3901L,
      setup = if (!is.null(songs_dir)) {
        sprintf("options(rockshiny.library_dir = %s, rockshiny.creator = TRUE)", deparse(songs_dir))
      } else {
        "options(rockshiny.creator = TRUE)"
      }
    ),
    director = list(
      id    = "director",
      title = "DirectoR — Launch Film Studio",
      dir   = file.path(projects_root, "DirectoR"),
      port  = 3904L,
      setup = ""
    )
  )
}

port_is_open <- function(port, host = "127.0.0.1") {
  con <- tryCatch(
    suppressWarnings(socketConnection(host = host, port = as.integer(port), open = "r+", blocking = TRUE, timeout = 0.25)),
    error = function(e) NULL
  )
  if (!is.null(con)) {
    try(close(con), silent = TRUE)
    return(TRUE)
  }
  FALSE
}

spawn_live_process <- function(spec) {
  rscript <- file.path(R.home("bin"), "Rscript")
  libs_expr <- sprintf(".libPaths(%s); ", paste(deparse(.libPaths()), collapse = ""))
  lib_paths <- paste(.libPaths(), collapse = .Platform$path.sep)
  child_env <- c(
    "current",
    RENV_CONFIG_AUTOLOADER_ENABLED = "FALSE",
    R_LIBS = lib_paths,
    R_LIBS_USER = lib_paths
  )
  expr <- paste0(
    libs_expr,
    "options(shiny.autoload.r = FALSE); ",
    if (nzchar(spec$setup)) paste0(spec$setup, "; ") else "",
    sprintf("shiny::runApp('.', port = %dL, host = '127.0.0.1', launch.browser = FALSE)", spec$port)
  )
  log_file <- file.path(tempdir(), paste0("DeckForge-live-", spec$id, ".log"))
  proc <- processx::process$new(
    command = rscript,
    args    = c("--no-init-file", "-e", expr),
    wd      = spec$dir,
    env     = child_env,
    stdout  = log_file,
    stderr  = "2>&1",
    cleanup = TRUE,
    cleanup_tree = TRUE
  )
  list(proc = proc, log_file = log_file)
}

#' Start a sibling Shiny app in the background for live Theatre playback
#'
#' Launches one of the registered sibling apps (`"teal_neue"`, `"blockr"`,
#' `"tealdeck"`, `"rockshiny"`, `"director"`) on a dedicated localhost port via
#' `processx`. Reuses an already running instance in 0 ms.
#'
#' @param id App identifier from [live_app_registry()].
#' @param wait_sec Maximum seconds to wait for the app port to accept connections.
#'   Pass `0` to start asynchronously without blocking.
#'
#' @return A list with `ok`, `id`, `title`, `url`, `port`, and optional `error`.
#' @export
start_live_app <- function(id, wait_sec = 30) {
  reg <- live_app_registry()
  spec <- reg[[id]]
  if (is.null(spec)) {
    return(list(ok = FALSE, id = id, error = paste("Unknown live app:", id)))
  }
  if (!dir.exists(spec$dir)) {
    return(list(ok = FALSE, id = id, title = spec$title,
                error = paste("Project directory not found:", spec$dir)))
  }

  url <- sprintf("http://127.0.0.1:%d/", spec$port)

  existing <- .live_state$procs[[id]]
  if (!is.null(existing) && existing$proc$is_alive() && port_is_open(spec$port)) {
    return(list(ok = TRUE, id = id, title = spec$title, url = url, port = spec$port, reused = TRUE))
  }
  if (port_is_open(spec$port)) {
    return(list(ok = TRUE, id = id, title = spec$title, url = url, port = spec$port, reused = TRUE))
  }

  if (!requireNamespace("processx", quietly = TRUE)) {
    return(list(ok = FALSE, id = id, title = spec$title,
                error = "Package 'processx' is required to launch live sibling Shiny apps."))
  }

  if (is.null(existing) || !existing$proc$is_alive()) {
    existing <- spawn_live_process(spec)
    .live_state$procs[[id]] <- existing
  }

  if (wait_sec <= 0) {
    return(list(ok = TRUE, id = id, title = spec$title, url = url, port = spec$port, starting = TRUE))
  }

  deadline <- Sys.time() + wait_sec
  while (Sys.time() < deadline) {
    if (!existing$proc$is_alive()) {
      tail_log <- if (file.exists(existing$log_file)) paste(utils::tail(readLines(existing$log_file, warn = FALSE), 15), collapse = "\n") else ""
      return(list(ok = FALSE, id = id, title = spec$title,
                  error = paste("App exited during startup:\n", tail_log)))
    }
    if (port_is_open(spec$port)) {
      return(list(ok = TRUE, id = id, title = spec$title, url = url, port = spec$port, reused = FALSE))
    }
    Sys.sleep(0.25)
  }

  list(ok = FALSE, id = id, title = spec$title,
       error = sprintf("Timed out waiting for %s on port %d. Check %s", spec$title, spec$port, existing$log_file))
}

#' Pre-warm sibling Shiny apps asynchronously in the background
#'
#' Starts background Shiny servers without blocking `run_app()`, so live demos
#' open in 0 milliseconds when you reach their slides.
#'
#' @param ids Character vector of app IDs (default: clinical apps + RockShiny).
#' @param async Logical; if `TRUE` (default), spawns without blocking.
#' @return Invisibly returns a named list of startup results.
#' @export
prewarm_live_apps <- function(ids = c("teal_neue", "blockr", "tealdeck", "rockshiny"), async = TRUE) {
  wait <- if (isTRUE(async)) 0 else 30
  res <- lapply(ids, function(id) tryCatch(start_live_app(id, wait_sec = wait), error = function(e) NULL))
  names(res) <- ids
  invisible(res)
}

#' Stop all background sibling Shiny apps launched by DeckForge
#'
#' @return Invisibly returns `TRUE`.
#' @export
stop_live_apps <- function() {
  for (id in names(.live_state$procs)) {
    entry <- .live_state$procs[[id]]
    p <- if (is.list(entry)) entry$proc else entry
    if (!is.null(p) && p$is_alive()) {
      try(p$kill_tree(), silent = TRUE)
    }
  }
  .live_state$procs <- list()
  invisible(TRUE)
}
