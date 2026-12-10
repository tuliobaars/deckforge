"""Turn a parsed .pptx into a *deck*: the JSON document rendered by the web player.

A deck folder contains ``deck.json`` (canonical), ``deck.js`` (the same data wrapped so
pages opened from ``file://`` can load it with a ``<script>`` tag) and ``images/``.

Deck schema (``schema: 2``)::

    {
      "schema": 2, "id": "...", "title": "...", "subtitle": "...", "author": "...",
      "theme": "journey",                   # style: a look id or a recreate mode (styling.STYLES)
      "source_theme": {...},                # colours/fonts extracted from the .pptx
      "aspect": 1.7778, "duration_min": 18.0, "max_minutes": 20 | null,
      "settings": {...},                    # theme, title, notes, max_minutes, section_budgets
      "sections": [{"name": "...", "slides": [0, 1], "budget_min": 3.0}],
      "slides": [{
        "index": 0, "layout": "title|section|bullets|split|image|table|statement",
        "look": "acme-cover",               # visual language of this slide
        "title": "...", "subtitle": "...", "lede": "...",
        "bullets": [{"text": "...", "level": 0}], "captions": ["..."],
        "tables": [{"header": true, "rows": [[{"text": "", "colspan": 1, "rowspan": 1}]]}],
        "images": [{"src": "images/x.png", "alt": "...", "width": 800, "height": 600}],
        "notes": "...", "notes_auto": false, "notes_edited": false,
        "source_notes": "...", "original_notes": "...", "source_index": 1,
        "time_min": 2.0, "time_marker": null, "time_suggested": 2.0,
        "time_source": "marker|suggested|scaled", "section": "..."
      }]
    }

Speaker notes may start with a timing marker such as ``[2 min]`` or ``[time: 1.5 min]``;
it sets the slide's target time and is removed from the notes. Slides without a marker
get a suggested time (see :mod:`deckforge.styling`); ``max_minutes`` caps the total.
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Mapping

from .pptx_parser import ParsedPresentation, Slide, TextBlock, parse_pptx
from .styling import (
    DEFAULT_THEME,
    MODES,
    NOTES_MODES,
    STYLES,
    THEMES,
    assign_looks,
    fit_times,
    generate_notes,
    suggest_minutes,
)

SCHEMA_VERSION = 2
__all__ = ["DEFAULT_THEME", "MODES", "NOTES_MODES", "STYLES", "THEMES", "apply_settings", "build_deck", "build_deck_dir"]

_BROWSER_IMAGES = {"png", "jpg", "jpeg", "gif", "svg", "webp", "bmp", "avif"}
_CONVERTIBLE_IMAGES = {"tif", "tiff"}
_TIME_RE = re.compile(
    r"^\s*\[(?:time:\s*)?(\d+(?:[.,]\d+)?)\s*(?:min|mins|minutes|m)\]\s*", re.IGNORECASE
)


def split_timing(notes: str) -> tuple[float | None, str]:
    """Extract a leading ``[N min]`` marker from speaker notes."""
    match = _TIME_RE.match(notes or "")
    if not match:
        return None, notes or ""
    return float(match.group(1).replace(",", ".")), notes[match.end() :].strip()


def _paragraph_items(blocks: list[TextBlock]) -> list[dict[str, Any]]:
    return [
        {"text": p.text.strip(), "level": p.level}
        for block in blocks
        for p in block.paragraphs
        if p.text.strip()
    ]


def _layout(slide: Slide, payload: dict[str, Any]) -> str:
    name = slide.layout.lower()
    if "title slide" in name:
        return "title"
    if "section" in name:
        return "section"
    if payload["tables"]:
        return "table"
    if payload["images"]:
        return "split" if payload["bullets"] or payload["lede"] else "image"
    if payload["bullets"]:
        return "bullets"
    if slide.index == 1 and payload["subtitle"]:
        return "title"
    return "statement"  # title (+ short subtitle) only


def _slide_payload(slide: Slide, images: list[dict[str, Any]]) -> dict[str, Any]:
    subtitles = [t for t in slide.texts if t.role == "subtitle"]
    bodies = [t for t in slide.texts if t.role == "body"]
    free = [t for t in slide.texts if t.role == "text"]

    # Free text boxes (not placeholders) are classified by position: above the main
    # content (body placeholder, tables, pictures) they read as a lede, below as captions.
    # Without any main content they are the slide's bullets, or a statement's subtitle.
    lede_blocks: list[TextBlock] = []
    caption_blocks: list[TextBlock] = []
    bullet_blocks: list[TextBlock] = bodies
    statement_blocks: list[TextBlock] = []
    anchors = [b.box.top for b in bodies] + [t.box.top for t in slide.tables] + [i.box.top for i in slide.images]
    content_top = min((top for top in anchors if top is not None), default=None)
    if bodies or slide.tables or slide.images:
        for block in free:
            if content_top is not None and block.box.top is not None and block.box.top < content_top:
                lede_blocks.append(block)
            else:
                caption_blocks.append(block)
    elif sum(len(b.paragraphs) for b in free) <= 2:
        statement_blocks = free
    else:
        bullet_blocks = free

    time_min, notes = split_timing(slide.notes)
    tables = [
        {
            "header": table.first_row_is_header,
            "rows": [
                [
                    {"text": c.text, "colspan": c.col_span, "rowspan": c.row_span}
                    for c in row
                    if not c.is_spanned
                ]
                for row in table.rows
            ],
        }
        for table in slide.tables
    ]
    payload: dict[str, Any] = {
        "title": slide.title or "",
        "subtitle": "\n".join(t.text for t in subtitles + statement_blocks).strip(),
        "lede": "\n".join(t.text for t in lede_blocks).strip(),
        "bullets": _paragraph_items(bullet_blocks),
        "captions": [t.text.strip() for t in caption_blocks if t.text.strip()],
        "tables": tables,
        "images": images,
        "notes": notes,
        "time_min": time_min,
        "section": slide.section,
    }
    payload["layout"] = _layout(slide, payload)
    if payload["layout"] in ("section", "title") and not payload["subtitle"] and payload["bullets"]:
        payload["subtitle"] = "\n".join(b["text"] for b in payload["bullets"])
        payload["bullets"] = []
    return payload


def _web_images(slide: Slide, deck_dir: Path) -> list[dict[str, Any]]:
    """Move a slide's extracted images into ``deck_dir/images`` in a browser format."""
    out = []
    for img in slide.images:
        if not img.saved_path:
            continue
        src = Path(img.saved_path)
        ext = img.ext.lower()
        supported = ext in _BROWSER_IMAGES
        if ext in _CONVERTIBLE_IMAGES:
            try:
                from PIL import Image as PILImage

                target = deck_dir / "images" / (src.stem + ".png")
                with PILImage.open(src) as im:
                    im.save(target, "PNG")
                src.unlink()
                src, supported = target, True
            except Exception:  # keep the original; the player shows a placeholder
                supported = False
        out.append(
            {
                "src": f"images/{src.name}",
                "alt": img.alt_text,
                "width": img.width_px,
                "height": img.height_px,
                "supported": supported,
            }
        )
    return out


