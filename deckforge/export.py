"""Standalone exports: a deck plus the web player in one folder (or zip) that works offline.

Layout of a standalone export::

    index.html        -> opens app/player.html?deck=deck
    app/              player, presenter console, CSS and JS
    deck/             deck.json, deck.js, images/ (source.pptx is not included)
"""

from __future__ import annotations

import shutil
import tempfile
import zipfile
from pathlib import Path

from .paths import app_dir

_APP_FILES = ("player.html", "presenter.html", "import.html", "notes.html", "present.html", "css", "js", "assets")

_INDEX = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta http-equiv="refresh" content="0; url=app/player.html?deck=deck">
  <title>{title}</title>
</head>
<body style="font-family:system-ui,sans-serif;padding:32px">
  <p><a href="app/player.html?deck=deck">Open “{title}”</a> ·
     <a href="app/presenter.html?deck=deck">Presenter console (two screens)</a></p>
</body>
</html>
"""


def export_standalone(deck_dir: str | Path, dest: str | Path, title: str = "Presentation") -> Path:
    """Copy the web player and one deck folder into ``dest`` (created/overwritten)."""
    deck_dir, dest = Path(deck_dir), Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    (dest / "app").mkdir(parents=True)
    for name in _APP_FILES:
        src = app_dir() / name
        if src.is_dir():
            shutil.copytree(src, dest / "app" / name)
        else:
            shutil.copy2(src, dest / "app" / name)
    shutil.copytree(deck_dir, dest / "deck", ignore=shutil.ignore_patterns("source.pptx", ".*"))
    # Empty sample/library indexes keep the wizard pages quiet (nothing to list in a bundle).
    for folder in ("examples", "library"):
        (dest / folder).mkdir()
        (dest / folder / "index.js").write_text(
            f"window.DECKFORGE_INDEX = window.DECKFORGE_INDEX || {{}};\nwindow.DECKFORGE_INDEX[\"{folder}\"] = [];\n",
            encoding="utf-8",
        )
    safe = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    (dest / "index.html").write_text(_INDEX.format(title=safe), encoding="utf-8")
    return dest


def zip_folder(folder: str | Path, root_name: str, compress: bool = True) -> Path:
    """Zip ``folder`` into a temporary file whose entries live under ``root_name/``."""
    folder = Path(folder)
    handle = tempfile.NamedTemporaryFile(prefix="deckforge-", suffix=".zip", delete=False)
    handle.close()
    method = zipfile.ZIP_DEFLATED if compress else zipfile.ZIP_STORED
    with zipfile.ZipFile(handle.name, "w", method) as zf:
        for path in sorted(folder.rglob("*")):
            if path.is_file() and not any(p.startswith(".") for p in path.relative_to(folder).parts):
                zf.write(path, f"{root_name}/{path.relative_to(folder).as_posix()}")
    return Path(handle.name)


def standalone_zip(deck_dir: str | Path, name: str, title: str) -> Path:
    """Build a standalone export in a temp folder and zip it; returns the zip path."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = export_standalone(deck_dir, Path(tmp) / name, title=title)
        return zip_folder(folder, name)
