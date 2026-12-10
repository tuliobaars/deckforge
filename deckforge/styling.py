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

import colorsys
import json
import math
import re
from functools import lru_cache
from pathlib import Path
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
DEFAULT_THEME = "neue-light"

# Every look a slide can carry (the 18 sample-deck looks + the file's own template).
THEMES: dict[str, str] = {look["id"]: look["label"] for look in LOOKS}
THEMES["pptx"] = "Original PPTX template"

MODES: dict[str, str] = {
    "journey": "Journey — morph through all 18 looks",
    "acme-template": "Acme template (sample slides 1–3)",
    "match": "Match my template — closest of the 18 looks",
}

# Core colours of each look (kept identical to app/css/themes.css; a test checks this):
# background, ink, accent, accent-2, accent-3.
LOOK_PALETTES: dict[str, tuple[str, str, str, str, str]] = {
    "acme-cover": ("#2b3036", "#ffffff", "#ff671f", "#eb3300", "#ff9e1b"),
    "acme-agenda": ("#ffffff", "#101820", "#ff671f", "#6c1d45", "#0e8f83"),
    "acme-content": ("#ffffff", "#101820", "#ff671f", "#eb3300", "#ff9e1b"),
    "lumen-paper": ("#f8f7f3", "#1c1b18", "#0a62c9", "#7c3aed", "#e85d26"),
    "lumen-day": ("#fbfbfd", "#1d1d1f", "#0071e3", "#7c3aed", "#0e8f83"),
    "neue-bridge": ("#f3f6f6", "#0f1720", "#0e8f83", "#3a62c9", "#7650b6"),
    "neue-light": ("#f3f5f6", "#0f1720", "#0e8f83", "#3a62c9", "#b4572c"),
    "neue-dark": ("#0c1116", "#edf2f6", "#22b8a8", "#60a5fa", "#f59e0b"),
    "neue-emerald": ("#091214", "#eef7f6", "#10b981", "#0ea5e9", "#a78bfa"),
    "lumen-quant": ("#080915", "#f4f5fc", "#6366f1", "#a855f7", "#ec4899"),
    "lab-divider": ("#111827", "#f3f8f7", "#1db954", "#06b6d4", "#8b5cf6"),
    "lab-twilight": ("#111827", "#f3f8f7", "#1db954", "#06b6d4", "#8b5cf6"),
    "lumen-polyglot": ("#f6e7dc", "#271520", "#ea580c", "#db2777", "#7c3aed"),
    "acontecer-dusk": ("#201835", "#f6f1ff", "#ffb224", "#ff4d79", "#bf5af2"),
    "stage-amber": ("#0b0d14", "#eef0f6", "#f5a524", "#ff375f", "#38bdf8"),
    "golden-hour": ("#f6e8cf", "#2b1e0f", "#f59e0b", "#ff7a45", "#d97706"),
    "finale": ("#07090f", "#f6f7fb", "#ff671f", "#7c3aed", "#10b981"),
    "qa-playground": ("#07090f", "#f6f7fb", "#ff671f", "#7c3aed", "#10b981"),
}


