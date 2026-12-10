"""Looks, recreate modes (incl. template matching), the thesaurus, AutoNotes and timing."""

from __future__ import annotations

import json
import re

import pytest

from deckforge.styling import (
    LOOK_IDS,
    LOOK_PALETTES,
    LOOKS,
    MODES,
    STYLES,
    THEMES,
    THESAURUS_FILE,
    assign_looks,
    concepts_in,
    fit_times,
    generate_notes,
    key_phrase,
    match_look,
    slide_concepts,
    stem,
    suggest_minutes,
    thesaurus,
)

from conftest import REPO_ROOT


def _slide(layout="bullets", title="T", **kw):
    base = {"index": 0, "layout": layout, "title": title, "subtitle": "", "lede": "", "bullets": [],
            "captions": [], "tables": [], "images": []}
    return {**base, **kw}


def _b(*texts, level=0):
    return [{"text": t, "level": level} for t in texts]


# --- looks and recreate modes -------------------------------------------------------------


def test_one_look_per_sample_slide():
    assert [look["slide"] for look in LOOKS] == list(range(1, 19))
    assert len(set(LOOK_IDS)) == 18
    assert set(THEMES) == set(LOOK_IDS) | {"pptx"}
    assert set(MODES) == {"journey", "acme-template", "match"}
    assert set(STYLES) == set(THEMES) | set(MODES)


def test_palettes_match_the_css():
    css = (REPO_ROOT / "app" / "css" / "themes.css").read_text(encoding="utf-8")
    found: dict[str, dict[str, str]] = {}
    for selectors, body in re.findall(r'((?:\[data-theme="[a-z-]+"\],?\s*)+)\{([^}]*)\}', css):
        values = dict(re.findall(r"--(bg|ink|accent|accent-2|accent-3):\s*(#[0-9a-fA-F]{6})", body))
        for look in re.findall(r'data-theme="([a-z-]+)"', selectors):
            found.setdefault(look, {}).update(values)
    for look, (bg, ink, a1, a2, a3) in LOOK_PALETTES.items():
        assert found[look] == {"bg": bg, "ink": ink, "accent": a1, "accent-2": a2, "accent-3": a3}, look


def test_journey_follows_the_sample_deck():
    assert assign_looks("journey", [_slide() for _ in range(18)]) == LOOK_IDS
    five = assign_looks("journey", [_slide() for _ in range(5)])
    assert five[0] == "acme-cover" and five[-1] == "qa-playground" and len(set(five)) == 5
    assert assign_looks("journey", [_slide()]) == ["acme-cover"]
    assert assign_looks("journey", []) == []


def test_acme_template_and_single_looks():
    slides = [_slide("title"), _slide(title="Agenda"), _slide(title="Today's outline"), _slide("table"),
              _slide("section"), _slide("statement"), _slide("image")]
    assert assign_looks("acme-template", slides) == [
        "acme-cover", "acme-agenda", "acme-agenda", "acme-content", "acme-cover", "acme-cover", "acme-content",
    ]  # fmt: skip
    assert assign_looks("golden-hour", slides) == ["golden-hour"] * len(slides)
    with pytest.raises(ValueError):
        assign_looks("comic", slides)


@pytest.mark.parametrize(
    ("colors", "background", "expected"),
    [
        ({"accent1": "#FF671F", "accent2": "#EB3300"}, "#FFFFFF", "acme-content"),   # orange on white
        ({"accent1": "#0E8F83", "accent2": "#3A62C9"}, "#F3F5F6", "neue-bridge"),    # clinical teal on light
        ({"accent1": "#6366F1", "accent2": "#A855F7"}, "#0B0D1A", "lumen-quant"),    # indigo on near-black
        ({"accent1": "#F59E0B", "accent2": "#FF7A45"}, "#F6E8CF", "golden-hour"),    # amber on warm cream
        ({"accent1": "#1DB954", "accent2": "#06B6D4"}, "#111827", "lab-divider"),    # green/cyan on navy
    ],
)
def test_match_look_picks_the_closest_look(colors, background, expected):
    theme = {"colors": {"lt1": "#FFFFFF", **colors}, "background": background}
    assert match_look(theme) == expected
    assert assign_looks("match", [_slide(), _slide()], theme) == [expected, expected]


