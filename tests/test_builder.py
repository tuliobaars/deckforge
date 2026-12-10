"""Tests for deckforge.builder (pptx -> deck JSON) and deckforge.authoring."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation

from deckforge.authoring import DeckWriter
from deckforge.builder import STYLES, THEMES, apply_settings, build_deck_dir, split_timing
from deckforge.styling import LOOKS
from deckforge.pptx_parser import parse_pptx

from conftest import REPO_ROOT


@pytest.fixture
def png(tmp_path) -> Path:
    path = tmp_path / "pic.png"
    Image.new("RGB", (64, 32), (14, 143, 131)).save(path)
    return path


@pytest.fixture
def authored(tmp_path, png) -> Path:
    """A deck exercising every layout, written with DeckWriter."""
    w = DeckWriter("Layouts", author="Ana Lima", theme_colors={"accent1": "FF671F"}, major_font="Aptos Display")
    w.section("One")
    w.title_slide("Layouts", "Every slide type", notes="Hello", minutes=1)
    w.bullets("Bullets", ["Label: detail", ("Nested", 1)], lede="A lede above the body", caption="A caption", minutes=2)
    w.section("Two")
    w.section_slide("Part two", "Subtitle of the section")
    w.table("Table", [["A", "B"], ["1", "2"]], caption="Source: test", notes="[ignored marker] Table notes")
    w.bullets("Split", ["With a picture"], image=png, image_alt="Teal")
    w.gallery("Gallery", [(png, "one"), (png, "two")], caption="Two pictures")
    w.statement("Thanks!", "Questions welcome", minutes=3)
    hidden = w.bullets("Backup", ["Hidden"])
    w.hide(hidden)
    return w.save(tmp_path / "layouts.pptx")


def test_split_timing():
    assert split_timing("[2 min] Say hello") == (2.0, "Say hello")
    assert split_timing("[time: 1,5 minutes]\nNext") == (1.5, "Next")
    assert split_timing("  [3m] x") == (3.0, "x")
    assert split_timing("No marker [2 min] here") == (None, "No marker [2 min] here")
    assert split_timing("") == (None, "")


def test_authoring_roundtrip(authored):
    parsed = parse_pptx(authored)
    assert parsed.core["author"] == "Ana Lima"
    assert parsed.theme.colors["accent1"] == "#FF671F"
    assert parsed.theme.major_font.latin == "Aptos Display"
    assert [(s.name, s.slides) for s in parsed.sections] == [("One", [1, 2]), ("Two", [3, 4, 5, 6, 7, 8])]
    assert parsed.slides[-1].hidden is True
    assert round(parsed.slide_width / parsed.slide_height, 2) == 1.78


def test_authoring_four_by_three_and_bad_aspect(tmp_path):
    w = DeckWriter("Square-ish", aspect="4:3")
    w.statement("Hi")
    parsed = parse_pptx(w.save(tmp_path / "x.pptx"))
    assert round(parsed.slide_width / parsed.slide_height, 3) == 1.333
    with pytest.raises(ValueError):
        DeckWriter("bad", aspect="21:9")


def test_build_deck_layouts_and_content(authored, tmp_path):
    deck = build_deck_dir(authored, tmp_path / "deck", theme="neue-dark")
    layouts = [(s["layout"], s["title"]) for s in deck["slides"]]
    assert layouts == [
        ("title", "Layouts"),
        ("bullets", "Bullets"),
        ("section", "Part two"),
        ("table", "Table"),
        ("split", "Split"),
        ("image", "Gallery"),
        ("statement", "Thanks!"),
    ]
    title, bullets, section, table, split, gallery, statement = deck["slides"]
    assert title["subtitle"] == "Every slide type"
    assert bullets["lede"] == "A lede above the body"
    assert bullets["bullets"] == [{"text": "Label: detail", "level": 0}, {"text": "Nested", "level": 1}]
    assert bullets["captions"] == ["A caption"]
    assert section["subtitle"] == "Subtitle of the section" and section["bullets"] == []
    assert table["tables"][0]["rows"][0] == [
        {"text": "A", "colspan": 1, "rowspan": 1},
        {"text": "B", "colspan": 1, "rowspan": 1},
    ]
    assert table["notes"] == "[ignored marker] Table notes" and table["time_marker"] is None
    assert table["captions"] == ["Source: test"]
    assert split["images"][0]["alt"] == "Teal"
    assert len(gallery["images"]) == 2 and gallery["captions"] == ["Two pictures"]
    assert statement["subtitle"] == "Questions welcome"
    assert [s["index"] for s in deck["slides"]] == list(range(7))


def test_build_deck_metadata_sections_and_budgets(authored, tmp_path):
    deck = build_deck_dir(authored, tmp_path / "deck")
    assert deck["schema"] == 2 and deck["id"] == "deck"
    assert deck["theme"] == "neue-light" and all(s["look"] == "neue-light" for s in deck["slides"])
    assert deck["title"] == "Layouts" and deck["author"] == "Ana Lima"
    assert deck["source"] == {"filename": "layouts.pptx", "slides_total": 8, "hidden_skipped": 1}
    assert deck["source_theme"]["colors"]["accent1"] == "#FF671F"
    slides = deck["slides"]
    # [N min] markers win; other slides get a suggested time
    assert [s["time_source"] for s in slides] == ["marker", "marker", "suggested", "suggested", "suggested", "suggested", "marker"]
    assert (slides[0]["time_min"], slides[1]["time_min"], slides[6]["time_min"]) == (1.0, 2.0, 3.0)
    assert all(s["time_suggested"] >= 0.25 and s["time_suggested"] * 4 == int(s["time_suggested"] * 4) for s in slides)
    one, two = deck["sections"]
    assert (one["name"], one["slides"]) == ("One", [0, 1]) and one["budget_min"] == 3.0
    assert two["budget_min"] == round(sum(slides[i]["time_min"] for i in two["slides"]), 2)
    assert deck["duration_min"] == round(one["budget_min"] + two["budget_min"], 2)
    assert deck["max_minutes"] is None


def test_notes_are_written_for_slides_without_notes(authored, tmp_path):
    deck = build_deck_dir(authored, tmp_path / "deck")
    slides = deck["slides"]
    assert slides[0]["notes"] == "Hello" and slides[0]["notes_auto"] is False  # author's note kept
    auto = [s for s in slides if s["notes_auto"]]
    # slides whose notes were only a "[N min]" marker count as having no notes
    assert [s["title"] for s in auto] == ["Bullets", "Part two", "Split", "Gallery", "Thanks!"]
    assert slides[2]["notes"].startswith("• Section 2 of 2: Part two — Subtitle of the section.")
    assert "• In this section: Table, Split, Gallery and Thanks!." in slides[2]["notes"]
    assert "• Next: “Gallery”" in slides[4]["notes"]
    assert "• Show the visual: Teal." in slides[4]["notes"]
    assert "• Link back to “Table”" in slides[4]["notes"]
    assert all(s["source_notes"] == "" for s in auto)

    apply_settings(deck, {"notes": "all"})
    assert all(s["notes_auto"] for s in slides)
    assert slides[0]["notes"].startswith("• Welcome everyone and introduce yourself (Ana Lima).\n• Today: Layouts — Every slide type.")
    assert slides[-1]["notes"].endswith("• Close: thank the audience and invite questions.")
    apply_settings(deck, {"notes": "off"})
    assert [s["notes"] for s in slides][:2] == ["Hello", ""] and not any(s["notes_auto"] for s in slides)
    with pytest.raises(ValueError, match="notes mode"):
        apply_settings(deck, {"notes": "sometimes"})


def test_max_minutes_scales_suggestions_then_everything(authored, tmp_path):
    deck = build_deck_dir(authored, tmp_path / "deck", max_minutes=8)
    slides = deck["slides"]
    assert sum(s["time_min"] for s in slides) <= 8 + 1e-9
    assert [s["time_source"] for s in slides if s["time_marker"] is not None] == ["marker"] * 3  # 6 min of markers kept
    assert {s["time_source"] for s in slides if s["time_marker"] is None} == {"scaled"}
    apply_settings(deck, {"max_minutes": 3})  # markers alone exceed the maximum: scale all
    assert sum(s["time_min"] for s in slides) <= 3 + 1e-9 and {s["time_source"] for s in slides} == {"scaled"}
    apply_settings(deck, {"max_minutes": 0})  # 0 / None removes the cap
    assert deck["max_minutes"] is None and "max_minutes" not in deck["settings"]
    assert [s["time_min"] for s in slides][:2] == [1.0, 2.0]
    with pytest.raises(ValueError):
        apply_settings(deck, {"max_minutes": -5})


@pytest.mark.parametrize(
    ("style", "expected"),
    [
        # 7 slides spread over the 18 sample-deck looks, first and last pinned
        ("journey", ["acme-cover", "lumen-paper", "neue-light", "neue-emerald", "lab-twilight", "stage-amber", "qa-playground"]),
        # title / section / statement -> cover, everything else -> content
        ("acme-template", ["acme-cover", "acme-content", "acme-cover", "acme-content", "acme-content", "acme-content", "acme-cover"]),
        ("lumen-quant", ["lumen-quant"] * 7),
    ],
)
def test_recreate_styles_assign_a_look_per_slide(authored, tmp_path, style, expected):
    deck = build_deck_dir(authored, tmp_path / "deck", theme=style)
    assert [s["look"] for s in deck["slides"]] == expected
    assert deck["theme"] == style


def test_build_deck_writes_json_js_and_images(authored, tmp_path):
    out = tmp_path / "deck"
    deck = build_deck_dir(authored, out)
    assert json.loads((out / "deck.json").read_text(encoding="utf-8")) == deck
    js = (out / "deck.js").read_text(encoding="utf-8")
    assert js.startswith("(window.DECKFORGE_DECKS = window.DECKFORGE_DECKS || []).push(")
    payload = json.loads(js.split(".push(", 1)[1].rsplit(");", 1)[0])
    assert payload == deck
    srcs = [i["src"] for s in deck["slides"] for i in s["images"]]
    assert srcs and all((out / src).is_file() for src in srcs)
    assert all(i["supported"] for s in deck["slides"] for i in s["images"])
    # rebuilding replaces stale images
    (out / "images" / "stale.png").write_bytes(b"x")
    build_deck_dir(authored, out)
    assert not (out / "images" / "stale.png").exists()


def test_sections_derived_from_section_headers(tmp_path):
    prs = Presentation()
    for layout, title in ((0, "Deck"), (1, "Intro slide"), (2, "Results"), (1, "Numbers"), (2, "Next"), (1, "Plan")):
        slide = prs.slides.add_slide(prs.slide_layouts[layout])
        slide.shapes.title.text = title
        if layout == 1:
            slide.placeholders[1].text = "point"
    prs.save(tmp_path / "h.pptx")
    deck = build_deck_dir(tmp_path / "h.pptx", tmp_path / "out")
    assert [(s["name"], s["slides"]) for s in deck["sections"]] == [
        ("Opening", [0, 1]), ("Results", [2, 3]), ("Next", [4, 5]),
    ]  # fmt: skip


def test_single_section_uses_deck_title(tmp_path):
    prs = Presentation()
    prs.core_properties.title = "Solo"
    prs.slides.add_slide(prs.slide_layouts[5]).shapes.title.text = "Only"
    prs.save(tmp_path / "s.pptx")
    deck = build_deck_dir(tmp_path / "s.pptx", tmp_path / "out")
    assert [s["name"] for s in deck["sections"]] == ["Solo"]
    assert deck["slides"][0]["layout"] == "statement"


def test_tiff_images_are_converted(tmp_path):
    tiff = tmp_path / "scan.tiff"
    Image.new("RGB", (20, 10), (200, 10, 10)).save(tiff)
    w = DeckWriter("Tiff")
    w.gallery("Scan", [(tiff, "scan")])
    deck = build_deck_dir(w.save(tmp_path / "t.pptx"), tmp_path / "out")
    img = deck["slides"][0]["images"][0]
    assert img["src"].endswith(".png") and img["supported"] is True
    assert not list((tmp_path / "out" / "images").glob("*.tif*"))


def test_apply_settings(authored, tmp_path):
    deck = build_deck_dir(authored, tmp_path / "deck")
    apply_settings(deck, {"theme": "journey", "title": "Renamed", "section_budgets": {"Two": 20}})
    assert deck["theme"] == "journey" and deck["title"] == "Renamed"
    assert deck["sections"][1]["budget_min"] == 20.0
    assert deck["duration_min"] == round(deck["sections"][0]["budget_min"] + 20.0, 2)
    apply_settings(deck, {"section_budgets": {}, "title": None})
    assert deck["sections"][1]["budget_min"] != 20.0 and deck["title"] == "Renamed"
    with pytest.raises(ValueError):
        apply_settings(deck, {"theme": "comic-sans"})
    with pytest.raises(ValueError):
        build_deck_dir(authored, tmp_path / "x", theme="nope")


def test_schema_1_decks_are_upgraded(authored, tmp_path):
    deck = build_deck_dir(authored, tmp_path / "deck")
    for s in deck["slides"]:  # simulate a deck written before schema 2
        s.pop("source_notes"), s.pop("time_marker")
        s["time_min"] = None
    deck["schema"] = 1
    apply_settings(deck, {})
    assert deck["schema"] == 2 and all("source_notes" in s and s["time_min"] for s in deck["slides"])


def test_looks_match_the_web_player():
    core = (REPO_ROOT / "app" / "js" / "core.js").read_text(encoding="utf-8")
    js = re.findall(r'L\("([a-z-]+)", "([^"]+)", (\d+|null)', core)
    expected = [(look["id"], look["label"], str(look["slide"])) for look in LOOKS] + [("pptx", THEMES["pptx"], "null")]
    assert js == expected
    modes = re.findall(r'\{ id: "([a-z-]+)", label: "([^"]+)" \}', core)
    assert modes == [(k, v) for k, v in STYLES.items() if k not in THEMES]
    css = (REPO_ROOT / "app" / "css" / "themes.css").read_text(encoding="utf-8")
    for theme in THEMES:
        assert f'[data-theme="{theme}"]' in css


def test_template_is_carried_into_the_deck(tmp_path):
    from deckforge.builder import theme_css

    logo = tmp_path / "logo.png"
    Image.new("RGBA", (300, 100), (255, 103, 31, 255)).save(logo)
    w = DeckWriter("Dark", theme_colors={"dk1": "0B1020", "lt1": "F5F7FF", "accent1": "22D3EE"},
                   major_font="Inter", minor_font="Lato", dark_template=True, master_logo=logo)
    w.title_slide("Hello", "World")
    deck = build_deck_dir(w.save(tmp_path / "dark.pptx"), tmp_path / "deck", theme="pptx")
    src = deck["source_theme"]
    assert (src["background"], src["dark"], src["title_color"], src["body_color"]) == ("#0B1020", True, "#F5F7FF", "#F5F7FF")
    assert (src["title_font"], src["body_font"]) == ("Inter", "Lato")
    assert src["logo"]["src"] == "images/template-logo.png" and (tmp_path / "deck" / src["logo"]["src"]).is_file()
    css = theme_css(deck)
    for line in ("color-scheme: dark;", "--pp-bg: #0B1020;", "--pp-text: #F5F7FF;", "--pp-title: #F5F7FF;",
                 '--pp-major: "Inter";', '--pp-minor: "Lato";'):
        assert line in css
    assert deck["slides"][0]["background"] is None


def test_time_overrides(authored, tmp_path):
    # markers (1 + 2 + 3 min) + an edit of 4 min fit in 12; the remaining suggestions shrink around them
    deck = build_deck_dir(authored, tmp_path / "deck", max_minutes=12)
    deck["slides"][2]["time_override"] = 4.0
    apply_settings(deck)
    s = deck["slides"][2]
    assert (s["time_min"], s["time_source"]) == (4.0, "edited")
    assert {x["time_source"] for x in deck["slides"] if x["index"] not in (0, 1, 2, 6)} == {"scaled"}
    assert sum(x["time_min"] for x in deck["slides"]) <= 12 + 1e-9
    deck["slides"][2]["time_override"] = None
    apply_settings(deck)
    assert deck["slides"][2]["time_source"] in ("suggested", "scaled")
