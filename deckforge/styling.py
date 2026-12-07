"""Looks, recreate modes, generated speaker notes and suggested timing.

*Looks* are the visual languages of the 18 slides of the handcrafted sample deck
(``deck/index.html``) plus ``pptx`` (the colours/fonts of the imported file itself).
*Recreate modes* assign a look per slide:

* a single look for every slide;
* ``acme-template`` — the corporate template of sample slides 1–3 (cover for title,
  section and statement slides, agenda for agenda-like slides, content for the rest);
* ``journey`` — morph through all 18 looks in order, like the sample talk.

Keep ``LOOKS`` in sync with ``app/js/core.js`` (a test checks this).
"""

from __future__ import annotations

import math
import re
from typing import Any, Iterable, Sequence

LOOKS: list[dict[str, Any]] = [
    {"id": "acme-cover", "label": "Acme Cover", "slide": 1, "source": "All Teach All Learn (cover)"},
    {"id": "acme-agenda", "label": "Acme Agenda", "slide": 2, "source": "Agenda"},
    {"id": "acme-content", "label": "Acme Content", "slide": 3, "source": "How Every Project Connects"},
    {"id": "lumen-paper", "label": "Lumen Paper", "slide": 4, "source": "lumenJourney"},
    {"id": "lumen-day", "label": "Lumen Day", "slide": 5, "source": "taiga — Two Voices, One System"},
    {"id": "neue-bridge", "label": "Neue Bridge", "slide": 6, "source": "teal → teal_neue → BlockR → tealdeck"},
    {"id": "neue-light", "label": "Neue Light", "slide": 7, "source": "teal_neue"},
    {"id": "neue-dark", "label": "Neue Dark", "slide": 8, "source": "BlockR"},
    {"id": "neue-emerald", "label": "Neue Emerald", "slide": 9, "source": "tealdeck"},
    {"id": "lumen-quant", "label": "Lumen Quant", "slide": 10, "source": "QuantSkill"},
    {"id": "lab-divider", "label": "Lab Divider", "slide": 11, "source": "After-Hours R&D Lab"},
    {"id": "lab-twilight", "label": "Lab Twilight", "slide": 12, "source": "WorldWrapped"},
    {"id": "lumen-polyglot", "label": "Lumen Polyglot", "slide": 13, "source": "PolyglotR"},
    {"id": "acontecer-dusk", "label": "aconteceR Dusk", "slide": 14, "source": "One Syllable “ma”"},
    {"id": "stage-amber", "label": "Stage Amber", "slide": 15, "source": "RockShiny + Creator"},
    {"id": "golden-hour", "label": "Golden Hour", "slide": 16, "source": "Everyday R Apps"},
    {"id": "finale", "label": "Finale", "slide": 17, "source": "One Codebase. Any Screen."},
    {"id": "qa-playground", "label": "Q&A Playground", "slide": 18, "source": "Questions & Live Playground"},
]
LOOK_IDS = [look["id"] for look in LOOKS]

# Every look a slide can carry (the 18 sample-deck looks + the file's own template).
THEMES: dict[str, str] = {look["id"]: look["label"] for look in LOOKS}
THEMES["pptx"] = "Original PPTX template"

MODES: dict[str, str] = {
    "journey": "Journey — morph through all 18 looks",
    "acme-template": "Acme template (sample slides 1–3)",
}
# Values accepted as a deck's style ("theme" setting).
STYLES: dict[str, str] = {**MODES, **THEMES}
DEFAULT_THEME = "neue-light"

NOTES_MODES = {
    "missing": "Keep existing notes, write the missing ones",
    "all": "Write new notes for every slide",
    "off": "Keep notes as they are",
}

_AGENDA_RE = re.compile(r"\b(agenda|contents|outline|overview|today)\b", re.IGNORECASE)


def assign_looks(style: str, slides: Sequence[dict[str, Any]]) -> list[str]:
    """Return the look of every slide for a style (a look id or a recreate mode)."""
    n = len(slides)
    if style in THEMES:
        return [style] * n
    if style == "journey":
        if n <= 1:
            return LOOK_IDS[:n]
        return [LOOK_IDS[round(i * (len(LOOK_IDS) - 1) / (n - 1))] for i in range(n)]
    if style == "acme-template":
        looks = []
        for s in slides:
            if s["layout"] in ("title", "section", "statement"):
                looks.append("acme-cover")
            elif _AGENDA_RE.search(s.get("title") or ""):
                looks.append("acme-agenda")
            else:
                looks.append("acme-content")
        return looks
    raise ValueError(f"Unknown style: {style!r}")


# --- suggested timing ---------------------------------------------------------------------

_BASE_MIN = {"title": 0.75, "section": 0.5, "statement": 0.75, "bullets": 1.0, "split": 1.25, "image": 1.0, "table": 1.5}
SPEAKING_WPM = 130


def _words(text: str) -> int:
    return len(re.findall(r"\w+", text or ""))


def slide_text(slide: dict[str, Any]) -> str:
    parts = [slide.get("title", ""), slide.get("subtitle", ""), slide.get("lede", "")]
    parts += [b["text"] for b in slide.get("bullets", [])]
    parts += slide.get("captions", [])
    for table in slide.get("tables", []):
        parts += [c["text"] for row in table["rows"] for c in row]
    return "\n".join(p for p in parts if p)