def _template_payload(template: Any) -> dict[str, Any]:
    """Master background, text styles and logo, as stored in ``source_theme``."""
    if template is None:
        return {"background": None, "dark": False, "title_color": None, "body_color": None,
                "title_font": None, "body_font": None, "logo": None}
    logo = None
    if template.logo and template.logo.image.saved_path:
        ext = Path(template.logo.image.saved_path).suffix.lstrip(".").lower()
        if ext in _BROWSER_IMAGES:
            logo = {
                "src": f"images/{Path(template.logo.image.saved_path).name}",
                "left": round(template.logo.left, 4), "top": round(template.logo.top, 4),
                "width": round(template.logo.width, 4), "height": round(template.logo.height, 4),
            }
    return {
        "background": template.background,
        "dark": template.dark,
        "title_color": template.title_color,
        "body_color": template.body_color,
        "title_font": template.title_font,
        "body_font": template.body_font,
        "logo": logo,
    }


def _derive_sections(slides: list[dict[str, Any]], parsed: ParsedPresentation) -> list[dict[str, Any]]:
    """Sections from the .pptx; else one per "Section Header" slide; else a single one."""
    sections: list[dict[str, Any]] = []
    if any(s.get("section") for s in slides):
        for i, s in enumerate(slides):
            name = s.get("section") or "Untitled section"
            if not sections or sections[-1]["name"] != name:
                sections.append({"name": name, "slides": []})
            sections[-1]["slides"].append(i)
        return sections
    for i, s in enumerate(slides):
        if s["layout"] == "section":
            sections.append({"name": s["title"] or f"Section {len(sections) + 1}", "slides": []})
        elif not sections:
            sections.append({"name": "Opening", "slides": []})
        sections[-1]["slides"].append(i)
    if len(sections) == 1:
        sections[0]["name"] = parsed.core.get("title") or "Presentation"
    return sections


