"""Utilities for the handcrafted deck: demo inventory, export, browser open, link checks."""

from __future__ import annotations

import os
import re
import shutil
import webbrowser
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .paths import deck_path, index_path, repo_root


@dataclass(frozen=True)
class DemoEntry:
    """A standalone HTML demo bundled in ``deck/demos``."""

    name: str
    size_mb: float
    path: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def deck_demos(deck_dir: str | os.PathLike[str] | None = None) -> list[DemoEntry]:
    """List the standalone HTML demos in ``<deck>/demos`` (sorted by name)."""
    demos_dir = Path(deck_dir) / "demos" if deck_dir else deck_path("demos")
    return [
        DemoEntry(p.name, round(p.stat().st_size / 1024**2, 2), str(p))
        for p in sorted(demos_dir.glob("*.html"))
        if p.is_file()
    ]


def open_in_browser(file: str | os.PathLike[str] | None = None) -> Path:
    """Open a page in the system browser without a server (``file://``).

    With no argument, opens the homepage (root ``index.html``); otherwise ``file``
    is resolved against the repository root, e.g. ``"deck/index.html"``.
    """
    target = index_path() if file is None else repo_root() / file
    if not target.is_file():
        raise FileNotFoundError(f"File not found: {target}")
    webbrowser.open(target.resolve().as_uri())
    return target


def export_deck(
    dest: str | os.PathLike[str] = "DeckForge-standalone",
    overwrite: bool = False,
    deck_dir: str | os.PathLike[str] | None = None,
) -> Path:
    """Copy the self-contained handcrafted deck folder to ``dest`` (USB, intranet, static host).

    Raises :class:`FileExistsError` when ``dest`` exists and ``overwrite`` is false.
    """
    src = Path(deck_dir).resolve() if deck_dir else deck_path()
    target = Path(dest).expanduser().resolve()
    if target == src or src in target.parents:
        raise ValueError(f"Export destination must be outside the deck directory: {target}")
    if target.exists() and not overwrite:
        raise FileExistsError(
            f"Destination already exists (pass overwrite=True to replace): {target}"
        )
    shutil.copytree(src, target, dirs_exist_ok=True)
    return target


# --- Reference checking ----------------------------------------------------------------

_REF_RE = re.compile(
    r'\b(?:src|href|data-demo|data-demo-poster|data-demo-captions|data-demo-fallback|data-fallback-demo|data-shot-tab)="([^"]+)"'
)
_EXTERNAL_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#|//)", re.IGNORECASE)


def deck_references(html_file: str | os.PathLike[str] | None = None) -> list[str]:
    """Return local file references (``src``, ``href``, ``data-demo``, …) in an HTML page."""
    page = Path(html_file) if html_file else deck_path("index.html")
    text = page.read_text(encoding="utf-8")
    refs = [m.group(1) for m in _REF_RE.finditer(text)]
    return [r for r in refs if not _EXTERNAL_RE.match(r)]


def missing_references(html_file: str | os.PathLike[str] | None = None) -> list[str]:
    """Return the sorted unique local references in a page that do not exist on disk."""
    page = Path(html_file) if html_file else deck_path("index.html")
    base = page.resolve().parent
    missing = {
        ref
        for ref in deck_references(page)
        if not (base / ref.split("#", 1)[0].split("?", 1)[0]).exists()
    }
    return sorted(missing)
