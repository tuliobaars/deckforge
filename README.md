# DeckForge

DeckForge imports PowerPoint files and **recreates** them as HTML presentations.
Every slide is rebuilt in one of the **18 visual languages** of the sample talk, or kept
in the file's own template. DeckForge also writes missing **speaker notes**, **suggests
a time for each slide** (optionally capped at a maximum), and adds a
**dual-screen presenter console**. It's pure Python with a plain HTML/CSS/JS front end;
no R, Shiny or Quarto is involved.

The sample talk is *All Teach All Learn — From Static Outputs to Living Instruments*
(Ana Lima · Acme Corp, 20 Nov 2026). Its handcrafted version ships in `deck/`, and every
one of its 18 slides has its own visual language.

## Quick start

```bash
python -m pip install -e ".[test]"     # python-pptx, lxml, Pillow (+ pytest, playwright)
python -m deckforge serve               # opens the homepage (root index.html)
```

## The homepage: import & present

The repository's root `index.html` is the primary entry point.

**Import a presentation** in four steps:

1. **Choose a `.pptx`**, or drop it onto the page.
2. **Recreate the slides with:**
   - **Keep original template**: the colours and fonts extracted from your file;
   - **Acme template**: the corporate look of sample slides 1–3 (cover for title, section
     and closing slides; agenda rail for agenda slides; content look for the rest);
   - **Journey**: every slide takes the next look of the sample deck, from the Acme cover
     to the Q&A playground, just as the original talk morphs;
   - **any of the 18 looks**, shown with a live preview.
3. **Speaker notes:** keep yours and write the missing ones, write new notes for every
   slide, or leave notes as they are. Generated notes are short bullet points built from
   the slide **and its context**: the key message, each point as a full phrase, real table
   values ("Europe: Q2 210, Q3 248"), the visual to show, a link back to the previous
   slide, and what comes next.
4. **Timing:** each slide gets a suggested time based on its layout, amount of text,
   bullets, table size, images and the length of any notes you wrote. A note starting
   with `[2 min]` overrides the suggestion. Set a **maximum total time** and the
   suggestions are scaled down to fit; if your own markers already exceed it, every slide
   is scaled.

The rest of the homepage:

- **Your presentations**, most recently opened first. Each card offers ▶ Open,
  🖥 Present, ⚙ Recreate (change look, notes, maximum time, per-section budgets),
  ⬇ Standalone (player + deck that works offline), ⬇ JSON (the extraction), ⬇ .pptx, and 🗑.
- **Examples**: ten decks built from real `.pptx` files.
- **Tools**: the CLI as buttons. Each button shows its equivalent command:

  | Button | Command |
  |---|---|
  | Regenerate the examples | `deckforge examples` |
  | Regenerate the demo pages | `deckforge demo` |
  | Check the original deck | `deckforge check` |
  | Original deck's HTML demos | `deckforge demos` |
  | Export the original deck | `deckforge export` |
  | Looks & recreate modes | `deckforge styles` |
  | Extract a .pptx as JSON | `deckforge parse` |
  | Acme brand images | `deckforge brand` |
  | ⬇ Standalone (on each card) | `deckforge build` |

Opened straight from disk (`file://`), the homepage still lists examples and earlier
presentations, but it's read-only: importing and tools need `deckforge serve`.
The homepage opens in a **random look from the sample deck** each time
(`index.html?look=<id>` pins one).

## Editing speaker notes

Notes are easy to change wherever you see them:

- **Player:** press **E** (or ✎ Edit in the notes drawer), type, then **Ctrl/Cmd+S**.
  Moving to another slide saves an open edit.
- **Presenter console:** the same ✎ Edit / **E** in the notes panel.
- **Notes editor** (✎ Notes on any card, or "All notes"): every slide with its thumbnail
  and an editable box. Edits autosave (or press Save all, Ctrl/Cmd+S). Per slide you have
  ✨ Suggest (fresh notes from the slide and its neighbours) and ↺ Revert to original.
  ✨ Fill empty writes every empty slide. ⬇ .md exports all notes, and
  ⬇ .pptx with notes writes them back into the original PowerPoint, with `[N min]`
  markers, so re-importing keeps your timing.

Where edits are stored:

- **With `deckforge serve`:** edits are saved into the presentation. This applies to
  library decks and to the examples, which are committed files, so editing an example
  changes what's in the repo.
- **Opened from disk:** edits are kept in this browser (`localStorage`) and reapplied
  each time you open the deck.

Edited notes always win over generated ones, even if you later choose "write new notes
for every slide".

## The 18 looks

| # | Look | Sample slide | Character |
|---|---|---|---|
| 1 | Acme Cover | cover | photo scrim, white type, orange accents |
| 2 | Acme Agenda | agenda | orange rail, numbered rows with dividers |
| 3 | Acme Content | How Every Project Connects | crisp white, orange rule above titles |
| 4 | Lumen Paper | lumenJourney | warm paper, blue→violet gradient headlines |
| 5 | Lumen Day | taiga | light glass, 24px radii |
| 6 | Neue Bridge | evolution map | teal dot-grid, monospaced headlines |
| 7 | Neue Light | teal_neue | calm, dense clinical light |
| 8 | Neue Dark | BlockR | dark instrument panel, ✓ bullets |
| 9 | Neue Emerald | tealdeck | green-black, emerald glass |
| 10 | Lumen Quant | QuantSkill | indigo night glass, violet→pink |
| 11 | Lab Divider | After-Hours R&D Lab | centred twilight, accent phrase |
| 12 | Lab Twilight | WorldWrapped | twilight navy, green gradient headlines |
| 13 | Lumen Polyglot | PolyglotR | peach sunset glass |
| 14 | aconteceR Dusk | Mandarin tones | purple dusk, amber accent word |
| 15 | Stage Amber | RockShiny | concert black, amber→pink lead word |
| 16 | Golden Hour | Everyday R Apps | golden sky with a low sun |
| 17 | Finale | One Codebase. Any Screen. | night finale, tri-colour phrase |
| 18 | Q&A Playground | Questions & Live Playground | colour-edged dock tiles |

The colours come from each slide's phase in `deck/css/deck.css`. Slides that share a
palette (1–3, 11/12, 17/18) differ in structure: title treatment, bullet style,
alignment and decoration.

## Demo: 10 examples × 18 looks

`demo/index.html` compares all 18 looks side by side on any example. Each
`demo/<look>.html` is the full player, with:

- a picker for the ten examples;
- a feature tour (timer, notes, grid, presenter, looks, shortcuts);
- ‹ › links to step through the looks.

| # | Example | Shows |
|---|---|---|
| 1 | All Teach All Learn | **the current talk**, recreated as a Journey (exactly the original 18 looks) |
| 2 | Quarterly Business Review | Acme template, KPI tables, merged cells, chart, hidden slide |
| 3 | Clinical Data Standards 101 | 4:3 training deck, section headers, diagram |
| 4 | Offline-First Web Apps | image-heavy talk |
| 5 | Launching Lumen Notes | product launch, statements |
| 6 | Sprint 42 Review | **no notes**: DeckForge writes them and suggests timing |
| 7 | User Research Findings | no notes, **capped at 8 minutes** |
| 8 | Welcome to Acme | kept in its **own PPTX template** (4:3) |
| 9 | Survival Analysis Workshop | partial notes, generated Kaplan–Meier chart |
| 10 | Town Hall 2026 | all notes rewritten, **capped at 15 minutes** |

All figures in the examples are illustrative.

## Presenting on two screens

Choose 🖥 Present on a card, or press **P** in the player, to open the presenter console.
Then click **Open audience screen** (or press **A**). Share that window, or move it to the
projector and press **F** there; **Use 2nd screen** asks the browser for permission to
place it automatically.

The console shows:

- the current slide and a preview of the next one;
- elapsed and remaining time, time on this slide vs. its target, and pace (ahead/behind);
- large, adjustable speaker notes;
- time per section against each section's budget, with overruns in red.

Navigation works from either window. **B** blanks the audience screen, and changing
the look applies to both windows.

## Player shortcuts

| Key | Action |
|---|---|
| `→` `Space` `PgDn` / `←` `PgUp` | Next / previous slide |
| `Home` / `End`, digits + `Enter` | First / last slide, jump to slide N |
| `T` (double-click resets) | Countdown timer for the whole deck |
| `N` | Speaker notes drawer |
| `G` / `O` | Overview grid by section |
| `P` | Presenter console (dual screen) |
| `V` | Next look ("as designed" → 18 looks → original template) |
| `B` / `.` | Black screen |
| `F` | Fullscreen |
| `?` | Help; click an image to zoom |