def apply_settings(deck: dict[str, Any], settings: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """(Re)apply user settings: style, title, notes, maximum time and section budgets.

    ``settings`` keys (all optional, merged into ``deck["settings"]``):

    * ``theme`` — a look id or a recreate mode (``journey``, ``acme-template``)
    * ``title``
    * ``notes`` — ``missing`` (default), ``all`` or ``off`` (see ``NOTES_MODES``)
    * ``max_minutes`` — cap for the total time (``0``/``None`` = no cap)
    * ``section_budgets`` — ``{section name: minutes}`` overrides
    """
    merged = {**deck.get("settings", {}), **{k: v for k, v in (settings or {}).items() if v is not None}}
    if "max_minutes" in (settings or {}) and not (settings or {})["max_minutes"]:
        merged.pop("max_minutes", None)
    theme = merged.get("theme", deck.get("theme", DEFAULT_THEME))
    if theme not in STYLES:
        raise ValueError(f"Unknown theme: {theme!r} (choose from {', '.join(STYLES)})")
    notes_mode = merged.get("notes", "missing")
    if notes_mode not in NOTES_MODES:
        raise ValueError(f"Unknown notes mode: {notes_mode!r} (choose from {', '.join(NOTES_MODES)})")
    max_minutes = merged.get("max_minutes")
    if max_minutes is not None:
        max_minutes = float(max_minutes)
        if max_minutes <= 0:
            raise ValueError("max_minutes must be positive")
        merged["max_minutes"] = max_minutes
    budgets = {str(k): float(v) for k, v in merged.get("section_budgets", {}).items()}
    if any(v < 0 for v in budgets.values()):
        raise ValueError("Section budgets must be zero or positive")

    slides = deck["slides"]
    deck.setdefault("theme_css", "theme.css" if deck.get("source_theme") else None)
    for s in slides:  # decks written before schema 2
        s.setdefault("source_index", s["index"] + 1)
        s.setdefault("source_notes", s.get("notes", ""))
        s.setdefault("original_notes", s["source_notes"])
        s.setdefault("time_marker", s.get("time_min"))
    for i, (s, look) in enumerate(zip(slides, assign_looks(theme, slides, deck.get("source_theme")))):
        s["look"] = look
        # Notes edited by the presenter always win over generated ones.
        write = not s.get("notes_edited") and (
            notes_mode == "all" or (notes_mode == "missing" and not s["source_notes"].strip())
        )
        if write:
            s["notes"] = generate_notes(
                s,
                next_slide=slides[i + 1] if i + 1 < len(slides) else None,
                prev_slide=slides[i - 1] if i > 0 else None,
                sections=deck["sections"],
                slides=slides,
                deck_title=deck.get("source_title") or deck["title"],
                author=deck.get("author", ""),
            )
        else:
            s["notes"] = s["source_notes"]
        s["notes_auto"] = write
        s["time_suggested"] = suggest_minutes(s, s["source_notes"])
    # A time set by hand (time_override) acts like a marker and wins over suggestions.
    fixed = [s.get("time_override") if s.get("time_override") is not None else s["time_marker"] for s in slides]
    minutes, sources = fit_times(zip(fixed, (s["time_suggested"] for s in slides)), max_minutes)
    for s, m, src in zip(slides, minutes, sources):
        if src == "marker" and s.get("time_override") is not None:
            src = "edited"
        s["time_min"], s["time_source"] = round(m, 2), src

    deck["theme"] = theme
    deck["title"] = merged.get("title") or deck.get("source_title") or deck["title"]
    deck["max_minutes"] = max_minutes
    deck.pop("default_slide_min", None)
    for section in deck["sections"]:
        natural = sum(slides[i]["time_min"] for i in section["slides"])
        section["budget_min"] = round(budgets.get(section["name"], natural), 2)
    deck["duration_min"] = round(sum(s["budget_min"] for s in deck["sections"]), 2)
    deck["schema"] = SCHEMA_VERSION
    deck["settings"] = merged
    return deck


def build_deck(
    parsed: ParsedPresentation,
    deck_dir: str | Path,
    *,
    deck_id: str,
    theme: str = DEFAULT_THEME,
    title: str | None = None,
    notes: str = "missing",
    max_minutes: float | None = None,
) -> dict[str, Any]:
    """Build the deck dict from a parsed presentation whose images were extracted to
    ``deck_dir/images`` (see :func:`build_deck_dir`). Hidden slides are skipped."""
    deck_dir = Path(deck_dir)
    visible = [s for s in parsed.slides if not s.hidden]
    slides = []
    for position, slide in enumerate(visible):
        payload = _slide_payload(slide, _web_images(slide, deck_dir))
        payload["source_notes"] = payload["notes"]
        payload["original_notes"] = payload["notes"]
        payload["time_marker"] = payload["time_min"]
        slides.append({"index": position, "source_index": slide.index, **payload})

    cover = slides[0] if slides else {}
    theme_obj = parsed.theme
    template = parsed.template
    for slide_payload, slide in zip(slides, visible):
        slide_payload["background"] = slide.background
    source_title = parsed.core.get("title") or cover.get("title") or deck_id
    deck: dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "id": deck_id,
        "title": source_title,
        "source_title": source_title,
        "subtitle": cover.get("subtitle", "") if cover.get("layout") == "title" else "",
        "author": parsed.core.get("author") or "",
        "aspect": round(parsed.slide_width / parsed.slide_height, 4)
        if parsed.slide_width and parsed.slide_height
        else round(16 / 9, 4),
        "source_theme": {
            "name": theme_obj.name,
            "colors": theme_obj.colors,
            "major_font": theme_obj.major_font.latin,
            "minor_font": theme_obj.minor_font.latin,
            **_template_payload(template),
        }
        if theme_obj
        else None,
        "source": {
            "filename": Path(parsed.source).name,
            "slides_total": len(parsed.slides),
            "hidden_skipped": len(parsed.slides) - len(visible),
        },
        "sections": [],
        "slides": slides,
        "settings": {},
        "theme_css": "theme.css" if theme_obj else None,
    }
    deck["sections"] = _derive_sections(slides, parsed)
    for section in deck["sections"]:
        for i in section["slides"]:
            slides[i]["section"] = section["name"]
    return apply_settings(deck, {"theme": theme, "title": title, "notes": notes, "max_minutes": max_minutes})


