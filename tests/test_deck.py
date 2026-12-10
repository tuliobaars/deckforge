"""Tests for the repository layout and the handcrafted deck (deck/)."""

from __future__ import annotations

import re

import pytest

from deckforge import (
    deck_demos,
    deck_path,
    deck_references,
    export_deck,
    index_path,
    missing_references,
    repo_root,
)
from deckforge.cli import main as cli_main

from conftest import REPO_ROOT


def test_repo_root_and_master_menu():
    assert repo_root() == REPO_ROOT
    assert index_path() == REPO_ROOT / "index.html"
    menu = index_path().read_text(encoding="utf-8")
    assert 'src="app/js/home.js"' in menu and 'href="app/import.html?tour=1"' in menu
    assert missing_references(index_path()) == []


@pytest.mark.parametrize("page", ["app/player.html", "app/presenter.html", "app/import.html", "app/notes.html",
                                  "app/present.html", "demo/index.html", "demo/neue-dark.html"])
def test_app_pages_reference_existing_files(page):
    assert missing_references(REPO_ROOT / page) == []


def test_deck_core_files_and_audio():
    for parts in (("index.html",), ("css", "deck.css"), ("js", "deck.js")):
        assert deck_path(*parts).is_file(), parts
    for name in ("ma1.mp3", "ma2.mp3", "ma3.mp3", "ma4.mp3", "ma_all.mp3"):
        assert deck_path("assets", "audio", name).stat().st_size > 3000


def test_deck_path_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("DECKFORGE_DECK_DIR", str(tmp_path))
    assert deck_path() == tmp_path.resolve()
    monkeypatch.setenv("DECKFORGE_DECK_DIR", str(tmp_path / "missing"))
    with pytest.raises(FileNotFoundError):
        deck_path()


@pytest.mark.parametrize("name", ["taiga-lumen.html", "taiga-neue.html"])
def test_taiga_styleguides_inline_every_image(name):
    text = deck_path("demos", name).read_text(encoding="utf-8")
    srcs = re.findall(r'<img[^>]+src="([^"]+)"', text)
    assert srcs and all(s.startswith("data:") for s in srcs)


def test_live_apps_are_standalone_html_only():
    html = deck_path("index.html").read_text(encoding="utf-8")
    assert "data-live-app" not in html
    js = deck_path("js", "deck.js").read_text(encoding="utf-8")
    assert "Shiny" not in js and "live-app" not in js and "liveApp" not in js
    demos = {d.name for d in deck_demos()}
    assert {"tealdeck.html", "rockshiny-karaoke.html", "rockshiny-creator.html"} <= demos
    # every demo button points at a bundled HTML file, screenshot or video
    targets = re.findall(r'data-demo="([^"]+)"', html)
    assert targets and all(t.startswith(("demos/", "assets/shots/", "assets/video/")) for t in targets)


def test_deck_demos(tmp_path):
    (tmp_path / "demos").mkdir()
    (tmp_path / "demos" / "b.html").write_text("b" * 2048, encoding="utf-8")
    (tmp_path / "demos" / "a.html").write_text("a", encoding="utf-8")
    (tmp_path / "demos" / "notes.txt").write_text("x", encoding="utf-8")
    rows = deck_demos(tmp_path)
    assert [r.name for r in rows] == ["a.html", "b.html"]
    assert rows[1].to_dict()["size_mb"] == round(2048 / 1024**2, 2)


def test_references_skip_external_and_inline(tmp_path):
    page = tmp_path / "index.html"
    (tmp_path / "ok.css").write_text("", encoding="utf-8")
    page.write_text(
        '<link href="ok.css"><img src="missing.png"><a href="https://x.org/a.png"></a><a href="#3"></a>'
        '<img src="data:image/png;base64,AA"><a href="mailto:a@b.c"></a><a href="ok.css?v=1#x"></a>'
        '<button data-demo="demos/gone.html"></button>',
        encoding="utf-8",
    )
    assert deck_references(page) == ["ok.css", "missing.png", "ok.css?v=1#x", "demos/gone.html"]
    assert missing_references(page) == ["demos/gone.html", "missing.png"]
    assert cli_main(["check", str(page)]) == 1


def test_every_reference_in_handcrafted_deck_exists():
    # brand images are generated (`deckforge brand`), the QuantSkill films were supplied
    assert missing_references() == []


def test_brand_images_and_films():
    from PIL import Image

    brand = deck_path("assets", "brand")
    for name, size in (("Acme-cover.jpg", (1920, 1080)), ("Acme-agenda-bar.jpg", (900, 1600))):
        with Image.open(brand / name) as im:
            assert im.size == size
    for name in ("Acme-logo-color.png", "Acme-logo-white.png"):
        with Image.open(brand / name) as im:
            assert im.mode == "RGBA" and im.height == 160
    video = deck_path("assets", "video")
    for stem in ("quantskill-launch", "quantskill-teaser"):
        assert (video / f"{stem}.webm").stat().st_size > 1_000_000  # VP9 primary video
        assert (video / f"{stem}-poster.png").is_file()
    vtt = (video / "quantskill-launch.vtt").read_text(encoding="utf-8")
    assert vtt.startswith("WEBVTT") and vtt.count("-->") == 10
    html = deck_path("index.html").read_text(encoding="utf-8")
    assert 'id="vtt-quantskill-launch"' in html and html.count("-->") >= 10  # inline copy for file://


def test_export_deck(tmp_path):
    src = tmp_path / "src"
    (src / "demos").mkdir(parents=True)
    (src / "index.html").write_text("<p>deck</p>", encoding="utf-8")
    dest = export_deck(tmp_path / "out", deck_dir=src)
    assert (dest / "index.html").read_text(encoding="utf-8") == "<p>deck</p>"
    with pytest.raises(FileExistsError):
        export_deck(dest, deck_dir=src)
    assert export_deck(dest, overwrite=True, deck_dir=src) == dest
    with pytest.raises(ValueError):
        export_deck(src / "inside", deck_dir=src)
