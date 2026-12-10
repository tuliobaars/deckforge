"""Presentation library: .pptx files added through the homepage or the CLI.

Each presentation lives in ``<library>/<id>/`` with ``source.pptx``, ``deck.json``,
``deck.js`` and ``images/``. The library also maintains ``index.json`` and ``index.js``
(summaries, most recently used first) so the homepage can list previous
presentations even when opened from ``file://`` without the server.
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import threading
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from .builder import (
    DEFAULT_THEME,
    NOTES_MODES,
    STYLES,
    apply_settings,
    build_deck_dir,
    read_deck,
    write_deck,
)
from .pptx_parser import PptxParseError

MAX_UPLOAD_BYTES = 300 * 1024 * 1024
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")


def slugify(text: str, fallback: str = "presentation") -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")[:60].strip("-")
    return slug or fallback


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class LibraryError(ValueError):
    """Invalid request against the library (unknown id, bad settings, bad file)."""


class Library:
    def __init__(self, root: str | Path, url_prefix: str = "library") -> None:
        self.root = Path(root)
        self.url_prefix = url_prefix.strip("/")
        self._lock = threading.RLock()

    # --- queries ---------------------------------------------------------------------
    def _dir(self, deck_id: str) -> Path:
        if not _ID_RE.match(deck_id or ""):
            raise LibraryError(f"Invalid presentation id: {deck_id!r}")
        path = self.root / deck_id
        if not (path / "deck.json").is_file():
            raise LibraryError(f"Unknown presentation: {deck_id}")
        return path

    def ids(self) -> list[str]:
        if not self.root.is_dir():
            return []
        return sorted(
            p.name
            for p in self.root.iterdir()
            if not p.name.startswith(".") and (p / "deck.json").is_file()
        )

    def get(self, deck_id: str) -> dict[str, Any]:
        return read_deck(self._dir(deck_id))

    def summary(self, deck: Mapping[str, Any]) -> dict[str, Any]:
        meta = deck.get("library", {})
        return {
            "id": deck["id"],
            "path": f"{self.url_prefix}/{deck['id']}",
            "title": deck["title"],
            "subtitle": deck.get("subtitle", ""),
            "author": deck.get("author", ""),
            "theme": deck["theme"],
            "style_label": STYLES.get(deck["theme"], deck["theme"]),
            "slides": len(deck["slides"]),
            "notes_mode": deck.get("settings", {}).get("notes", "missing"),
            "notes_written": sum(1 for s in deck["slides"] if s.get("notes_auto")),
            "max_minutes": deck.get("max_minutes"),
            "suggested_min": round(sum(s.get("time_suggested") or 0 for s in deck["slides"]), 2),
            "sections": [
                {"name": s["name"], "budget_min": s["budget_min"], "slides": len(s["slides"])}
                for s in deck["sections"]
            ],
            "duration_min": deck["duration_min"],
            "section_overrides": deck.get("settings", {}).get("section_budgets", {}),
            "aspect": deck.get("aspect"),
            "source_theme": deck.get("source_theme"),
            "cover": deck["slides"][0] if deck["slides"] else None,
            "source_filename": meta.get("source_filename", deck.get("source", {}).get("filename")),
            "added_at": meta.get("added_at"),
            "last_opened_at": meta.get("last_opened_at"),
        }

    def list(self) -> list[dict[str, Any]]:
        """Summaries, most recently opened (or added) first."""
        items = [self.summary(read_deck(self.root / i)) for i in self.ids()]
        items.sort(key=lambda s: s["last_opened_at"] or s["added_at"] or "", reverse=True)
        return items

    # --- mutations -------------------------------------------------------------------
    def _unique_id(self, base: str) -> str:
        candidate, n = base, 2
        while (self.root / candidate).exists():
            candidate = f"{base}-{n}"
            n += 1
        return candidate

    def add(
        self,
        source: str | Path | bytes,
        filename: str | None = None,
        *,
        theme: str = DEFAULT_THEME,
        title: str | None = None,
        deck_id: str | None = None,
        notes: str = "missing",
        max_minutes: float | None = None,
    ) -> dict[str, Any]:
        """Add a .pptx (path or raw bytes) and return its summary.

        ``theme`` recreates the slides in a look or mode (see ``styling.STYLES``),
        ``notes`` controls generated speaker notes and ``max_minutes`` caps the total time.
        """
        if isinstance(source, (bytes, bytearray)):
            data = bytes(source)
            filename = filename or "presentation.pptx"
        else:
            data = Path(source).read_bytes()
            filename = filename or Path(source).name
        if len(data) > MAX_UPLOAD_BYTES:
            raise LibraryError("File is too large")
        if not data.startswith(b"PK"):
            raise LibraryError(f"{filename} is not a .pptx file")
        if theme not in STYLES:
            raise LibraryError(f"Unknown theme: {theme!r}")
        if notes not in NOTES_MODES:
            raise LibraryError(f"Unknown notes mode: {notes!r}")
        if max_minutes is not None and max_minutes <= 0:
            raise LibraryError("max_minutes must be positive")
        if deck_id is not None and not _ID_RE.match(deck_id):
            raise LibraryError(f"Invalid presentation id: {deck_id!r}")

        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            base = deck_id or slugify(title or Path(filename).stem)
            new_id = deck_id if deck_id and not (self.root / deck_id).exists() else self._unique_id(base)
            staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=self.root))
            try:
                (staging / "source.pptx").write_bytes(data)
                try:
                    deck = build_deck_dir(
                        staging / "source.pptx", staging, deck_id=new_id, theme=theme, title=title,
                        notes=notes, max_minutes=max_minutes,
                    )
                except PptxParseError as exc:
                    raise LibraryError(str(exc)) from exc
                deck["library"] = {"source_filename": filename, "added_at": _now(), "last_opened_at": None}
                deck["source"]["filename"] = filename
                write_deck(deck, staging)
                target = self.root / new_id
                if target.exists():
                    shutil.rmtree(target)
                staging.rename(target)
                target.chmod(0o755)
            except BaseException:
                shutil.rmtree(staging, ignore_errors=True)
                raise
            self.write_index()
            return self.summary(deck)

    def update(self, deck_id: str, **settings: Any) -> dict[str, Any]:
        """Update ``theme``, ``title``, ``notes``, ``max_minutes`` or ``section_budgets``."""
        allowed = {"theme", "title", "notes", "max_minutes", "section_budgets"}
        unknown = set(settings) - allowed
        if unknown:
            raise LibraryError(f"Unknown setting(s): {', '.join(sorted(unknown))}")
        with self._lock:
            path = self._dir(deck_id)
            deck = read_deck(path)
            budgets = settings.get("section_budgets")
            if budgets is not None:
                names = {s["name"] for s in deck["sections"]}
                if not isinstance(budgets, dict) or set(budgets) - names:
                    raise LibraryError("section_budgets must map existing section names to minutes")
            try:
                apply_settings(deck, settings)
            except (TypeError, ValueError) as exc:
                raise LibraryError(str(exc)) from exc
            write_deck(deck, path)
            self.write_index()
            return self.summary(deck)

    def mark_opened(self, deck_id: str) -> dict[str, Any]:
        with self._lock:
            path = self._dir(deck_id)
            deck = read_deck(path)
            deck.setdefault("library", {})["last_opened_at"] = _now()
            write_deck(deck, path)
            self.write_index()
            return self.summary(deck)

    # --- speaker notes -----------------------------------------------------------------
    def set_notes(self, deck_id: str, updates: Mapping[int | str, str | None]) -> list[dict[str, Any]]:
        """Save edited notes: ``{slide index: text}``; ``None`` reverts to the .pptx notes.

        Returns the updated slides (index, notes, flags and timing, which may change
        because suggested times take the notes' length into account).
        """
        with self._lock:
            path = self._dir(deck_id)
            deck = read_deck(path)
            slides = deck["slides"]
            touched = []
            for key, text in updates.items():
                try:
                    i = int(key)
                except (TypeError, ValueError):
                    raise LibraryError(f"Invalid slide index: {key!r}") from None
                if not 0 <= i < len(slides):
                    raise LibraryError(f"Slide index out of range: {i}")
                if text is not None and not isinstance(text, str):
                    raise LibraryError("Notes must be text (or null to revert)")
                if text is not None and len(text) > 20000:
                    raise LibraryError("Notes are too long")
                slide = slides[i]
                if text is None:
                    slide["source_notes"] = slide.get("original_notes", "")
                    slide["notes_edited"] = False
                else:
                    slide["source_notes"] = text.replace("\r\n", "\n").strip()
                    slide["notes_edited"] = True
                touched.append(i)
            apply_settings(deck)
            write_deck(deck, path)
            self.write_index()
            keys = ("index", "notes", "notes_auto", "notes_edited", "time_min", "time_suggested", "time_source")
            return [{k: slides[i].get(k) for k in keys} for i in sorted(set(touched))]

    def set_times(self, deck_id: str, updates: Mapping[int | str, float | None]) -> list[dict[str, Any]]:
        """Set slide target times by hand: ``{slide index: minutes}``; ``None`` clears."""
        with self._lock:
            path = self._dir(deck_id)
            deck = read_deck(path)
            slides = deck["slides"]
            for key, minutes in updates.items():
                try:
                    i = int(key)
                except (TypeError, ValueError):
                    raise LibraryError(f"Invalid slide index: {key!r}") from None
                if not 0 <= i < len(slides):
                    raise LibraryError(f"Slide index out of range: {i}")
                if minutes is not None:
                    try:
                        minutes = float(minutes)
                    except (TypeError, ValueError):
                        raise LibraryError("Minutes must be a number (or null to clear)") from None
                    if not 0 < minutes <= 120:
                        raise LibraryError("Minutes must be between 0 and 120")
                slides[i]["time_override"] = minutes
            apply_settings(deck)
            write_deck(deck, path)
            self.write_index()
            return self._timing(deck)

    @staticmethod
    def _timing(deck: Mapping[str, Any]) -> dict[str, Any]:
        keys = ("index", "time_min", "time_suggested", "time_source", "time_override")
        return {
            "slides": [{k: s.get(k) for k in keys} for s in deck["slides"]],
            "sections": [{"name": s["name"], "budget_min": s["budget_min"]} for s in deck["sections"]],
            "duration_min": deck["duration_min"],
        }

    def suggest_notes(self, deck_id: str, index: int) -> str:
        """Generated notes for one slide (not saved), from its content and neighbours."""
        from .styling import generate_notes

        deck = self.get(deck_id)
        slides = deck["slides"]
        if not 0 <= index < len(slides):
            raise LibraryError(f"Slide index out of range: {index}")
        return generate_notes(
            slides[index],
            next_slide=slides[index + 1] if index + 1 < len(slides) else None,
            prev_slide=slides[index - 1] if index > 0 else None,
            sections=deck["sections"],
            slides=slides,
            deck_title=deck.get("source_title") or deck["title"],
            author=deck.get("author", ""),
        )

    def notes_markdown(self, deck_id: str) -> str:
        """All speaker notes as Markdown (slide titles, target times, notes)."""
        deck = self.get(deck_id)
        lines = [f"# {deck['title']} — speaker notes", ""]
        for section in deck["sections"]:
            lines += [f"## {section['name']} ({section['budget_min']:g} min)", ""]
            for i in section["slides"]:
                s = deck["slides"][i]
                lines += [f"### {i + 1}. {s.get('title') or 'Untitled'} · {s.get('time_min', 0):g} min", ""]
                lines += [s.get("notes") or "_No notes._", ""]
        return "\n".join(lines)

    def pptx_with_notes(self, deck_id: str) -> bytes:
        """The original .pptx with the current notes (and ``[N min]`` markers) written in."""
        import io

        from pptx import Presentation

        path = self._dir(deck_id)
        deck = read_deck(path)
        prs = Presentation(str(path / "source.pptx"))
        originals = list(prs.slides)
        for s in deck["slides"]:
            number = s.get("source_index")
            if not number or not 1 <= number <= len(originals):
                continue
            text = (s.get("notes") or "").strip()
            minutes = s.get("time_min")
            if minutes:
                text = f"[{minutes:g} min] {text}".strip()
            originals[number - 1].notes_slide.notes_text_frame.text = text
        buffer = io.BytesIO()
        prs.save(buffer)
        return buffer.getvalue()

    def path(self, deck_id: str) -> Path:
        """Folder of a presentation (validated)."""
        return self._dir(deck_id)

    def remove(self, deck_id: str) -> None:
        with self._lock:
            shutil.rmtree(self._dir(deck_id))
            self.write_index()

    def write_index(self, items: list[dict[str, Any]] | None = None) -> None:
        """Write ``index.json`` / ``index.js`` (summaries, default :meth:`list` order)."""
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            text = json.dumps(self.list() if items is None else items, ensure_ascii=False, indent=1)
            (self.root / "index.json").write_text(text + "\n", encoding="utf-8")
            (self.root / "index.js").write_text(
                f"window.DECKFORGE_INDEX = window.DECKFORGE_INDEX || {{}};\n"
                f"window.DECKFORGE_INDEX[{json.dumps(self.url_prefix)}] = {text};\n",
                encoding="utf-8",
            )