def _hls(hex_color: str) -> tuple[float, float, float]:
    r, g, b = (int(hex_color.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return colorsys.rgb_to_hls(r, g, b)


def _hue_distance(a: str, b: str) -> float:
    """0 (same hue) … 1 (opposite hues); greys count as far from any hue."""
    ha, _, sa = _hls(a)
    hb, _, sb = _hls(b)
    if sa < 0.12 or sb < 0.12:
        return 0.6
    d = abs(ha - hb)
    return min(d, 1 - d) * 2


def match_look(source_theme: dict[str, Any] | None) -> str:
    """The sample-deck look closest to an imported template (background lightness first,
    then the accent hues). Falls back to the default look without a theme."""
    if not source_theme or not source_theme.get("colors"):
        return DEFAULT_THEME
    colors = source_theme["colors"]
    bg = source_theme.get("background") or colors.get("lt1") or "#ffffff"
    accents = [colors.get(k) for k in ("accent1", "accent2") if colors.get(k)]
    best, best_score = DEFAULT_THEME, float("inf")
    for look in LOOK_IDS:  # sample-deck order breaks ties deterministically
        p_bg, _, p_acc, p_acc2, p_acc3 = LOOK_PALETTES[look]
        score = 3.0 * abs(_hls(bg)[1] - _hls(p_bg)[1])
        if accents:
            score += min(_hue_distance(accents[0], c) for c in (p_acc, p_acc2))
        if len(accents) > 1:
            score += 0.5 * min(_hue_distance(accents[1], c) for c in (p_acc, p_acc2, p_acc3))
        if score < best_score - 1e-9:
            best, best_score = look, score
    return best
# Values accepted as a deck's style ("theme" setting).
STYLES: dict[str, str] = {**MODES, **THEMES}

NOTES_MODES = {
    "missing": "Keep existing notes, write the missing ones",
    "all": "Write new notes for every slide",
    "off": "Keep notes as they are",
}

_AGENDA_RE = re.compile(r"\b(agenda|contents|outline|overview|today)\b", re.IGNORECASE)


def assign_looks(
    style: str, slides: Sequence[dict[str, Any]], source_theme: dict[str, Any] | None = None
) -> list[str]:
    """Return the look of every slide for a style (a look id or a recreate mode)."""
    n = len(slides)
    if style in THEMES:
        return [style] * n
    if style == "match":
        return [match_look(source_theme)] * n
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


def _table_points(table: dict[str, Any], index: int = 0) -> list[str]:
    rows = table["rows"]
    if not rows:
        return []
    header = _cells(rows[0]) if table.get("header") else []
    body = rows[1:] if header else rows
    lines = []
    if header:
        what = _join([h for h in header[1:] if h]) or "the values"
        lines.append(f"{BULLET} {_phrase('table', index)} {what} by {header[0] or 'row'} ({len(body)} rows).")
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


# --- thesaurus: concepts with words of similar meaning --------------------------------

THESAURUS_FILE = Path(__file__).resolve().parent / "data" / "thesaurus.json"
_WORD_RE = re.compile(r"[a-z0-9&+]+(?:[-'][a-z0-9]+)*")


def stem(word: str) -> str:
    """A light English stemmer: enough to match 'risks'/'risk', 'shipped'/'ship'."""
    w = word.lower()
    for suffix, repl in (("ations", "ate"), ("ation", "ate"), ("ies", "y"), ("ied", "y"), ("ings", ""), ("ing", ""),
                         ("ed", ""), ("es", ""), ("s", ""), ("ly", "")):
        if len(w) > len(suffix) + 2 and w.endswith(suffix) and not w.endswith("ss"):
            w = w[: -len(suffix)] + repl
            # shipped -> ship, planned -> plan (but keep "ll"/"ss"/"zz": called -> call)
            if suffix in ("ed", "ing", "ings") and len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiouylsz":
                w = w[:-1]
            return w
    return w


@lru_cache(maxsize=1)
def thesaurus() -> dict[str, Any]:
    """Load the concept thesaurus (deckforge/data/thesaurus.json) and index it by stem."""
    data = json.loads(THESAURUS_FILE.read_text(encoding="utf-8"))
    single: dict[str, set[str]] = {}
    phrases: list[tuple[str, str]] = []
    for concept, entry in data["concepts"].items():
        for word in entry["words"]:
            w = word.lower()
            if " " in w:
                phrases.append((w, concept))
            else:
                single.setdefault(stem(w), set()).add(concept)
    return {**data, "_single": single, "_phrases": phrases}


def concepts_in(text: str) -> dict[str, int]:
    """Concept hit counts in a piece of text (stems + multi-word phrases)."""
    th = thesaurus()
    low = (text or "").lower()
    hits: dict[str, int] = {}
    for phrase, concept in th["_phrases"]:
        if phrase in low:
            hits[concept] = hits.get(concept, 0) + 1
    for word in _WORD_RE.findall(low):
        for concept in th["_single"].get(stem(word), ()):
            hits[concept] = hits.get(concept, 0) + 1
    return hits


def slide_concepts(slide: dict[str, Any]) -> list[tuple[str, float]]:
    """Concepts a slide is about, strongest first (title ×3, lede/subtitle ×2, rest ×1)."""
    score: dict[str, float] = {}
    parts = [(slide.get("title", ""), 3.0), (slide.get("lede", ""), 2.0), (slide.get("subtitle", ""), 2.0)]
    parts += [(b["text"], 1.0) for b in slide.get("bullets", [])]
    parts += [(c, 1.0) for c in slide.get("captions", [])]
    for table in slide.get("tables", []):
        if table.get("rows"):
            parts.append((" ".join(c["text"] for c in table["rows"][0]), 1.0))
    for text, weight in parts:
        for concept, n in concepts_in(text).items():
            score[concept] = score.get(concept, 0.0) + weight * min(n, 2)
    return sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))


def _label(concept: str) -> str:
    return thesaurus()["concepts"][concept]["label"]


def _phrase(kind: str, index: int) -> str:
    options = thesaurus()["phrases"][kind]
    return options[index % len(options)]


def _main_concepts(slide: dict[str, Any], minimum: float = 2.0) -> list[str]:
    return [c for c, sc in slide_concepts(slide) if sc >= minimum]


def _shared(a: dict[str, Any] | None, b: dict[str, Any] | None) -> list[str]:
    if not a or not b:
        return []
    mine = _main_concepts(a)
    theirs = {c for c, _ in slide_concepts(b)}
    return [c for c in mine if c in theirs]


_FIGURE_RE = re.compile(r"[−+\-]?\d[\d.,]*\s?(?:%|×|x\b|pp\b)|[−+\-]\d[\d.,]*")
_ANY_NUMBER_RE = re.compile(r"\d[\d.,]*")


