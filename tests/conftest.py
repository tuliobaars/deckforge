from __future__ import annotations

import socket
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))  # make pptx_factory importable

from pptx_factory import build_sample_pptx  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch):
    """Tests must not depend on the developer's DeckForge environment variables."""
    for var in (
        "DECKFORGE_ROOT",
        "DECKFORGE_DECK_DIR",
        "DECKFORGE_LIVE_APPS",
        "DECKFORGE_PROJECTS_ROOT",
        "QUARTO_PATH",
    ):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def sample_pptx(tmp_path) -> Path:
    return build_sample_pptx(tmp_path / "sample.pptx", tmp_path / "src-images")


@pytest.fixture
def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def fake_deck(tmp_path) -> Path:
    """A minimal deck directory: index.html referencing a few files, plus demos."""
    deck = tmp_path / "deck"
    (deck / "demos").mkdir(parents=True)
    (deck / "css").mkdir()
    (deck / "css" / "deck.css").write_text("body{}", encoding="utf-8")
    (deck / "demos" / "a.html").write_text("<p>a</p>" * 1000, encoding="utf-8")
    (deck / "demos" / "b.html").write_text("<p>b</p>", encoding="utf-8")
    (deck / "demos" / "notes.txt").write_text("not a demo", encoding="utf-8")
    (deck / "index.html").write_text(
        '<link href="css/deck.css"><button data-demo="demos/a.html"></button>'
        '<button data-fallback-demo="demos/missing.html"></button>'
        '<img src="assets/missing.png"><a href="https://example.org/x.png"></a>'
        '<a href="#3"></a><img src="data:image/png;base64,AAAA"><a href="mailto:a@b.c"></a>'
        '<iframe src="about:blank"></iframe><a href="demos/b.html#top"></a>',
        encoding="utf-8",
    )
    return deck
