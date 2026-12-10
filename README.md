# DeckForge

DeckForge imports PowerPoint files and **recreates** them as living HTML presentations.
You can keep the file's own template (colours, fonts, background, logo), match it to the
closest look, or use any of the **18 visual languages** of the sample talk. DeckForge also
writes **speaker notes with context**, suggests a **time for every slide**, and gives you
a **dual-screen presenter console**. Everything autosaves. It's pure Python with a plain
HTML/CSS/JS front end; no R, Shiny or Quarto is involved.

The sample talk is *All Teach All Learn — From Static Outputs to Living Instruments*
(Ana Lima · Acme Corp, 20 Nov 2026). Its handcrafted original ships in `deck/`.

## Preview

| | |
|---|---|
| ![DeckForge Home & live stage](docs/screenshots/01-home-library.jpg)<br>**Home & live stage showcase** | ![PPTX Import & Theme Recreator](docs/screenshots/02-import-recreate.jpg)<br>**PPTX Import & Theme Recreator** |
| ![Living HTML presentation](docs/screenshots/03-living-deck.jpg)<br>**Living HTML presentation (`deck/`)** | ![Present & Export Console](docs/screenshots/04-present-console.jpg)<br>**Present & Export Console** |

## Quick start

```bash
python -m pip install -e ".[test]"     # python-pptx, lxml, Pillow (+ pytest, playwright, jsonschema)
python -m deckforge serve               # opens the homepage
```

## The site: a homepage and a three-step wizard

The steps live in the top bar, like an install wizard: **Home · ① Import · ② Notes &
timing · ③ Present**. Finished steps get a tick, and steps 2 and 3 unlock once a
presentation is chosen.

| Page | What it does |
|---|---|
| **Home** (`index.html`) | A showcase. A live stage plays example slides with their transitions; below are how it works, the features, the 18 looks (click one to see the stage in it) and the examples. It opens in a random look each time (`?look=<id>` pins one). |
| **① Import** (`app/import.html`) | Drop a `.pptx`, pick one of 10 samples, or continue a recent presentation. Then choose how to recreate it (below), with a live preview of your own slides. |
| **② Notes & timing** (`app/notes.html`) | Choose the AutoNotes mode, a maximum total time and the look. A timing overview shows each section. Every slide has editable notes and editable minutes. Everything autosaves. |
| **③ Present** (`app/present.html`) | Play the deck, or present it on two screens. Take it with you as standalone HTML, the `.pptx` with your notes, Markdown notes or a JSON extraction. Also holds your presentations and the tools (the CLI as buttons). |

**Interactive tutorial:** use "Start the interactive tutorial" on the homepage, or
"? Tutorial" in the top bar. It spotlights each part of the three pages, explains it and
waits for you to actually do the step (pick a sample, pick a look, click Next). It
continues across pages, and Esc ends it.

Opened straight from disk (`file://`), everything still works with the samples: note edits
are kept in your browser. Importing files, settings, minutes and exports need
`deckforge serve`.

### Recreate with…

| Choice | Result |
|---|---|
| **Keep my template** | Your file's colour scheme, fonts, master background (dark templates stay dark), title and text colours, and the logo on the slide master, placed where it was |
| **Match my template** | The closest of the 18 looks, by background lightness and accent hues |
| **Acme template** | The corporate look of sample slides 1–3: cover for title, section and closing slides; agenda rail for agenda slides; content look for the rest |
| **Journey** | Each slide takes the next look of the sample deck, as the original talk does |
| **Any of the 18 looks** | One visual language for every slide |

## Slide transitions

When you change slides, the old one fades out underneath while the new one fades in, so
the colours morph between looks. Its elements then arrive one after another (eyebrow,
title, text, each bullet, then media sliding in). Going back reverses the direction. It's
deliberately subtle. **M** turns animations off, and the OS "reduce motion" setting is
respected.

## AutoNotes

Generated notes are short bullet points, built from the slide and its context:

- the **key message** (the lede or first point) and each **point as a full phrase**;
- **table rows with real values** ("Europe — Q2 210, Q3 248, Change +18%"), with merged
  cells aligned to their columns;
- the **figures to stress** ("Teams onboarded +23%; tickets per team down 31%");
- the **visual** to show (its alt text) and the source or caption;
- a **link back** to the previous slide, noting what they share ("same thread: results");
- a **callback** to an earlier slide on the same subject;
- a **speaking tip** for what the slide is about;
- what comes **next**.

The context comes from a **thesaurus** (`deckforge/data/thesaurus.json`): 18 concepts
such as *risk*, *results*, *growth*, *plan* and *the ask*, each with words of similar
meaning matched on word stems. "Blockers", "concerns" and "a growing backlog" are all
recognised as *risk*, so related slides are linked even when they use different words.
Lead-in phrases vary from slide to slide so the notes don't repeat themselves.

Modes: keep your notes and write the missing ones (default), write new notes for every
slide, or leave notes as they are. Notes you edit always win.

## Timing

Each slide gets a suggested time from its layout, text, bullets, table size, images and
the length of your own notes. A note starting with `[2 min]` or a minute value you edit
in step 2 wins over the suggestion. With a maximum total time, suggestions shrink to fit;
if your fixed times alone exceed it, everything scales. Section budgets are the sums,
unless you override them.

## Autosave