## Command line

```bash
deckforge serve [--port N] [--no-browser] [--library DIR]
deckforge add talk.pptx --theme journey --notes missing --max-minutes 20
deckforge list | remove ID
deckforge build talk.pptx out/ --theme acme-template     # standalone player + deck (--deck-only for the deck)
deckforge parse talk.pptx -o talk.json --images imgs/
deckforge styles | examples | demo | demos | brand | schema | export [DEST] | check [HTML] | open [FILE]
```

`deckforge build` calls `deckforge.ingest.ingest()`, which is also the Python entry
point. It validates the generated `deck.json` against the JSON Schema in
`deckforge/schemas/deck.schema.json`. A deck folder holds:

- `deck.json`, plus `deck.js` (the same data, loadable from `file://`);
- `theme.css`: the template's colours and fonts as CSS variables, used by the
  "Original PPTX template" look;
- `images/`.

`--theme` accepts any look id (`deckforge styles`), `journey`, `acme-template` or `pptx`.
`python -m deckforge …` works without installing.

## Layout

```
index.html      homepage: import & recreate, your presentations, examples, tools
app/            player.html, presenter.html, notes.html, css/, js/, assets/brand/
deck/           the handcrafted sample deck + its standalone HTML demos
examples/       10 example decks: source.pptx, deck.json, deck.js, images/
demo/           index.html + one page per look (18)
library/        imported presentations (git-ignored; DECKFORGE_LIBRARY to move it)
deckforge/      pptx_parser, builder, styling (looks/notes/timing), library, server, ingest,
                schema (+ schemas/deck.schema.json), export, brand, authoring, examples, demo, cli
tests/          pytest unit + Playwright tests, test_pptx_ingest.py, check_deck_ui.py
```

## Tests

```bash
python -m pytest                          # everything (browser tests need Playwright's Chromium)
python -m pytest -m "not e2e"             # skip browser tests
python -m pytest tests/test_pptx_ingest.py
python3 tests/check_deck_ui.py            # browser checks of every deck (add --server, --quick, --screenshots DIR)
```

- **`tests/test_pptx_ingest.py`** generates a template with custom theme colours and
  fonts, then builds a 10-slide presentation from it with python-pptx
  (`tests/synthetic_pptx.py`). The deck has sections, bullet levels, a merged table,
  grouped pictures, notes with and without timing markers, Unicode text and a hidden
  slide. The test runs the ingestor (API and CLI) and verifies:
  - the JSON against the schema;
  - the generated CSS (`theme.css` colours and fonts; every look used is defined; every
    CSS `url()` resolves);
  - the assets (images exist with the right sizes, no orphans, brand assets bundled,
    every page reference resolves);
  - the notes round trip into a `.pptx`.
- **`tests/check_deck_ui.py`** opens every example, a freshly ingested synthetic deck,
  the original deck and the homepage in Chromium. It checks:
  - rendering: every slide has a layout and a look, text fits the canvas, images load;
  - keyboard navigation: →, Space, PgDn, ←, PgUp, Home, End, digits+Enter, and the URL hash;
  - notes: present on every slide, and edit → save → reload → revert works;
  - the overview grid, help overlay, presenter console and notes editor;
  - **no console errors**.

  It prints PASS/FAIL per check and exits non-zero on any failure.

## Assets

- **Acme brand images** (`deck/assets/brand`, `app/assets/brand`) are generated by
  `deckforge brand`: colour and white logos, the sunrise cover and the agenda bar. The
  original deck and the three Acme looks use them.
- **QuantSkill films** (`deck/assets/video`): the 60 s launch film and the 30 s teaser,
  with posters. Each has a VP9/Opus `.webm` copy for browsers without H.264 (the player
  only loads a format the browser can decode). The launch film has captions from its
  `.srt`, converted to `.vtt` and also embedded inline in the deck so they show from
  `file://`. The server supports HTTP Range requests, so the films can be seeked.

Native PowerPoint charts, SmartArt and animations are not recreated; pictures are.
