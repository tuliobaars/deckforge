"""Repository hygiene: Python-only (no R), no old names, no unused assets or modules."""

from __future__ import annotations

import re
import subprocess

from conftest import REPO_ROOT

TEXT_SUFFIXES = {".py", ".js", ".css", ".html", ".md", ".toml", ".json", ".txt", ".vtt", ""}


def _files() -> list:
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=REPO_ROOT, capture_output=True, text=True, check=True,
    ).stdout.split("\n")
    return [REPO_ROOT / f for f in out if f and (REPO_ROOT / f).is_file()]


def _rel(paths) -> set[str]:
    return {p.relative_to(REPO_ROOT).as_posix() for p in paths}


def test_no_r_or_quarto_files():
    names = _rel(_files())
    assert not [n for n in names if n.endswith((".R", ".Rd", ".Rproj", ".Rmd", ".qmd", ".Rhistory", ".RData"))]
    assert not {"DESCRIPTION", "NAMESPACE", ".Rbuildignore", "app.R"} & names
    assert not [n for n in names if n.startswith(("R/", "man/", "inst/", "tests/testthat"))]
    for f in (REPO_ROOT / "deckforge").glob("*.py"):  # the Python never shells out to R
        text = f.read_text(encoding="utf-8")
        assert "Rscript" not in text and "shiny::" not in text, f.name


def test_no_previous_presenter_name():
    needle = ("Ba" + "ars").encode()  # built at runtime so this file does not match itself
    offenders = [p for p in _files() if p.suffix in TEXT_SUFFIXES and needle in p.read_bytes()]
    assert offenders == []
    assert "Ana Lima" in (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")


def test_no_junk_files():
    names = _rel(_files())
    assert not [n for n in names if n.endswith((".DS_Store", ".pyc", ".orig", ".rej", ".part.webm"))]
    assert not [n for n in names if "__MACOSX" in n]


def test_every_deck_asset_is_used():
    """Every file under deck/assets is referenced by the deck, the app or the Python code."""
    sources = ""
    for pattern in ("deck/index.html", "deck/js/*.js", "deck/css/*.css", "deckforge/*.py", "app/js/*.js", "app/css/*.css"):
        for f in REPO_ROOT.glob(pattern):
            sources += f.read_text(encoding="utf-8", errors="ignore")
    unused = []
    for asset in (REPO_ROOT / "deck" / "assets").rglob("*"):
        if asset.is_file() and asset.name not in sources and asset.stem not in sources:
            unused.append(asset.relative_to(REPO_ROOT).as_posix())
    assert unused == []


def test_every_app_script_is_loaded_by_a_page():
    pages = "".join(p.read_text(encoding="utf-8") for p in [REPO_ROOT / "index.html", *REPO_ROOT.glob("app/*.html"),
                                                            *REPO_ROOT.glob("demo/*.html")])
    for script in (REPO_ROOT / "app" / "js").glob("*.js"):
        assert f"js/{script.name}" in pages, script.name


def test_every_python_module_is_used():
    package = REPO_ROOT / "deckforge"
    code = "".join(f.read_text(encoding="utf-8") for f in [*package.glob("*.py"), *(REPO_ROOT / "tests").glob("*.py")])
    for module in package.glob("*.py"):
        if module.stem in ("__init__", "__main__"):
            continue
        assert re.search(rf"(from \.|from deckforge\.|import deckforge\.){module.stem}\b", code), module.name
