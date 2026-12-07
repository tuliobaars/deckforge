"""Browser tests (Playwright/Chromium): homepage, player features, demo pages,
dual-screen presenter console and the handcrafted deck."""

from __future__ import annotations

import re
import threading

import pytest

from deckforge.library import Library
from deckforge.server import make_server

from conftest import REPO_ROOT

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect
pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as exc:  # browser binaries not installed
            pytest.skip(f"Chromium unavailable for Playwright: {exc}")
        yield browser
        browser.close()


@pytest.fixture
def context(browser):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    yield ctx
    ctx.close()


@pytest.fixture
def page(context):
    pg = context.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    return pg


@pytest.fixture
def server(tmp_path):
    srv = make_server(library=Library(tmp_path / "library"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def file_url(rel: str) -> str:
    path, _, rest = rel.partition("?")
    return (REPO_ROOT / path).as_uri() + (f"?{rest}" if rest else "")


# --- homepage (import & present) -------------------------------------------------------


def test_homepage_offline(page):
    page.goto(file_url("index.html"))
    expect(page.locator("#serverStatus")).to_contain_text("Offline")
    expect(page.locator("#exampleCards .df-card")).to_have_count(10)
    expect(page.locator("#exampleCards .df-card-title").first).to_have_text("All Teach All Learn")
    expect(page.locator("#exampleCards .df-theme-tag").first).to_have_text("Journey")
    expect(page.locator("#lookGrid .df-look")).to_have_count(21)  # original, Acme template, journey + 18 looks
    expect(page.locator("#offlineHelp")).to_be_visible()
    expect(page.locator("#fileInput")).to_be_disabled()
    expect(page.locator('[data-tool="check"]')).to_be_disabled()
    page.click('[data-tool="styles"]')  # works without the server
    expect(page.locator("#toolOutput")).to_contain_text("qa-playground")
    assert page.errors == []


def test_homepage_starts_with_a_random_look(page):
    from deckforge.styling import LOOK_IDS

    seen = set()
    for _ in range(6):
        page.goto(file_url("index.html"))
        expect(page.locator("#exampleCards .df-card")).to_have_count(10)
        look = page.locator("html").get_attribute("data-theme")
        assert look in LOOK_IDS
        seen.add(look)
    assert len(seen) > 1  # 6 draws from 18 looks: identical every time is ~1e-6
    page.goto(file_url("index.html?look=golden-hour"))
    expect(page.locator("html")).to_have_attribute("data-theme", "golden-hour")
    expect(page.locator("#menuTheme")).to_have_value("golden-hour")


def test_homepage_import_recreate_and_manage(page, server, sample_pptx):
    page.goto(server.url)
    expect(page.locator("#serverStatus")).to_contain_text("Server connected")
    expect(page.locator("#libraryCards .df-empty")).to_be_visible()
    expect(page.locator("#importBtn")).to_be_disabled()

    page.set_input_files("#fileInput", str(sample_pptx))
    expect(page.locator("#fileName")).to_contain_text("sample.pptx")
    page.click('[data-style="acme-template"]')
    expect(page.locator("#styleChosen")).to_contain_text("Acme template")
    expect(page.locator("#stylePreview .df-slide")).to_have_attribute("data-theme", "acme-agenda")
    page.check('input[name="notes"][value="all"]')
    page.fill("#maxMinutes", "3")
    expect(page.locator("#importCli")).to_have_text("deckforge add sample.pptx --theme acme-template --notes all --max-minutes 3")
    page.click("#importBtn")
    result = page.locator("#importResult")
    expect(result).to_contain_text("Quarterly Review", timeout=20_000)
    expect(result).to_contain_text("4 notes written")
    expect(result).to_contain_text("fitted to")
    deck = Library(server.library.root).get("sample")
    assert [s["look"] for s in deck["slides"]] == ["acme-cover", "acme-agenda", "acme-content", "acme-content"]
    assert sum(s["time_min"] for s in deck["slides"]) <= 3

    card = page.locator("#libraryCards .df-card")
    expect(card).to_have_count(1)
    expect(card.locator(".df-theme-tag")).to_have_text("Acme template")
    card.locator('[data-act="settings"]').click()
    expect(page.locator("#settings")).to_be_visible()
    page.fill("#setTitle", "Board update")
    page.select_option("#setTheme", "neue-emerald")
    page.select_option("#setNotes", "missing")
    page.fill("#setMax", "")
    page.fill("#budget1", "12")
    page.click('#settingsForm button[type="submit"]')
    expect(card.locator(".df-card-title")).to_have_text("Board update")
    expect(card.locator(".df-theme-tag")).to_have_text("Neue Emerald")
    deck = Library(server.library.root).get("sample")
    assert deck["sections"][1]["budget_min"] == 12 and deck["max_minutes"] is None
    assert {s["look"] for s in deck["slides"]} == {"neue-emerald"}

    with page.expect_download() as dl:
        card.locator('[data-act="json"]').click()
    assert dl.value.suggested_filename == "sample.json"
    with page.expect_download() as dl:
        card.locator('[data-act="standalone"]').click()
    assert dl.value.suggested_filename == "sample-standalone.zip"

    page.once("dialog", lambda d: d.accept())
    card.locator('[data-act="delete"]').click()
    expect(page.locator("#libraryCards .df-empty")).to_be_visible()
    assert page.errors == []


def test_homepage_tools(page, server, sample_pptx):
    page.goto(server.url + "#tools")
    expect(page.locator("#serverStatus")).to_contain_text("Server connected")
    page.click('[data-tool="check"]')
    expect(page.locator("#toolOutput")).to_contain_text("All local references resolve")
    page.click('[data-tool="demos"]')
    expect(page.locator("#toolOutput a", has_text="tealdeck.html")).to_have_attribute("href", "deck/demos/tealdeck.html")
    page.set_input_files("#fileInput", str(sample_pptx))
    with page.expect_download() as dl:
        page.click('[data-tool="parse"]')
    assert dl.value.suggested_filename == "sample.json"
    with page.expect_download() as dl:
        page.click('[data-tool="deckzip"]')
    assert dl.value.suggested_filename == "DeckForge-standalone.zip"
    assert page.errors == []


def test_homepage_rejects_non_pptx(page, server, tmp_path):
    bogus = tmp_path / "notes.pptx"
    bogus.write_text("not a presentation", encoding="utf-8")
    page.goto(server.url)
    expect(page.locator("#serverStatus")).to_contain_text("Server connected")
    page.set_input_files("#fileInput", str(bogus))
    page.click("#importBtn")
    expect(page.locator("#uploadMsg")).to_contain_text("not a .pptx")
    expect(page.locator("#uploadMsg")).to_have_class("df-msg is-error")


def test_standalone_export_works_offline(page, server, sample_pptx, tmp_path):
    import io
    import urllib.request
    import zipfile

    from test_server import CSRF, upload

    deck_id = upload(server, sample_pptx.read_bytes(), "Offline Talk.pptx", "?theme=golden-hour")[1]["presentation"]["id"]
    with urllib.request.urlopen(f"{server.url}api/presentations/{deck_id}/standalone.zip") as resp:
        zipfile.ZipFile(io.BytesIO(resp.read())).extractall(tmp_path)
    page.goto((tmp_path / deck_id / "index.html").as_uri())
    page.wait_for_url("**/app/player.html?deck=deck*")
    expect(page.locator("#dfCounter")).to_have_text("1 / 4")
    expect(page.locator("html")).to_have_attribute("data-theme", "golden-hour")
    assert CSRF and page.errors == []


# --- player ----------------------------------------------------------------------------


def test_player_features(page):
    page.goto(file_url("app/player.html?deck=examples/quarterly-business-review"))
    counter = page.locator("#dfCounter")
    expect(counter).to_have_text("1 / 8")
    expect(page.locator("html")).to_have_attribute("data-theme", "acme-cover")  # Acme template: cover first
    expect(page.locator("#dfStage .df-slide")).to_have_attribute("data-layout", "title")

    page.keyboard.press("ArrowRight")
    expect(counter).to_have_text("2 / 8")
    expect(page.locator("html")).to_have_attribute("data-theme", "acme-agenda")
    assert page.url.endswith("#2")
    page.keyboard.press("4")
    page.keyboard.press("Enter")
    expect(counter).to_have_text("4 / 8")
    expect(page.locator("#dfSectionLabel")).to_have_text("2/3 · Performance")
    expect(page.locator("html")).to_have_attribute("data-theme", "acme-content")

    page.keyboard.press("t")  # timer
    expect(page.locator("#dfTimer")).to_have_class("df-hud timer active")
    page.wait_for_timeout(1300)
    expect(page.locator("#dfTimer")).not_to_contain_text("17:00")

    page.keyboard.press("n")  # notes
    expect(page.locator("#dfNotes")).to_have_class("df-notes is-open")
    expect(page.locator("#dfNotesBody")).to_contain_text("August step")

    page.keyboard.press("g")  # overview grid with thumbnails grouped by section
    expect(page.locator("#dfOverview")).to_have_class("df-modal is-open")
    expect(page.locator(".df-ov-section")).to_have_count(3)
    expect(page.locator(".df-ov-card .df-slide")).to_have_count(8)
    page.locator(".df-ov-card").nth(6).click()
    expect(counter).to_have_text("7 / 8")

    page.keyboard.press("v")  # from "as designed" to the first look
    expect(page.locator("#dfTheme")).to_have_value("acme-cover")
    page.select_option("#dfTheme", "stage-amber")
    expect(page.locator("html")).to_have_attribute("data-theme", "stage-amber")
    expect(page.locator("#dfStage .df-slide")).to_have_attribute("data-title", "head")
    page.select_option("#dfTheme", "")  # back to as designed
    expect(page.locator("html")).to_have_attribute("data-theme", "acme-content")

    page.keyboard.press("b")
    expect(page.locator("#dfBlack")).to_have_class("df-black is-on")
    page.keyboard.press("b")
    page.keyboard.press("?")
    expect(page.locator("#dfHelp")).to_have_class("df-modal is-open")
    page.keyboard.press("Escape")
    expect(page.locator("#dfHelp")).not_to_have_class("df-modal is-open")
    page.keyboard.press("End")
    expect(counter).to_have_text("8 / 8")
    assert page.errors == []


def test_journey_morphs_through_all_looks(page):
    from deckforge.styling import LOOK_IDS

    page.goto(file_url("app/player.html?deck=examples/all-teach-all-learn"))
    seen = []
    for i in range(18):
        expect(page.locator("#dfCounter")).to_have_text(f"{i + 1} / 18")
        seen.append(page.locator("html").get_attribute("data-theme"))
        page.keyboard.press("ArrowRight")
    assert seen == LOOK_IDS
    assert page.errors == []


def test_player_missing_deck(page):
    page.goto(file_url("app/player.html?deck=examples/nope"))
    expect(page.locator(".df-error")).to_contain_text("Could not open")


# --- demo pages ------------------------------------------------------------------------


def test_demo_gallery_and_variants(page):
    page.goto(file_url("demo/index.html"))
    expect(page.locator("[data-variant]")).to_have_count(18)
    expect(page.locator("[data-variant] .df-slide")).to_have_count(18)
    page.locator('[data-variant="neue-dark"]').click()

    page.wait_for_url("**/demo/neue-dark.html*")
    expect(page.locator("html")).to_have_attribute("data-theme", "neue-dark")
    picker = page.locator("#dfExampleSelect")
    expect(picker.locator("option")).to_have_count(10)
    expect(page.locator(".df-tour")).to_be_visible()
    picker.select_option("examples/clinical-data-standards-101")
    expect(page.locator("#dfCounter")).to_have_text("1 / 9")
    page.click("#dfExNext")
    expect(picker).to_have_value("examples/offline-first-field-notes")
    page.click("#dfExPrev")
    expect(picker).to_have_value("examples/clinical-data-standards-101")
    page.keyboard.press("ArrowRight")
    expect(page.locator(".df-tour")).to_have_count(0)  # closes once you start presenting

    page.click("#dfLookNext")  # next look keeps the deck and slide
    page.wait_for_url("**/demo/neue-emerald.html*")
    expect(page.locator("html")).to_have_attribute("data-theme", "neue-emerald")
    expect(page.locator("#dfCounter")).to_have_text("2 / 9")
    expect(page.locator("#dfExampleSelect")).to_have_value("examples/clinical-data-standards-101")
    assert page.errors == []


# --- dual-screen presenter -------------------------------------------------------------


@pytest.mark.parametrize("mode", ["server", "file"])
def test_presenter_drives_audience_window(context, page, server, mode):
    rel = "app/presenter.html?deck=examples/all-teach-all-learn&theme=lab-twilight"
    page.goto(server.url + rel if mode == "server" else file_url(rel))
    expect(page.locator("#pcTitle")).to_have_text("All Teach All Learn")
    expect(page.locator("#pcCallout")).to_be_visible()
    with context.expect_page() as popup:
        page.click("#pcCalloutOpen")
    audience = popup.value
    audience.wait_for_load_state()
    expect(audience.locator("body")).to_have_class("df-player df-audience")
    expect(audience.locator("#dfCounter")).to_have_text("1 / 18")
    expect(page.locator("#pcConn")).to_have_text("Audience: live")

    page.keyboard.press("ArrowRight")  # advancing from slide 1 auto-starts the timer
    expect(audience.locator("#dfCounter")).to_have_text("2 / 18")
    expect(page.locator("#pcTimer")).to_contain_text("Pause")
    expect(page.locator("#pcNotes")).to_contain_text("Clear Split")
    expect(page.locator("#pcNextTitle")).to_have_text("How Every Project Connects")

    audience.keyboard.press("ArrowRight")  # clicker focused on the shared screen
    expect(page.locator("#pcCounter")).to_have_text("3 / 18")

    page.locator(".df-sec-row").nth(2).click()  # jump to Part II
    expect(audience.locator("#dfCounter")).to_have_text("11 / 18")
    expect(page.locator(".df-sec-row").nth(2)).to_have_class("df-sec-row is-current")
    page.wait_for_timeout(1300)
    expect(page.locator(".df-sec-row").nth(2).locator(".df-sec-time")).not_to_contain_text("00:00 /")

    page.select_option("#pcTheme", "neue-light")
    expect(audience.locator("html")).to_have_attribute("data-theme", "neue-light")
    page.keyboard.press("b")
    expect(audience.locator("#dfBlack")).to_have_class("df-black is-on")
    page.keyboard.press("b")
    expect(audience.locator("#dfBlack")).to_have_class("df-black")
    assert page.errors == []


# --- handcrafted deck ------------------------------------------------------------------


def test_handcrafted_deck_html_demos(page):
    page.goto(file_url("deck/index.html") + "#7")
    expect(page.locator("#slideCounter")).to_have_text("7 / 18")
    page.keyboard.press("d")  # teal_neue screens open in the theatre (image)
    expect(page.locator("#theatreBody img.theatre-image")).to_have_attribute("src", "assets/shots/teal-neue-home.jpg")
    page.keyboard.press("Escape")
    page.goto(file_url("deck/index.html") + "#9")
    page.reload()
    page.keyboard.press("d")  # tealdeck standalone HTML
    expect(page.locator("#theatreBody iframe")).to_have_attribute("src", "demos/tealdeck.html")
    assert page.errors == []


# --- speaker notes editing ---------------------------------------------------------------


def test_notes_editor_page_saves_to_server(page, server, sample_pptx):
    item = server.library.add(sample_pptx, notes="missing")
    page.goto(f"{server.url}app/notes.html?deck={item['path']}&back=../index.html")
    boxes = page.locator(".df-ne-text")
    expect(boxes).to_have_count(4)
    expect(page.locator("#neState")).to_have_text("All changes saved")
    expect(page.locator(".df-ne-row").nth(3).locator(".df-badge")).to_have_text("written by DeckForge")
    boxes.nth(1).fill("• Agenda, rewritten by hand")
    expect(page.locator("#neState")).to_have_text("Unsaved changes")
    page.keyboard.press("Control+s")
    expect(page.locator("#neState")).to_have_text("All changes saved")
    expect(page.locator(".df-ne-row").nth(1).locator(".df-badge")).to_have_text("edited")
    assert Library(server.library.root).get(item["id"])["slides"][1]["notes"] == "• Agenda, rewritten by hand"

    boxes.nth(2).fill("")
    page.locator(".df-ne-row").nth(2).locator('[data-act="suggest"]').click()
    expect(boxes.nth(2)).to_have_value(re.compile(r"^• Walk the table: Q1 and Q2 by Region"))
    expect(page.locator("#neState")).to_have_text("All changes saved")
    page.locator(".df-ne-row").nth(1).locator('[data-act="revert"]').click()
    expect(boxes.nth(1)).to_have_value("Keep the agenda short.")
    with page.expect_download() as dl:
        page.click("#nePptx")
    assert dl.value.suggested_filename == f"{item['id']}-with-notes.pptx"
    with page.expect_download() as dl:
        page.click("#neMd")
    assert dl.value.suggested_filename == f"{item['id']}-notes.md"
    page.click("#neBack")
    page.wait_for_url(server.url + "index.html")
    assert page.errors == []


def test_player_notes_edit_offline_keeps_edits_in_browser(page):
    page.goto(file_url("app/player.html?deck=examples/sprint-42-review#2"))
    expect(page.locator("#dfCounter")).to_have_text("2 / 6")
    page.keyboard.press("e")
    ta = page.locator("#dfNotesBody textarea")
    expect(ta).to_be_visible()
    expect(page.locator(".df-notes-where")).to_have_text("saves in this browser")
    ta.fill("My offline note")
    page.keyboard.press("ArrowRight")  # typing in the editor must not navigate
    expect(page.locator("#dfCounter")).to_have_text("2 / 6")
    ta.press("Control+s")
    expect(page.locator("#dfNotesBody")).to_have_text("My offline note")
    page.reload()
    expect(page.locator("#dfNotesBody")).to_have_text("My offline note")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("e")
    page.locator("#dfNotesBody textarea").fill("Saved by navigating away")
    page.locator("#dfNext").click()  # auto-saves the open editor
    page.locator("#dfPrev").click()
    expect(page.locator("#dfNotesBody")).to_have_text("Saved by navigating away")
    page.evaluate("localStorage.clear()")
    assert page.errors == []


def test_check_deck_ui_script():
    """The standalone UI checker passes: python3 tests/check_deck_ui.py (one example + synthetic)."""
    import subprocess
    import sys

    proc = subprocess.run(
        [sys.executable, "tests/check_deck_ui.py", "--deck", "examples/town-hall-2026", "--no-original"],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=240, check=False,
    )
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-2000:]
    assert "checks passed" in proc.stdout and "FAIL" not in proc.stdout
