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
#
# Notes are short bullet points written from the slide's own content *and* its context:
# the previous slide (to link back), the next slide (to set up the transition) and the
# section it belongs to. Each bullet is a full phrase taken from the slide, never a
# truncated fragment, so the presenter can read them at a glance and edit them freely.

BULLET = "•"
SUB = "  –"
_FILENAME_RE = re.compile(r"\.\w{2,4}$")
_LABEL_RE = re.compile(r"^([^:]{2,60}?):\s+(.+)$", re.DOTALL)


def _clean(text: str) -> str:
    return " ".join((text or "").split())


def _brief(text: str, limit: int = 90) -> str:
    """Shorten at a word boundary (whole words only) and drop trailing punctuation."""
    text = _clean(text).rstrip(" .;:,")
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:–—-")
    return cut + "…"


def _sentence(text: str) -> str:
    text = _clean(text)
    if not text:
        return ""
    return text if text[-1] in ".!?…”\"" else text + "."


def _point(text: str) -> str:
    """A bullet as a readable phrase: 'Label: detail' becomes 'Label — detail'."""
    match = _LABEL_RE.match(_clean(text))
    if match:
        return f"{match.group(1)} — {match.group(2)}"
    return _clean(text)


def _join(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _cells(row: Sequence[dict[str, Any]]) -> list[str]:
    """Row text with merged (colspan) cells expanded so columns line up with the header."""
    out: list[str] = []
    for cell in row:
        out.append(_clean(cell.get("text", "")))
        out.extend([""] * (int(cell.get("colspan", 1) or 1) - 1))
    return out


_NUMERIC_RE = re.compile(r"^[−+\-~≈<>±$€£]*\d")


def _row_text(label: str, header: Sequence[str], cells: Sequence[str]) -> str:
    """'Europe — Q2 210, Q3 248' for numbers; 'PLAT-318 — Summary: Loader; Status: Done' for text."""
    values = [(h, v) for h, v in zip(header, cells) if v] if header else [("", v) for v in cells if v]
    if not values:
        return label
    if all(_NUMERIC_RE.match(v) for _, v in values):
        return f"{label} — " + ", ".join(f"{h} {v}".strip() for h, v in values)
    return f"{label} — " + "; ".join(f"{h}: {v}" if h else v for h, v in values)


_DISCLAIMER_RE = re.compile(r"\s*\b(illustrative|example) (figures|data)\.?", re.IGNORECASE)


def key_phrase(slide: dict[str, Any] | None) -> str:
    """The single most informative line of a slide (lede, subtitle, first point, caption)."""
    if not slide:
        return ""
    for candidate in (slide.get("lede"), slide.get("subtitle")):
        if candidate and _clean(candidate):
            return _brief(candidate)
    for bullet in slide.get("bullets", []):
        if bullet.get("level", 0) == 0 and _clean(bullet["text"]):
            return _brief(_point(bullet["text"]))
    for caption in slide.get("captions", []):
        text = _DISCLAIMER_RE.sub("", caption).strip()
        if text and not text.lower().startswith("source"):
            return _brief(text)
    for table in slide.get("tables", []):
        rows = table["rows"][1:] if table.get("header") else table["rows"]
        header = _cells(table["rows"][0]) if table.get("header") and table["rows"] else []
        if rows:
            cells = _cells(rows[0])
            return _brief(_row_text(cells[0], header[1:], cells[1:]))
    return ""


def _ref(slide: dict[str, Any] | None) -> str:
    """'“Title” — key phrase' for links to the previous / next slide."""
    if not slide:
        return ""
    title = _clean(slide.get("title") or "") or "the next slide"
    phrase = key_phrase(slide)
    return f"“{title}”" + (f" — {phrase}" if phrase and phrase != title else "")


def _table_points(table: dict[str, Any]) -> list[str]:
    rows = table["rows"]
    if not rows:
        return []
    header = _cells(rows[0]) if table.get("header") else []
    body = rows[1:] if header else rows
    lines = []
    if header:
        what = _join([h for h in header[1:] if h]) or "the values"
        lines.append(f"{BULLET} Walk the table: {what} by {header[0] or 'row'} ({len(body)} rows).")
    shown = body if len(body) <= 4 else body[:3]
    for row in shown:
        cells = _cells(row)
        if not cells or not cells[0]:
            continue
        lines.append(f"{SUB} {_row_text(cells[0], header[1:], cells[1:])}")
    if len(body) > len(shown):
        more = len(body) - len(shown)
        lines.append(f"{SUB} …and {more} more row{'s' if more > 1 else ''} — pick the one that matters most.")
    return lines


def _section_of(slide: dict[str, Any], sections: Sequence[dict[str, Any]]) -> tuple[int, dict[str, Any] | None]:
    for i, s in enumerate(sections):
        if slide.get("index") in s["slides"]:
            return i, s
    return -1, None


def generate_notes(
    slide: dict[str, Any],
    *,
    next_slide: dict[str, Any] | None,
    sections: Sequence[dict[str, Any]],
    slides: Sequence[dict[str, Any]] = (),
    deck_title: str,
    author: str = "",
    prev_slide: dict[str, Any] | None = None,
) -> str:
    """Write bullet-point presenter notes for a slide from its content and its neighbours."""
    title = _clean(slide.get("title") or "")
    subtitle = _clean((slide.get("subtitle") or "").replace("\n", " · "))
    layout = slide.get("layout")
    s_idx, section = _section_of(slide, sections)
    out: list[str] = []

    if layout == "title":
        out.append(f"{BULLET} Welcome everyone{f' and introduce yourself ({author})' if author else ''}.")
        out.append(f"{BULLET} Today: {title or deck_title}{f' — {subtitle}' if subtitle else ''}.")
        names = [s["name"] for s in sections]
        if len(names) > 1:
            out.append(f"{BULLET} Roadmap — {len(names)} parts: {_join(names)}.")
        out.append(f"{BULLET} Say when you will take questions.")
    elif layout == "section":
        out.append(f"{BULLET} Section {s_idx + 1} of {len(sections)}: {title}{f' — {subtitle}' if subtitle else ''}.")
        if s_idx > 0:
            prev_section = sections[s_idx - 1]
            covered = [slides[i]["title"] for i in prev_section["slides"] if i < len(slides) and slides[i].get("title")
                       and slides[i].get("layout") not in ("section", "title")][:3]
            if covered:
                out.append(f"{BULLET} Close “{prev_section['name']}” in one sentence: {_join(covered)}.")
        upcoming = [slides[i]["title"] for i in (section["slides"] if section else [])
                    if i > slide.get("index", 0) and i < len(slides) and slides[i].get("title")]
        if upcoming:
            out.append(f"{BULLET} In this section: {_join(upcoming[:4])}.")
    elif layout == "statement":
        quoted = title if title[:1] in "\"“'‘" else f"“{title}”"
        out.append(f"{BULLET} Pause on {quoted} and let it land.")
        if subtitle:
            out.append(f"{BULLET} {_sentence(subtitle)}")
        if prev_slide is not None and prev_slide.get("layout") not in ("title",):
            out.append(f"{BULLET} It sums up {_ref(prev_slide)}.")
    else:
        lede = _clean(slide.get("lede") or "")
        points = [b for b in slide.get("bullets", []) if _clean(b["text"])]
        top = [b for b in points if b.get("level", 0) == 0]
        if lede:
            out.append(f"{BULLET} Key message: {_sentence(lede)}")
        elif top and title:
            out.append(f"{BULLET} {title}: {_sentence(_point(top[0]['text']))}" if len(top) == 1 else f"{BULLET} {title} — {len(top)} points to make:")
        elif title and not (slide.get("tables") or slide.get("images")):
            out.append(f"{BULLET} {_sentence(title)}")
        if len(top) > 1 or (lede and top):
            for b in points[:8]:
                prefix = SUB if b.get("level", 0) == 0 else "      ·"
                out.append(f"{prefix} {_point(b['text'])}")
        for table in slide.get("tables", []):
            out.extend(_table_points(table))
        alts = [_clean(i["alt"]) for i in slide.get("images", []) if i.get("alt") and not _FILENAME_RE.search(i["alt"])]
        if alts:
            out.append(f"{BULLET} Show the visual: {_join(alts[:3])}.")
        elif slide.get("images"):
            out.append(f"{BULLET} Show the visual and say what the audience should notice.")
        for caption in slide.get("captions", [])[:1]:
            label = "Source" if caption.lower().startswith(("source", "illustrative")) else "Note"
            text = caption.split(":", 1)[1] if caption.lower().startswith("source:") else caption
            out.append(f"{BULLET} {label}: {_sentence(text.strip())}")
        if prev_slide is not None and prev_slide.get("layout") not in ("title", "section"):
            out.append(f"{BULLET} Link back to {_ref(prev_slide)}.")
        elif prev_slide is not None and prev_slide.get("layout") == "section" and section:
            out.append(f"{BULLET} Opens “{section['name']}”.")

    if next_slide is not None:
        out.append(f"{BULLET} Next: {_ref(next_slide)}.")
    else:
        out.append(f"{BULLET} Close: thank the audience and invite questions.")
    return "\n".join(out)