def test_match_look_without_a_theme():
    assert match_look(None) == "neue-light"
    assert match_look({"colors": {}}) == "neue-light"


# --- thesaurus ----------------------------------------------------------------------------


def test_thesaurus_file():
    data = json.loads(THESAURUS_FILE.read_text(encoding="utf-8"))
    assert len(data["concepts"]) >= 15
    for name, entry in data["concepts"].items():
        assert entry["words"] and entry["tip"][-1] in ".?" and entry["label"], name
    for kind, options in data["phrases"].items():
        assert len(options) >= 3, kind


def test_stemming_and_synonyms():
    assert stem("risks") == stem("risk") and stem("shipped") == stem("ship") and stem("priorities") == stem("priority")
    assert stem("planned") == "plan" and stem("called") == "call" and stem("class") == "class"
    # different words, same concept
    for text in ("Open risks", "Main concerns", "Blockers we hit", "A growing backlog"):
        assert "risk" in concepts_in(text), text
    assert "agenda" in concepts_in("What we will cover")           # multi-word phrase
    assert "growth" in concepts_in("Adoption keeps compounding")
    assert "decline" in concepts_in("Support tickets per team down 31%")


def test_slide_concepts_weight_the_title():
    slide = _slide(title="Risks and mitigations", bullets=_b("Validation backlog: add reviewers", "Legacy macros"))
    concepts = slide_concepts(slide)
    assert concepts[0][0] == "risk" and concepts[0][1] >= 5
    assert slide_concepts(_slide(title="Hello"))[:1] == []


# --- AutoNotes ------------------------------------------------------------------------------


def _notes(slides, sections, i, author="Ana Lima"):
    return generate_notes(slides[i], next_slide=slides[i + 1] if i + 1 < len(slides) else None,
                          prev_slide=slides[i - 1] if i else None, sections=sections, slides=slides,
                          deck_title="Deck", author=author).splitlines()


@pytest.fixture
def talk():
    sections = [{"name": "Intro", "slides": [0, 1]}, {"name": "Results", "slides": [2, 3, 4, 5]}]
    slides = [
        _slide("title", "Quarterly Review", subtitle="Q3"),
        _slide(title="Agenda", index=1, lede="Three things.", bullets=_b("Context: why it matters now", "Plan")
               + _b("with owners", level=1)),
        _slide("section", "Results", index=2, subtitle="What changed"),
        _slide("table", "KPIs against targets", index=3, tables=[{"header": True, "rows": [
            [{"text": "KPI", "colspan": 1}, {"text": "Target", "colspan": 1}, {"text": "Actual", "colspan": 1}],
            [{"text": "Adoption", "colspan": 1}, {"text": "450", "colspan": 1}, {"text": "530", "colspan": 1}],
            [{"text": "Total", "colspan": 2}, {"text": "530", "colspan": 1}]]}],
               images=[{"alt": "chart.png"}], captions=["Source: finance"]),
        _slide(title="Adoption keeps growing", index=4, lede="Growth came from self-service.",
               bullets=_b("Teams onboarded: 530 (+23% QoQ)", "Support tickets per team down 31%")),
        _slide("statement", "Questions?", index=5, subtitle="Thank you"),
    ]
    return slides, sections


def test_title_and_section_notes(talk):
    slides, sections = talk
    assert _notes(slides, sections, 0) == [
        "• Welcome everyone and introduce yourself (Ana Lima).",
        "• Today: Quarterly Review — Q3.",
        "• Roadmap — 2 parts: Intro and Results.",
        "• Say when you will take questions.",
        "• Next: “Agenda” — Three things.",
    ]
    section = _notes(slides, sections, 2)
    assert section[:3] == [
        "• Section 2 of 2: Results — What changed.",
        "• Close “Intro” in one sentence: Agenda.",
        "• In this section: KPIs against targets, Adoption keeps growing and Questions?.",
    ]
    assert section[3] == "• Theme of this part: goals and results."  # concepts of the upcoming slides


