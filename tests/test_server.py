"""Tests for the local server: static files, homepage and the library API."""

from __future__ import annotations

import io
import json
import threading
import zipfile
import urllib.error
import urllib.request
from urllib.parse import quote

import pytest

from deckforge.library import Library
from deckforge.server import make_server

from conftest import REPO_ROOT

CSRF = {"X-DeckForge-Request": "1"}


@pytest.fixture
def server(tmp_path):
    srv = make_server(port=None, library=Library(tmp_path / "library"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def call(srv, path, method="GET", body=None, headers=None):
    req = urllib.request.Request(srv.url.rstrip("/") + path, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.headers, err.read()


def api(srv, path, method="GET", payload=None, headers=None):
    body = json.dumps(payload).encode() if payload is not None else None
    hdrs = {**CSRF, "Content-Type": "application/json", **(headers or {})} if method != "GET" else {}
    status, _, raw = call(srv, path, method, body, hdrs)
    return status, json.loads(raw)


def upload(srv, pptx_bytes, name="Talk.pptx", query=""):
    headers = {**CSRF, "X-Filename": quote(name)}
    status, _, raw = call(srv, f"/api/presentations{query}", "POST", pptx_bytes, headers)
    return status, json.loads(raw)


def test_static_pages(server):
    status, headers, body = call(server, "/")
    assert status == 200 and body == (REPO_ROOT / "index.html").read_bytes()
    assert headers["Content-Type"].startswith("text/html")
    assert call(server, "/app/js/core.js")[1]["Content-Type"].startswith("text/javascript")
    assert call(server, "/app/css/app.css")[1]["Content-Type"].startswith("text/css")
    assert call(server, "/examples/index.js")[0] == 200
    assert call(server, "/deck/index.html")[0] == 200
    assert call(server, "/deck/assets/audio/ma1.mp3")[1]["Content-Type"] == "audio/mpeg"


@pytest.mark.parametrize("path", ["/.git/HEAD", "/.gitignore", "/%2Egitignore", "/library/.staging-x/deck.json"])
def test_hidden_files_are_not_served(server, path):
    assert call(server, path)[0] == 404


def test_health_themes_examples(server):
    assert api(server, "/api/health") == (200, {"ok": True, "app": "deckforge"})
    status, data = api(server, "/api/styles")
    assert status == 200 and len(data["themes"]) == 19 and len(data["looks"]) == 18
    assert set(data["modes"]) == {"journey", "acme-template", "match"} and data["default"] == "neue-light"
    assert set(data["notes"]) == {"missing", "all", "off"}
    status, data = api(server, "/api/examples")
    assert [p["id"] for p in data["presentations"]][:1] == ["all-teach-all-learn"]
    assert api(server, "/api/nope")[0] == 404


def test_presentation_lifecycle(server, sample_pptx):
    assert api(server, "/api/presentations") == (200, {"ok": True, "presentations": []})
    status, data = upload(server, sample_pptx.read_bytes(), "Team Update.pptx", "?theme=lumen-quant")
    assert status == 201
    item = data["presentation"]
    assert item["id"] == "team-update" and item["theme"] == "lumen-quant" and item["slides"] == 4
    deck_id = item["id"]

    # files are served from /library/<id>/
    status, _, js = call(server, f"/library/{deck_id}/deck.js")
    assert status == 200 and b"DECKFORGE_DECKS" in js
    assert call(server, "/library/index.js")[0] == 200

    status, data = api(server, f"/api/presentations/{deck_id}")
    assert status == 200 and data["deck"]["slides"][0]["title"] == "Quarterly Review"

    status, data = api(server, f"/api/presentations/{deck_id}", "PATCH", {"theme": "neue-dark", "section_budgets": {"Data": 9}})
    assert status == 200 and data["presentation"]["theme"] == "neue-dark"
    assert data["presentation"]["sections"][1]["budget_min"] == 9

    status, data = api(server, f"/api/presentations/{deck_id}/opened", "POST")
    assert status == 200 and data["presentation"]["last_opened_at"]

    assert [p["id"] for p in api(server, "/api/presentations")[1]["presentations"]] == [deck_id]
    assert api(server, f"/api/presentations/{deck_id}", "DELETE") == (200, {"ok": True})
    assert api(server, f"/api/presentations/{deck_id}")[0] == 404


def test_mutations_require_custom_header(server, sample_pptx):
    status, _, raw = call(server, "/api/presentations", "POST", sample_pptx.read_bytes(), {"X-Filename": "a.pptx"})
    assert status == 403 and b"X-DeckForge-Request" in raw
    assert call(server, "/api/presentations/x", "DELETE")[0] == 403
    assert api(server, "/api/presentations")[1]["presentations"] == []


def test_upload_errors(server):
    status, data = upload(server, b"not a pptx", "notes.txt")
    assert status == 400 and "Only .pptx" in data["error"]
    status, data = upload(server, b"plain text", "fake.pptx")
    assert status == 400 and "not a .pptx" in data["error"]
    status, data = upload(server, b"PK\x03\x04broken", "broken.pptx")
    assert status == 400 and "Not a readable" in data["error"]
    status, data = upload(server, b"PK\x03\x04", "x.pptx", "?theme=nope")
    assert status == 400 and "Unknown theme" in data["error"]
    status, _, raw = call(server, "/api/presentations", "POST", None, CSRF)
    assert status == 400


def test_patch_errors(server, sample_pptx):
    deck_id = upload(server, sample_pptx.read_bytes())[1]["presentation"]["id"]
    status, _, raw = call(server, f"/api/presentations/{deck_id}", "PATCH", b"{oops", {**CSRF})
    assert status == 400 and b"Invalid JSON" in raw
    assert api(server, f"/api/presentations/{deck_id}", "PATCH", ["list"])[0] == 400
    assert api(server, f"/api/presentations/{deck_id}", "PATCH", {"theme": "nope"})[0] == 400
    assert api(server, "/api/presentations/missing", "PATCH", {"theme": "neue-dark"})[0] == 404
    assert api(server, "/api/presentations/..%2Fetc", "DELETE")[0] == 400


def test_make_server_requires_index(tmp_path):
    with pytest.raises(FileNotFoundError):
        make_server(root=tmp_path, library=tmp_path / "lib")


def test_upload_with_recreate_options(server, sample_pptx):
    status, data = upload(server, sample_pptx.read_bytes(), "Opts.pptx", "?theme=journey&notes=all&max_minutes=2")
    assert status == 201
    item = data["presentation"]
    assert item["theme"] == "journey" and item["notes_written"] == item["slides"]
    assert item["max_minutes"] == 2 and item["duration_min"] <= 2
    assert upload(server, sample_pptx.read_bytes(), "x.pptx", "?max_minutes=abc")[0] == 400
    assert upload(server, sample_pptx.read_bytes(), "x.pptx", "?notes=never")[0] == 400


def test_presentation_downloads(server, sample_pptx):
    deck_id = upload(server, sample_pptx.read_bytes(), "Talk.pptx")[1]["presentation"]["id"]
    status, headers, raw = call(server, f"/api/presentations/{deck_id}/extraction.json")
    assert status == 200 and 'filename="talk.json"' in headers["Content-Disposition"]
    assert json.loads(raw)["slides"][0]["title"] == "Quarterly Review"

    status, headers, raw = call(server, f"/api/presentations/{deck_id}/standalone.zip")
    assert status == 200 and headers["Content-Type"] == "application/zip"
    names = zipfile.ZipFile(io.BytesIO(raw)).namelist()
    assert {"talk/index.html", "talk/app/player.html", "talk/app/presenter.html", "talk/app/js/core.js",
            "talk/deck/deck.js", "talk/deck/deck.json"} <= set(names)
    assert not any(n.endswith("source.pptx") for n in names)
    assert call(server, f"/library/{deck_id}/source.pptx")[2] == sample_pptx.read_bytes()
    assert call(server, "/api/presentations/missing/standalone.zip")[0] == 404


def test_tools_read_only(server, sample_pptx):
    status, data = api(server, "/api/tools/check")
    assert status == 200 and data["page"] == "deck/index.html"
    assert data["missing"] == []
    status, data = api(server, "/api/tools/demos")
    assert {"tealdeck.html", "rockshiny-karaoke.html"} <= {d["name"] for d in data["demos"]}
    assert all(d["url"].startswith("deck/demos/") for d in data["demos"])
    status, headers, raw = call(server, "/api/tools/parse", "POST", sample_pptx.read_bytes(), {**CSRF, "X-Filename": "My%20Deck.pptx"})
    assert status == 200 and 'filename="My Deck.json"' in headers["Content-Disposition"]
    assert json.loads(raw)["sections"][0]["name"] == "Intro"
    assert call(server, "/api/tools/parse", "POST", b"nope", CSRF)[0] == 400
    assert call(server, "/api/tools/parse", "POST", sample_pptx.read_bytes())[0] == 403  # CSRF header
    assert api(server, "/api/tools/unknown")[0] == 404


def test_tool_export_original_deck(server):
    status, headers, raw = call(server, "/api/tools/deck.zip")
    assert status == 200 and 'filename="DeckForge-standalone.zip"' in headers["Content-Disposition"]
    names = zipfile.ZipFile(io.BytesIO(raw)).namelist()
    assert "DeckForge-standalone/index.html" in names and "DeckForge-standalone/js/deck.js" in names


def test_tools_regenerate_into_server_root(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    (root / "index.html").write_text("<p>menu</p>", encoding="utf-8")
    srv = make_server(root=root, library=Library(tmp_path / "lib"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        status, data = api(srv, "/api/tools/demo", "POST", {})
        assert status == 200 and len(data["pages"]) == 19 and (root / "demo" / "index.html").is_file()
        status, data = api(srv, "/api/tools/examples", "POST", {})
        assert status == 200 and len(data["presentations"]) == 10
        assert (root / "examples" / "town-hall-2026" / "deck.js").is_file()
        assert api(srv, "/api/examples")[1]["presentations"][0]["id"] == "all-teach-all-learn"
    finally:
        srv.shutdown()
        srv.server_close()


def test_notes_api(server, sample_pptx):
    deck_id = upload(server, sample_pptx.read_bytes(), "Notes.pptx")[1]["presentation"]["id"]
    base = f"/api/decks/library/{deck_id}"
    status, data = api(server, f"{base}/notes", "PUT", {"updates": {"1": "• My agenda notes"}})
    assert status == 200 and data["slides"][0]["index"] == 1
    assert data["slides"][0]["notes"] == "• My agenda notes" and data["slides"][0]["notes_edited"] is True
    status, _, js = call(server, f"/library/{deck_id}/deck.js")
    assert "• My agenda notes" in js.decode("utf-8")

    status, data = api(server, f"{base}/notes/suggest", "POST", {"index": 1})
    assert status == 200 and data["notes"].startswith("• Agenda — 2 points to")
    assert "• Tip: Say roughly how long each part takes" in data["notes"]  # agenda, found via the thesaurus
    status, headers, raw = call(server, f"{base}/notes.md")
    assert status == 200 and headers["Content-Type"].startswith("text/markdown")
    assert "### 2. Agenda" in raw.decode("utf-8") and "• My agenda notes" in raw.decode("utf-8")
    status, headers, raw = call(server, f"{base}/with-notes.pptx")
    assert status == 200 and f'filename="{deck_id}-with-notes.pptx"' in headers["Content-Disposition"]
    from pptx import Presentation

    assert "• My agenda notes" in Presentation(io.BytesIO(raw)).slides[1].notes_slide.notes_text_frame.text

    status, data = api(server, f"{base}/notes", "PUT", {"updates": {"1": None}})
    assert data["slides"][0]["notes"] == "Keep the agenda short." and data["slides"][0]["notes_edited"] is False
    assert api(server, f"{base}/notes", "PUT", {"updates": {"42": "x"}})[0] == 400
    assert api(server, f"{base}/notes", "PUT", {"nope": 1})[0] == 400
    assert api(server, f"{base}/notes/suggest", "POST", {"index": "1"})[0] == 400
    assert api(server, "/api/decks/elsewhere/x/notes", "PUT", {"updates": {}})[0] == 404
    assert api(server, f"/api/decks/library/missing/notes", "PUT", {"updates": {}})[0] == 404
    assert call(server, f"{base}/notes", "PUT", b'{"updates": {}}', {"Content-Type": "application/json"})[0] == 403


def test_example_notes_are_editable(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    (root / "index.html").write_text("<p>menu</p>", encoding="utf-8")
    srv = make_server(root=root, library=Library(tmp_path / "lib"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        api(srv, "/api/tools/examples", "POST", {})
        status, data = api(srv, "/api/decks/examples/sprint-42-review/notes", "PUT", {"updates": {"0": "Hello team"}})
        assert status == 200 and data["slides"][0]["notes"] == "Hello team"
        deck = json.loads((root / "examples" / "sprint-42-review" / "deck.json").read_text(encoding="utf-8"))
        assert deck["slides"][0]["notes"] == "Hello team"
    finally:
        srv.shutdown()
        srv.server_close()


def test_range_requests_for_media(server):
    path = "/deck/assets/audio/ma_all.mp3"
    size = (REPO_ROOT / "deck/assets/audio/ma_all.mp3").stat().st_size
    status, headers, body = call(server, path, headers={"Range": "bytes=0-99"})
    assert status == 206 and len(body) == 100 and headers["Content-Range"] == f"bytes 0-99/{size}"
    assert headers["Content-Type"] == "audio/mpeg"
    status, headers, body = call(server, path, headers={"Range": "bytes=-10"})
    assert status == 206 and body == (REPO_ROOT / "deck/assets/audio/ma_all.mp3").read_bytes()[-10:]
    status, headers, body = call(server, path, headers={"Range": f"bytes={size + 5}-"})
    assert status == 416 and headers["Content-Range"] == f"bytes */{size}"
    status, headers, body = call(server, path)
    assert status == 200 and headers["Accept-Ranges"] == "bytes" and len(body) == size
    assert call(server, "/deck/assets/video/quantskill-launch.vtt")[1]["Content-Type"].startswith("text/vtt")


def test_times_and_settings_api(server, sample_pptx):
    deck_id = upload(server, sample_pptx.read_bytes(), "Timing.pptx")[1]["presentation"]["id"]
    base = f"/api/decks/library/{deck_id}"
    status, data = api(server, f"{base}/times", "PUT", {"updates": {"2": 6}})
    assert status == 200 and data["slides"][2]["time_source"] == "edited" and data["duration_min"] >= 6
    assert api(server, f"{base}/times", "PUT", {"updates": {"2": -1}})[0] == 400
    status, data = api(server, f"{base}/settings", "PATCH", {"notes": "all", "max_minutes": 4, "theme": "match"})
    assert status == 200 and data["presentation"]["theme"] == "match" and data["duration_min"] <= 4
    assert data["presentation"]["notes_written"] == 4
    assert api(server, f"{base}/settings", "PATCH", {"theme": "nope"})[0] == 400
    assert api(server, f"{base}/settings", "PATCH", ["x"])[0] == 400
