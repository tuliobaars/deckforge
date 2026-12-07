"""Ingest a .pptx: parse → recreate → deck folder (+ the web player for a standalone build).

This is the one-call entry point used by ``deckforge build`` and the ingest tests::

    result = ingest("talk.pptx", "out/", theme="journey", notes="missing", max_minutes=20)
    result.deck            # the deck dict (validated against deckforge/schemas/deck.schema.json)
    result.deck_dir        # out/deck: deck.json, deck.js, theme.css, images/
    result.entry           # out/index.html (opens the player)
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .builder import DEFAULT_THEME, build_deck_dir
from .export import export_standalone
from .schema import validate_deck


class IngestError(ValueError):
    """The generated deck does not match the deck schema."""


@dataclass
class IngestResult:
    deck: dict[str, Any]
    out_dir: Path
    deck_dir: Path
    entry: Path | None
    files: list[Path] = field(default_factory=list)


def ingest(
    pptx: str | Path,
    out_dir: str | Path,
    *,
    theme: str = DEFAULT_THEME,
    notes: str = "missing",
    max_minutes: float | None = None,
    title: str | None = None,
    standalone: bool = True,
    validate: bool = True,
) -> IngestResult:
    """Build ``out_dir`` from ``pptx``. With ``standalone`` (default) the folder also holds
    the player (``index.html``, ``app/``) and the deck lives in ``out_dir/deck``."""
    from .library import slugify

    out = Path(out_dir)
    deck_id = slugify(title or Path(pptx).stem)
    options = dict(theme=theme, notes=notes, max_minutes=max_minutes, title=title, deck_id=deck_id)
    if standalone:
        with tempfile.TemporaryDirectory() as tmp:
            deck = build_deck_dir(pptx, Path(tmp) / "deck", **options)
            export_standalone(Path(tmp) / "deck", out, title=deck["title"])
        deck_dir, entry = out / "deck", out / "index.html"
    else:
        if out.exists():
            shutil.rmtree(out)
        deck = build_deck_dir(pptx, out, **options)
        deck_dir, entry = out, None
    if validate:
        errors = validate_deck(deck)
        if errors:
            raise IngestError("Generated deck does not match the schema:\n" + "\n".join(errors[:20]))
    files = sorted(p for p in out.rglob("*") if p.is_file())
    return IngestResult(deck=deck, out_dir=out, deck_dir=deck_dir, entry=entry, files=files)
