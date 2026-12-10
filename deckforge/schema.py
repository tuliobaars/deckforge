"""JSON Schema of a DeckForge deck (``deck.json``, schema version 2).

``deck_schema()`` builds the schema from the same constants the builder uses (looks,
recreate modes, layouts, notes modes), and ``deckforge/schemas/deck.schema.json`` is a
copy of it for other tools (a test keeps the two identical). ``validate_deck`` uses the
optional ``jsonschema`` package when it is installed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .styling import NOTES_MODES, STYLES, THEMES

SCHEMA_FILE = Path(__file__).resolve().parent / "schemas" / "deck.schema.json"
LAYOUTS = ["title", "section", "bullets", "split", "image", "table", "statement"]
COLOR_SLOTS = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"]

_num = {"type": "number", "minimum": 0}
_str = {"type": "string"}


def deck_schema() -> dict[str, Any]:
    cell = {
        "type": "object",
        "required": ["text", "colspan", "rowspan"],
        "properties": {"text": _str, "colspan": {"type": "integer", "minimum": 1}, "rowspan": {"type": "integer", "minimum": 1}},
        "additionalProperties": False,
    }
    slide = {
        "type": "object",
        "required": [
            "index", "source_index", "layout", "look", "title", "subtitle", "lede", "bullets", "captions", "tables",
            "images", "notes", "notes_auto", "source_notes", "original_notes", "time_min", "time_marker",
            "time_suggested", "time_source", "section",
        ],
        "properties": {
            "index": {"type": "integer", "minimum": 0},
            "source_index": {"type": "integer", "minimum": 1},
            "layout": {"enum": LAYOUTS},
            "look": {"enum": list(THEMES)},
            "title": _str, "subtitle": _str, "lede": _str,
            "bullets": {"type": "array", "items": {
                "type": "object", "required": ["text", "level"],
                "properties": {"text": {"type": "string", "minLength": 1}, "level": {"type": "integer", "minimum": 0, "maximum": 8}},
                "additionalProperties": False}},
            "captions": {"type": "array", "items": _str},
            "tables": {"type": "array", "items": {
                "type": "object", "required": ["header", "rows"],
                "properties": {"header": {"type": "boolean"}, "rows": {"type": "array", "minItems": 1, "items": {"type": "array", "items": cell}}},
                "additionalProperties": False}},
            "images": {"type": "array", "items": {
                "type": "object", "required": ["src", "alt", "width", "height", "supported"],
                "properties": {
                    "src": {"type": "string", "pattern": "^images/[^/\\\\]+$"},
                    "alt": _str,
                    "width": {"type": ["integer", "null"], "minimum": 1},
                    "height": {"type": ["integer", "null"], "minimum": 1},
                    "supported": {"type": "boolean"},
                },
                "additionalProperties": False}},
            "notes": _str, "source_notes": _str, "original_notes": _str,
            "notes_auto": {"type": "boolean"}, "notes_edited": {"type": "boolean"},
            "time_min": _num, "time_suggested": {"type": "number", "minimum": 0.25},
            "time_marker": {"type": ["number", "null"], "minimum": 0},
            "time_source": {"enum": ["marker", "suggested", "scaled", "edited"]},
            "time_override": {"type": ["number", "null"], "exclusiveMinimum": 0},
            "background": {"type": ["string", "null"], "pattern": "^#[0-9A-F]{6}$"},
            "section": {"type": ["string", "null"]},
        },
        "additionalProperties": False,
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://deckforge.local/schemas/deck.schema.json",
        "title": "DeckForge deck",
        "type": "object",
        "required": [
            "schema", "id", "title", "source_title", "subtitle", "author", "theme", "aspect", "source_theme",
            "source", "sections", "slides", "settings", "duration_min", "max_minutes", "theme_css",
        ],
        "properties": {
            "schema": {"const": 2},
            "id": {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]{0,79}$"},
            "title": {"type": "string", "minLength": 1}, "source_title": _str, "subtitle": _str, "author": _str,
            "theme": {"enum": list(STYLES)},
            "aspect": {"type": "number", "exclusiveMinimum": 0},
            "duration_min": _num,
            "max_minutes": {"type": ["number", "null"], "exclusiveMinimum": 0},
            "theme_css": {"type": ["string", "null"]},
            "source_theme": {"type": ["object", "null"],
                             "required": ["name", "colors", "major_font", "minor_font", "background", "dark",
                                          "title_color", "body_color", "title_font", "body_font", "logo"],
                             "properties": {
                                 "name": {"type": ["string", "null"]},
                                 "background": {"type": ["string", "null"], "pattern": "^#[0-9A-F]{6}$"},
                                 "dark": {"type": "boolean"},
                                 "title_color": {"type": ["string", "null"], "pattern": "^#[0-9A-F]{6}$"},
                                 "body_color": {"type": ["string", "null"], "pattern": "^#[0-9A-F]{6}$"},
                                 "title_font": {"type": ["string", "null"]}, "body_font": {"type": ["string", "null"]},
                                 "logo": {"type": ["object", "null"], "required": ["src", "left", "top", "width", "height"],
                                          "properties": {"src": {"type": "string", "pattern": "^images/[^/\\\\]+$"},
                                                         "left": {"type": "number"}, "top": {"type": "number"},
                                                         "width": {"type": "number", "exclusiveMinimum": 0},
                                                         "height": {"type": "number", "exclusiveMinimum": 0}},
                                          "additionalProperties": False},
                                 "colors": {"type": "object", "propertyNames": {"enum": COLOR_SLOTS},
                                            "additionalProperties": {"type": "string", "pattern": "^#[0-9A-F]{6}$"}},
                                 "major_font": {"type": ["string", "null"]}, "minor_font": {"type": ["string", "null"]}},
                             "additionalProperties": False},
            "source": {"type": "object", "required": ["filename", "slides_total", "hidden_skipped"],
                       "properties": {"filename": _str, "slides_total": {"type": "integer", "minimum": 0},
                                      "hidden_skipped": {"type": "integer", "minimum": 0}}},
            "sections": {"type": "array", "items": {
                "type": "object", "required": ["name", "slides", "budget_min"],
                "properties": {"name": _str, "slides": {"type": "array", "items": {"type": "integer", "minimum": 0}}, "budget_min": _num},
                "additionalProperties": False}},
            "slides": {"type": "array", "items": slide},
            "settings": {"type": "object", "properties": {
                "theme": {"enum": list(STYLES)}, "title": {"type": ["string", "null"]},
                "notes": {"enum": list(NOTES_MODES)}, "max_minutes": {"type": "number", "exclusiveMinimum": 0},
                "section_budgets": {"type": "object", "additionalProperties": _num}}},
            "library": {"type": "object"},
        },
        "additionalProperties": False,
    }


def write_schema_file() -> Path:
    SCHEMA_FILE.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_FILE.write_text(json.dumps(deck_schema(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return SCHEMA_FILE


def validate_deck(deck: dict[str, Any]) -> list[str]:
    """Return schema violations (empty list = valid). Needs ``jsonschema`` for full checks."""
    try:
        from jsonschema import Draft202012Validator
    except ImportError:  # minimal fallback: required top-level keys and slide count
        missing = [k for k in deck_schema()["required"] if k not in deck]
        return [f"missing property: {k}" for k in missing]
    validator = Draft202012Validator(deck_schema())
    errors = []
    for err in sorted(validator.iter_errors(deck), key=lambda e: list(e.path)):
        where = "/".join(str(p) for p in err.path) or "(root)"
        errors.append(f"{where}: {err.message}")
    # Cross-field rules the schema cannot express.
    slides = deck.get("slides", [])
    if [s.get("index") for s in slides] != list(range(len(slides))):
        errors.append("slides: indices must be 0..n-1 in order")
    covered = sorted(i for sec in deck.get("sections", []) for i in sec.get("slides", []))
    if covered != list(range(len(slides))):
        errors.append("sections: every slide must belong to exactly one section")
    return errors
