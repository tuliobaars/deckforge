"""DeckForge — turn PowerPoint files into themed HTML presentations with a presenter console.

The homepage (the repository's root ``index.html``) is the primary entry point; run
``python -m deckforge serve`` to add .pptx files, browse previous presentations and present
on two screens.
"""

from .builder import THEMES, build_deck, build_deck_dir
from .deck import deck_demos, deck_references, export_deck, missing_references, open_in_browser
from .library import Library, LibraryError
from .paths import app_dir, deck_path, demo_dir, examples_dir, index_path, library_dir, repo_root
from .pptx_parser import ParsedPresentation, PptxParseError, parse_pptx
from .server import make_server, run_app

__version__ = "0.2.0"

__all__ = [
    "THEMES",
    "Library",
    "LibraryError",
    "ParsedPresentation",
    "PptxParseError",
    "app_dir",
    "build_deck",
    "build_deck_dir",
    "deck_demos",
    "deck_path",
    "deck_references",
    "demo_dir",
    "examples_dir",
    "export_deck",
    "index_path",
    "library_dir",
    "make_server",
    "missing_references",
    "open_in_browser",
    "parse_pptx",
    "repo_root",
    "run_app",
]
