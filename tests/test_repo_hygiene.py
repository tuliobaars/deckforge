"""The repository is Python-only: no R sources/package files, no live Shiny apps, no old names."""

from __future__ import annotations

import subprocess

from conftest import REPO_ROOT

TEXT_SUFFIXES = {".py", ".js", ".css", ".html", ".md", ".toml", ".json", ".txt", ""}


def _tracked_and_new_files():
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=REPO_ROOT, capture_output=True, text=True, check=True,
    ).stdout.split("\n")
    return [REPO_ROOT / f for f in out if f and (REPO_ROOT / f).is_file()]


def test_no_r_package_files_left():
    files = _tracked_and_new_files()
    names = {f.relative_to(REPO_ROOT).as_posix() for f in files}
    assert not [n for n in names if n.endswith((".R", ".Rd", ".Rproj", ".qmd"))]
    assert not {"DESCRIPTION", "NAMESPACE", ".Rbuildignore", "app.R"} & names
    assert not [n for n in names if n.startswith(("R/", "man/", "inst/", "tests/testthat"))]


def test_no_previous_presenter_name():
    needle = ("Ba" + "ars").encode()  # built at runtime so this file does not match itself
    offenders = [
        f.relative_to(REPO_ROOT).as_posix()
        for f in _tracked_and_new_files()
        if f.suffix in TEXT_SUFFIXES and needle in f.read_bytes()
    ]
    assert offenders == []
    assert "Ana Lima" in (REPO_ROOT / "deck" / "index.html").read_text(encoding="utf-8")
    assert "Ana Lima" in (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")


def test_python_code_does_not_call_r():
    for f in (REPO_ROOT / "deckforge").glob("*.py"):
        text = f.read_text(encoding="utf-8")
        assert "Rscript" not in text and "shiny::" not in text, f.name
