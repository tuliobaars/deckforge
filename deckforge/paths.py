"""Path resolution for the DeckForge repository layout.

Layout (relative to the repository root)::

    index.html     homepage: import & recreate .pptx files, library, tools (primary entry point)
    app/           web player, presenter console and menu assets (HTML/CSS/JS)
    deck/          the handcrafted "All Teach All Learn" deck (+ standalone HTML demos)
    examples/      ten example presentations (built from generated .pptx files)
    demo/          demo pages: one per visual language
    library/       presentations added through the menu / CLI (git-ignored)
    deckforge/     this Python package

Environment overrides: ``DECKFORGE_ROOT`` (repository root), ``DECKFORGE_DECK_DIR``
(handcrafted deck) and ``DECKFORGE_LIBRARY`` (presentation library).
"""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent


def repo_root() -> Path:
    """Return the repository root (the folder holding the homepage ``index.html``)."""
    env = os.environ.get("DECKFORGE_ROOT")
    if env:
        root = Path(env).expanduser().resolve()
        if not root.is_dir():
            raise FileNotFoundError(f"DECKFORGE_ROOT does not exist: {root}")
        return root
    for candidate in (PACKAGE_DIR.parent, Path.cwd()):
        if (candidate / "app").is_dir() and (candidate / "index.html").is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        "Could not locate the DeckForge repository root (no 'app/' and 'index.html' next "
        "to the package or in the working directory). Set DECKFORGE_ROOT."
    )


def index_path() -> Path:
    """Return the primary app entry point: ``<repo root>/index.html`` (the homepage)."""
    return repo_root() / "index.html"


def app_dir() -> Path:
    return repo_root() / "app"


def examples_dir() -> Path:
    return repo_root() / "examples"


def demo_dir() -> Path:
    return repo_root() / "demo"


def library_dir() -> Path:
    """Folder holding added presentations (``DECKFORGE_LIBRARY`` or ``<root>/library``)."""
    env = os.environ.get("DECKFORGE_LIBRARY")
    return Path(env).expanduser().resolve() if env else repo_root() / "library"


def deck_path(*parts: str | os.PathLike[str]) -> Path:
    """Locate files inside the handcrafted deck directory (``<root>/deck``).

    ``deck_path()`` returns the directory itself (which must exist);
    ``deck_path("css", "deck.css")`` returns a path inside it.
    """
    env = os.environ.get("DECKFORGE_DECK_DIR")
    root = Path(env).expanduser().resolve() if env else repo_root() / "deck"
    if not root.is_dir():
        raise FileNotFoundError(f"Could not locate the deck directory: {root}")
    return root.joinpath(*parts) if parts else root
