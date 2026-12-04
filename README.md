# DeckForge — All Teach All Learn (20 Nov 2026)

**Presenter:** Presenter Baars · Acme Corp  
**Structure:** 45 minutes · **Part I: Clinical & Enterprise Work (34 min)** · **Part II: After-Hours R&D Lab (11 min)**

`DeckForge` is a self-contained **R package & RStudio project** (`DeckForge.Rproj`) built on the **Taiga Triple-Format Delivery Model** (Shiny · Quarto · Standalone HTML).

## Opening & Running in RStudio

1. Open **`DeckForge.Rproj`** in RStudio.
2. Click **"Run App"** on `app.R` — or run in the R console:

```r
pkgload::load_all()
run_app()

# Pro tip before going on stage: pre-warm RockShiny + Creator so it opens in 0 ms!
run_app(prewarm = "rockshiny")
```

### Foolproof Standalone HTML Demos + Live RockShiny (`songs/`)
- Every core project (`lumenJourney`, `taiga` Lumen & Neue guides, freshly rebuilt `tealdeck` ARD HTML, `QuantSkill`, `WorldWrapped`, `PolyglotR`, `B.B. King Karaoke`, `RockShiny Creator`, `DirectoR`, `aconteceR`, `moradiaR`, `comerHoje`) runs **100% offline as a foolproof standalone HTML** with zero missing-package errors.
- `songs/` is pre-loaded with **three verified `.psarc` songs** that appear immediately inside **RockShiny + Creator**:
  1. **Toto — Hold The Line** (`Toto_Hold-The-Line_m.psarc`, built from `Toto - Hold The Line.mp3` + `.lrc` with 39 synced lyric lines + Lead guitar)
  2. **B.B. King & Eric Clapton — Key to the Highway** (`B_B_ King & Eric Clapton - Key to the Highway_m.psarc`, Guitar + Karaoke)
  3. **B.B. King — Lucille** (`BB_King-Lucille_v1_DD_Aludog_m.psarc`, Guitar + Karaoke)

## Presenter Keyboard Shortcuts

| Key | Action |
|---|---|
| `→` / `Space` / `PageDown` | Next slide |
| `←` / `PageUp` | Previous slide |
| `D` | Launch the primary **Live Demo** on the current slide |
| `T` | Start / Pause the **45:00** countdown timer *(double-click pill to reset)* |
| `N` | Toggle **Speaker Notes** drawer |
| `G` / `O` | Toggle **18-Slide Overview Grid** |
| `F` | Toggle Fullscreen |
| `Esc` | Close Live Demo Theatre / Overview Grid / Speaker Notes |
