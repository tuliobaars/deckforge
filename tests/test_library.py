"""Tests for the presentation library behind the homepage."""

from __future__ import annotations

import json
import time

import pytest

from deckforge.library import Library, LibraryError, slugify


@pytest.fixture
def lib(tmp_path) -> Library:
    return Library(tmp_path / "library")


def _index_js(lib: Library) -> list:
    text = (lib.root / "index.js").read_text(encoding="utf-8")
    return json.loads(text.split(" = ", 2)[-1].rstrip().rstrip(";"))


def test_slugify():
    assert slugify("Quarterly Review — Q3 2026.pptx") == "quarterly-review-q3-2026-pptx"
    assert slugify("Apresentação São Paulo") == "apresentacao-sao-paulo"
    assert slugify("!!!") == "presentation"
    assert len(slugify("x" * 200)) <= 60


def test_add_from_path_and_bytes(lib, sample_pptx):
    a = lib.add(sample_pptx, theme="lumen-day")
    assert a["id"] == "sample"  # ids come from the file name (or an explicit title)
    b = lib.add(sample_pptx.read_bytes(), "Board Update.pptx", title="Board update")
    assert b["id"] == "board-update" and b["title"] == "Board update"
    c = lib.add(sample_pptx)  # same name -> unique id
    assert c["id"] == "sample-2"
    for item in (a, b, c):
        folder = lib.root / item["id"]
        assert (folder / "source.pptx").read_bytes() == sample_pptx.read_bytes()
        assert (folder / "deck.json").is_file() and (folder / "deck.js").is_file()
        assert item["path"] == f"library/{item['id']}"
    assert a["theme"] == "lumen-day" and a["slides"] == 4  # hidden slide skipped
    assert [s["name"] for s in a["sections"]] == ["Intro", "Data", "Visuals"]
    assert a["cover"]["title"] == "Quarterly Review"
    assert a["source_filename"] == "sample.pptx" and a["added_at"] and a["last_opened_at"] is None


def test_list_index_and_recent_first(lib, sample_pptx):
    first = lib.add(sample_pptx, "first.pptx")
    time.sleep(1.1)
    second = lib.add(sample_pptx, "second.pptx")
    assert [s["id"] for s in lib.list()] == [second["id"], first["id"]]
    time.sleep(1.1)
    lib.mark_opened(first["id"])
    assert [s["id"] for s in lib.list()] == [first["id"], second["id"]]
    index = json.loads((lib.root / "index.json").read_text(encoding="utf-8"))
    assert [s["id"] for s in index] == [first["id"], second["id"]]
    assert [s["id"] for s in _index_js(lib)] == [first["id"], second["id"]]
    assert lib.get(first["id"])["library"]["last_opened_at"]


def test_update_settings(lib, sample_pptx):
    item = lib.add(sample_pptx, "deck.pptx")
    natural = [s["budget_min"] for s in item["sections"]]
    updated = lib.update(item["id"], theme="neue-emerald", title="New title", section_budgets={"Data": 7})
    assert updated["theme"] == "neue-emerald" and updated["title"] == "New title"
    assert [s["budget_min"] for s in updated["sections"]] == [natural[0], 7.0, natural[2]]
    assert updated["section_overrides"] == {"Data": 7.0}
    deck_js = (lib.root / item["id"] / "deck.js").read_text(encoding="utf-8")
    assert '"theme": "neue-emerald"' in deck_js and '"look": "neue-emerald"' in deck_js
    reset = lib.update(item["id"], section_budgets={})
    assert [s["budget_min"] for s in reset["sections"]] == natural
    recreated = lib.update(item["id"], theme="journey", notes="all", max_minutes=2)
    assert recreated["theme"] == "journey" and recreated["style_label"].startswith("Journey")
    assert recreated["notes_mode"] == "all" and recreated["notes_written"] == recreated["slides"]
    assert recreated["max_minutes"] == 2 and recreated["duration_min"] <= 2
    assert lib.update(item["id"], max_minutes=0)["max_minutes"] is None
    with pytest.raises(LibraryError, match="Unknown theme"):
        lib.update(item["id"], theme="nope")
    with pytest.raises(LibraryError, match="notes mode"):
        lib.update(item["id"], notes="maybe")
    with pytest.raises(LibraryError, match="section_budgets"):
        lib.update(item["id"], section_budgets={"Nope": 3})
    with pytest.raises(LibraryError, match="Unknown setting"):
        lib.update(item["id"], colour="red")


def test_import_options(lib, sample_pptx):
    item = lib.add(sample_pptx, "opts.pptx", theme="acme-template", notes="off", max_minutes=3)
    deck = lib.get(item["id"])
    assert [s["look"] for s in deck["slides"]] == ["acme-cover", "acme-agenda", "acme-content", "acme-content"]
    assert item["notes_written"] == 0 and deck["slides"][3]["notes"] == ""
    assert item["duration_min"] <= 3 and item["suggested_min"] > 3
    assert lib.path(item["id"]) == lib.root / item["id"]
    with pytest.raises(LibraryError, match="notes mode"):
        lib.add(sample_pptx, notes="sometimes")
    with pytest.raises(LibraryError, match="max_minutes"):
        lib.add(sample_pptx, max_minutes=0)


def test_remove_and_unknown_ids(lib, sample_pptx):
    item = lib.add(sample_pptx, "gone.pptx")
    lib.remove(item["id"])
    assert not (lib.root / item["id"]).exists()
    assert lib.list() == [] and _index_js(lib) == []
    for bad in ("gone", "../etc", "", "UPPER", ".hidden"):
        with pytest.raises(LibraryError):
            lib.get(bad)
    with pytest.raises(LibraryError):
        lib.remove("gone")


def test_rejects_bad_uploads(lib, tmp_path):
    with pytest.raises(LibraryError, match="not a .pptx"):
        lib.add(b"hello", "x.pptx")
    with pytest.raises(LibraryError, match="Not a readable"):
        lib.add(b"PK\x03\x04garbage", "broken.pptx")
    with pytest.raises(LibraryError, match="Unknown theme"):
        lib.add(b"PK\x03\x04", "x.pptx", theme="nope")
    # failed imports leave nothing behind (no staging folders either)
    assert [p.name for p in lib.root.iterdir() if p.is_dir()] == []


def test_fixed_ids(lib, sample_pptx):
    assert lib.add(sample_pptx, deck_id="my-talk")["id"] == "my-talk"
    assert lib.add(sample_pptx, deck_id="my-talk")["id"] == "my-talk-2"
    with pytest.raises(LibraryError):
        lib.add(sample_pptx, deck_id="Bad Id")


def test_set_times(lib, sample_pptx):
    item = lib.add(sample_pptx, "times.pptx")
    data = lib.set_times(item["id"], {"1": 5})
    assert data["slides"][1]["time_min"] == 5 and data["slides"][1]["time_source"] == "edited"
    assert data["duration_min"] == round(sum(s["time_min"] for s in data["slides"]), 2)
    assert data["sections"][0]["budget_min"] == round(data["slides"][0]["time_min"] + 5, 2)
    assert lib.get(item["id"])["slides"][1]["time_override"] == 5
    cleared = lib.set_times(item["id"], {1: None})
    assert cleared["slides"][1]["time_source"] != "edited"
    for bad in ({"9": 1}, {"x": 1}, {"1": 0}, {"1": 500}, {"1": "soon"}):
        with pytest.raises(LibraryError):
            lib.set_times(item["id"], bad)