def theme_css(deck: dict[str, Any]) -> str:
    """CSS for the "Original PPTX template" look: the extracted colours and fonts as
    ``--pp-*`` custom properties, scoped to this deck (``[data-deck="<id>"]``)."""
    src = deck.get("source_theme") or {}
    lines = [
        f"/* DeckForge · template extracted from {deck.get('source', {}).get('filename', 'the .pptx')}"
        f" (theme {json.dumps(src.get('name'))}). Generated — do not edit. */",
        f'[data-theme="pptx"][data-deck="{deck["id"]}"] {{',
    ]
    if src.get("dark"):
        lines.append("  color-scheme: dark;")
    for slot, value in (src.get("colors") or {}).items():
        lines.append(f"  --pp-{slot}: {value};")
    for key, var in (("background", "--pp-bg"), ("body_color", "--pp-text"), ("title_color", "--pp-title")):
        if src.get(key):
            lines.append(f"  {var}: {src[key]};")
    for key, fallback, var in (("title_font", "major_font", "--pp-major"), ("body_font", "minor_font", "--pp-minor")):
        font = src.get(key) or src.get(fallback)
        if font:
            lines.append(f"  {var}: {json.dumps(font)};")
    lines.append("}")
    return "\n".join(lines) + "\n"


def write_deck(deck: dict[str, Any], deck_dir: str | Path) -> Path:
    """Write ``deck.json``, ``deck.js`` and ``theme.css`` into ``deck_dir``; returns the JSON path."""
    deck_dir = Path(deck_dir)
    deck_dir.mkdir(parents=True, exist_ok=True)
    if deck.get("theme_css"):
        (deck_dir / deck["theme_css"]).write_text(theme_css(deck), encoding="utf-8")
    text = json.dumps(deck, ensure_ascii=False, indent=1)
    (deck_dir / "deck.json").write_text(text + "\n", encoding="utf-8")
    (deck_dir / "deck.js").write_text(
        "(window.DECKFORGE_DECKS = window.DECKFORGE_DECKS || []).push(" + text + ");\n",
        encoding="utf-8",
    )
    return deck_dir / "deck.json"


def read_deck(deck_dir: str | Path) -> dict[str, Any]:
    return json.loads((Path(deck_dir) / "deck.json").read_text(encoding="utf-8"))


def build_deck_dir(
    pptx: str | Path,
    deck_dir: str | Path,
    *,
    deck_id: str | None = None,
    theme: str = DEFAULT_THEME,
    title: str | None = None,
    notes: str = "missing",
    max_minutes: float | None = None,
) -> dict[str, Any]:
    """Parse ``pptx`` and write a complete deck folder (deck.json, deck.js, images/)."""
    deck_dir = Path(deck_dir)
    if theme not in STYLES:
        raise ValueError(f"Unknown theme: {theme!r} (choose from {', '.join(STYLES)})")
    if notes not in NOTES_MODES:
        raise ValueError(f"Unknown notes mode: {notes!r}")
    images = deck_dir / "images"
    if images.exists():
        shutil.rmtree(images)
    with tempfile.TemporaryDirectory() as tmp:
        parsed = parse_pptx(pptx, image_dir=tmp)
        images.mkdir(parents=True)
        for img in Path(tmp).iterdir():
            shutil.move(str(img), images / img.name)
        for slide in parsed.slides:
            for img in slide.images:
                if img.saved_path:
                    img.saved_path = str(images / Path(img.saved_path).name)
        for template in parsed.templates:
            if template.logo and template.logo.image.saved_path:
                template.logo.image.saved_path = str(images / Path(template.logo.image.saved_path).name)
        deck = build_deck(
            parsed, deck_dir, deck_id=deck_id or deck_dir.name, theme=theme, title=title,
            notes=notes, max_minutes=max_minutes,
        )
    write_deck(deck, deck_dir)
    return deck
