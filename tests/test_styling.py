"""Unit tests for looks, recreate modes, suggested timing and generated notes."""

from __future__ import annotations

import pytest

from deckforge.styling import (
    LOOK_IDS,
    LOOKS,
    MODES,
    STYLES,
    THEMES,
    assign_looks,
    fit_times,
    generate_notes,
    suggest_minutes,
)


def _slide(layout="bullets", title="T", **kw):
    base = {"index": 0, "layout": layout, "title": title, "subtitle": "", "lede": "", "bullets": [],
            "captions": [], "tables": [], "images": []}
    return {**base, **kw}


def test_one_look_per_sample_slide():
    assert [look["slide"] for look in LOOKS] == list(range(1, 19))
    assert len(set(LOOK_IDS)) == 18
    assert set(THEMES) == set(LOOK_IDS) | {"pptx"}
    assert set(STYLES) == set(THEMES) | set(MODES) == set(THEMES) | {"journey", "acme-template"}


def test_journey_follows_the_sample_deck():
    eighteen = [_slide() for _ in range(18)]
    assert assign_looks("journey", eighteen) == LOOK_IDS  # 18 slides -> exactly the talk's sequence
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


def test_suggest_minutes_grows_with_content_and_notes():
    empty = suggest_minutes(_slide("statement"))
    few = suggest_minutes(_slide(bullets=[{"text": "one", "level": 0}]))
    many = suggest_minutes(_slide(bullets=[{"text": f"point number {i} with detail", "level": 0} for i in range(6)]))
    table = suggest_minutes(_slide("table", tables=[{"header": True, "rows": [[{"text": "x"}] * 4] * 8}]))
    assert empty < few < many and table > few
    talky = suggest_minutes(_slide(bullets=[{"text": "one", "level": 0}]), "word " * 390)  # 3 min of speech
    assert talky == 3.0
    assert suggest_minutes(_slide(), "word " * 5000) == 10.0  # capped
    assert all(v * 4 == int(v * 4) for v in (empty, few, many, table))  # quarter minutes


def test_fit_times():
    assert fit_times([(None, 2.0), (1.0, 3.0)], None) == ([2.0, 1.0], ["suggested", "marker"])
    assert fit_times([(None, 2.0), (1.0, 3.0)], 10) == ([2.0, 1.0], ["suggested", "marker"])
    times, sources = fit_times([(None, 4.0), (None, 4.0), (2.0, 1.0)], 6)  # markers kept, rest shrinks
    assert times == [2.0, 2.0, 2.0] and sources == ["scaled", "scaled", "marker"]
    times, sources = fit_times([(None, 4.0), (5.0, 1.0)], 3)  # markers alone exceed: scale all
    assert sum(times) <= 3 and sources == ["scaled", "scaled"]
    assert fit_times([], 5) == ([], [])


def test_generate_notes_per_layout():
    sections = [{"name": "Intro", "slides": [0, 1]}, {"name": "Results", "slides": [2, 3]}]
    slides = [
        _slide("title", "Quarterly Review", subtitle="Q3"),
        _slide(title="Agenda", lede="Three things.", bullets=[{"text": "Context: why", "level": 0}, {"text": "Plan", "level": 0}]),
        _slide("section", "Results", index=2, subtitle="What changed"),
        _slide("table", "KPIs", index=3, tables=[{"header": True, "rows": [[{"text": "KPI"}, {"text": "Value"}], [{"text": "a"}, {"text": "1"}]]}],
               images=[{"alt": "chart.png"}]),
    ]
    notes = [generate_notes(s, next_slide=slides[i + 1] if i + 1 < len(slides) else None, sections=sections,
                            slides=slides, deck_title="Deck", author="Ana Lima") for i, s in enumerate(slides)]
    assert notes[0].splitlines() == [
        "Welcome everyone — I am Ana Lima. Today: Quarterly Review — Q3.",
        "We will go through 2 parts: Intro and Results.",
        "Say when you will take questions.",
        "Transition → Agenda.",
    ]
    assert "Key message: Three things." in notes[1] and "Cover 2 points: Context and Plan." in notes[1]
    assert notes[2].startswith("Section 2 of 2: Results.\nFrame it as: What changed.\nIn this part: KPIs.")
    assert "The table has 1 rows across 2 columns (KPI, Value)" in notes[3]
    assert "Point to the visual and say what the audience should notice." in notes[3]  # filename alt ignored
    assert notes[3].endswith("Close: thank the audience and invite questions.")