def suggest_minutes(slide: dict[str, Any], source_notes: str = "") -> float:
    """Suggest a target time for a slide from its content and (author-written) notes."""
    bullets = slide.get("bullets", [])
    top = sum(1 for b in bullets if b.get("level", 0) == 0)
    cells = sum(len(row) for t in slide.get("tables", []) for row in t["rows"])
    minutes = _BASE_MIN.get(slide.get("layout", "bullets"), 1.0)
    minutes += 0.2 * top + 0.1 * (len(bullets) - top) + 0.03 * cells
    minutes += 0.3 * max(0, len(slide.get("images", [])) - 1)
    minutes += _words(slide_text(slide)) / 220  # reading/explaining on-slide text
    if source_notes.strip():
        minutes = max(minutes, _words(source_notes) / SPEAKING_WPM)
    minutes = min(10.0, max(0.25, minutes))
    return math.ceil(minutes * 4) / 4  # quarter minutes


def fit_times(
    pairs: Iterable[tuple[float | None, float]], max_minutes: float | None
) -> tuple[list[float], list[str]]:
    """Combine author markers and suggestions, scaling down to respect ``max_minutes``.

    ``pairs`` are ``(marker_minutes or None, suggested_minutes)``. Markers win; when the
    total exceeds the maximum, suggested times shrink first, then everything.
    Returns ``(minutes, sources)`` with sources ``marker|suggested|scaled``.
    """
    pairs = list(pairs)
    base = [m if m is not None else s for m, s in pairs]
    sources = ["marker" if m is not None else "suggested" for m, _ in pairs]
    total = sum(base)
    if not max_minutes or total <= max_minutes or not pairs:
        return base, sources
    fixed = sum(m for m, _ in pairs if m is not None)
    flexible = sum(s for m, s in pairs if m is None)
    if flexible and fixed < max_minutes:
        factor, scale_all = (max_minutes - fixed) / flexible, False
    else:
        factor, scale_all = max_minutes / total, True
    out = []
    for i, (m, s) in enumerate(pairs):
        if m is not None and not scale_all:
            out.append(m)
            continue
        out.append(max(0.05, math.floor((base[i] * factor) * 20) / 20))
        sources[i] = "scaled"
    return out, sources


# --- generated speaker notes -------------------------------------------------------------

_FILENAME_RE = re.compile(r"\.\w{2,4}$")
_LABEL_RE = re.compile(r"^([^:]{2,60}?):\s+")


def _point(text: str) -> str:
    match = _LABEL_RE.match(text)
    if match:
        return match.group(1)
    words = text.split()
    return " ".join(words[:9]) + ("…" if len(words) > 9 else "")


def _join(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def generate_notes(
    slide: dict[str, Any],
    *,
    next_slide: dict[str, Any] | None,
    sections: Sequence[dict[str, Any]],
    slides: Sequence[dict[str, Any]] = (),
    deck_title: str,
    author: str = "",
) -> str:
    """Write presenter notes for a slide from its content (deterministic, offline)."""
    title = (slide.get("title") or "").strip()
    subtitle = (slide.get("subtitle") or "").strip().replace("\n", " · ")
    layout = slide.get("layout")
    lines: list[str] = []
    if layout == "title":
        intro = f"Welcome everyone{f' — I am {author}' if author else ''}."
        lines.append(f"{intro} Today: {title or deck_title}{f' — {subtitle}' if subtitle else ''}.")
        names = [s["name"] for s in sections]
        if len(names) > 1:
            lines.append(f"We will go through {len(names)} parts: {_join(names)}.")
        lines.append("Say when you will take questions.")
    elif layout == "section":
        number = next((i + 1 for i, s in enumerate(sections) if slide["index"] in s["slides"]), None)
        lines.append(f"Section {number} of {len(sections)}: {title}." if number else f"New section: {title}.")
        if subtitle:
            lines.append(f"Frame it as: {subtitle}.")
        section = next((s for s in sections if slide["index"] in s["slides"]), None)
        upcoming = [
            slides[i]["title"]
            for i in (section["slides"] if section else [])
            if i > slide["index"] and i < len(slides) and slides[i].get("title")
        ]
        if upcoming:
            lines.append(f"In this part: {_join(upcoming[:4])}.")
    elif layout == "statement":
        quoted = title if title[:1] in "\"“'‘" else f"“{title}”"
        lines.append(f"Pause on {quoted}{'' if quoted[-2:-1] in '.!?' else '.'}{f' {subtitle}.' if subtitle else ''} Let it land before moving on.")
    else:
        lines.append(f"{title}." if title else "Walk through this slide.")
        if slide.get("lede"):
            lines.append(f"Key message: {slide['lede'].strip()}")
        points = [_point(b["text"]) for b in slide.get("bullets", []) if b.get("level", 0) == 0]
        if points:
            lines.append(f"Cover {len(points)} point{'s' if len(points) > 1 else ''}: {_join(points)}.")
        for table in slide.get("tables", []):
            rows = table["rows"]
            header = [c["text"] for c in rows[0]] if table.get("header") and rows else []
            body = len(rows) - (1 if header else 0)
            cols = max((len(r) for r in rows), default=0)
            what = f" ({', '.join(h for h in header if h)})" if header else ""
            lines.append(f"The table has {body} rows across {cols} columns{what}; call out the row that matters most.")
        alts = [i["alt"] for i in slide.get("images", []) if i.get("alt") and not _FILENAME_RE.search(i["alt"])]
        if alts:
            lines.append(f"Point to the visual: {_join(alts[:3])}.")
        elif slide.get("images"):
            lines.append("Point to the visual and say what the audience should notice.")
        for caption in slide.get("captions", [])[:1]:
            lines.append(f"Mention: {caption}")
    if next_slide is not None:
        nxt = (next_slide.get("title") or "").strip()
        lines.append(f"Transition → {nxt}." if nxt else "Transition to the next slide.")
    else:
        lines.append("Close: thank the audience and invite questions.")
    return "\n".join(lines)