def _figure(text: str) -> str | None:
    """A compact figure with its context: 'Teams onboarded +23%', 'tickets per team down 31%'.

    Only figures that carry a change count: signed numbers, ×-factors, or numbers in a
    sentence with a growth/decline word (found through the thesaurus)."""
    clean = _clean(text)
    trend = concepts_in(clean)
    has_trend = bool(trend.get("growth") or trend.get("decline"))
    match = None
    for m in _FIGURE_RE.finditer(clean):
        if m.group(0).strip()[:1] in "+−-" or "×" in m.group(0) or has_trend:
            match = m
            break
    if match is None and has_trend:
        match = _ANY_NUMBER_RE.search(clean)
    if match is None:
        return None
    label = _LABEL_RE.match(clean)
    figure = match.group(0).strip()
    if label and match.start() > label.end(1):
        context = label.group(1)
    else:
        before = [w for w in clean[: match.start()].split() if w not in ("—", "–", "-")][-4:]
        context = " ".join(before).rstrip(":—-– ")
    after = [w.rstrip(".,;)") for w in clean[match.end() :].split()[:1]]
    if after and after[0].isalpha() and (not any(c in figure for c in "%×") or concepts_in(after[0]).keys() & {"growth", "decline", "speed"}):
        figure += " " + after[0]
    return _clean(f"{context} {figure}") or None


def _numbers_to_stress(slide: dict[str, Any]) -> list[str]:
    """Compact figures worth stressing (percentages, ×-factors, numbers with a trend)."""
    out: list[str] = []
    for text in [slide.get("lede", "")] + [b["text"] for b in slide.get("bullets", [])]:
        fig = _figure(text) if text else None
        if fig and fig not in out:
            out.append(fig)
    return out[:3]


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
    index = int(slide.get("index", 0))
    main = _main_concepts(slide)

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
        upcoming = [slides[i] for i in (section["slides"] if section else [])
                    if i > index and i < len(slides) and slides[i].get("title")]
        if upcoming:
            out.append(f"{BULLET} In this section: {_join([u['title'] for u in upcoming[:4]])}.")
            themes = []
            for u in upcoming:
                themes += [c for c in _main_concepts(u) if c not in themes]
            if themes:
                out.append(f"{BULLET} Theme of this part: {_join([_label(c) for c in themes[:2]])}.")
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
            out.append(f"{BULLET} {_phrase('key', index)} {_sentence(lede)}")
        elif top and title:
            out.append(f"{BULLET} {title}: {_sentence(_point(top[0]['text']))}" if len(top) == 1
                       else f"{BULLET} {title} — {len(top)} {_phrase('points', index)}")
        elif title and not (slide.get("tables") or slide.get("images")):
            out.append(f"{BULLET} {_sentence(title)}")
        if len(top) > 1 or (lede and top):
            for b in points[:8]:
                prefix = SUB if b.get("level", 0) == 0 else "      ·"
                out.append(f"{prefix} {_point(b['text'])}")
        for table in slide.get("tables", []):
            out.extend(_table_points(table, index))
        stress = _numbers_to_stress(slide)
        if stress:
            out.append(f"{BULLET} Stress the numbers: {'; '.join(stress)}.")
        alts = [_clean(i["alt"]) for i in slide.get("images", []) if i.get("alt") and not _FILENAME_RE.search(i["alt"])]
        if alts:
            out.append(f"{BULLET} {_phrase('visual', index)} {_join(alts[:3])}.")
        elif slide.get("images"):
            out.append(f"{BULLET} {_phrase('visual', index)} say what the audience should notice.")
        for caption in slide.get("captions", [])[:1]:
            label = "Source" if caption.lower().startswith(("source", "illustrative")) else "Note"
            text = caption.split(":", 1)[1] if caption.lower().startswith("source:") else caption
            out.append(f"{BULLET} {label}: {_sentence(text.strip())}")
        if prev_slide is not None and prev_slide.get("layout") not in ("title", "section"):
            shared = _shared(slide, prev_slide)
            thread = f" (same thread: {_join([_label(c) for c in shared[:2]])})" if shared else ""
            out.append(f"{BULLET} {_phrase('link', index)} {_ref(prev_slide)}{thread}.")
        elif prev_slide is not None and prev_slide.get("layout") == "section" and section:
            out.append(f"{BULLET} Opens “{section['name']}”.")
        # A callback to an earlier (non-adjacent) slide about the same thing, found by meaning
        # (the same primary concept, however it was worded); agenda slides mention everything.
        if main and slides:
            for earlier in reversed(slides[: max(0, index - 1)]):
                if earlier.get("layout") in ("title", "section") or not earlier.get("title"):
                    continue
                theirs = _main_concepts(earlier)
                if theirs and theirs[0] == main[0] and "agenda" not in theirs[:1]:
                    out.append(f"{BULLET} Callback: slide {earlier['index'] + 1}, “{_clean(earlier['title'])}”, "
                               f"was also about {_label(main[0])}.")
                    break

    if main and layout not in ("title", "section"):
        out.append(f"{BULLET} Tip: {thesaurus()['concepts'][main[0]]['tip']}")
    if next_slide is not None:
        out.append(f"{BULLET} {_phrase('next', index)} {_ref(next_slide)}.")
    else:
        out.append(f"{BULLET} Close: thank the audience and invite questions.")
    return "\n".join(out)
