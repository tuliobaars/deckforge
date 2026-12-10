from __future__ import annotations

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
        "DECKFORGE_LIBRARY",
    ):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def sample_pptx(tmp_path) -> Path:
    return build_sample_pptx(tmp_path / "sample.pptx", tmp_path / "src-images")
