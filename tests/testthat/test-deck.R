test_that("deck_path locates the bundled deck, native Mandarin audio, and core files", {
  expect_true(dir.exists(deck_path()))
  expect_true(file.exists(deck_path("index.html")))
  expect_true(file.exists(deck_path("css", "deck.css")))
  expect_true(file.exists(deck_path("js", "deck.js")))
  expect_true(file.exists(deck_path("DeckForge.qmd")))
  for (f in c("ma1.mp3", "ma2.mp3", "ma3.mp3", "ma4.mp3", "ma_all.mp3")) {
    p <- deck_path("assets", "audio", f)
    expect_true(file.exists(p))
    expect_gt(file.info(p)$size, 3000)
  }
})

test_that("Taiga styleguides have zero broken external images and modern soft-wrap styling", {
  for (fn in c("taiga-lumen.html", "taiga-neue.html")) {
    txt <- paste(readLines(deck_path("demos", fn), warn = FALSE), collapse = "\n")
    expect_true(grepl("DeckForge-guide-polish", txt, fixed = TRUE))
    expect_true(grepl("pre-wrap", txt, fixed = TRUE))
    m <- gregexpr('<img[^>]+src="([^"]+)"', txt, perl = TRUE)
    hits <- regmatches(txt, m)[[1]]
    srcs <- sub('^.*src="([^"]+)"$', "\\1", hits, perl = TRUE)
    expect_gt(length(srcs), 0L)
    expect_true(all(grepl("^data:", srcs)))
  }
})

test_that("deck_demos reports all 16 standalone HTML demos and 5 live Shiny apps", {
  tbl <- deck_demos()
  expect_s3_class(tbl, "data.frame")
  expect_equal(sum(tbl$kind == "standalone_html"), 16L)
  expect_equal(sum(tbl$kind == "live_shiny"), 5L)
  html_rows <- tbl[tbl$kind == "standalone_html", ]
  expect_true(all(file.exists(html_rows$path)))
  expect_true(all(html_rows$size_mb > 0))
  expect_true("rockshiny-bbking-karaoke.html" %in% html_rows$name)
  expect_true("rockshiny-toto-karaoke.html" %in% html_rows$name)
  expect_true("tealdeck.html" %in% html_rows$name)
  expect_true("tealdeck" %in% tbl$name[tbl$kind == "live_shiny"])
  expect_false("fortunecougar" %in% tbl$name)
})

test_that("songs folder contains verified .psarc files for B.B. King and Toto Hold The Line", {
  sdir <- atal_songs_dir()
  expect_true(!is.null(sdir) && dir.exists(sdir))
  files <- list.files(sdir)
  expect_true(any(grepl("Key to the Highway.*\\.psarc$", files)))
  expect_true(any(grepl("Lucille.*\\.psarc$", files)))
  expect_true("Toto_Hold-The-Line_m.psarc" %in% files)
})

test_that("every asset, audio, bridge video, screenshot, and demo referenced in index.html exists", {
  html <- paste(readLines(deck_path("index.html"), warn = FALSE), collapse = "\n")
  expect_true(file.exists(deck_path("assets", "video", "quantskill-launch.mp4")))
  expect_false(grepl('data-live-app="fortunecougar"', html, fixed = TRUE))

  m <- gregexpr('(src|href|data-demo|data-fallback-demo|data-shot-tab)="([^"]+)"', html, perl = TRUE)
  hits <- regmatches(html, m)[[1]]
  refs <- sub('^(src|href|data-demo|data-fallback-demo|data-shot-tab)="([^"]+)"$', "\\2", hits, perl = TRUE)
  refs <- refs[!grepl("^(https?:|#|mailto:|about:)", refs)]

  expect_gt(length(refs), 60L)
  missing <- refs[!file.exists(file.path(deck_path(), refs))]
  expect_identical(missing, character(0))
})

test_that("atal_app returns a valid shiny.appobj", {
  app <- atal_app(auto_prewarm = FALSE)
  expect_s3_class(app, "shiny.appobj")
})