def test_content_notes_use_full_phrases_and_neighbours(talk):
    slides, sections = talk
    agenda = _notes(slides, sections, 1)
    assert agenda[0].endswith("Three things.") and agenda[0].startswith("• ")
    assert agenda[1:4] == ["  – Context — why it matters now", "  – Plan", "      · with owners"]
    assert "• Tip: Say roughly how long each part takes so people can pace themselves." in agenda
    table = _notes(slides, sections, 3)
    assert table[1:3] == ["  – Adoption — Target 450, Actual 530", "  – Total — Actual 530"]  # merged cell aligned
    assert "say what the audience should notice." in table[3]     # filename alt text ignored
    assert "• Source: finance." in table
    assert "• Opens “Results”." in table
    assert "• Tip: Say how success will be measured." in table  # KPIs *against targets*: goals


def test_notes_stress_figures_link_shared_themes_and_call_back(talk):
    slides, sections = talk
    growth = _notes(slides, sections, 4)
    assert "• Stress the numbers: Teams onboarded +23%; tickets per team down 31%." in growth
    link = next(line for line in growth if "“KPIs against targets”" in line and "(same thread:" in line)
    assert "results" in link                                         # shared meaning, different words
    assert growth[-2].startswith("• Tip: Name the driver behind the growth")
    closing = _notes(slides, sections, 5)
    assert closing[0] == "• Pause on “Questions?” and let it land."
    assert closing[-1] == "• Close: thank the audience and invite questions."
    assert "• Tip: Invite questions and repeat each one before answering." in closing


def test_callback_to_an_earlier_slide_on_the_same_concept():
    sections = [{"name": "All", "slides": list(range(4))}]
    slides = [
        _slide(title="Open risks", index=0, bullets=_b("Validation backlog", "Legacy macros")),
        _slide(title="Timeline", index=1, bullets=_b("March milestone")),
        _slide(title="Intro to the demo", index=2, bullets=_b("Live walkthrough")),
        _slide(title="Remaining concerns", index=3, bullets=_b("Single point of failure", "Flaky tests")),
    ]
    lines = _notes(slides, sections, 3)
    assert "• Callback: slide 1, “Open risks”, was also about risks." in lines


def test_lead_in_phrases_vary_between_slides():
    sections = [{"name": "All", "slides": list(range(5))}]
    slides = [_slide(title=f"Slide {i}", index=i, bullets=_b("a", "b")) for i in range(5)]
    firsts = {_notes(slides, sections, i)[-1].split(" “")[0] for i in range(4)}
    assert len(firsts) >= 3  # "Next:", "Up next:", "Coming up:", "Then:"


def test_key_phrase():
    assert key_phrase(None) == ""
    assert key_phrase(_slide(lede="Growth came from self-service.")) == "Growth came from self-service"
    assert key_phrase(_slide(bullets=_b("Speed: Waiting breaks focus"))) == "Speed — Waiting breaks focus"
    assert key_phrase(_slide(captions=["Illustrative figures.", "Teams by region. Illustrative figures."])) == "Teams by region"
    long = key_phrase(_slide(lede="word " * 60))
    assert long.endswith("…") and len(long) <= 91


# --- timing -------------------------------------------------------------------------------


def test_suggest_minutes_grows_with_content_and_notes():
    empty = suggest_minutes(_slide("statement"))
    few = suggest_minutes(_slide(bullets=_b("one")))
    many = suggest_minutes(_slide(bullets=_b(*[f"point number {i} with detail" for i in range(6)])))
    table = suggest_minutes(_slide("table", tables=[{"header": True, "rows": [[{"text": "x"}] * 4] * 8}]))
    assert empty < few < many and table > few
    assert suggest_minutes(_slide(bullets=_b("one")), "word " * 390) == 3.0  # 3 min of speech
    assert suggest_minutes(_slide(), "word " * 5000) == 10.0               # capped
    assert all(v * 4 == int(v * 4) for v in (empty, few, many, table))


def test_fit_times():
    assert fit_times([(None, 2.0), (1.0, 3.0)], None) == ([2.0, 1.0], ["suggested", "marker"])
    times, sources = fit_times([(None, 4.0), (None, 4.0), (2.0, 1.0)], 6)
    assert times == [2.0, 2.0, 2.0] and sources == ["scaled", "scaled", "marker"]
    times, sources = fit_times([(None, 4.0), (5.0, 1.0)], 3)
    assert sum(times) <= 3 and sources == ["scaled", "scaled"]
    assert fit_times([], 5) == ([], [])


def test_thesaurus_is_cached():
    assert thesaurus() is thesaurus()
