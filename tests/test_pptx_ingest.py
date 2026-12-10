"""End-to-end ingest tests on a synthetic presentation generated on the fly.

A template with custom theme colours and fonts is created with python-pptx, a
multi-slide deck is built from it (see ``synthetic_pptx.py``), the ingestor runs
(API and CLI), and the output is verified: JSON schema, generated CSS and assets.
"""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation

from deckforge.deck import missing_references
from deckforge.ingest import IngestError, ingest
from deckforge.library import Library
from deckforge.pptx_parser import parse_pptx
from deckforge.schema import SCHEMA_FILE, deck_schema, validate_deck
from deckforge.styling import LOOK_IDS

from conftest import REPO_ROOT
from synthetic_pptx import COLORS, MAJOR_FONT, MINOR_FONT, SPEC, THEME_NAME, make_synthetic

jsonschema = pytest.importorskip("jsonschema")


@pytest.fixture(scope="module")
def synthetic(tmp_path_factory) -> Path:
    return make_synthetic(tmp_path_factory.mktemp("synthetic"))


@pytest.fixture(scope="module")
def schema() -> dict:
    return json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))


def _deck_js_payload(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("(window.DECKFORGE_DECKS = window.DECKFORGE_DECKS || []).push(")
    return json.loads(text.split(".push(", 1)[1].rsplit(");", 1)[0])


# --- the synthetic source ------------------------------------------------------------------


def test_synthetic_template_and_presentation(synthetic):
    template = synthetic.parent / "synthetic-template.pptx"
    for path in (template, synthetic):
        theme = parse_pptx(path).theme
        assert theme.name == THEME_NAME
        assert theme.colors == {k: f"#{v}" for k, v in COLORS.items()}
        assert (theme.major_font.latin, theme.minor_font.latin) == (MAJOR_FONT, MINOR_FONT)
    parsed = parse_pptx(synthetic)
    assert len(parsed.slides) == SPEC["slides_total"]
    assert [s.name for s in parsed.sections] == SPEC["sections"]
    assert parsed.slides[-1].hidden is True


# --- ingest: JSON schema ------------------------------------------------------------------


@pytest.mark.parametrize("style", ["pptx", "journey", "acme-template", "neue-dark"])
def test_ingest_json_matches_schema(synthetic, schema, tmp_path, style):
    result = ingest(synthetic, tmp_path / "out", theme=style)
    deck = json.loads((result.deck_dir / "deck.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema).validate(deck)  # the published schema file
    assert validate_deck(deck) == []                        # + cross-field rules
    assert _deck_js_payload(result.deck_dir / "deck.js") == deck

    assert deck["id"] == "synthetic-update" and deck["theme"] == style
    assert deck["source"] == {"filename": "synthetic-update.pptx", "slides_total": 10, "hidden_skipped": 1}
    assert [s["title"] for s in deck["slides"]] == SPEC["titles"]
    assert [s["layout"] for s in deck["slides"]] == SPEC["layouts"]
    assert [(s["name"], s["slides"]) for s in deck["sections"]] == list(zip(SPEC["sections"], SPEC["section_slides"]))
    assert [s["source_index"] for s in deck["slides"]] == list(range(1, 10))
    looks = [s["look"] for s in deck["slides"]]
    if style == "journey":
        assert looks[0] == LOOK_IDS[0] and looks[-1] == LOOK_IDS[-1] and len(set(looks)) == 9
    elif style == "acme-template":
        assert looks == ["acme-cover", "acme-agenda", "acme-cover", "acme-content", "acme-content",
                         "acme-content", "acme-cover", "acme-content", "acme-content"]
    else:
        assert set(looks) == {style}


def test_ingest_content_notes_and_timing(synthetic, tmp_path):
    deck = ingest(synthetic, tmp_path / "out").deck
    slides = deck["slides"]
    # timing: markers win, everything else is suggested
    for i, s in enumerate(slides):
        if i in SPEC["markers"]:
            assert (s["time_source"], s["time_min"]) == ("marker", SPEC["markers"][i])
        else:
            assert s["time_source"] == "suggested" and s["time_min"] == s["time_suggested"] >= 0.25
    assert deck["duration_min"] == round(sum(s["time_min"] for s in slides), 2)
    # notes: authored ones kept, the rest written with context (bullets, neighbours)
    for i, s in enumerate(slides):
        assert s["notes"].strip(), i
        assert s["notes_auto"] is (i not in SPEC["authored_notes"])
    table_notes = slides[3]["notes"]
    # (the lead-in words vary from slide to slide; the content does not)
    assert "the table: Q1, Q2 and Change by Region (4 rows)." in table_notes
    assert "  – Total — Q2 530, Change +23%" in table_notes  # merged cell aligned with its column
    assert "“Pipeline health” — The pipeline is faster and calmer." in table_notes.splitlines()[-1]
    assert "• Tip: Lead with the biggest number" in table_notes  # the slide is about results (thesaurus)
    assert "Prototype 1, Prototype 2 and Prototype 3." in slides[5]["notes"].splitlines()[0]
    assert "“Pipeline health” — The pipeline is faster and calmer." in slides[5]["notes"]
    assert slides[2]["notes"].startswith("• Section 2 of 4: Data — Where the numbers come from.")
    assert "• Theme of this part: results and the evidence." in slides[2]["notes"]
    # content details
    assert slides[1]["bullets"][:3] == [
        {"text": "Results: What changed this quarter", "level": 0},
        {"text": "By region", "level": 1},
        {"text": "Europe first", "level": 2},
    ]
    assert slides[3]["tables"][0]["rows"][4][0] == {"text": "Total", "colspan": 2, "rowspan": 1}
    assert slides[4]["lede"] == "The pipeline is faster and calmer."
    assert slides[8]["title"] == "Ações · São Paulo · 北京"
    assert "مرحبا" in slides[8]["bullets"][0]["text"]


def test_ingest_max_minutes_and_notes_modes(synthetic, tmp_path):
    capped = ingest(synthetic, tmp_path / "a", max_minutes=6, notes="all").deck
    assert capped["duration_min"] <= 6 and capped["max_minutes"] == 6
    assert all(s["notes_auto"] for s in capped["slides"])
    kept = ingest(synthetic, tmp_path / "b", notes="off").deck
    assert [bool(s["notes"]) for s in kept["slides"]] == [i in SPEC["authored_notes"] for i in range(9)]


# --- ingest: CSS ------------------------------------------------------------------------


def test_ingest_generates_template_css(synthetic, tmp_path):
    result = ingest(synthetic, tmp_path / "out", theme="pptx")
    css = (result.deck_dir / "theme.css").read_text(encoding="utf-8")
    assert result.deck["theme_css"] == "theme.css"
    assert css.count("{") == css.count("}") == 1
    assert '[data-theme="pptx"][data-deck="synthetic-update"] {' in css
    for slot, value in COLORS.items():
        assert f"  --pp-{slot}: #{value};" in css
    assert f'  --pp-major: "{MAJOR_FONT}";' in css and f'  --pp-minor: "{MINOR_FONT}";' in css
    assert THEME_NAME in css


def test_ingest_bundle_css_covers_every_look_and_asset(synthetic, tmp_path):
    result = ingest(synthetic, tmp_path / "out", theme="journey")
    app_css = result.out_dir / "app" / "css"
    themes = (app_css / "themes.css").read_text(encoding="utf-8")
    for look in {s["look"] for s in result.deck["slides"]}:
        assert f'[data-theme="{look}"]' in themes, look
    for sheet in app_css.glob("*.css"):
        text = sheet.read_text(encoding="utf-8")
        assert text.count("{") == text.count("}"), sheet.name
        for url in re.findall(r'url\("(?!data:)([^"]+)"\)', text):
            assert (sheet.parent / url).resolve().is_file(), f"{sheet.name}: {url}"


# --- ingest: assets -----------------------------------------------------------------------


def test_ingest_assets(synthetic, tmp_path):
    result = ingest(synthetic, tmp_path / "out")
    deck, deck_dir = result.deck, result.deck_dir
    images = [img for s in deck["slides"] for img in s["images"]]
    assert [len(s["images"]) for s in deck["slides"]] == [SPEC["images"].get(i, 0) for i in range(9)]
    for img, size in zip(images, SPEC["image_sizes"]):
        path = deck_dir / img["src"]
        with Image.open(path) as im:
            assert im.size == (img["width"], img["height"]) == size
        assert img["supported"] is True
    on_disk = {p.name for p in (deck_dir / "images").iterdir()}
    assert on_disk == {Path(img["src"]).name for img in images}  # no orphans, none missing
    assert not (deck_dir / "source.pptx").exists()
    # the bundle opens offline: entry point + player pages resolve every local reference
    assert "app/player.html?deck=deck" in result.entry.read_text(encoding="utf-8")
    for page in ("index.html", "app/player.html", "app/presenter.html", "app/notes.html"):
        assert missing_references(result.out_dir / page) == [], page
    for name in ("Acme-logo-color.png", "Acme-logo-white.png", "Acme-cover.jpg", "Acme-agenda-bar.jpg"):
        assert (result.out_dir / "app" / "assets" / "brand" / name).stat().st_size > 1000


def test_ingest_deck_only(synthetic, tmp_path):
    result = ingest(synthetic, tmp_path / "deck", standalone=False)
    assert result.entry is None and result.deck_dir == tmp_path / "deck"
    assert {p.name for p in result.deck_dir.iterdir()} == {"deck.json", "deck.js", "theme.css", "images"}


def test_ingest_rejects_invalid_output(synthetic, tmp_path, monkeypatch):
    monkeypatch.setattr("deckforge.ingest.validate_deck", lambda deck: ["slides/0: broken on purpose"])
    with pytest.raises(IngestError, match="broken on purpose"):
        ingest(synthetic, tmp_path / "out")


def test_cli_build(synthetic, schema, tmp_path):
    out = tmp_path / "cli"
    proc = subprocess.run(
        [sys.executable, "-m", "deckforge", "build", str(synthetic), str(out), "--theme", "acme-template",
         "--max-minutes", "10"],
        cwd=REPO_ROOT, capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "built" in proc.stdout and "9 slides" in proc.stdout
    deck = json.loads((out / "deck" / "deck.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema).validate(deck)
    assert deck["duration_min"] <= 10


def test_schema_file_is_up_to_date(schema):
    assert schema == deck_schema()


# --- notes round trip ---------------------------------------------------------------------


def test_notes_edit_roundtrip_into_pptx(synthetic, tmp_path):
    lib = Library(tmp_path / "lib")
    item = lib.add(synthetic)
    updated = lib.set_notes(item["id"], {3: "• Edited by hand\n  – with a sub-point"})
    assert updated[0]["notes_edited"] is True and updated[0]["notes_auto"] is False
    assert lib.update(item["id"], notes="all")["notes_written"] == 8  # edits survive "rewrite all"
    assert lib.get(item["id"])["slides"][3]["notes"].startswith("• Edited by hand")
    assert "the table: Q1, Q2 and Change" in lib.suggest_notes(item["id"], 3)

    prs = Presentation(io.BytesIO(lib.pptx_with_notes(item["id"])))
    notes = [s.notes_slide.notes_text_frame.text if s.has_notes_slide else "" for s in prs.slides]
    deck = lib.get(item["id"])
    assert notes[3] == f"[{deck['slides'][3]['time_min']:g} min] • Edited by hand\n  – with a sub-point"
    assert notes[0].startswith("[1 min] ")
    assert notes[9] == ""  # the hidden slide is left alone
    # re-importing the exported file keeps the edited notes and the timing
    reimport = tmp_path / "reimport.pptx"
    reimport.write_bytes(lib.pptx_with_notes(item["id"]))
    again = lib.add(reimport, notes="off")
    slides = lib.get(again["id"])["slides"]
    assert slides[3]["notes"].startswith("• Edited by hand")
    assert [s["time_min"] for s in slides] == [s["time_min"] for s in deck["slides"]]

    reverted = lib.set_notes(item["id"], {3: None})[0]
    assert reverted["notes_edited"] is False and reverted["notes_auto"] is True
    with pytest.raises(Exception, match="out of range"):
        lib.set_notes(item["id"], {99: "x"})
