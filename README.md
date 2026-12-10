# DeckForge

**Stop presenting clunky static slides.** DeckForge imports your `.pptx` PowerPoint files and recreates them as **living HTML presentations**—complete with colour-morphing transitions, 18 editorial visual languages (or your exact corporate template), **context-aware speaker notes**, smart **slide-by-slide timing budgets**, and a **dual-screen presenter console**.

Pure Python + plain HTML/CSS/JS. Zero framework bloat. Everything autosaves, and exported decks open offline from `file://` in any browser.

[![DeckForge Home & Live Stage](docs/screenshots/01-home-library.jpg)](docs/screenshots/01-home-library.jpg)

---

## Why DeckForge Beats Static Slide Decks

- **Keep your brand or level up instantly:** Preserve your `.pptx` master's exact palette, fonts, dark background, and logo—auto-match it to the closest of **18 visual languages**, cycle looks across slides (*Journey*), or apply one cohesive look across the entire deck.
- **Speaker notes that actually understand your talk:** **AutoNotes** reads tables with merged cells, pulls out key figures, and uses an 18-concept semantic thesaurus (*risk, results, growth, plan, the ask...*) to link threads and add callbacks to earlier slides—never repeating the same robotic lead-in.
- **Timing that fits your slot:** Every slide gets an automatic minute estimate based on text, bullets, tables, visuals, and your notes. Set a hard cap (e.g., 20 min) and suggestions shrink to fit; pin any slide with `[2 min]` or an inline edit.
- **Interactive tutorial built in:** Click **Start the interactive tutorial** (or `? Tutorial`) for a live spotlight walkthrough across all three wizard pages.

---

## ① Import & Recreate Your Deck

Drop any `.pptx` (or pick from 10 built-in examples) and preview your actual slides across five recreation modes before committing: **Keep my template**, **Match my template**, **Acme template**, **Journey**, or **any of the 18 looks**.

[![PPTX Import & Theme Recreator](docs/screenshots/02-import-recreate.jpg)](docs/screenshots/02-import-recreate.jpg)

---

## ② Living Slides, Transitions & AutoNotes

When you advance a slide, the outgoing canvas fades underneath while the incoming canvas crossfades in—morphing colours smoothly between looks before eyebrows, headlines, bullets, and media arrive in a subtle staggered beat. Press **M** to disable motion (OS `prefers-reduced-motion` is respected automatically).

[![Living HTML Presentation](docs/screenshots/03-living-deck.jpg)](docs/screenshots/03-living-deck.jpg)

> Sample talk included in `deck/`: *All Teach All Learn — From Static Outputs to Living Instruments* (Ana Lima · Acme Corp).

---

## Architecture

![How DeckForge works](docs/images/architecture.svg)

DeckForge parses PowerPoint XML in pure Python (`python-pptx`, `lxml`, `Pillow`), validates every deck against `deckforge/schemas/deck.schema.json`, and hands off a lightweight `deck.json` + `theme.css` bundle to a zero-dependency browser player and presenter studio.

---

## ③ Dual-Screen Presenter Console & Portable Exports

Click **Open audience screen** (**A**), drag it to the projector, and press **F**. Your presenter window stays in live sync with current + next slide previews, large inline-editable speaker notes (**E**), elapsed/remaining timers, section budgets, and instant audience blanking (**B**).

[![Present & Export Console](docs/screenshots/04-present-console.jpg)](docs/screenshots/04-present-console.jpg)

Take your finished deck anywhere:
- **Standalone HTML** (`deckforge build`) — single offline folder that opens straight from `file://`
- **Enriched `.pptx`** — your original PowerPoint written back with your edited/generated speaker notes
- **Markdown notes & validated JSON** — full timed script or structured slide data

---

## Quick Start

```bash
python -m pip install -e ".[test]"     # python-pptx, lxml, Pillow (+ pytest, playwright, jsonschema)
python -m deckforge serve               # launches the homepage & 3-step wizard
```

```bash
# Common CLI workflows
deckforge add talk.pptx --theme match --notes missing --max-minutes 20
deckforge build talk.pptx out/ --theme journey   # standalone offline HTML player
python -m pytest -m "not e2e"                    # fast unit & server checks
```

> Opened directly from disk (`file://`), all 10 built-in samples work out of the box with browser-saved note edits; importing new `.pptx` files and exporting requires `deckforge serve`.

---

## Deep-Dive Docs

- **[CLI, Shortcuts, Layout & Test Reference](docs/REFERENCE.md)** — Full command list, every keyboard shortcut, autosave details, repository layout, and Playwright E2E test breakdown.
- **Interactive Demos:** Open `demo/index.html` to compare all 18 visual languages side by side across all 10 sample decks.
