"""Tests for the ten example presentations and the demo pages (one per sample-deck look)."""

from __future__ import annotations

import json
import re

import pytest

from deckforge.demo import VARIANTS, build_demo_pages
from deckforge.examples import EXAMPLES, build_examples, extract_handcrafted_slides
from deckforge.paths import deck_path
from deckforge.pptx_parser import parse_pptx
from deckforge.styling import LOOKS

from conftest import REPO_ROOT


def test_handcrafted_deck_extraction():
    slides = extract_handcrafted_slides(deck_path("index.html"))
    assert len(slides) == 18
    assert slides[0]["title"] == "All Teach All Learn"
    assert slides[3]["title"] == "lumenJourney" and slides[3]["image"] == "assets/shots/lumen-overview.png"
    assert slides[13]["title"] == 'One Syllable "ma". Four Different Words.'
    assert all(s["notes"] for s in slides)
    assert slides[1]["bullets"][0].startswith("The Connecting Thread (3 min):")
    assert "<" not in slides[0]["notes"]  # HTML stripped


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("examples")
    return out, build_examples(out)


def test_build_examples(built):
    out, summaries = built
    assert [s["id"] for s in summaries] == [e["id"] for e in EXAMPLES]
    assert [s["theme"] for s in summaries] == [e["theme"] for e in EXAMPLES]
    by_id = {s["id"]: s for s in summaries}
    assert by_id["all-teach-all-learn"]["slides"] == 18
    assert [x["name"] for x in by_id["all-teach-all-learn"]["sections"]] == [
        "Opening", "Part I · Clinical & Enterprise Work", "Part II · After-Hours R&D Lab", "Takeaways & Q&A",
    ]  # fmt: skip
    assert round(by_id["clinical-data-standards-101"]["aspect"], 2) == 1.33
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert [s["path"] for s in index] == [f"examples/{e['id']}" for e in EXAMPLES]
    assert len(EXAMPLES) == 10
    for ex in EXAMPLES:
        parsed = parse_pptx(out / ex["id"] / "source.pptx")
        assert parsed.core["author"] == "Ana Lima"
        assert parsed.sections, ex["id"]


def test_examples_show_recreate_notes_and_timing(built):
    out, summaries = built
    by_id = {s["id"]: s for s in summaries}
    # the current talk is recreated as a journey: exactly the original 18 looks in order
    deck = json.loads((out / "all-teach-all-learn" / "deck.json").read_text(encoding="utf-8"))
    assert [s["look"] for s in deck["slides"]] == [look["id"] for look in LOOKS]
    # every recreate mode is demonstrated
    assert {"journey", "acme-template", "pptx"} <= {s["theme"] for s in summaries}
    assert len({s["theme"] for s in summaries}) == 10
    # decks without notes get them written; authored notes are kept
    for deck_id in ("sprint-42-review", "user-research-findings", "onboarding-week-one"):
        assert by_id[deck_id]["notes_written"] == by_id[deck_id]["slides"], deck_id
    assert by_id["all-teach-all-learn"]["notes_written"] == 0
    assert 0 < by_id["survival-analysis-workshop"]["notes_written"] < by_id["survival-analysis-workshop"]["slides"]
    assert by_id["town-hall-2026"]["notes_mode"] == "all"
    # maximum time respected
    for deck_id, cap in (("user-research-findings", 8), ("town-hall-2026", 15)):
        assert by_id[deck_id]["max_minutes"] == cap and by_id[deck_id]["duration_min"] <= cap


def test_examples_cover_every_layout(built):
    out, _ = built
    layouts = set()
    for ex in EXAMPLES:
        deck = json.loads((out / ex["id"] / "deck.json").read_text(encoding="utf-8"))
        layouts |= {s["layout"] for s in deck["slides"]}
    assert layouts == {"title", "section", "bullets", "split", "image", "table", "statement"}


def test_committed_examples_match_the_schema():
    from deckforge.schema import validate_deck

    for ex in EXAMPLES:
        folder = REPO_ROOT / "examples" / ex["id"]
        deck = json.loads((folder / "deck.json").read_text(encoding="utf-8"))
        assert validate_deck(deck) == [], ex["id"]
        assert (folder / "theme.css").is_file()


def test_committed_examples_are_present():
    index = json.loads((REPO_ROOT / "examples" / "index.json").read_text(encoding="utf-8"))
    assert [s["id"] for s in index] == [e["id"] for e in EXAMPLES]
    for item in index:
        folder = REPO_ROOT / item["path"]
        deck = json.loads((folder / "deck.json").read_text(encoding="utf-8"))
        assert (folder / "deck.js").is_file() and (folder / "source.pptx").is_file()
        for slide in deck["slides"]:
            for img in slide["images"]:
                assert (folder / img["src"]).is_file()


def test_build_demo_pages(tmp_path):
    pages = build_demo_pages(tmp_path)
    assert [p.name for p in pages] == [f"{t}.html" for t, _, _ in VARIANTS] + ["index.html"]
    assert [s for _, s, _ in VARIANTS] == list(range(1, 19))  # one demo per sample-deck slide
    for (theme, slide, _), page in zip(VARIANTS, pages):
        text = page.read_text(encoding="utf-8")
        config = json.loads(re.search(r"DECKFORGE_CONFIG = (\{.*\});", text).group(1))
        assert config["theme"] == theme and config["demo"] is True
        assert config["examples"] == [f"examples/{e['id']}" for e in EXAMPLES]
        assert f"slide {slide}" in text
    gallery = pages[-1].read_text(encoding="utf-8")
    assert gallery.count("data-variant=") == 18


def test_committed_demo_pages_are_up_to_date(tmp_path):
    for page in build_demo_pages(tmp_path):
        committed = REPO_ROOT / "demo" / page.name
        assert committed.read_text(encoding="utf-8") == page.read_text(encoding="utf-8"), page.name