| Where | What is saved |
|---|---|
| Step 2 | Notes as you type; slide minutes; the notes mode, maximum time and look (with a saved/saving indicator) |
| Player, presenter console | The notes editor (**E**) autosaves while you type; Done or Esc closes it |
| Player | Your slide. Opening a deck again resumes where you were |
| Presenter console | Elapsed time and time per slide and per section, every few seconds. A reload restores them; **R** resets |
| Offline (`file://`) | Note edits are kept in your browser and reapplied on every open |

## Presenting on two screens

The presenter console shows the current and next slide, large editable notes, elapsed
and remaining time, time on this slide vs. its target, pace, and time per section. Click
**Open audience screen** (or press **A**), then share that window or move it to the
projector and press **F**. Navigation works from either window, **B** blanks the audience
screen, and a look change applies to both.

## Player shortcuts

| Key | Action |
|---|---|
| `→` `Space` `PgDn` / `←` `PgUp` | Next / previous slide |
| `Home` / `End`, digits + `Enter` | First / last slide, jump to slide N |
| `T` (double-click resets) | Countdown timer |
| `N` / `E` | Speaker notes / edit them |
| `G` / `O` | Overview grid by section |
| `P` | Presenter console (dual screen) |
| `V` / `M` | Next look / animations on–off |
| `B` / `.`, `F`, `?` | Black screen, fullscreen, help |

## Demo: 10 examples × 18 looks

`demo/index.html` compares all 18 looks on any example. `demo/<look>.html` is the full
player with the ten examples, a feature tour, and ‹ › links between looks. The examples
include:

- the current talk as a Journey;
- decks with no notes (AutoNotes writes them);
- decks capped at a maximum time;
- a deck in its own template with the Acme logo on its master.

All figures are illustrative.

## Command line

```bash
deckforge serve [--port N] [--no-browser] [--library DIR]
deckforge add talk.pptx --theme match --notes missing --max-minutes 20
deckforge list | remove ID
deckforge build talk.pptx out/ --theme journey        # standalone player + deck (--deck-only: just the deck)
deckforge parse talk.pptx -o talk.json --images imgs/
deckforge styles | examples | demo | demos | brand | schema | export [DEST] | check [HTML] | open [FILE]
```

`--theme` accepts any look id, `pptx`, `match`, `journey` or `acme-template`.
`deckforge build` goes through `deckforge.ingest.ingest()`, which validates `deck.json`
against `deckforge/schemas/deck.schema.json`. A deck folder holds:

- `deck.json`, plus `deck.js` (the same data, loadable from `file://`);
- `theme.css` with the template's colours, background, text colours and fonts;
- `images/`, including the template logo.

## Layout

```
index.html      homepage (showcase)
app/            import.html · notes.html · present.html (wizard), player.html, presenter.html,
                css/, js/ (core, wizard, home, import, notes, present, player, presenter), assets/brand/
deck/           the handcrafted sample deck, its HTML demos, brand images and films
examples/       10 example decks (source.pptx, deck.json, deck.js, theme.css, images/)
demo/           index.html + one page per look
library/        imported presentations (git-ignored; DECKFORGE_LIBRARY moves it)
deckforge/      pptx_parser, builder, styling (looks, thesaurus, AutoNotes, timing), library, server,
                ingest, schema, export, brand, authoring, examples, demo, cli, data/thesaurus.json
tests/          see below
```

## Tests

```bash
python -m pytest                        # everything (browser tests need Playwright's Chromium)
python -m pytest -m "not e2e"           # without the browser
python3 tests/check_deck_ui.py          # browser checks of every deck and page (--server, --quick, --screenshots DIR)
```

| File | Covers |
|---|---|
| `test_pptx_parser.py` | Theme colours and fonts, the template (background through the colour map and luminance modifiers, gradients, dark templates, master logo vs. backdrop, per-slide backgrounds), text, tables, images, notes, sections |
| `test_builder.py` | Layouts, timing markers, sections, template payload, `theme.css`, time overrides, authoring helpers |
| `test_styling.py` | Looks and palettes (checked against the CSS), template matching, journey and Acme template, the thesaurus, AutoNotes (context, callbacks, figures, tips, phrase variation), suggested and fitted times |
| `test_library.py` / `test_server.py` | Import options, settings, notes, times, exports, tools, Range requests, CSRF header |
| `test_pptx_ingest.py` | Synthetic template + multi-slide `.pptx` (python-pptx) through the ingestor: JSON Schema, CSS, assets, notes round trip |
| `test_examples_demo.py` | The 10 examples and the demo pages |
| `test_deck.py` | The handcrafted deck: references, brand images, films, captions |
| `test_repo_hygiene.py` | No R or Quarto files, no old names, no junk files, no unused assets, scripts or modules |
| `test_e2e.py` | Homepage, the wizard with autosave, the tutorial, player features, transitions, resume, presenter sync and timing restore, demo pages, standalone export, the UI checker |

## Assets

- **Acme brand images** (`deck/assets/brand`, `app/assets/brand`) are generated by
  `deckforge brand`.
- **QuantSkill films** (`deck/assets/video`): the launch film and the teaser, each with a
  VP9/Opus `.webm` fallback and a poster. The launch film has WebVTT captions, also
  embedded inline in the deck so they show from `file://`.

Native PowerPoint charts, SmartArt and animations aren't recreated; pictures are.
